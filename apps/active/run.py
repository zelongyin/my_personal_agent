"""Look at the owner's new data once, by hand (the loop itself runs inside pa-api, see loop.py).

    python -m apps.active.run --show        # what the owl would see now: new items and the step's prompt, no model call
    python -m apps.active.run --once        # one real look and step (spends a cent or two), even when the mode is off
    python -m apps.active.run --dry --once  # the same with the mock model, no network
"""
from __future__ import annotations

import sys

from core import db

from . import loop, sources, store, think


def main(argv: list[str]) -> int:
    conn = db.connect()
    db.init(conn)
    c = store.cfg()
    dry = "--dry" in argv
    if "--show" in argv:
        new = sources.fresh(conn, sources.collect(conn))
        print(f"{len(new)} new or changed items ({sum(1 for i in new if not i.get('minor'))} worth a line):")
        for it in new[:40]:
            print(("   " if it.get("minor") else " * ") + it["line"])
        u = {"id": 0, "items": loop._refs(None, new), "steps": 0, "pieces": 0}
        system, version = think.system_prompt(c, conn)
        user, shown = think.user_message(conn, u, c, store.utcnow())
        print(f"\n--- prompt {version}: system {len(system)} chars, step {len(user)} chars, {len(shown)} lines shown ---\n")
        print(user)
        return 0
    if "--once" in argv:
        was = store.is_on(conn)
        store.set_on(conn, True)
        try:
            out = loop.tick(conn, thinker=think.make_thinker(dry, c), c=c, force=True)
        finally:
            store.set_on(conn, was)
        print(out)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
