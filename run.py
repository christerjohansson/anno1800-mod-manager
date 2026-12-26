"""Startar Anno Mod Manager från projektmappen:  py -3 run.py <kommando>."""

from __future__ import annotations

import sys

from anno_mod_manager.cli import main

if __name__ == "__main__":
    sys.exit(main())
