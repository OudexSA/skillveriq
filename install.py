#!/usr/bin/env python3
"""Install skillveriq itself into Claude Code and Codex.

    python3 install.py                     both agents, for this user
    python3 install.py --agent codex       repeat for another target, or use --agent all
    python3 install.py --scope project --project PATH
    python3 install.py --force             replace an older version (a backup is kept)
"""
import sys
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("skillveriq needs Python 3.9 or newer")
SKILL = Path(__file__).resolve().parent / "skills" / "skillveriq"
sys.path.insert(0, str(SKILL / "scripts"))
sys.dont_write_bytecode = True

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    import svq
    code = svq.main(["install", str(SKILL), *sys.argv[1:]])
    if code == 0 and "--dry-run" not in sys.argv:
        print("\nTry it: ask your agent to \"make a skill from https://github.com/owner/repo and install it\".\n"
              "If the skill does not appear, restart the agent.")
    sys.exit(code)
