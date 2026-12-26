"""Startpunkt för den paketerade appen (AnnoModManager.exe) och för utveckling.

    py run_gui.py                 startar skrivbordsfönstret
    py run_gui.py --smoke-test    dolt röktest (används av packaging/build_release.ps1)
"""

from __future__ import annotations

import sys

from anno_mod_manager.gui import main

if __name__ == "__main__":
    sys.exit(main())
