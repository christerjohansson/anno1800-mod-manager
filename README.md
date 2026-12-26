# Anno Mod Manager

Ett fristående verktyg för att hantera dina Anno 1800-mods i **profiler** utanför spelet – även de 90+ paket som är nedladdade via mod.io. Du byter profil, verktyget skriver spelets egen aktiveringsfil, och modsen ligger kvar installerad hela tiden. Inget avinstalleras och inget laddas ner igen.

> **Status: 0.1.0 (etapp 2 av 4).** Kärnan är byggd och testad: inventering av mods, profiler, beroendekontroll, aktiveringsfil och loggkontroll via kommandoraden. Webb-UI och paketering (exe/installer) kommer i etapp 3–4. Mekanismen (`activations.json`) är under verifiering mot spelet – se [Verifiering](#verifiering).

## Så fungerar det

Anno 1800:s inbyggda modladdare känner till nyckeln `disabledIds` i filen `activations.json` i `Dokument\Anno 1800\mods`. ModID:n i listan hoppas över vid nästa uppstart – de är fortfarande installerade och kan slås på igen direkt.

Verktyget gör fyra saker:

1. **Inventerar** alla mods: mod.io-paket (`C:\Users\Public\mod.io\4169\mods\<paketid>`) och manuella mods (`Dokument\Anno 1800\mods`, mappar och zip). Varje `modinfo.json` läses förlåtande (BOM, cp1252, efterföljande komma) – en trasig fil stoppar inte resten.
2. **Räknar ut** vilka ModIDs som ska vara på respektive av för en profil, och kontrollerar beroenden (`ModDependencies`), inkompatibiliteter (`IncompatibleIds`) och delade mods.
3. **Tillämpar** profilen genom att skriva `disabledIds` till aktiveringsfilen (med backup av förra versionen). Vägrar om spelet körs.
4. **Kontrollerar** efter uppstart mot `Dokument\Anno 1800\log\mod-loader.log` att loggen stämmer med profilen (`verify`).

### Delade mods

Många mod.io-paket buntar in samma delade mods (t.ex. `shared-pools-and-definitions` finns i ett 40-tal paket, och Jakobs paket delar undermods som `merge-tabs-jakob`). Laddaren laddar bara en kopia per ModID. Verktyget räknar därför en mod som **på** så länge minst ett paket som innehåller den är på, och `disabledIds` innehåller bara unika ModIDs.

## Kommandon

Kör från projektmappen (`py -3 run.py …` eller `anno-mod …`):

| Kommando | Vad det gör |
| --- | --- |
| `anno-mod scan [--packages] [--duplicates]` | Inventerar mods och paket, visar fel och varningar |
| `anno-mod mods [--profile SLUG] [--package NYCKEL]` | Listar paket (med på/av enligt profil) eller modsen i ett paket |
| `anno-mod profiles` | Listar profiler (`*` = senast tillämpad) |
| `anno-mod show SLUG [--packages]` | Visar en profil och kontrollerar beroenden/konflikter |
| `anno-mod apply SLUG [--dry-run] [--fix] [--force]` | Tillämpar profilen (skriver aktiveringsfilen) |
| `anno-mod reset` | Tar bort aktiveringsfilen – alla mods på igen |
| `anno-mod status` | Läget: aktiveringsfil, tillämpad profil, logg |
| `anno-mod verify [--profile SLUG]` | Jämför senaste modladdningen i loggen med profilen |
| `anno-mod delete SLUG` | Tar bort en profil |
| `anno-mod export SLUG [-o FIL]` / `anno-mod import FIL [--force]` | Flyttar profiler mellan datorer |

`apply` avbryter om profilen har **fel** (en påslagen mod saknar ett beroende som är avstängt i profilen, eller två påslagna mods är inkompatibla). `--fix` slår automatiskt på saknade beroenden i profilen, `--force` tillämpar ändå. Saknade beroenden som inte är installerade alls är bara en varning (samma sak som laddaren själv varnar för i loggen).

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

- `base: "none"` – bara paketen/mods i listan är på.
- `base: "all"` – allt är på utom `packages` (som då är paket att stänga av).
- `extraMods` – enskilda ModIDs som slås på utöver paketen (kan användas för att plocka en undermod ur ett annars avstängt paket).
- `disabledMods` – enskilda ModIDs som alltid slås av.

Paketnyckel: mod.io-paketets ID som text (`"3227009"`), manuella mods som `"manual:<mappnamn>"`.

Standardprofiler skapas första gången (`user_data\profiles\`) och är sedan vanliga filer du kan ändra eller ta bort:

| Slug | Innehåll |
| --- | --- |
| `core` | 28 mod.io-paket + din lokala mod: Spice It Up QoL, Jakobs städer/visuella, Kurila Large Fishery, Community Patch, No Snow and Rain m.m. |
| `core-optional` | `core` + 31 valfria paket (floder, ornament, skepp, kartor, specialister) |
| `all` | Allt som är installerat (utgångsläget) |
| `vanilla` | Inget på – bra för felsökning |

Klassificeringen kommer från genomgången av de 91 paket som var installerade 2026-12-26. Tre paket som laddades ner senare samma dag är inlagda manuellt: *Bigger Oil Pump Radius* i `core`, *The perfect specialists and items pack* i `core-optional`; *21 Legendary Items* (fuskgrejer) är utanför båda.

## Säkerhet

- Vägrar skriva om `Anno1800.exe` kör (`--force` överstyr, men ändringen gäller ändå först nästa uppstart).
- Skriver aldrig över en aktiveringsfil som inte går att tolka – felmeddelande och filen lämnas orörd.
- Sparar en kopia av förra aktiveringsfilen i `user_data\backups\` före varje ändring. Andra nycklar än `disabledIds` behålls.
- `reset` tar bort filen helt om den bara innehöll `disabledIds`.
- **Tänk på:** att stänga av mods som lagt till byggnader eller varor i en pågående sparfil kan göra sparfilen ostabil. Testa nya profiler på en ny stad eller efter backup av sparfilerna.

## Verifiering

Mekanismen testas skarpt: profilen `test-2disabled` (allt på utom `Game Of Thrones Logo` och `Where Is My Bus`, två ofarliga UI-mods) är tillämpad och `Dokument\Anno 1800\mods\activations.json` innehåller:

```json
{ "disabledIds": ["Game Of Thrones Logo", "JDG_02_where_is_my_bus"] }
```

Efter nästa uppstart avgör `anno-mod verify` om laddaren respekterar filen för mod.io-hanterade mods. Om inte finns reservmetoden: flytta paketmappar till `mods_disabled\` (planerad i verktyget).

## Sökvägar

| Vad | Var |
| --- | --- |
| Manuella mods | `Dokument\Anno 1800\mods` (Dokument hittas via Windows, även omdirigerad till OneDrive) |
| mod.io | `%LOCALAPPDATA%\mod.io\globalsettings.json` → `RootLocalStoragePath` (annars `C:\Users\Public\mod.io`), spel `4169` |
| Logg | `Dokument\Anno 1800\log\mod-loader.log` |
| Spelets mods-mapp | Hittas via Steam-biblioteken om den finns; annars `ANNO_MODMANAGER_GAME_DIR` |
| Verktygets data | `user_data\` (profiler, state.json, backuper) |

Miljövariabler för test: `ANNO_MODMANAGER_DOCUMENTS`, `ANNO_MODMANAGER_MODIO_ROOT`, `ANNO_MODMANAGER_GAME_DIR`, `ANNO_MODMANAGER_DATA_DIR`, samt `--data-dir`.

## Utveckling

Krav: Python 3.11+ (testat med 3.13), inga externa beroenden i kärnan.

```
py -3 -X utf8 -m unittest discover -s tests     # 74 tester
py -3 run.py scan
```

| Modul | Ansvar |
| --- | --- |
| `anno_mod_manager/paths.py` | Hittar Anno-mappar, mod.io och verktygets data |
| `anno_mod_manager/modinfo.py` | Förlåtande läsning av `modinfo.json` |
| `anno_mod_manager/catalog.py` | Inventering av paket, mods och delade ModIDs |
| `anno_mod_manager/profiles.py` | Profilformat, lagring, upplösning och beroendekontroll |
| `anno_mod_manager/builtin.py` | Standardprofilerna |
| `anno_mod_manager/activation.py` | Läser/skriver `activations.json` med backup |
| `anno_mod_manager/logscan.py` | Tolkar `mod-loader.log` och jämför med en profil |
| `anno_mod_manager/cli.py` | Kommandoraden |

### Plan framåt

- **Etapp 3 – webb-UI:** lokal server med paketlista, sökning, kryssrutor för paket/mods, profilväljare, konflikt- och beroendepanel, "Tillämpa och starta spelet", verifieringsvy mot loggen. Samma upplägg som i Anno 1800 Seed Explorer (FastAPI + vanlig JS/CSS, svenska/engelska).
- **Etapp 4 – paketering:** PyInstaller + Inno Setup (installer och portabel zip), tray-ikon, `user_data` bredvid exe i portabelt läge.
- Reservmekanism (mappflytt) och starta-spelet-knapp om verifieringen visar att aktiveringsfilen inte räcker.

## Begränsningar

- Spelet måste vara stängt när en profil tillämpas; ändringen gäller från nästa uppstart.
- mod.io uppdaterar paket automatiskt. Profiler pekar på paket-ID och ModID, så det tål uppdateringar – men nya undermods i ett påslaget paket blir på, och nya paket är av i `base: "none"`-profiler.
- Verktyget rör inte dina prenumerationer på mod.io och avinstallerar inget.
- Endast Windows (sökvägar och processkontroll är Windows-specifika; kärnlogiken är testad plattformsoberoende).
