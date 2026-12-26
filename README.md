# Anno Mod Manager

Ett fristående verktyg för att hantera dina Anno 1800-mods i **profiler** utanför spelet – även de 90+ paket som är nedladdade via mod.io. Du byter profil, verktyget pausar och återaktiverar paketmappar, och modsen ligger kvar installerad hela tiden. Inget avinstalleras, inget raderas och inget laddas ner igen.

> **Status: 0.3.0 (etapp 3 av 4).** Kärnan är byggd, testad och verifierad mot spelet, och skrivbordsgränssnittet med steampunk-tema (pywebview + WebView2) är på plats. Kvar: etapp 4 – paketering till en startbar exe med installer och portabel zip.

## Så fungerar det

Anno 1800:s laddare skannar mod.io-paket i `C:\Users\Public\mod.io\4169\mods\<paketid>` och manuella mods i `Dokument\Anno 1800\mods`. Verktyget pausar ett paket genom att flytta hela mappen utanför den mapp laddaren skannar:

| Källa | Aktiv | Pausad (`mods_disabled`) |
| --- | --- | --- |
| mod.io-paket | `…\4169\mods\<paketid>` | `…\4169\mods_disabled\<paketid>` |
| Manuell mod (mapp eller zip) | `Dokument\Anno 1800\mods\<namn>` | `Dokument\Anno 1800\mods_disabled\<namn>` |

Flytten är en namnbyte på samma disk (omedelbar), `mod.io\4169\metadata\state.json` rörs inte, och `reset` flyttar tillbaka allt.

Verktyget gör fyra saker:

1. **Inventerar** alla mods i båda källorna, inklusive pausade paket. Varje `modinfo.json` läses förlåtande (BOM, cp1252, efterföljande komma) – en trasig fil stoppar inte resten.
2. **Räknar ut** vilka ModIDs som ska vara på respektive av för en profil, och kontrollerar beroenden (`ModDependencies`), inkompatibiliteter (`IncompatibleIds`) och delade mods.
3. **Tillämpar** profilen genom att pausa/återaktivera paketmappar. Vägrar om spelet körs.
4. **Kontrollerar** efter uppstart mot `Dokument\Anno 1800\log\mod-loader.log` att loggen stämmer med profilen (`verify`).

### Delade mods

Många mod.io-paket buntar in samma delade mods (t.ex. `shared-pools-and-definitions` finns i ett 40-tal paket, och Jakobs paket delar undermods som `merge-tabs-jakob`). Laddaren laddar bara en kopia per ModID. Verktyget räknar därför en mod som **på** så länge minst ett paket som innehåller den är på.

### Vad som inte fungerar (testat)

Modladdarens dokumentation nämner en aktiveringsfil (`activation.json` / `activations.json` med `disabledIds`). Den har **ingen effekt** i den här spelversionen. Testat 2026-12-26, varje gång med en ny uppstart och kontroll av `mod-loader.log`:

| Test | Fil | Utfall |
| --- | --- | --- |
| 1 | `Dokument\Anno 1800\mods\activations.json` med två mod.io-mods | ignorerad |
| 2 | `Dokument\Anno 1800\mods\activation.json` med två mod.io-mods | ignorerad |
| 3a | `Dokument\…\mods\activation.json` med den manuella moden `ChristerHQ_NoSnowAndRain` | ignorerad |
| 3b | `<spelmapp>\mods\activation.json` med två mod.io-mods | ignorerad |

Spelets egen avaktivering i Mod Browser (*My Collection*) fungerar, men sparar bara i kontodata/accountdata – inga lokala filer ändras – så den kan inte styras utifrån. Därför använder verktyget pausmappar i stället, vilket är verifierat: pausade paket laddas inte, ligger kvar i `mods_disabled` och laddas inte ner igen.

## Skrivbordsappen

Appen är ett eget fönster (pywebview med Windows inbyggda WebView2 – ingen webbläsarflik, ingen server och ingen port). Gränssnittet är HTML/CSS/JS i `frontend\` och pratar med Python via `anno_mod_manager\api.py`. Tema: mässing, valnöt, koppar och gräddpapper; typsnitt Cinzel och Cormorant Garamond (SIL OFL).

Flikar: **Mods** (paketlista med reglage, sökfält, filter, statusbrickor PÅ/AV/PAUSAD, expanderbara undermods med beroenden), **Profiler** (korten: visa, duplicera, ta bort), **Kontroll** (verifiera mot loggen) och **Om**.

![Paketlistan](docs/screenshots/ui-paket.png)
![Expanderat paket med undermods](docs/screenshots/ui-paket-expanderad.png)
![Profiler](docs/screenshots/ui-profiler.png)
![Kontroll mot loggen](docs/screenshots/ui-kontroll.png)

- Reglagen i paketlistan ändrar profilen direkt (sparas i `user_data\profiles\`); summeringen och **Tillämpa**-knappens siffra visar vad som kommer att hända.
- **Tillämpa profil** visar exakt vilka paket som pausas respektive återaktiveras och vägrar när spelet körs. Efteråt erbjuds **Verifiera mot loggen**.
- **Ny profil** skapar en tom profil eller en kopia av en befintlig; **Återställ allt** tömmer `mods_disabled`.
- **Svenska och engelska** är valbara språk (SV/EN i sidopanelen); alla texter, knappar, dialoger och meddelanden finns i båda. Valet sparas i `localStorage` (`anno_mod_manager_lang`, standard svenska).

![Paketlistan på engelska](docs/screenshots/ui-paket-en.png)

Kör i utvecklingsmiljön (kräver `.venv` med `pip install -r requirements-ui.txt`):

```
.venv\Scripts\python.exe -m anno_mod_manager.gui
```

eller `anno-mod-ui.cmd`. Skärmdumparna ovan genereras om med `docs\capture_ui.py` (Playwright + Edge med en attrapp av API:t, så inget ändras).

## Kommandon

Kör från projektmappen (`py -3 run.py …` eller `anno-mod …`):

| Kommando | Vad det gör |
| --- | --- |
| `anno-mod scan [--packages] [--duplicates]` | Inventerar mods och paket, visar fel, varningar och pausade paket |
| `anno-mod mods [--profile SLUG] [--package NYCKEL]` | Listar paket (med på/av/pausad enligt profil) eller modsen i ett paket |
| `anno-mod profiles` | Listar profiler (`*` = senast tillämpad) |
| `anno-mod show SLUG [--packages]` | Visar en profil och kontrollerar beroenden/konflikter |
| `anno-mod apply SLUG [--dry-run] [--fix] [--force]` | Tillämpar profilen: pausar/återaktiverar paketmappar |
| `anno-mod reset` | Återaktiverar alla pausade paket (tömmer `mods_disabled`) |
| `anno-mod status` | Läget: pausade paket, tillämpad profil, logg |
| `anno-mod verify [--profile SLUG]` | Jämför senaste modladdningen i loggen med profilen |
| `anno-mod delete SLUG` | Tar bort en profil |
| `anno-mod export SLUG [-o FIL]` / `anno-mod import FIL [--force]` | Flyttar profiler mellan datorer |

`apply` avbryter om profilen har **fel** (en påslagen mod saknar ett beroende som är avstängt i profilen, eller två påslagna mods är inkompatibla). `--fix` slår automatiskt på saknade beroenden i profilen, `--force` tillämpar ändå. Saknade beroenden som inte är installerade alls är bara en varning (samma sak som laddaren själv varnar för i loggen).

`--dry-run` visar exakt vilka paket som skulle pausas respektive återaktiveras, utan att flytta något.

## Profiler

En profil är en JSON-fil i `user_data\profiles\<slug>.json`:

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

Standardprofiler skapas första gången (`user_data\profiles\`) och är sedan vanliga filer du kan ändra eller ta bort:

| Slug | Innehåll |
| --- | --- |
| `core` | 28 mod.io-paket + din lokala mod: Spice It Up QoL, Jakobs städer/visuella, Kurila Large Fishery, Community Patch, No Snow and Rain m.m. (80 mods på) |
| `core-optional` | `core` + 31 valfria paket (floder, ornament, skepp, kartor, specialister) – 119 mods på |
| `all` | Allt som är installerat (utgångsläget) |
| `vanilla` | Inget på – bra för felsökning |

Klassificeringen kommer från genomgången av de 91 paket som var installerade 2026-12-26. Tre paket som laddades ner senare samma dag är inlagda manuellt: *Bigger Oil Pump Radius* i `core`, *The perfect specialists and items pack* i `core-optional`; *21 Legendary Items* (fuskgrejer) är utanför båda.

## Säkerhet

- Vägrar flytta något om `Anno1800.exe` kör (`--force` överstyr, men ändringen gäller ändå först nästa uppstart).
- Raderar aldrig något: bara `os.rename` mellan `mods` och `mods_disabled`. Finns målet redan hoppas paketet över med en varning, och inget skrivs över.
- Pausade paket hittas igen vid nästa inventering även om verktygets `user_data` skulle försvinna (katalogen läser båda mapparna).
- **Tänk på:** att stänga av mods som lagt till byggnader eller varor i en pågående sparfil kan göra sparfilen ostabil. Testa nya profiler på en ny stad eller efter backup av sparfilerna.
- Om du avaktiverar en mod i spelets Mod Browser räknar verktyget att den är på – `verify` visar då att den "saknas" i loggen.

## Verifiering

Pausmekanismen är testad skarpt 2026-12-26: paketen `3265959` (*Where Is My Bus*) och `4066447` (*Building size in title*) flyttades till `mods_disabled`, spelet startades och loggen visade 260 laddade mods (mot 263 innan) – båda saknades, mapparna låg kvar i `mods_disabled` och mod.io laddade inte ner dem igen. Samtidigt visade sig spelets egen avaktivering av *Game Of Thrones Logo* fungera (den laddades inte heller).

Efter varje `apply`: starta spelet och kör `anno-mod verify` – då jämförs loggens laddade ModIDs med profilens förväntade och du får listor över avvikelser.

## Sökvägar

| Vad | Var |
| --- | --- |
| Manuella mods | `Dokument\Anno 1800\mods` (Dokument hittas via Windows, även omdirigerad till OneDrive) |
| Pausade manuella mods | `Dokument\Anno 1800\mods_disabled` |
| mod.io | `%LOCALAPPDATA%\mod.io\globalsettings.json` → `RootLocalStoragePath` (annars `C:\Users\Public\mod.io`), spel `4169` |
| Pausade mod.io-paket | `…\4169\mods_disabled` |
| Logg | `Dokument\Anno 1800\log\mod-loader.log` |
| Spelets mods-mapp | Hittas via Steam-biblioteken om den finns; annars `ANNO_MODMANAGER_GAME_DIR` |
| Verktygets data | `user_data\` (profiler, state.json) |

Miljövariabler för test: `ANNO_MODMANAGER_DOCUMENTS`, `ANNO_MODMANAGER_MODIO_ROOT`, `ANNO_MODMANAGER_GAME_DIR`, `ANNO_MODMANAGER_DATA_DIR`, samt `--data-dir`.

## Utveckling

Krav: Python 3.11+ (testat med 3.13). Kärnan och CLI:t har inga externa beroenden; skrivbordsappen använder pywebview (`requirements-ui.txt`, byggverktyg i `requirements-build.txt`).

```
py -3 -X utf8 -m unittest discover -s tests       # 108 tester
py -3 run.py scan
.venv\Scripts\python.exe -m anno_mod_manager.gui  # skrivbordsappen (utveckling)
```

| Modul | Ansvar |
| --- | --- |
| `anno_mod_manager/paths.py` | Hittar Anno-mappar, mod.io, pausmappar och verktygets data |
| `anno_mod_manager/modinfo.py` | Förlåtande läsning av `modinfo.json` |
| `anno_mod_manager/catalog.py` | Inventering av paket, mods, delade ModIDs och pausade paket |
| `anno_mod_manager/profiles.py` | Profilformat, lagring, upplösning och beroendekontroll |
| `anno_mod_manager/builtin.py` | Standardprofilerna |
| `anno_mod_manager/stash.py` | Pausmekanismen: planerar och utför flyttar mellan `mods` och `mods_disabled` |
| `anno_mod_manager/process.py` | Kollar om Anno 1800 kör |
| `anno_mod_manager/logscan.py` | Tolkar `mod-loader.log` och jämför med en profil |
| `anno_mod_manager/cli.py` | Kommandoraden |
| `anno_mod_manager/api.py` | API-lagret som gränssnittet anropar: paketstatus, profil-CRUD, tillämpa, verifiera |
| `anno_mod_manager/gui.py` | Skrivbordsfönstret (pywebview, enkel instans, WebView2) |
| `frontend/` | HTML/CSS/JS, typsnitt och SVG-ikoner (steampunk-temat, i18n sv/en) |

### Plan framåt

- **Etapp 4 – paketering:** PyInstaller (`--onedir --windowed`, ikon och versionsinfo) → `AnnoModManager.exe` med `gui.main` som startpunkt; Inno Setup-installer + portabel zip; `user_data` i `%LOCALAPPDATA%` vid installation och bredvid exe i portabelt läge; smoke-test; CI-bygge likt Seed Explorer.
- Möjligen: starta spelet-knapp och varning för sparfilmods.

## Begränsningar

- Pausning gäller **hela paket** (mod.io-paket eller manuell mod), inte enskilda undermods inuti ett paket.
- Spelet måste vara stängd när en profil tillämpas; ändringen gäller från nästa uppstart.
- mod.io uppdaterar paket automatiskt. Profiler pekar på paket-ID, så det tål uppdateringar – nya paket är av i `base: "none"`-profiler.
- Verktyget rör inte dina prenumerationer på mod.io och avinstallerar inget.
- Endast Windows (sökvägar och processkontroll är Windows-specifika; kärnlogiken är testad plattformsoberoende).
