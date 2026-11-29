"""Provide a demo by default when opening the Windows executable."""

import sys

from suiteledger.cli import main


if __name__ == "__main__":
    if len(sys.argv) == 1:
        status = main(["demo"])
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                input("\nPress Enter to close.")
            except (EOFError, KeyboardInterrupt):
                pass
    else:
        status = main()
    raise SystemExit(status)
