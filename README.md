<div align="center">
  <img src="docs/logo.png" alt="Anno Mod Manager" width="840" />
  <br /><br />

  [![Version](https://img.shields.io/badge/version-1.0.1-c9a45c?style=flat-square&labelColor=1c140e)](VERSION)
  [![Build](https://github.com/christerjohansson/anno1800-mod-manager/actions/workflows/build.yml/badge.svg?branch=main)](https://github.com/christerjohansson/anno1800-mod-manager/actions/workflows/build.yml)
  ![Python](https://img.shields.io/badge/python-3.13-4b8bbe?style=flat-square&labelColor=1c140e)
  ![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-c9a45c?style=flat-square&labelColor=1c140e)
  ![UI](https://img.shields.io/badge/UI-steampunk-b5673a?style=flat-square&labelColor=1c140e)
  ![Languages](https://img.shields.io/badge/languages-SV%20%7C%20EN-c9a45c?style=flat-square&labelColor=1c140e)
  ![Data](https://img.shields.io/badge/data-100%25%20local-5e8a45?style=flat-square&labelColor=1c140e)
</div>

# Anno Mod Manager

Ett skrivbordsprogram för Windows som byter mellan **modprofiler för Anno 1800** utanför spelet – även för de 90+ paket som är hämtade via mod.io. Du väljer en profil, verktyget pausar och återaktiverar paketmappar, och efter uppstart jämför det spelets egen logg mot profilen. Inget avinstalleras, inget raderas och inget laddas ner igen. Gränssnittet är gjort i mässing, valnöt och lite ånga – och finns på **svenska och engelska**.

> **English?** Jump to the [English section](#english) below for the full documentation in English.

## Skärmdumpar

![Paketlistan med CORE-profilen](docs/screenshots/ui-paket.png)

*Paketlistan – 95 paket med reglage, sökfält, filter och statusbrickor. Här visar profilen CORE vad som är på, av och pausat, och knappen **Tillämpa profil** visar hur många paket som kommer att flyttas.*

![Expanderat paket med undermods](docs/screenshots/ui-paket-expanderad.png)

*Expandera ett paket för att se varje undermod med ModID, version och beroenden. mod.io-paket buntar ofta in flera mods under samma paket.*

![Tillämpa-dialogen](docs/screenshots/ui-tillampa.png)

*Innan något flyttas visar dialogen exakt vilka paket som pausas respektive återaktiveras.*

![Klart-dialogen](docs/screenshots/ui-klart.png)

*Efter tillämpningen: resultatet med de pausade paketen och en genväg till Kontroll-fliken.*

![Profiler](docs/screenshots/ui-profiler.png)

*Profilkorten – visa paketen, duplicera eller ta bort. Den tillämpade profilen har ett band.*

![Kontroll mot loggen](docs/screenshots/ui-kontroll.png)

*Kontroll-fliken jämför den senaste modladdningen i `mod-loader.log` med profilen: grön banner när loggen stämmer, röd med listor över saknade och oväntat laddade mods när den avviker.*

![Engelska som valbart språk](docs/screenshots/ui-paket-en.png)

*Hela gränssnittet finns även på engelska – växla med SV/EN längst ned i sidopanelen.*

> Skärmdumparna genereras av `docs\capture_ui.py` (headless Edge via Playwright med en attrapp av API:t, så inget i din installation ändras).

## Funktioner

- **Paketlista** för alla mod.io-paket och manuella mods (mappar och zip), med sökning, filter (*Alla · På · Av · Pausade · Problem*) och expanderbara undermods med ModID, version och beroenden.
- **Profiler** – en lista över vilka paket som ska vara på. Reglagen i paketlistan ändrar profilen direkt, och varje ändring sparas. Skapa nya profiler (tomma eller kopior), duplicera och ta bort.
- **Beroende- och konfliktkontroll** – varnar för saknade beroenden (`ModDependencies`), inkompatibiliteter (`IncompatibleIds`) och kan automatiskt slå på saknade beroenden.
- **Tillämpa** – pausar/återaktiverar hela paketmappar med en förhandsvisning; vägrar medan Anno 1800 körs.
- **Kontroll** – verifierar mot spelets `mod-loader.log` att exakt rätt mods laddades vid senaste uppstarten.
- **Återställ allt** – flyttar tillbaka alla pausade paket.
- **Steampunk-gränssnitt** i ett eget fönster (pywebview + WebView2), typsnitt Cinzel och Cormorant Garamond (SIL OFL).
- **Svenska och engelska** som valbara språk; valet sparas.
- **100 % lokalt** – inga konton, ingen server, inga uppkopplingar. Verktyget rör inte dina prenumerationer på mod.io.

## Så fungerar det

Anno 1800:s laddare skannar mod.io-paket i `C:\Users\Public\mod.io\4169\mods\<paketid>` och manuella mods i `Dokument\Anno 1800\mods` (samt spelets egen `mods`-mapp om den finns). Verktyget **pausar** ett paket genom att flytta hela mappen utanför den mapp laddaren skannar:

| Källa | Aktiv | Pausad (`mods_disabled`) |
| --- | --- | --- |
| mod.io-paket | `…\4169\mods\<paketid>` | `…\4169\mods_disabled\<paketid>` |
| Manuell mod (mapp eller zip) | `Dokument\Anno 1800\mods\<namn>` | `Dokument\Anno 1800\mods_disabled\<namn>` |

Flytten är en namnbyte på samma disk (omedelbar), `mod.io\4169\metadata\state.json` rörs inte, och **Återställ allt** flyttar tillbaka allt. Inget raderas och inget skrivs över: finns målet redan hoppas paketet över med en varning.

### Varför inte en aktiveringsfil?

Modladdarens dokumentation nämner en aktiveringsfil (`activation.json` / `activations.json` med `disabledIds`). Den har **ingen effekt** i den här spelversionen. Testat 2026-12-26, varje gång med ny uppstart och kontroll av loggen:

| Test | Fil | Utfall |
| --- | --- | --- |
| 1 | `Dokument\Anno 1800\mods\activations.json` med två mod.io-mods | ignorerad |
| 2 | `Dokument\Anno 1800\mods\activation.json` med två mod.io-mods | ignorerad |
| 3a | `Dokument\…\mods\activation.json` med den manuella moden `ChristerHQ_NoSnowAndRain` | ignorerad |
| 3b | `<spelmapp>\mods\activation.json` med två mod.io-mods | ignorerad |

Spelets egen avaktivering i Mod Browser (*My Collection*) fungerar, men sparar bara i kontodata – inga lokala filer ändras – så den kan inte styras utifrån. Pausmappar däremot är verifierade i skarpt läge: pausade paket laddas inte, ligger kvar i `mods_disabled` och laddas inte ner igen.

### Delade mods

Många mod.io-paket buntar in samma delade mods (t.ex. `shared-pools-and-definitions` finns i ett 40-tal paket, och Jakobs paket delar undermods som `merge-tabs-jakob`). Laddaren laddar bara en kopia per ModID. Verktyget räknar därför en mod som **på** så länge minst ett paket som innehåller den är på.

## Ladda ner och installera

Hämta senaste versionen från [**Releases**](https://github.com/christerjohansson/anno1800-mod-manager/releases/latest):

| Fil | Vad det är |
| --- | --- |
| `AnnoModManager-Setup-1.0.1.exe` | Installationsprogram (per användare, ingen administratör krävs). Skapar genvägar i Startmenyn och på skrivbordet. |
| `AnnoModManager-Portable-1.0.1.zip` | Portabel version – packa upp och dubbelklicka på `AnnoModManager.exe`. Profiler och status sparas i `user_data` bredvid exe-filen. |
| `SHA256SUMS-1.0.1.txt` | Kontrollsummor för filerna ovan. |

**Första start:** exe-filerna är inte kodsignerade, så Windows SmartScreen kan säga *"Windows har skyddat datorn"*. Klicka **Mer information → Kör ändå**. Krav: Windows 10/11 och Microsoft Edge WebView2 Runtime (ingår i Windows 11 och i uppdaterade Windows 10; installeras annars kostnadsfritt från Microsoft).

**Var sparas allt?**

| Vad | Var |
| --- | --- |
| Installerad app | `%LOCALAPPDATA%\AnnoModManager\` (profiler i `profiles\`, logg i `logs\app.log`) |
| Portabel app | `user_data\` bredvid `AnnoModManager.exe` (så länge `portable.flag` finns kvar) |
| Spelets mods | Rörs aldrig utöver flytten mellan `mods` och `mods_disabled` |

Vid avinstallation tas bara programmet bort – dina profiler i `%LOCALAPPDATA%\AnnoModManager` sparas.

## Snabbstart

1. **Stäng Anno 1800.** Verktyget vägrar flytta något medan spelet körs.
2. Starta **Anno Mod Manager** och välj en profil i listan (t.ex. `CORE – kärnan`).
3. Justera paketen med reglagen om du vill – statusbrickorna visar *På*, *Av*, *Pausad* och vad som kommer att hända.
4. Klicka **Tillämpa profil**, kontrollera listan i dialogen och bekräfta.
5. Starta Anno 1800 till huvudmenyn och stäng (eller fortsätt spela).
6. Öppna fliken **Kontroll** och klicka **Verifiera mot loggen** – grön banner betyder att exakt rätt mods laddades.

## Profiler

En profil är en JSON-fil i `profiles\<slug>.json` (i `user_data\` eller `%LOCALAPPDATA%\AnnoModManager\`):

```json
{
  "format": 1,
  "slug": "core",
  "title": "CORE – kärnan",
  "description": "…",
  "base": "none",
  "packages": ["3211314", "…", "manual:[Misc] No Snow and Rain"],
  "extraMods": [],
  "disabledMods": []
}
```

- `base: "none"` – bara paketen i listan är på; alla andra pausas.
- `base: "all"` – allt är på utom `packages` (som då är paket att pausa).
- `extraMods` – enskilda ModIDs utöver paketen. Eftersom pausning gäller **hela paket** håller en mod i `extraMods` hela sitt paket påslaget.
- `disabledMods` – enskilda ModIDs som ska slås av. Pausmekanismen klarar bara hela paket: står *alla* mods i ett paket i `disabledMods` pausas paketet, annars visas en varning och moden laddas ändå.

Paketnyckel: mod.io-paketets ID som text (`"3227009"`), manuella mods som `"manual:<mappnamn>"`.

### Standardprofiler

Skapas första gången och är sedan vanliga filer du kan ändra eller ta bort:

| Slug | Innehåll |
| --- | --- |
| `core` | 28 mod.io-paket + din lokala mod: Spice It Up QoL, Jakobs städer/visuella, Kurila Large Fishery, Community Patch, No Snow and Rain m.m. (80 mods på) |
| `core-optional` | `core` + 31 valfria paket (floder, ornament, skepp, kartor, specialister) – 119 mods på |
| `all` | Allt som är installerat (utgångsläget) |
| `vanilla` | Inget på – bra för felsökning |

Klassificeringen kommer från en genomgång av de 91 paket som var installerade 2026-12-26. Tre paket som laddades ner senare samma dag är inlagda manuellt: *Bigger Oil Pump Radius* i `core`, *The perfect specialists and items pack* i `core-optional`; *21 Legendary Items* (fuskgrejer) är utanför båda.

## Säkerhet

- Vägrar flytta något om `Anno1800.exe` körs.
- Raderar aldrig något: bara `os.rename` mellan `mods` och `mods_disabled`. Finns målet redan hoppas paketet över med en varning.
- Pausade paket hittas igen vid nästa start även om verktygets data skulle försvinna (katalogen läser båda mapparna).
- **Tänk på:** att stänga av mods som lagt till byggnader eller varor i en pågående sparfil kan göra sparfilen ostabil. Testa nya profiler på en ny stad eller efter backup av sparfilerna.
- Om du avaktiverar en mod i spelets Mod Browser räknar verktyget att den är på – **Kontroll** visar då att den "saknas" i loggen.

## Kommandoraden

Samma kärna finns som CLI (kräver bara Python 3.11+, inga externa paket):

| Kommando | Vad det gör |
| --- | --- |
| `scan [--packages] [--duplicates]` | Inventerar mods och paket, visar fel, varningar och pausade paket |
| `mods [--profile SLUG] [--package NYCKEL]` | Listar paket (med på/av/pausad enligt profil) eller modsen i ett paket |
| `profiles` | Listar profiler (`*` = senast tillämpad) |
| `show SLUG [--packages]` | Visar en profil och kontrollerar beroenden/konflikter |
| `apply SLUG [--dry-run] [--fix] [--force]` | Tillämpar profilen: pausar/återaktiverar paketmappar |
| `reset` | Återaktiverar alla pausade paket |
| `status` | Läget: pausade paket, tillämpad profil, logg |
| `verify [--profile SLUG]` | Jämför senaste modladdningen i loggen med profilen |
| `delete SLUG`, `export SLUG [-o FIL]`, `import FIL [--force]` | Hantera profiler som filer |

Exempel: `py -3 run.py apply core --dry-run`, `py -3 run.py verify`, eller `anno-mod.cmd scan --packages`.

## Bygga release (installationsprogram + portabel ZIP)

Kräver Python 3.13, Inno Setup 6 (`winget install JRSoftware.InnoSetup`) och:

```
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
pwsh -File packaging\build_release.ps1
```

Skriptet bygger `dist\AnnoModManager\AnnoModManager.exe` med PyInstaller (`--onedir`, fönsterlöst, ikon och versionsinfo), **röktestar exe-filen** i ett dolt fönster (både i `dist` och i det portabla paketet, där det även kontrollerar att data hamnar i `user_data` bredvid exe), skapar `AnnoModManager-Portable-<version>.zip`, `AnnoModManager-Setup-<version>.exe` och `SHA256SUMS-<version>.txt` i `release\`. CI (`.github/workflows/build.yml`) kör testerna och bygger samma artefakter vid varje push till `main`/`development` och varje `v*`-tagg.

## Utveckling och arkitektur

```
py -3 -X utf8 -m unittest discover -s tests        # 108 tester (kärna, CLI, API)
py -3 run.py scan                                   # CLI mot din riktiga installation
.venv\Scripts\python.exe -m anno_mod_manager.gui   # skrivbordsappen i utvecklingsmiljön
.venv\Scripts\python.exe docs\capture_ui.py         # skärmdumpar (kräver playwright)
.venv\Scripts\python.exe packaging\make_icon.py     # ikon (kräver pillow)
.venv\Scripts\python.exe docs\make_logo.py          # logotyp (kräver pillow)
```

| Modul | Ansvar |
| --- | --- |
| `anno_mod_manager/paths.py` | Hittar Anno-mappar, mod.io, pausmappar och verktygets data (utveckling, installerad, portabel) |
| `anno_mod_manager/modinfo.py` | Förlåtande läsning av `modinfo.json` (BOM, cp1252, efterföljande komma) |
| `anno_mod_manager/catalog.py` | Inventering av paket, mods, delade ModIDs och pausade paket |
| `anno_mod_manager/profiles.py` | Profilformat, lagring, upplösning och beroendekontroll |
| `anno_mod_manager/builtin.py` | Standardprofilerna |
| `anno_mod_manager/stash.py` | Pausmekanismen: planerar och utför flyttar mellan `mods` och `mods_disabled` |
| `anno_mod_manager/process.py` | Kollar om Anno 1800 kör |
| `anno_mod_manager/logscan.py` | Tolkar `mod-loader.log` och jämför med en profil |
| `anno_mod_manager/cli.py` | Kommandoraden |
| `anno_mod_manager/api.py` | API-lagret som gränssnittet anropar: paketstatus, profil-CRUD, tillämpa, verifiera |
| `anno_mod_manager/gui.py` | Skrivbordsfönstret (pywebview, enkel instans, `--smoke-test`) |
| `frontend/` | HTML/CSS/JS, typsnitt och SVG-ikoner (steampunk-temat, i18n sv/en) |
| `packaging/` | PyInstaller-spec, Inno Setup-skript, bygg- och rök­testskript, ikongenerator |

Miljövariabler för test och udda installationer: `ANNO_MODMANAGER_DOCUMENTS`, `ANNO_MODMANAGER_MODIO_ROOT`, `ANNO_MODMANAGER_GAME_DIR`, `ANNO_MODMANAGER_DATA_DIR` samt `--data-dir`.

## Felsökning

- **"Anno 1800 körs"** – stäng spelet helt (inte bara huvudmenyn) och försök igen; ändringen gäller ändå först nästa uppstart.
- **En mod laddas inte efter byte** – kör **Kontroll → Verifiera mot loggen**. Saknas en mod som är på i profilen: kontrollera att paketet inte ligger kvar i `mods_disabled` (klicka Tillämpa igen) och läs `Dokument\Anno 1800\log\mod-loader.log`.
- **Varning "X kräver Y"** – använd *Fixa beroenden och tillämpa* i tillämpa-dialogen, eller slå på paketet som innehåller Y.
- **Fönstret är vitt eller öppnas inte** – kontrollera att Microsoft Edge WebView2 Runtime är installerat; loggen i `user_data\logs\app.log` (eller `%LOCALAPPDATA%\AnnoModManager\logs\app.log`) säger vad som hänt.
- **Appen startar inte igen** – den tillåter bara en instans; stäng det öppna fönstret först.

## Begränsningar

- Pausning gäller **hela paket** (mod.io-paket eller manuell mod), inte enskilda undermods inuti ett paket.
- Spelet måste vara stängt när en profil tillämpas; ändringen gäller från nästa uppstart.
- mod.io uppdaterar paket automatiskt. Profiler pekar på paket-ID, så det tål uppdateringar – nya paket är av i `base: "none"`-profiler.
- Verktyget rör inte dina prenumerationer på mod.io och avinstallerar inget.
- Endast Windows (sökvägar, fönster och processkontroll är Windows-specifika).

## Krediter och disclaimer

- Fan-made verktyg, inte kopplat till Ubisoft eller mod.io. Anno 1800 är ett varumärke som tillhör Ubisoft.
- Typsnitt: **Cinzel** och **Cormorant Garamond** under SIL Open Font License (licenstexterna finns i `frontend\fonts\`).
- Ikoner: egna SVG-ikoner; appikonen och logotypen ritas av `packaging\make_icon.py` och `docs\make_logo.py`.
- Inget innehåll från spelet eller mods ingår i repot.

---

## English

<div align="center">
  <img src="docs/logo.png" alt="Anno Mod Manager" width="620" />
</div>

**Anno Mod Manager** is a Windows desktop app for switching between **mod profiles for Anno 1800** outside the game – including the 90+ packages downloaded through mod.io. Pick a profile, the tool pauses and restores package folders, and after the next launch it compares the game's own log with the profile. Nothing is uninstalled, nothing is deleted, and nothing is downloaded again. The interface is styled in brass, walnut and a little steam – and is available in **Swedish and English**.

### Features

- **Package list** of every mod.io package and manual mod (folders and zips), with search, filters (*All · On · Off · Paused · Problems*) and expandable sub-mods showing ModID, version and dependencies.
- **Profiles** – a list of which packages should be on. The switches in the package list edit the profile directly and save it. Create new profiles (empty or copies), duplicate and delete.
- **Dependency and conflict checks** – warns about missing dependencies (`ModDependencies`) and incompatibilities (`IncompatibleIds`), and can automatically enable missing dependencies.
- **Apply** – pauses/restores whole package folders with a preview; refuses while Anno 1800 is running.
- **Verify** – checks `mod-loader.log` to confirm exactly the right mods loaded on the last launch.
- **Restore all** – moves every paused package back.
- **Steampunk UI** in its own window (pywebview + WebView2) with the Cinzel and Cormorant Garamond typefaces (SIL OFL).
- **Swedish and English** are selectable languages; the choice is remembered.
- **100 % local** – no accounts, no servers, no network calls. Your mod.io subscriptions are never touched.

### How it works

Anno 1800's loader scans mod.io packages in `C:\Users\Public\mod.io\4169\mods\<package id>` and manual mods in `Documents\Anno 1800\mods` (plus the game's own `mods` folder if present). The tool **pauses** a package by moving its whole folder outside the folders the loader scans:

| Source | Active | Paused (`mods_disabled`) |
| --- | --- | --- |
| mod.io package | `…\4169\mods\<package id>` | `…\4169\mods_disabled\<package id>` |
| Manual mod (folder or zip) | `Documents\Anno 1800\mods\<name>` | `Documents\Anno 1800\mods_disabled\<name>` |

The move is a rename on the same disk (instant), `mod.io\4169\metadata\state.json` is left untouched, and **Restore all** moves everything back. Nothing is deleted or overwritten – if the target already exists the package is skipped with a warning.

**Why not an activation file?** The mod loader documentation mentions `activation.json` / `activations.json` with `disabledIds`, but it has **no effect** in this game version (four variants were tested on 2026-12-26, each with a fresh launch and log inspection – all ignored, even for a manual mod). The in-game deactivation in the Mod Browser only writes account data, not local files. Pausing via `mods_disabled` is verified end-to-end and is what the tool uses. Shared ModIDs (mods bundled into many packages) count as **on** as long as at least one package containing them is on.

### Download and install

Get the latest version from [**Releases**](https://github.com/christerjohansson/anno1800-mod-manager/releases/latest):

| File | What it is |
| --- | --- |
| `AnnoModManager-Setup-1.0.1.exe` | Installer (per user, no administrator needed). Creates Start Menu and desktop shortcuts. |
| `AnnoModManager-Portable-1.0.1.zip` | Portable version – extract and double-click `AnnoModManager.exe`. Profiles and state live in `user_data` next to the exe. |
| `SHA256SUMS-1.0.1.txt` | Checksums for the files above. |

**First launch:** the executables are not code-signed, so Windows SmartScreen may warn you – click **More info → Run anyway**. Requirements: Windows 10/11 and the Microsoft Edge WebView2 Runtime (included in Windows 11 and up-to-date Windows 10; otherwise a free download from Microsoft).

Where things live: the installed app stores profiles and logs in `%LOCALAPPDATA%\AnnoModManager\`; the portable app keeps `user_data\` next to the exe as long as `portable.flag` stays there. Uninstalling removes only the program – your profiles are kept.

### Quick start

1. **Close Anno 1800.** The tool refuses to move anything while the game is running.
2. Start **Anno Mod Manager** and pick a profile (e.g. `CORE – kärnan`).
3. Flip package switches if you like – the badges show *On*, *Off*, *Paused* and what applying will do.
4. Click **Apply profile**, review the list in the dialog and confirm.
5. Launch Anno 1800 to the main menu (and quit, or keep playing).
6. Open the **Verify** tab and click **Verify against log** – a green banner means exactly the right mods loaded.

### Profiles

Each profile is a JSON file in `profiles\<slug>.json`:

```json
{
  "format": 1,
  "slug": "core",
  "title": "CORE – kärnan",
  "description": "…",
  "base": "none",
  "packages": ["3211314", "…", "manual:[Misc] No Snow and Rain"],
  "extraMods": [],
  "disabledMods": []
}
```

- `base: "none"` – only the listed packages are on; everything else is paused.
- `base: "all"` – everything is on except `packages` (packages to pause).
- `extraMods` – individual ModIDs on top of the packages. Pausing works on whole packages, so a mod in `extraMods` keeps its whole package on.
- `disabledMods` – individual ModIDs to switch off. Only honoured when *all* mods of a package are listed (the package is then paused); otherwise the tool warns and the mod still loads.

Package keys: the mod.io package ID as text (`"3227009"`), manual mods as `"manual:<folder name>"`. Built-in profiles created on first run:

| Slug | Contents |
| --- | --- |
| `core` | 28 mod.io packages + your local mod: Spice It Up QoL, Jakob's city/visual mods, Kurila Large Fishery, Community Patch, No Snow and Rain and more (80 mods on) |
| `core-optional` | `core` + 31 optional packages (rivers, ornaments, ships, maps, specialists) – 119 mods on |
| `all` | Everything installed (the starting point) |
| `vanilla` | Nothing on – handy for troubleshooting |

The classification comes from a review of the 91 packages installed on 2026-12-26; three packages downloaded later that day were added by hand (*Bigger Oil Pump Radius* to `core`, *The perfect specialists and items pack* to `core-optional`; *21 Legendary Items* – cheat items – to neither).

### Safety

- Refuses to move anything while `Anno1800.exe` is running.
- Never deletes: only `os.rename` between `mods` and `mods_disabled`; existing targets are skipped with a warning.
- Paused packages are rediscovered on the next start even if the tool's data folder is lost (the catalog reads both folders).
- **Note:** turning off mods that added buildings or goods to an existing save can destabilise that save. Try new profiles in a new city or after backing up your saves.
- If you deactivate a mod in the game's Mod Browser, the tool still considers it on – the **Verify** tab will then list it as missing from the log.

### Command line

The same core is available as a CLI (Python 3.11+, standard library only):

| Command | What it does |
| --- | --- |
| `scan [--packages] [--duplicates]` | Inventories mods and packages, shows errors, warnings and paused packages |
| `mods [--profile SLUG] [--package KEY]` | Lists packages (on/off/paused per profile) or the mods inside one package |
| `profiles` / `show SLUG [--packages]` | Lists profiles / shows one with dependency and conflict checks |
| `apply SLUG [--dry-run] [--fix] [--force]` | Applies the profile: pauses/restores package folders |
| `reset` / `status` | Restore all paused packages / show paused packages, applied profile and log |
| `verify [--profile SLUG]` | Compares the latest mod load in the log with the profile |
| `delete SLUG`, `export SLUG [-o FILE]`, `import FILE [--force]` | Manage profiles as files |

Example: `py -3 run.py apply core --dry-run`, `py -3 run.py verify`.

### Build a release (installer + portable ZIP)

Requires Python 3.13, Inno Setup 6 (`winget install JRSoftware.InnoSetup`) and:

```
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
pwsh -File packaging\build_release.ps1
```

The script builds `dist\AnnoModManager\AnnoModManager.exe` with PyInstaller (onedir, windowed, icon and version resource), **smoke-tests the exe** in a hidden window (in `dist` and in the portable stage, where it also checks that data lands in `user_data` next to the exe), and produces `AnnoModManager-Portable-<version>.zip`, `AnnoModManager-Setup-<version>.exe` and `SHA256SUMS-<version>.txt` in `release\`. CI (`.github/workflows/build.yml`) runs the tests and builds the same artifacts on every push to `main`/`development` and every `v*` tag.

### Development and architecture

```
py -3 -X utf8 -m unittest discover -s tests        # 108 tests (core, CLI, API)
py -3 run.py scan                                   # CLI against your real installation
.venv\Scripts\python.exe -m anno_mod_manager.gui   # desktop app in dev mode
.venv\Scripts\python.exe docs\capture_ui.py         # screenshots (needs playwright)
.venv\Scripts\python.exe packaging\make_icon.py     # icon (needs pillow)
.venv\Scripts\python.exe docs\make_logo.py          # logo (needs pillow)
```

| Module | Responsibility |
| --- | --- |
| `anno_mod_manager/paths.py` | Finds Anno folders, mod.io, stash folders and tool data (dev, installed, portable) |
| `anno_mod_manager/modinfo.py` | Lenient `modinfo.json` parsing (BOM, cp1252, trailing commas) |
| `anno_mod_manager/catalog.py` | Inventory of packages, mods, shared ModIDs and paused packages |
| `anno_mod_manager/profiles.py` | Profile format, storage, resolution and dependency checks |
| `anno_mod_manager/builtin.py` | Built-in profiles |
| `anno_mod_manager/stash.py` | The pause mechanism: plans and performs moves between `mods` and `mods_disabled` |
| `anno_mod_manager/process.py` | Checks whether Anno 1800 is running |
| `anno_mod_manager/logscan.py` | Parses `mod-loader.log` and compares it with a profile |
| `anno_mod_manager/cli.py` | Command line interface |
| `anno_mod_manager/api.py` | API layer used by the UI: package state, profile CRUD, apply, verify |
| `anno_mod_manager/gui.py` | Desktop window (pywebview, single instance, `--smoke-test`) |
| `frontend/` | HTML/CSS/JS, fonts and SVG icons (steampunk theme, sv/en i18n) |
| `packaging/` | PyInstaller spec, Inno Setup script, build and smoke-test scripts, icon generator |

Environment variables for testing and unusual installs: `ANNO_MODMANAGER_DOCUMENTS`, `ANNO_MODMANAGER_MODIO_ROOT`, `ANNO_MODMANAGER_GAME_DIR`, `ANNO_MODMANAGER_DATA_DIR` and `--data-dir`.

### Troubleshooting

- **"Anno 1800 is running"** – close the game completely and try again; the change only takes effect on the next launch anyway.
- **A mod is not loading after switching** – run **Verify → Verify against log**. If a mod that is on in the profile is missing, make sure its package is not still in `mods_disabled` (click Apply again) and read `Documents\Anno 1800\log\mod-loader.log`.
- **Warning "X requires Y"** – use *Resolve dependencies & apply* in the apply dialog, or switch on the package that provides Y.
- **Blank window or the app does not open** – check that the Microsoft Edge WebView2 Runtime is installed; `user_data\logs\app.log` (or `%LOCALAPPDATA%\AnnoModManager\logs\app.log`) tells you what happened.
- **The app will not start again** – only one instance is allowed; close the open window first.

### Limitations

- Pausing works on **whole packages** (a mod.io package or a manual mod), not on individual sub-mods inside a package.
- The game must be closed when applying a profile; the change takes effect on the next launch.
- mod.io updates packages automatically. Profiles reference package IDs, so they survive updates – new packages are off in `base: "none"` profiles.
- Subscriptions on mod.io are never touched and nothing is uninstalled.
- Windows only (paths, window and process checks are Windows-specific).

### Credits and disclaimer

- Fan-made tool, not affiliated with Ubisoft or mod.io. Anno 1800 is a trademark of Ubisoft.
- Fonts: **Cinzel** and **Cormorant Garamond** under the SIL Open Font License (license texts in `frontend\fonts\`).
- Icons: our own SVG icons; the app icon and logo are drawn by `packaging\make_icon.py` and `docs\make_logo.py`.
- No game or mod content is included in this repository.
