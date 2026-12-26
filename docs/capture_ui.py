"""Tar skärmdumpar av Anno Mod Managers gränssnitt (för README och designkontroll).

Körs med valfri Python som har playwright installerad, t.ex. Seed Explorers venv:

    C:\\projekt\\anno1800-seed-explorer\\.venv\\Scripts\\python.exe docs\\capture_ui.py

Läser den riktiga installationen skrivskyddat via Api och injicerar svaren som en
pywebview-attrapp i sidan, så inget flyttas eller ändras. Använder Microsoft Edge
som redan finns på datorn.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from anno_mod_manager.api import Api  # noqa: E402
from anno_mod_manager.paths import discover  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
VIEWPORT = {"width": 1440, "height": 900}

STUB_JS = """
(() => {
  const S = window.__STUB__;
  const later = (v) => Promise.resolve(v);
  window.pywebview = { api: {
    bootstrap: () => later(S.boot),
    packages: (slug) => later(S.packages[slug] || S.packages['all']),
    set_package: (slug, key, on) => later(S.packages[slug] || S.packages['all']),
    apply_profile: (slug, fix, force) => later(S.applyResult),
    verify_profile: (slug) => later(S.verify),
    reset_all: (force) => later(S.boot),
    create_profile: (title, from) => later(S.boot),
    delete_profile: (slug) => later(S.boot)
  }};
})();
"""


def build_stub() -> dict:
    api = Api(discover())
    boot = api.bootstrap()
    packages = {}
    for profile in boot["profiles"]:
        data = api.packages(profile["slug"])
        if data.get("ok"):
            packages[profile["slug"]] = data

    core = packages["core"]
    core_view = copy.deepcopy(core)
    core_view["gameRunning"] = False

    # Ett snyggt "tillämpad"-resultat: core på, allt annat pausat.
    apply_result = copy.deepcopy(core_view)
    paused = [p for p in core_view["packages"] if p["key"] in set(core_view["plan"]["pause"])]
    paused_keys = {p["key"] for p in paused}
    for item in apply_result["packages"]:
        if item["key"] in paused_keys:
            item["stashed"] = True
    apply_result["plan"] = {"pause": [], "restore": []}
    apply_result["summary"]["packagesStashed"] = sum(1 for p in apply_result["packages"] if p["stashed"])
    apply_result["summary"]["toPause"] = 0
    apply_result["applied"] = {"profile": "core", "title": core["profile"]["title"], "at": "2026-12-26 19:05:12", "mechanism": "stash"}
    apply_result["appliedNow"] = {
        "paused": [{"key": p["key"], "title": p["title"]} for p in paused[:12]],
        "restored": [],
        "moveProblems": [],
        "fixChanges": [],
    }

    verify_ok = {
        "ok": True,
        "matches": True,
        "profile": "core",
        "profileTitle": core["profile"]["title"],
        "sessionStarted": "2026-12-26 18:36:54.720",
        "complete": True,
        "loadedCount": core["summary"]["modsOn"],
        "expectedOn": core["summary"]["modsOn"],
        "expectedOff": core["summary"]["modsOff"],
        "missing": [],
        "unexpected": [],
    }

    boot_view = copy.deepcopy(boot)
    boot_view["activeProfile"] = "core"
    boot_view["gameRunning"] = False
    return {
        "boot": boot_view,
        "packages": {**{k: copy.deepcopy(v) for k, v in packages.items() if k != "core"}, "core": core_view},
        "applyResult": apply_result,
        "verify": verify_ok,
    }


def main() -> int:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    index = ROOT / "frontend" / "index.html"
    stub = build_stub()
    init_script = "window.__STUB__ = " + json.dumps(stub, ensure_ascii=False) + ";\n" + STUB_JS

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)

        def shot(name: str) -> None:
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / name))
            print("skriv", OUT / name)

        page.add_init_script(script=init_script)
        page.goto(index.as_uri())
        page.wait_for_selector(".pkg")
        page.wait_for_timeout(500)
        shot("ui-paket.png")

        page.click(".pkg .pkg-expand")
        shot("ui-paket-expanderad.png")

        # Problempanelen: profilen "all" har två varningar i den riktiga katalogen.
        page.select_option("#profile-select", "all")
        page.wait_for_selector('[data-action="problems"]')
        page.wait_for_timeout(250)
        page.click('[data-action="problems"]')
        page.wait_for_selector("#modal:not([hidden])")
        shot("ui-problem.png")
        page.keyboard.press("Escape")

        page.select_option("#profile-select", "core")
        page.wait_for_timeout(400)
        page.click("#btn-apply")
        page.wait_for_selector("#modal:not([hidden])")
        shot("ui-tillampa.png")
        page.click(".modal-actions button:last-child")
        page.wait_for_timeout(300)
        shot("ui-klart.png")
        page.keyboard.press("Escape")
        page.evaluate("document.querySelectorAll('.toast').forEach((el) => el.remove())")

        page.click("#btn-new-profile")
        page.wait_for_selector("#modal:not([hidden])")
        shot("ui-ny-profil.png")
        page.keyboard.press("Escape")

        page.click('.nav-btn[data-view="profiles"]')
        shot("ui-profiler.png")

        page.click('.nav-btn[data-view="verify"]')
        page.wait_for_timeout(200)
        page.click("#btn-verify")
        page.wait_for_selector(".banner")
        shot("ui-kontroll.png")

        page.click('.nav-btn[data-view="about"]')
        shot("ui-om.png")

        # Engelska är också valbart (SV/EN i sidopanelen).
        page.click('.nav-btn[data-view="packages"]')
        page.wait_for_timeout(200)
        page.click('.lang-switch button[data-lang="en"]')
        page.wait_for_timeout(350)
        shot("ui-paket-en.png")
        page.click('.lang-switch button[data-lang="sv"]')

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
