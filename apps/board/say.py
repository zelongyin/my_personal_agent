"""An agent answers the owner on a Board item, in the item's thread (like a help ticket).

    python -m apps.board.say <item-id> <role> "what you did, or what you need from the owner"

Then `make site` so Home and Dev → Board show it. The answer ends the item's "agent is on it" lock. Remove the item
from wiki/board.yaml when it is done, as before."""
from __future__ import annotations

import sys

from . import board


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        it = board.say(a[0], a[1], a[2])
    except KeyError:
        print(f"no board item {a[0]!r}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    print(f"answered on “{it['title']}” ({len(it['replies'])} in its thread); run make site")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
