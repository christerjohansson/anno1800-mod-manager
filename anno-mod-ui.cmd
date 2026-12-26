@echo off
rem Anno Mod Manager – skrivbordsappen i utvecklingsmiljön (kräver .venv med pywebview).
rem I den paketerade versionen startas appen med AnnoModManager.exe i stället.
"%~dp0.venv\Scripts\pythonw.exe" -m anno_mod_manager.gui %*
