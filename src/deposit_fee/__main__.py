"""Run with: python -m deposit_fee

Uses an absolute import so PyInstaller can also use this file as its entry script.
"""

import sys

from deposit_fee.cli import main

if __name__ == "__main__":
    sys.exit(main())
