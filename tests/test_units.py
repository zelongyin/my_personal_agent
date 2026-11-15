"""ops/deploy/pa-units: the owner-installed helper that lets agents install the house's systemd units, never as root."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

from core.config import ROOT

_loader = SourceFileLoader("pa_units", str(ROOT / "ops" / "deploy" / "pa-units"))
_spec = spec_from_loader("pa_units", _loader)
units = module_from_spec(_spec)
_loader.exec_module(units)

SERVICE = """[Unit]
Description=pa mailbox
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=zelong
WorkingDirectory=/home/zelong/pa
EnvironmentFile=/home/zelong/pa/.env
ExecStart=/home/zelong/.local/bin/uv run python -m apps.mailbox.run
TimeoutStartSec=900
Nice=10
"""
HOUSE = {"mailbox.service", "mailbox.timer"}


def test_every_card_the_house_has_passes():
    cards = sorted(Path(ROOT / "ops" / "systemd").glob("*.[st]*"))
    house = {c.name for c in cards}
    for c in cards:
        units.check_card(c.name, c.read_text(), house)


def test_a_plain_house_service_passes():
    assert units.check_card("mailbox.service", SERVICE, HOUSE)["install"] == []


@pytest.mark.parametrize("change, why", [
    (("User=zelong", "User=root"), "must run as zelong"),
    (("User=zelong\n", ""), "needs exactly one User"),
    (("ExecStart=/home", "ExecStart=+/home"), "run the step as root"),
    (("ExecStart=/home", "ExecStart=-!/home"), "run the step as root"),
    (("Nice=10", "StandardOutput=file:/etc/sudoers.d/x"), "opened as root"),
    (("Nice=10", "BindReadOnlyPaths=/home/zelong/x:/etc/sudoers.d/x"), "not an allowed setting"),
    (("Nice=10", "AmbientCapabilities=CAP_SYS_ADMIN"), "not an allowed setting"),
    (("Nice=10", "SupplementaryGroups=sudo"), "not an allowed setting"),
    (("Nice=10", "Nice=-20"), "Nice must be"),
    (("Wants=network-online.target", "Wants=reboot.target"), "only network targets"),
    (("WorkingDirectory=/home/zelong/pa", "WorkingDirectory=/root"), "must be under /home/zelong/"),
    (("Nice=10", "Nice=10\n[Install]\nAlias=ssh.service"), "not an allowed setting"),
])
def test_side_doors_to_root_are_refused(change, why):
    with pytest.raises(units.Refused, match=why):
        units.check_card("mailbox.service", SERVICE.replace(*change), HOUSE)


def test_names_and_timers():
    with pytest.raises(units.Refused, match="plain lower-case"):
        units.check_card("Evil@x.service", SERVICE, HOUSE)
    timer = "[Unit]\nDescription=t\n\n[Timer]\nOnCalendar=*:00/30\nUnit=sshd.service\n\n[Install]\nWantedBy=timers.target\n"
    with pytest.raises(units.Refused, match="not one of the house's services"):
        units.check_card("mailbox.timer", timer, HOUSE)
    ok = units.check_card("mailbox.timer", timer.replace("sshd.service", "mailbox.service"), HOUSE)
    assert ok["install"] == ["timers.target"] and ok["unit"] == "mailbox.service"
