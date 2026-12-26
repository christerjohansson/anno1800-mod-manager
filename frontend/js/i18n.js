/* Språkhantering: svenska (standard) och engelska. */
(function () {
  'use strict';

  const STORAGE_KEY = 'anno_mod_manager_lang';

  const STRINGS = {
    sv: {
      'nav.packages': 'Mods',
      'nav.profiles': 'Profiler',
      'nav.verify': 'Kontroll',
      'nav.about': 'Om',

      'sidebar.running': 'Anno 1800 körs',
      'sidebar.stopped': 'Spelet är stängt',
      'sidebar.modsOn': '{n} mods på',
      'sidebar.paused': '{n} pausade',

      'toolbar.profile': 'Profil',
      'toolbar.new': 'Ny profil',
      'toolbar.delete': 'Ta bort profil',
      'toolbar.reset': 'Återställ allt',
      'toolbar.apply': 'Tillämpa profil',
      'toolbar.search': 'Sök paket eller mod…',

      'summary.modsOn': 'Mods på',
      'summary.ofTotal': 'av {n}',
      'summary.paused': 'Pausade',
      'summary.pending': 'Vid tillämpning',
      'summary.pauseN': '+{n} pausas',
      'summary.restoreN': '−{n} återaktiveras',
      'summary.noChanges': 'inga ändringar',
      'summary.problems': 'Problem',
      'summary.errors': '{n} fel',
      'summary.warnings': '{n} varningar',
      'summary.noProblems': 'inga problem',
      'summary.applied': 'Tillämpad',
      'summary.notApplied': 'ingen profil tillämpad',

      'filters.all': 'Alla',
      'filters.on': 'På',
      'filters.off': 'Av',
      'filters.paused': 'Pausade',
      'filters.problem': 'Problem',

      'pkg.on': 'På',
      'pkg.off': 'Av',
      'pkg.paused': 'Pausad',
      'pkg.willPause': 'Pausas',
      'pkg.willRestore': 'Återaktiveras',
      'pkg.mods': '{n} mods',
      'pkg.mod': '{n} mod',
      'pkg.manual': 'manuell',
      'pkg.modio': 'mod.io',
      'pkg.noMods': 'Ingen läsbar modinfo.json i paketet.',
      'pkg.colMod': 'ModID',
      'pkg.colName': 'Namn',
      'pkg.colVersion': 'Version',
      'pkg.colRequires': 'Kräver',
      'pkg.empty': 'Inga paket matchar filtret.',
      'pkg.toggleTitle': 'Slå på eller av paketet i profilen',
      'pkg.expandTitle': 'Visa eller dölj mods i paketet',
      'pkg.stashPath': 'Pausad i mods_disabled',

      'profiles.heading': 'Profiler',
      'profiles.intro': 'En profil är en lista över vilka paket som ska vara på. Klicka på ett reglage i paketlistan för att ändra profilen – den sparas direkt. Tillämpa sedan profilen för att flytta paketmapparna.',
      'profiles.applied': 'Tillämpad',
      'profiles.show': 'Visa paket',
      'profiles.duplicate': 'Duplicera',
      'profiles.remove': 'Ta bort',
      'profiles.packages': '{n} paket',
      'profiles.baseNone': 'Endast valda paket på',
      'profiles.baseAll': 'Allt på utom valda',

      'verify.heading': 'Kontroll mot loggen',
      'verify.intro': 'Jämför spelets senaste modladdning (mod-loader.log) med profilen. Starta Anno 1800 till huvudmenyn efter att du tillämpat en profil och kör sedan kontrollen.',
      'verify.forProfile': 'Kontrollerar profil:',
      'verify.run': 'Verifiera mot loggen',
      'verify.running': 'Verifierar…',
      'verify.ok': 'Loggen stämmer med profilen',
      'verify.bad': 'Loggen avviker från profilen',
      'verify.incomplete': 'Loggen saknar "Loading complete" – sessionen kan ha avbrutits innan laddningen blev klar.',
      'verify.session': 'Senaste laddningen startade {ts}',
      'verify.loaded': 'Laddade mods',
      'verify.expectedOn': 'Förväntat på',
      'verify.expectedOff': 'Förväntat av',
      'verify.missing': 'På i profilen men inte laddade',
      'verify.unexpected': 'Av i profilen men ändå laddade',
      'verify.none': 'Inga',
      'verify.noLog': 'Ingen logg hittades. Starta spelet en gång först.',
      'verify.stale': 'Kör kontrollen för att jämföra den valda profilen med loggen.',
      'verify.profileChanged': 'Profilen är ändrad sedan kontrollen – kör den igen.',

      'modal.cancel': 'Avbryt',
      'modal.apply': 'Tillämpa',
      'modal.fixApply': 'Fixa beroenden och tillämpa',
      'modal.forceApply': 'Tillämpa ändå',
      'modal.close': 'Stäng',
      'modal.verifyNow': 'Verifiera mot loggen',
      'modal.create': 'Skapa',
      'modal.nameLabel': 'Namn',
      'modal.namePlaceholder': 't.ex. Min stad',
      'modal.startFrom': 'Utgå från',
      'modal.startEmpty': 'Tom profil (alla paket av)',
      'modal.startCopy': 'Kopia av {title}',
      'modal.nameRequired': 'Ange ett namn på profilen.',

      'apply.title': 'Tillämpa {title}?',
      'apply.mods': 'Mods på / av',
      'apply.paused': 'Pausas (flyttas till mods_disabled)',
      'apply.restored': 'Återaktiveras (flyttas tillbaka till mods)',
      'apply.nothing': 'Mapparna matchar redan profilen – inget flyttas.',
      'apply.gameRunning': 'Spelet körs – stäng Anno 1800 först.',
      'apply.note': 'Ändringen gäller från nästa uppstart av Anno 1800.',
      'apply.doneTitle': 'Profilen är tillämpad',
      'apply.pausedDone': 'Pausade paket',
      'apply.restoredDone': 'Återaktiverade paket',
      'apply.fixDone': 'Beroenden kompletterade i profilen',
      'apply.moveProblems': 'Problem vid flytten',
      'apply.noteDone': 'Starta Anno 1800 – ändringen gäller från nästa uppstart. Kör sedan Kontroll för att se att loggen stämmer.',
      'apply.errorsTitle': 'Profilen har fel som måste åtgärdas',
      'apply.errorsHelp': 'En påslagen mod saknar ett beroende som är avstängt, eller två påslagna mods är inkompatibla. "Fixa beroenden" slår på saknade beroenden i profilen.',

      'reset.title': 'Återställa allt?',
      'reset.body': '{n} pausade paket flyttas tillbaka till mods. Alla mods laddas som vanligt igen.',
      'reset.button': 'Återställ',
      'reset.doneTitle': 'Allt är återaktiverat',
      'reset.none': 'Inga paket är pausade.',

      'delete.title': 'Ta bort profilen {title}?',
      'delete.body': 'Profilen tas bort permanent. Pausade paket påverkas inte – de ligger kvar i mods_disabled.',
      'delete.button': 'Ta bort',

      'empty.title': 'Ingen profil',
      'empty.body': 'Skapa en ny profil för att komma igång.',

      'about.heading': 'Om Anno Mod Manager',
      'about.p1': 'Verktyget byter mellan modprofiler för Anno 1800 utan att starta spelet. Ett paket pausas genom att hela mappen flyttas från mods till mods_disabled – inget raderas, inget avinstalleras och mod.io rör inte mapparna.',
      'about.p2': 'mod.io-paket flyttas mellan …\\4169\\mods och …\\4169\\mods_disabled. Manuella mods flyttas mellan Dokument\\Anno 1800\\mods och Dokument\\Anno 1800\\mods_disabled. Pausning gäller hela paket, inte enskilda undermods.',
      'about.p3': 'Verktyget vägrar flytta något medan Anno 1800 körs. Efter uppstart jämför Kontroll-fliken mod-loader.log med profilen.',
      'about.pathsTitle': 'Sökvägar',
      'about.pathMods': 'Manuella mods',
      'about.pathModio': 'mod.io-paket',
      'about.pathLog': 'Logg',
      'about.pathData': 'Verktygets data',
      'about.fonts': 'Typsnitt: Cinzel och Cormorant Garamond (SIL Open Font License). Gjord i mässing, valnöt och lite ånga.',
      'about.version': 'Version',

      'toast.error': 'Något gick fel: {msg}',
      'toast.applied': 'Klart – starta Anno 1800 när du vill.',
      'toast.profileCreated': 'Profilen skapades.',
      'toast.profileDeleted': 'Profilen togs bort.',
      'toast.resetDone': 'Allt är återaktiverat.',
      'toast.saved': 'Profilen sparad.'
    },

    en: {
      'nav.packages': 'Mods',
      'nav.profiles': 'Profiles',
      'nav.verify': 'Verify',
      'nav.about': 'About',

      'sidebar.running': 'Anno 1800 is running',
      'sidebar.stopped': 'Game is closed',
      'sidebar.modsOn': '{n} mods on',
      'sidebar.paused': '{n} paused',

      'toolbar.profile': 'Profile',
      'toolbar.new': 'New profile',
      'toolbar.delete': 'Delete profile',
      'toolbar.reset': 'Restore all',
      'toolbar.apply': 'Apply profile',
      'toolbar.search': 'Search packages or mods…',

      'summary.modsOn': 'Mods on',
      'summary.ofTotal': 'of {n}',
      'summary.paused': 'Paused',
      'summary.pending': 'On apply',
      'summary.pauseN': '+{n} pause',
      'summary.restoreN': '−{n} restore',
      'summary.noChanges': 'no changes',
      'summary.problems': 'Problems',
      'summary.errors': '{n} errors',
      'summary.warnings': '{n} warnings',
      'summary.noProblems': 'no problems',
      'summary.applied': 'Applied',
      'summary.notApplied': 'no profile applied',

      'filters.all': 'All',
      'filters.on': 'On',
      'filters.off': 'Off',
      'filters.paused': 'Paused',
      'filters.problem': 'Problems',

      'pkg.on': 'On',
      'pkg.off': 'Off',
      'pkg.paused': 'Paused',
      'pkg.willPause': 'Pauses',
      'pkg.willRestore': 'Restores',
      'pkg.mods': '{n} mods',
      'pkg.mod': '{n} mod',
      'pkg.manual': 'manual',
      'pkg.modio': 'mod.io',
      'pkg.noMods': 'No readable modinfo.json in this package.',
      'pkg.colMod': 'ModID',
      'pkg.colName': 'Name',
      'pkg.colVersion': 'Version',
      'pkg.colRequires': 'Requires',
      'pkg.empty': 'No packages match the filter.',
      'pkg.toggleTitle': 'Turn the package on or off in the profile',
      'pkg.expandTitle': 'Show or hide the mods in this package',
      'pkg.stashPath': 'Paused in mods_disabled',

      'profiles.heading': 'Profiles',
      'profiles.intro': 'A profile lists which packages should be on. Use the switches in the package list to edit the profile – it is saved immediately. Then apply the profile to move the package folders.',
      'profiles.applied': 'Applied',
      'profiles.show': 'View packages',
      'profiles.duplicate': 'Duplicate',
      'profiles.remove': 'Delete',
      'profiles.packages': '{n} packages',
      'profiles.baseNone': 'Only selected packages on',
      'profiles.baseAll': 'All on except selected',

      'verify.heading': 'Verify against the log',
      'verify.intro': 'Compare the latest mod load (mod-loader.log) with the profile. Start Anno 1800 to the main menu after applying a profile, then run the check.',
      'verify.forProfile': 'Checking profile:',
      'verify.run': 'Verify against log',
      'verify.running': 'Verifying…',
      'verify.ok': 'The log matches the profile',
      'verify.bad': 'The log differs from the profile',
      'verify.incomplete': 'The log has no "Loading complete" – the session may have been cut short before loading finished.',
      'verify.session': 'Latest load started {ts}',
      'verify.loaded': 'Mods loaded',
      'verify.expectedOn': 'Expected on',
      'verify.expectedOff': 'Expected off',
      'verify.missing': 'On in profile but not loaded',
      'verify.unexpected': 'Off in profile but still loaded',
      'verify.none': 'None',
      'verify.noLog': 'No log found. Start the game once first.',
      'verify.stale': 'Run the check to compare the selected profile with the log.',
      'verify.profileChanged': 'The profile changed since the check – run it again.',

      'modal.cancel': 'Cancel',
      'modal.apply': 'Apply',
      'modal.fixApply': 'Resolve dependencies & apply',
      'modal.forceApply': 'Apply anyway',
      'modal.close': 'Close',
      'modal.verifyNow': 'Verify against the log',
      'modal.create': 'Create',
      'modal.nameLabel': 'Name',
      'modal.namePlaceholder': 'e.g. My city',
      'modal.startFrom': 'Start from',
      'modal.startEmpty': 'Empty profile (all packages off)',
      'modal.startCopy': 'Copy of {title}',
      'modal.nameRequired': 'Please enter a name for the profile.',

      'apply.title': 'Apply {title}?',
      'apply.mods': 'Mods on / off',
      'apply.paused': 'Paused (moved to mods_disabled)',
      'apply.restored': 'Restored (moved back to mods)',
      'apply.nothing': 'The folders already match the profile – nothing is moved.',
      'apply.gameRunning': 'The game is running – close Anno 1800 first.',
      'apply.note': 'The change takes effect on the next launch of Anno 1800.',
      'apply.doneTitle': 'Profile applied',
      'apply.pausedDone': 'Paused packages',
      'apply.restoredDone': 'Restored packages',
      'apply.fixDone': 'Dependencies added to the profile',
      'apply.moveProblems': 'Problems while moving',
      'apply.noteDone': 'Start Anno 1800 – the change takes effect on the next launch. Then use Verify to confirm the log matches.',
      'apply.errorsTitle': 'The profile has errors that must be fixed',
      'apply.errorsHelp': 'An enabled mod needs a dependency that is switched off, or two enabled mods are incompatible. "Resolve dependencies" turns on missing dependencies in the profile.',

      'reset.title': 'Restore everything?',
      'reset.body': '{n} paused packages are moved back to mods. All mods load as usual again.',
      'reset.button': 'Restore',
      'reset.doneTitle': 'Everything is restored',
      'reset.none': 'No packages are paused.',

      'delete.title': 'Delete the profile {title}?',
      'delete.body': 'The profile is removed permanently. Paused packages are not affected – they stay in mods_disabled.',
      'delete.button': 'Delete',

      'empty.title': 'No profile',
      'empty.body': 'Create a new profile to get started.',

      'about.heading': 'About Anno Mod Manager',
      'about.p1': 'The tool switches between mod profiles for Anno 1800 without launching the game. A package is paused by moving its whole folder from mods to mods_disabled – nothing is deleted, nothing is uninstalled and mod.io does not touch the folders.',
      'about.p2': 'mod.io packages move between …\\4169\\mods and …\\4169\\mods_disabled. Manual mods move between Documents\\Anno 1800\\mods and Documents\\Anno 1800\\mods_disabled. Pausing applies to whole packages, not individual sub-mods.',
      'about.p3': 'The tool refuses to move anything while Anno 1800 is running. After a launch, the Verify tab compares mod-loader.log with the profile.',
      'about.pathsTitle': 'Paths',
      'about.pathMods': 'Manual mods',
      'about.pathModio': 'mod.io packages',
      'about.pathLog': 'Log',
      'about.pathData': 'Tool data',
      'about.fonts': 'Fonts: Cinzel and Cormorant Garamond (SIL Open Font License). Made of brass, walnut and a little steam.',
      'about.version': 'Version',

      'toast.error': 'Something went wrong: {msg}',
      'toast.applied': 'Done – start Anno 1800 when ready.',
      'toast.profileCreated': 'Profile created.',
      'toast.profileDeleted': 'Profile deleted.',
      'toast.resetDone': 'Everything is restored.',
      'toast.saved': 'Profile saved.'
    }
  };

  function getLang() {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored === 'sv' || stored === 'en') return stored;
    } catch (err) { /* localStorage kan saknas */ }
    return 'sv';
  }

  function setLang(lang) {
    const value = lang === 'en' ? 'en' : 'sv';
    try { localStorage.setItem(STORAGE_KEY, value); } catch (err) { /* ignorera */ }
    return value;
  }

  function t(key, vars) {
    const table = STRINGS[getLang()] || STRINGS.sv;
    let text = table[key];
    if (text === undefined) text = STRINGS.sv[key];
    if (text === undefined) return key;
    if (vars) {
      Object.keys(vars).forEach(function (name) {
        text = text.replace(new RegExp('\\{' + name + '\\}', 'g'), String(vars[name]));
      });
    }
    return text;
  }

  function applyI18n(root) {
    const scope = root || document;
    scope.querySelectorAll('[data-i18n]').forEach(function (el) {
      el.textContent = t(el.getAttribute('data-i18n'));
    });
    scope.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      el.setAttribute('placeholder', t(el.getAttribute('data-i18n-placeholder')));
    });
    scope.querySelectorAll('[data-i18n-title]').forEach(function (el) {
      el.setAttribute('title', t(el.getAttribute('data-i18n-title')));
    });
  }

  window.AnnoI18n = { t: t, getLang: getLang, setLang: setLang, applyI18n: applyI18n };
})();
