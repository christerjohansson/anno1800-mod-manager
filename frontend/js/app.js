/* Anno Mod Manager – gränslogik. Pratar med Python via window.pywebview.api. */
(function () {
  'use strict';

  const I18n = window.AnnoI18n;
  const t = I18n.t;
  const $ = function (sel, root) { return (root || document).querySelector(sel); };
  const $$ = function (sel, root) { return Array.from((root || document).querySelectorAll(sel)); };

  function esc(value) {
    return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function icon(name) {
    return '<svg class="icon"><use href="#i-' + name + '"></use></svg>';
  }

  const state = {
    boot: null,
    data: null,
    view: 'packages',
    filter: 'all',
    search: '',
    expanded: new Set(),
    busy: false,
    verify: null,
    verifyBusy: false
  };

  function api() {
    return (window.pywebview && window.pywebview.api) || null;
  }

  async function call(method) {
    const a = api();
    if (!a || typeof a[method] !== 'function') throw new Error('API saknas: ' + method);
    return a[method].apply(a, Array.prototype.slice.call(arguments, 1));
  }

  /* ------------------------------------------------------------------ toasts & modal */

  function toast(message, kind) {
    const box = $('#toasts');
    const el = document.createElement('div');
    el.className = 'toast' + (kind ? ' is-' + kind : '');
    el.textContent = message;
    box.appendChild(el);
    setTimeout(function () { el.remove(); }, 4800);
  }

  function errorToast(result) {
    const msg = (result && result.message) || '';
    toast(t('toast.error', { msg: msg }), 'error');
  }

  function openModal(options) {
    $('#modal-title').textContent = options.title;
    $('#modal-body').innerHTML = options.body || '';
    const bar = $('#modal-actions');
    bar.innerHTML = '';
    (options.actions || []).forEach(function (a) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'btn-paper' + (a.primary ? ' btn-paper-primary' : '') + (a.danger ? ' btn-paper-danger' : '');
      b.textContent = a.label;
      b.addEventListener('click', a.onClick);
      bar.appendChild(b);
    });
    $('#modal').hidden = false;
    const firstInput = $('#modal-body input, #modal-body select');
    const target = firstInput || bar.querySelector('button');
    if (target) target.focus();
  }

  function closeModal() {
    $('#modal').hidden = true;
  }

  function htmlList(items, limit) {
    if (!items.length) return '<span>' + esc(t('verify.none')) + '</span>';
    const shown = items.slice(0, limit || 8);
    const cls = shown.length > 6 ? ' two-col' : '';
    let out = '<ul class="mlist' + cls + '">' + shown.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('');
    if (items.length > shown.length) out += '<li class="more">… +' + (items.length - shown.length) + '</li>';
    return out + '</ul>';
  }

  function problemList(problems) {
    return problems.map(function (p) {
      return '<div class="prob ' + esc(p.severity) + '">' + icon('alert') + '<span>' + esc(p.message) + '</span></div>';
    }).join('');
  }

  /* ------------------------------------------------------------------ tillstånd */

  function setBusy(flag) {
    state.busy = flag;
    document.body.classList.toggle('is-busy', flag);
    if (state.boot) renderToolbar();
  }

  function profileList() {
    return (state.boot && state.boot.profiles) || [];
  }

  function currentSlug() {
    return state.data ? state.data.profile.slug : (state.boot ? state.boot.activeProfile : null);
  }

  function syncProfileSummary(payload) {
    // Håller profilkortens sammanfattning i takt med paketreglagen utan att läsa om allt.
    if (!state.boot || !payload || !payload.profile) return;
    const summary = state.boot.profiles.find(function (p) { return p.slug === payload.profile.slug; });
    if (!summary) return;
    summary.title = payload.profile.title;
    summary.description = payload.profile.description;
    summary.base = payload.profile.base;
    summary.packageCount = payload.profile.packages.length;
    summary.extraMods = payload.profile.extraMods.length;
    summary.disabledMods = payload.profile.disabledMods.length;
  }

  /* ------------------------------------------------------------------ rendering */

  function renderAll() {
    if (!state.boot) return;
    I18n.applyI18n();
    renderSidebar();
    renderToolbar();
    renderView();
  }

  function renderSidebar() {
    const boot = state.boot;
    const data = state.data;
    const running = data ? data.gameRunning : !!(boot && boot.gameRunning);
    const runState = $('#run-state');
    runState.classList.toggle('is-running', running);
    runState.querySelector('span').textContent = running ? t('sidebar.running') : t('sidebar.stopped');

    if (data) {
      $('#foot-counts').textContent = t('sidebar.modsOn', { n: data.summary.modsOn }) + ' · ' + t('sidebar.paused', { n: data.summary.packagesStashed });
    } else if (boot) {
      $('#foot-counts').textContent = t('sidebar.modsOn', { n: boot.stats.mods }) + ' · ' + t('sidebar.paused', { n: boot.stats.stashed });
    }
    $$('.nav-btn').forEach(function (b) { b.classList.toggle('is-active', b.dataset.view === state.view); });
    $$('.lang-switch button').forEach(function (b) { b.classList.toggle('is-active', b.dataset.lang === I18n.getLang()); });
    document.body.dataset.view = state.view;
  }

  function renderToolbar() {
    const sel = $('#profile-select');
    const profiles = profileList();
    const current = currentSlug();
    sel.innerHTML = profiles.map(function (p) {
      return '<option value="' + esc(p.slug) + '"' + (p.slug === current ? ' selected' : '') + '>' + esc(p.title) + '</option>';
    }).join('');
    sel.disabled = state.busy || !state.data;

    const data = state.data;
    const running = !!(data && data.gameRunning);
    const applyBtn = $('#btn-apply');
    const pending = data ? data.plan.pause.length + data.plan.restore.length : 0;
    applyBtn.disabled = state.busy || running || !data;
    applyBtn.title = running ? t('apply.gameRunning') : '';
    const chip = $('#apply-pending');
    chip.hidden = !(pending > 0);
    chip.textContent = pending > 0 ? String(pending) : '';

    $('#btn-reset').disabled = state.busy || running || !data || data.summary.packagesStashed === 0;
    $('#btn-new-profile').disabled = state.busy;
    $('#btn-delete-profile').disabled = state.busy || profiles.length <= 1;
    $('#search').disabled = state.busy || !data;
  }

  function renderView() {
    ['packages', 'profiles', 'verify', 'about'].forEach(function (v) { $('#view-' + v).hidden = v !== state.view; });
    renderSidebar();
    if (!state.boot) return;
    if (state.view === 'packages') renderPackages();
    else if (state.view === 'profiles') renderProfiles();
    else if (state.view === 'verify') renderVerify();
    else renderAbout();
  }

  function statCell(value, label, cls) {
    return '<div class="stat ' + (cls || '') + '"><b>' + value + '</b><span>' + esc(label) + '</span></div>';
  }

  function renderPackages() {
    const data = state.data;
    if (!data) return;
    const s = data.summary;
    const pendingParts = [];
    if (data.plan.pause.length) pendingParts.push(t('summary.pauseN', { n: data.plan.pause.length }));
    if (data.plan.restore.length) pendingParts.push(t('summary.restoreN', { n: data.plan.restore.length }));
    const pendingText = pendingParts.length ? pendingParts.join(' · ') : t('summary.noChanges');
    let problemHtml;
    if (s.problemErrors || s.problemWarnings) {
      const text = s.problemErrors
        ? t('summary.errors', { n: s.problemErrors }) + (s.problemWarnings ? ' · ' + t('summary.warnings', { n: s.problemWarnings }) : '')
        : t('summary.warnings', { n: s.problemWarnings });
      problemHtml = '<button type="button" class="chip-problem ' + (s.problemErrors ? 'has-errors' : 'has-warnings') + '" data-action="problems">' + icon('alert') + esc(text) + '</button>';
    } else {
      problemHtml = '<span class="ok-text">' + esc(t('summary.noProblems')) + '</span>';
    }
    const applied = data.applied;
    const appliedText = applied
      ? t('summary.applied') + ': ' + applied.title + (applied.at ? ' · ' + String(applied.at).slice(11, 16) : '')
      : t('summary.notApplied');

    $('#summary-strip').innerHTML =
      statCell(s.modsOn, t('summary.modsOn') + ' (' + t('summary.ofTotal', { n: s.modsTotal }) + ')', '') +
      statCell(s.packagesStashed, t('summary.paused'), s.packagesStashed ? 'is-warn' : '') +
      statCell(esc(pendingText), t('summary.pending'), pendingParts.length ? 'is-warn' : 'is-good') +
      '<div class="stat ' + (s.problemErrors ? 'is-bad' : (s.problemWarnings ? 'is-warn' : 'is-good')) + '"><b>' + problemHtml + '</b><span>' + esc(t('summary.problems')) + '</span></div>' +
      '<div class="stat stat-right"><b>' + esc(appliedText) + '</b></div>';

    const pkgs = data.packages;
    const counts = {
      all: pkgs.length,
      on: pkgs.filter(function (p) { return p.wantedOn; }).length,
      off: pkgs.filter(function (p) { return !p.wantedOn; }).length,
      paused: pkgs.filter(function (p) { return p.stashed; }).length,
      problem: pkgs.filter(function (p) { return p.problems.length || p.notes.length; }).length
    };
    $('#filters').innerHTML = ['all', 'on', 'off', 'paused', 'problem'].map(function (key) {
      return '<button type="button" class="chip' + (state.filter === key ? ' is-active' : '') + '" data-filter="' + key + '">' +
        esc(t('filters.' + key)) + ' <b>' + counts[key] + '</b></button>';
    }).join('');

    renderList();
  }

  function packageSearchText(p) {
    if (!p._hay) {
      p._hay = (p.title + ' ' + p.key + ' ' + p.mods.map(function (m) { return m.id + ' ' + m.name; }).join(' ')).toLowerCase();
    }
    return p._hay;
  }

  function renderList() {
    const data = state.data;
    if (!data) return;
    const view = $('#view-packages');
    const y = view.scrollTop;
    const q = state.search.trim().toLowerCase();
    const planPause = new Set(data.plan.pause);
    const planRestore = new Set(data.plan.restore);
    const items = data.packages.filter(function (p) {
      if (state.filter === 'on' && !p.wantedOn) return false;
      if (state.filter === 'off' && p.wantedOn) return false;
      if (state.filter === 'paused' && !p.stashed) return false;
      if (state.filter === 'problem' && !(p.problems.length || p.notes.length)) return false;
      if (q && packageSearchText(p).indexOf(q) === -1) return false;
      return true;
    });
    $('#pkg-list').innerHTML = items.length
      ? items.map(function (p) { return packageHtml(p, planPause, planRestore); }).join('')
      : '<div class="list-empty">' + esc(t('pkg.empty')) + '</div>';
    view.scrollTop = y;
  }

  function packageHtml(p, planPause, planRestore) {
    const open = state.expanded.has(p.key);
    const badges = [];
    badges.push(p.wantedOn
      ? '<span class="badge badge-on">' + esc(t('pkg.on')) + '</span>'
      : '<span class="badge badge-off">' + esc(t('pkg.off')) + '</span>');
    if (p.stashed) badges.push('<span class="badge badge-paused" title="' + esc(t('pkg.stashPath')) + '">' + esc(t('pkg.paused')) + '</span>');
    if (planRestore.has(p.key)) badges.push('<span class="badge badge-restore">' + esc(t('pkg.willRestore')) + '</span>');
    else if (planPause.has(p.key)) badges.push('<span class="badge badge-plan">' + esc(t('pkg.willPause')) + '</span>');
    if (p.problems.length) badges.push('<span class="badge badge-warn">' + icon('alert') + p.problems.length + '</span>');

    let body = '';
    if (p.mods.length) {
      body += '<table class="mods"><thead><tr><th>' + esc(t('pkg.colMod')) + '</th><th>' + esc(t('pkg.colName')) + '</th><th>' + esc(t('pkg.colVersion')) + '</th><th>' + esc(t('pkg.colRequires')) + '</th></tr></thead><tbody>' +
        p.mods.map(function (m) {
          return '<tr><td class="mid">' + esc(m.id) + '</td><td>' + esc(m.name) + '</td><td class="mver">' + esc(m.version || '–') + '</td><td class="mdep">' + esc(m.dependencies.length ? m.dependencies.join(', ') : '–') + '</td></tr>';
        }).join('') + '</tbody></table>';
    } else {
      body += '<p class="pkg-empty">' + esc(t('pkg.noMods')) + '</p>';
    }
    if (p.problems.length) body += '<div class="pkg-problems">' + problemList(p.problems) + '</div>';
    if (p.notes.length) body += '<div class="pkg-notes">' + p.notes.map(function (n) { return '<div>' + esc(n) + '</div>'; }).join('') + '</div>';

    const countLabel = p.modCount === 1 ? t('pkg.mod', { n: 1 }) : t('pkg.mods', { n: p.modCount });
    const cls = 'pkg' + (open ? ' is-open' : '') + (p.stashed ? ' is-stashed' : '') + (p.wantedOn ? '' : ' is-off');
    return '<article class="' + cls + '" data-key="' + esc(p.key) + '">' +
      '<div class="pkg-head">' +
        '<label class="switch" title="' + esc(t('pkg.toggleTitle')) + '"><input type="checkbox" data-toggle="' + esc(p.key) + '"' + (p.wantedOn ? ' checked' : '') + (state.busy ? ' disabled' : '') + ' aria-label="' + esc(p.title) + '"><span class="track"></span></label>' +
        '<div class="pkg-info"><div class="pkg-title">' + esc(p.title) + '</div>' +
          '<div class="pkg-meta"><span class="src' + (p.source === 'manual' ? ' is-manual' : '') + '">' + esc(p.source === 'manual' ? t('pkg.manual') : t('pkg.modio')) + '</span>' +
          '<span>' + esc(countLabel) + '</span><span class="sep">·</span><span class="pkg-key">#' + esc(p.key) + '</span></div></div>' +
        '<div class="pkg-badges">' + badges.join('') + '</div>' +
        '<button type="button" class="pkg-expand" data-expand="' + esc(p.key) + '" aria-expanded="' + (open ? 'true' : 'false') + '" title="' + esc(t('pkg.expandTitle')) + '">' + icon('chevron') + '</button>' +
      '</div>' +
      '<div class="pkg-body">' + body + '</div>' +
    '</article>';
  }

  function renderProfiles() {
    const grid = $('#profile-grid');
    const profiles = profileList();
    const appliedSlug = state.boot.applied ? state.boot.applied.profile : null;
    const current = currentSlug();
    grid.innerHTML = profiles.map(function (p) {
      const meta = [p.base === 'none' ? t('profiles.baseNone') : t('profiles.baseAll'), t('profiles.packages', { n: p.packageCount })];
      if (p.extraMods) meta.push('extraMods ' + p.extraMods);
      if (p.disabledMods) meta.push('disabledMods ' + p.disabledMods);
      return '<article class="profile-card' + (p.slug === current ? ' is-current' : '') + '">' +
        (p.slug === appliedSlug ? '<span class="ribbon">' + esc(t('profiles.applied')) + '</span>' : '') +
        '<h3>' + esc(p.title) + '</h3>' +
        '<p class="desc' + (p.description ? '' : ' is-empty') + '">' + esc(p.description || '–') + '</p>' +
        '<div class="pc-meta">' + meta.map(function (m) { return '<span>' + esc(m) + '</span>'; }).join('') + '</div>' +
        '<div class="pc-actions">' +
          '<button type="button" class="btn-dark" data-action="use" data-slug="' + esc(p.slug) + '">' + icon('box') + esc(t('profiles.show')) + '</button>' +
          '<button type="button" class="btn-dark" data-action="duplicate" data-slug="' + esc(p.slug) + '">' + esc(t('profiles.duplicate')) + '</button>' +
          '<button type="button" class="btn-dark btn-dark-danger" data-action="delete" data-slug="' + esc(p.slug) + '">' + icon('trash') + esc(t('profiles.remove')) + '</button>' +
        '</div>' +
      '</article>';
    }).join('');
  }

  function vlist(title, items, cls) {
    const body = items.length
      ? '<ul>' + items.map(function (it) { return '<li>' + esc(it.name) + '<span class="mid">' + esc(it.id) + '</span></li>'; }).join('') + '</ul>'
      : '<div class="vlist-none">' + esc(t('verify.none')) + '</div>';
    return '<div class="vlist ' + cls + '"><h4>' + esc(title) + ' <b>' + items.length + '</b></h4>' + body + '</div>';
  }

  function renderVerify() {
    const btn = $('#btn-verify');
    const label = $('#btn-verify-label');
    const box = $('#verify-result');
    if (!state.data) { box.innerHTML = ''; return; }
    const slug = state.data.profile.slug;
    $('#verify-profile-title').textContent = state.data.profile.title;
    const running = state.data.gameRunning;
    btn.disabled = state.busy || state.verifyBusy || running;
    btn.title = running ? t('apply.gameRunning') : '';
    label.textContent = state.verifyBusy ? t('verify.running') : t('verify.run');

    const v = state.verify;
    if (!v) {
      box.innerHTML = '<div class="verify-hint">' + esc(t('verify.stale')) + '</div>';
      return;
    }
    if (v.slug !== slug) {
      box.innerHTML = '<div class="verify-hint">' + esc(t('verify.profileChanged')) + '</div>';
      return;
    }
    const r = v.result;
    if (!r || !r.ok) {
      box.innerHTML = '<div class="verify-hint">' + esc((r && r.message) || t('verify.noLog')) + '</div>';
      return;
    }
    const ok = r.matches;
    let html = '<div class="banner ' + (ok ? 'is-ok' : 'is-bad') + '">' + icon(ok ? 'check' : 'alert') +
      '<div><h3>' + esc(ok ? t('verify.ok') : t('verify.bad')) + '</h3>' +
      '<p>' + esc(t('verify.session', { ts: r.sessionStarted })) + (r.complete ? '' : ' — ' + esc(t('verify.incomplete'))) + '</p></div></div>';
    html += '<div class="verify-facts">' +
      statCell(r.loadedCount, t('verify.loaded'), '') +
      statCell(r.expectedOn, t('verify.expectedOn'), '') +
      statCell(r.expectedOff, t('verify.expectedOff'), '') +
      '</div>';
    html += '<div class="verify-lists">' +
      vlist(t('verify.missing'), r.missing, r.missing.length ? 'is-bad' : '') +
      vlist(t('verify.unexpected'), r.unexpected, r.unexpected.length ? 'is-warn' : '') +
      '</div>';
    box.innerHTML = html;
  }

  function renderAbout() {
    const paths = (state.boot && state.boot.paths) || {};
    $('#about-card').innerHTML =
      '<p>' + esc(t('about.p1')) + '</p><p>' + esc(t('about.p2')) + '</p><p>' + esc(t('about.p3')) + '</p>' +
      '<h4>' + esc(t('about.pathsTitle')) + '</h4><dl class="about-paths">' +
        '<dt>' + esc(t('about.pathMods')) + '</dt><dd>' + esc(paths.mods) + '</dd>' +
        '<dt>' + esc(t('about.pathModio')) + '</dt><dd>' + esc(paths.modio) + '</dd>' +
        '<dt>' + esc(t('about.pathLog')) + '</dt><dd>' + esc(paths.log) + '</dd>' +
        '<dt>' + esc(t('about.pathData')) + '</dt><dd>' + esc(paths.data) + '</dd>' +
      '</dl>' +
      '<div class="about-foot"><span>' + esc(t('about.fonts')) + '</span><span class="about-version">' + esc(t('about.version')) + ' ' + esc(state.boot.version) + '</span></div>';
  }

  /* ------------------------------------------------------------------ åtgärder */

  function setView(view) {
    state.view = view;
    renderAll();
  }

  async function selectProfile(slug, options) {
    if (!slug) return;
    setBusy(true);
    try {
      const res = await call('packages', slug);
      if (!res || !res.ok) { errorToast(res); return; }
      state.data = res;
      state.expanded = new Set();
      if (options && options.view) state.view = options.view;
      renderAll();
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
    } finally {
      setBusy(false);
    }
  }

  async function togglePackage(key, on) {
    if (state.busy || !state.data) return;
    const slug = state.data.profile.slug;
    setBusy(true);
    try {
      const res = await call('set_package', slug, key, on);
      if (!res || !res.ok) { errorToast(res); renderAll(); return; }
      state.data = res;
      syncProfileSummary(res);
      renderAll();
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      renderAll();
    } finally {
      setBusy(false);
    }
  }

  function toggleExpand(key) {
    if (state.expanded.has(key)) state.expanded.delete(key); else state.expanded.add(key);
    renderList();
  }

  function openProblemsModal() {
    if (!state.data) return;
    const data = state.data;
    let body = problemList(data.problems);
    if (data.notes.length) body += data.notes.map(function (n) { return '<div class="prob warning">' + icon('alert') + '<span>' + esc(n) + '</span></div>'; }).join('');
    if (!body) body = '<p>' + esc(t('summary.noProblems')) + '</p>';
    openModal({ title: t('summary.problems'), body: body, actions: [{ label: t('modal.close'), primary: true, onClick: closeModal }] });
  }

  function openNewProfileModal() {
    const current = state.data ? state.data.profile : null;
    const options = ['<option value="">' + esc(t('modal.startEmpty')) + '</option>'].concat(profileList().map(function (p) {
      return '<option value="' + esc(p.slug) + '"' + (current && p.slug === current.slug ? ' selected' : '') + '>' + esc(t('modal.startCopy', { title: p.title })) + '</option>';
    })).join('');
    openModal({
      title: t('toolbar.new'),
      body: '<div class="field"><label for="np-name">' + esc(t('modal.nameLabel')) + '</label>' +
        '<input type="text" id="np-name" maxlength="60" autocomplete="off" spellcheck="false" placeholder="' + esc(t('modal.namePlaceholder')) + '">' +
        '<div class="field-error" id="np-error" hidden></div></div>' +
        '<div class="field"><label for="np-from">' + esc(t('modal.startFrom')) + '</label><select id="np-from">' + options + '</select></div>',
      actions: [
        { label: t('modal.cancel'), onClick: closeModal },
        { label: t('modal.create'), primary: true, onClick: submitNewProfile }
      ]
    });
    const input = $('#np-name');
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); submitNewProfile(); }
    });
  }

  async function submitNewProfile() {
    const input = $('#np-name');
    if (!input) return;
    const name = input.value.trim();
    if (!name) {
      const err = $('#np-error');
      err.textContent = t('modal.nameRequired');
      err.hidden = false;
      input.focus();
      return;
    }
    const from = $('#np-from').value || null;
    setBusy(true);
    let res = null;
    try {
      res = await call('create_profile', name, from);
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      setBusy(false);
      return;
    }
    setBusy(false);
    if (!res || !res.ok) { errorToast(res); return; }
    state.boot = res;
    closeModal();
    toast(t('toast.profileCreated'), 'ok');
    await selectProfile(res.created, { view: 'packages' });
  }

  function confirmDeleteProfile(slug) {
    const profile = profileList().find(function (p) { return p.slug === slug; });
    if (!profile) return;
    openModal({
      title: t('delete.title', { title: profile.title }),
      body: '<p>' + esc(t('delete.body')) + '</p>',
      actions: [
        { label: t('modal.cancel'), onClick: closeModal },
        { label: t('delete.button'), danger: true, onClick: function () { doDeleteProfile(slug); } }
      ]
    });
  }

  async function doDeleteProfile(slug) {
    setBusy(true);
    let res = null;
    try {
      res = await call('delete_profile', slug);
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      setBusy(false);
      return;
    }
    setBusy(false);
    if (!res || !res.ok) { errorToast(res); return; }
    state.boot = res;
    closeModal();
    toast(t('toast.profileDeleted'), 'ok');
    if (!state.data || state.data.profile.slug === slug) {
      await selectProfile(res.activeProfile);
    } else {
      renderAll();
    }
  }

  function openApplyModal() {
    const data = state.data;
    if (!data) return;
    if (data.gameRunning) { toast(t('apply.gameRunning'), 'error'); return; }
    const errors = data.problems.filter(function (p) { return p.severity === 'error'; });
    const warnings = data.problems.filter(function (p) { return p.severity === 'warning'; });
    const titles = new Map(data.packages.map(function (p) { return [p.key, p.title]; }));
    const pause = data.plan.pause.map(function (k) { return titles.get(k) || k; });
    const restore = data.plan.restore.map(function (k) { return titles.get(k) || k; });

    if (errors.length && !data._forceOpen) {
      openModal({
        title: t('apply.errorsTitle'),
        body: problemList(data.problems) + '<p class="hint">' + esc(t('apply.errorsHelp')) + '</p>',
        actions: [
          { label: t('modal.cancel'), onClick: closeModal },
          { label: t('modal.forceApply'), danger: true, onClick: function () { doApply({ force: true }); } },
          { label: t('modal.fixApply'), primary: true, onClick: function () { doApply({ fix: true }); } }
        ]
      });
      return;
    }

    let body = '<div class="dl">' +
      '<dt>' + esc(t('toolbar.profile')) + '</dt><dd><strong>' + esc(data.profile.title) + '</strong></dd>' +
      '<dt>' + esc(t('apply.mods')) + '</dt><dd>' + data.summary.modsOn + ' på · ' + data.summary.modsOff + ' av</dd>' +
      '</div>';
    if (pause.length || restore.length) {
      if (pause.length) body += '<div class="mlabel">' + esc(t('apply.paused')) + ' <b>' + pause.length + '</b></div>' + htmlList(pause, 12);
      if (restore.length) body += '<div class="mlabel">' + esc(t('apply.restored')) + ' <b>' + restore.length + '</b></div>' + htmlList(restore, 12);
    } else {
      body += '<p>' + esc(t('apply.nothing')) + '</p>';
    }
    if (warnings.length) body += problemList(warnings);
    body += '<p class="hint">' + esc(t('apply.note')) + '</p>';
    openModal({
      title: t('apply.title', { title: data.profile.title }),
      body: body,
      actions: [
        { label: t('modal.cancel'), onClick: closeModal },
        { label: t('modal.apply'), primary: true, onClick: function () { doApply({}); }
        }
      ]
    });
  }

  async function doApply(options) {
    const data = state.data;
    if (!data) return;
    const slug = data.profile.slug;
    setBusy(true);
    let res = null;
    try {
      res = await call('apply_profile', slug, !!(options && options.fix), !!(options && options.force));
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      setBusy(false);
      return;
    }
    setBusy(false);
    if (!res || !res.ok) {
      if (res && res.error === 'profile-errors' && res.problems) {
        state.data.problems = res.problems;
        state.data.summary.problemErrors = res.problems.filter(function (p) { return p.severity === 'error'; }).length;
        state.data.summary.problemWarnings = res.problems.filter(function (p) { return p.severity === 'warning'; }).length;
        renderAll();
        openApplyModal();
        return;
      }
      errorToast(res);
      return;
    }
    state.data = res;
    state.boot.applied = res.applied;
    syncProfileSummary(res);
    state.filter = 'all';
    renderAll();
    toast(t('toast.applied'), 'ok');
    showApplyResult(res);
  }

  function resultBlock(label, items) {
    if (!items.length) return '';
    return '<div class="mlabel">' + esc(label) + ' <b>' + items.length + '</b></div>' + htmlList(items, 12);
  }

  function showApplyResult(res) {
    const now = res.appliedNow || {};
    const paused = (now.paused || []).map(function (x) { return x.title; });
    const restored = (now.restored || []).map(function (x) { return x.title; });
    const problems = now.moveProblems || [];
    const fixes = now.fixChanges || [];
    let body = resultBlock(t('apply.pausedDone'), paused) +
      resultBlock(t('apply.restoredDone'), restored) +
      resultBlock(t('apply.fixDone'), fixes) +
      resultBlock(t('apply.moveProblems'), problems);
    if (!body) body = '<p>' + esc(t('apply.nothing')) + '</p>';
    body += '<p class="hint">' + esc(t('apply.noteDone')) + '</p>';
    openModal({
      title: t('apply.doneTitle'),
      body: body,
      actions: [
        { label: t('modal.close'), onClick: closeModal },
        { label: t('modal.verifyNow'), primary: true, onClick: function () { closeModal(); setView('verify'); runVerify(); } }
      ]
    });
  }

  function openResetModal() {
    const data = state.data;
    if (!data) return;
    if (!data.summary.packagesStashed) { toast(t('reset.none')); return; }
    if (data.gameRunning) { toast(t('apply.gameRunning'), 'error'); return; }
    openModal({
      title: t('reset.title'),
      body: '<p>' + esc(t('reset.body', { n: data.summary.packagesStashed })) + '</p>',
      actions: [
        { label: t('modal.cancel'), onClick: closeModal },
        { label: t('reset.button'), danger: true, onClick: doReset }
      ]
    });
  }

  async function doReset() {
    setBusy(true);
    let res = null;
    try {
      res = await call('reset_all');
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      setBusy(false);
      return;
    }
    setBusy(false);
    if (!res || !res.ok) { errorToast(res); return; }
    const now = res.resetNow || {};
    state.boot = res;
    state.verify = null;
    closeModal();
    toast(t('toast.resetDone'), 'ok');
    await selectProfile(res.activeProfile);
    const restored = (now.restored || []).map(function (x) { return x.title; });
    let body = resultBlock(t('apply.restoredDone'), restored) + resultBlock(t('apply.moveProblems'), now.moveProblems || []);
    body += '<p class="hint">' + esc(t('apply.noteDone')) + '</p>';
    openModal({ title: t('reset.doneTitle'), body: body || '<p>' + esc(t('reset.none')) + '</p>', actions: [{ label: t('modal.close'), primary: true, onClick: closeModal }] });
  }

  async function runVerify() {
    if (!state.data || state.verifyBusy) return;
    const slug = state.data.profile.slug;
    state.verifyBusy = true;
    renderVerify();
    try {
      const res = await call('verify_profile', slug);
      state.verify = { slug: slug, result: res };
    } catch (err) {
      state.verify = { slug: slug, result: { ok: false, message: err && err.message ? err.message : String(err) } };
    } finally {
      state.verifyBusy = false;
    }
    renderVerify();
  }

  /* ------------------------------------------------------------------ händelser */

  function bindEvents() {
    $$('.nav-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { setView(btn.dataset.view); });
    });
    $$('.lang-switch button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        I18n.setLang(btn.dataset.lang);
        closeModal();
        renderAll();
      });
    });

    $('#profile-select').addEventListener('change', function (e) { selectProfile(e.target.value); });
    $('#btn-new-profile').addEventListener('click', openNewProfileModal);
    $('#btn-delete-profile').addEventListener('click', function () { confirmDeleteProfile(currentSlug()); });
    $('#btn-apply').addEventListener('click', openApplyModal);
    $('#btn-reset').addEventListener('click', openResetModal);
    $('#btn-verify').addEventListener('click', runVerify);

    $('#search').addEventListener('input', function (e) {
      state.search = e.target.value;
      renderList();
    });

    $('#filters').addEventListener('click', function (e) {
      const btn = e.target.closest('button[data-filter]');
      if (!btn) return;
      state.filter = btn.dataset.filter;
      renderPackages();
    });

    $('#summary-strip').addEventListener('click', function (e) {
      if (e.target.closest('[data-action="problems"]')) openProblemsModal();
    });

    const list = $('#pkg-list');
    list.addEventListener('change', function (e) {
      const input = e.target.closest('input[data-toggle]');
      if (input) togglePackage(input.dataset.toggle, input.checked);
    });
    list.addEventListener('click', function (e) {
      const expand = e.target.closest('[data-expand]');
      if (expand) { toggleExpand(expand.dataset.expand); return; }
      if (e.target.closest('.switch')) return;
      const head = e.target.closest('.pkg-head');
      if (head && !e.target.closest('button')) {
        const article = head.closest('.pkg');
        if (article) toggleExpand(article.dataset.key);
      }
    });

    $('#profile-grid').addEventListener('click', function (e) {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      const slug = btn.dataset.slug;
      const action = btn.dataset.action;
      if (action === 'use') { selectProfile(slug, { view: 'packages' }); }
      else if (action === 'duplicate') { duplicateProfile(slug); }
      else if (action === 'delete') { confirmDeleteProfile(slug); }
    });

    $('#modal').addEventListener('mousedown', function (e) {
      if (e.target === $('#modal')) closeModal();
    });

    document.addEventListener('keydown', function (e) {
      const modalOpen = !$('#modal').hidden;
      if (e.key === 'Escape' && modalOpen) { e.preventDefault(); closeModal(); return; }
      const tag = (e.target && e.target.tagName ? e.target.tagName.toLowerCase() : '');
      if (e.key === '/' && !modalOpen && tag !== 'input' && tag !== 'select' && tag !== 'textarea' && state.view === 'packages') {
        e.preventDefault();
        $('#search').focus();
      }
    });
  }

  async function duplicateProfile(slug) {
    const profile = profileList().find(function (p) { return p.slug === slug; });
    if (!profile) return;
    setBusy(true);
    let res = null;
    try {
      res = await call('create_profile', profile.title + ' (kopia)', slug);
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
      setBusy(false);
      return;
    }
    setBusy(false);
    if (!res || !res.ok) { errorToast(res); return; }
    state.boot = res;
    toast(t('toast.profileCreated'), 'ok');
    await selectProfile(res.created);
  }

  /* ------------------------------------------------------------------ start */

  let started = false;

  async function init() {
    if (started) return;
    started = true;
    bindEvents();
    I18n.applyI18n();
    try {
      const boot = await call('bootstrap');
      if (!boot || !boot.ok) { errorToast(boot); return; }
      state.boot = boot;
      if (boot.activeProfile) {
        await selectProfile(boot.activeProfile);
      } else {
        renderAll();
        $('#pkg-list').innerHTML = '<div class="list-empty">' + esc(t('empty.body')) + '</div>';
      }
    } catch (err) {
      toast(t('toast.error', { msg: err && err.message ? err.message : String(err) }), 'error');
    }
  }

  if (window.pywebview && window.pywebview.api) {
    init();
  } else {
    window.addEventListener('pywebviewready', init);
  }
})();
