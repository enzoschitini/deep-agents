/* Shell: barra lateral recolhível (como a da web), topo (migalhas, ações, intervalo de tempo, atualizar, tema) e o contêiner da view. */
TA.shell = (function () {
  const h = TA.h;
  let appEl, crumbsEl, actionsEl, viewEl, navEls = {};

  const NAV = [
    ['dashboard', 'Visão geral', 'dashboard', ''],
    ['runs', 'Traces', 'list', 'runs'],
    ['sessions', 'Sessões', 'chat', 'sessions'],
    ['prompts', 'Prompts', 'layers', 'prompts'],
    ['data', 'Dados', 'db', 'data'],
  ];
  const RANGES = [['1h', 'Última hora'], ['24h', '24 horas'], ['7d', '7 dias'], ['30d', '30 dias'], ['all', 'Tudo']];
  // tema: 'auto' segue o sistema (sem data-theme); 'light'/'dark' forçam, como na web
  const THEMES = [['auto', 'Automático', 'monitor'], ['light', 'Claro', 'sun'], ['dark', 'Escuro', 'moon']];
  const NARROW = '(max-width: 820px)';

  function applyTheme(t) {
    TA.state.theme = t;
    if (t === 'auto') document.documentElement.removeAttribute('data-theme');
    else document.documentElement.setAttribute('data-theme', t);
    try { localStorage.setItem('ta.theme', t); } catch (e) { /* ok */ }
    TA.bus.emit('theme', t);
  }

  const isNarrow = () => !!(window.matchMedia && window.matchMedia(NARROW).matches);
  function toggleSide() {
    if (isNarrow()) appEl.classList.toggle('side-open');
    else { appEl.classList.toggle('collapsed'); TA.util.store.set('side.collapsed', appEl.classList.contains('collapsed')); }
  }

  function build(root) {
    TA.state.range = TA.util.store.get('range', 'all');
    let saved = 'auto';
    try { saved = localStorage.getItem('ta.theme') || 'auto'; } catch (e) { /* ok */ }
    TA.state.theme = THEMES.some((t) => t[0] === saved) ? saved : 'auto';

    const nav = NAV.map(([id, label, icon, path]) => {
      const a = h('a', { class: 'nav-item', href: TA.router.hashFor(path, null), title: label, onClick: () => appEl.classList.remove('side-open') },
        h('span', { class: 'side-icon' }, TA.ui.icon(icon, 'lg')), h('span', { class: 'side-label' }, label), h('span', { class: 'count' }));
      navEls[id] = a;
      return a;
    });
    const sidebar = h('aside', { class: 'sidebar', 'aria-label': 'Barra lateral' },
      h('div', { class: 'side-top' },
        h('span', { class: 'side-brand' }, h('span', { class: 'mark', 'aria-hidden': 'true' }), h('span', { class: 'side-brand-name' }, 'Deep Agents'), h('span', { class: 'side-brand-sub' }, 'Tracing')),
        h('button', { type: 'button', class: 'icon-btn', title: 'Recolher barra lateral', 'aria-label': 'Recolher barra lateral', onClick: toggleSide }, TA.ui.icon('panel', 'lg'))),
      h('nav', { class: 'side-nav' }, nav),
      h('div', { class: 'sidebar-spacer' }),
      h('div', { class: 'account', id: 'ta-foot' }, h('span', { class: 'account-badge' }, TA.ui.icon('db', 'sm')), h('span', { class: 'account-text' }, h('span', { class: 'account-name' }, 'carregando…'))));

    crumbsEl = h('div', { class: 'crumbs' });
    actionsEl = h('div', { class: 'topbar-actions' });
    const range = TA.ui.select({
      options: RANGES.map(([v, l]) => ({ value: v, label: l })), value: TA.state.range, title: 'Intervalo de tempo',
      onChange: (v) => { TA.state.range = v; TA.util.store.set('range', v); TA.bus.emit('refresh', { reason: 'range' }); },
    });
    const themeBtn = h('button', { class: 'btn icon', onClick: () => { const i = THEMES.findIndex((t) => t[0] === TA.state.theme); applyTheme(THEMES[(i + 1) % THEMES.length][0]); } });
    const paintTheme = () => {
      const [, label, icon] = THEMES.find((t) => t[0] === TA.state.theme);
      themeBtn.title = themeBtn.ariaLabel = `Tema: ${label} (clique para alternar)`;
      TA.util.clear(themeBtn); themeBtn.appendChild(TA.ui.icon(icon, 'lg'));
    };
    paintTheme(); TA.bus.on('theme', paintTheme);
    const refreshBtn = h('button', { class: 'btn icon', title: 'Atualizar', 'aria-label': 'Atualizar', onClick: () => { loadMeta(); TA.bus.emit('refresh', { reason: 'manual' }); } }, TA.ui.icon('refresh', 'lg'));
    const menuBtn = h('button', { type: 'button', class: 'icon-btn only-narrow', title: 'Mostrar barra lateral', 'aria-label': 'Mostrar barra lateral', onClick: toggleSide }, TA.ui.icon('panel', 'lg'));

    viewEl = h('main', { class: 'view', id: 'view' });
    appEl = h('div', { class: ['app', TA.util.store.get('side.collapsed', false) && 'collapsed'] }, sidebar,
      h('div', { class: 'scrim', onClick: () => appEl.classList.remove('side-open') }),
      h('div', { class: 'main' },
        h('header', { class: 'topbar' }, menuBtn, crumbsEl, h('div', { class: 'topbar-spacer' }), actionsEl, range.el, refreshBtn, themeBtn),
        viewEl));
    root.appendChild(appEl);
    return viewEl;
  }

  async function loadMeta() {
    const foot = document.getElementById('ta-foot');
    const paint = (name, sub, title) => {
      if (!foot) return;
      TA.util.clear(foot);
      foot.append(h('span', { class: 'account-badge' }, TA.ui.icon('db', 'sm')),
        h('span', { class: 'account-text', title }, h('span', { class: 'account-name' }, name), sub ? h('span', { class: 'account-sub' }, sub) : null));
    };
    try {
      const m = await TA.api.meta();
      TA.state.meta = m;
      paint(`${TA.fmt.num(m.n_runs)} runs · ${TA.fmt.num(m.n_sessions)} sessões`, TA.fmt.trunc(m.data_dir, 38), m.data_dir);
      const set = (id, n) => { const c = navEls[id] && navEls[id].querySelector('.count'); if (c) c.textContent = n ? TA.fmt.compact(n) : ''; };
      set('runs', m.n_runs); set('sessions', m.n_sessions); set('prompts', m.n_configs);
      TA.bus.emit('meta', m);
    } catch (e) {
      paint('API indisponível', e.message, e.message);
    }
  }

  return {
    mount(root) { const v = build(root); loadMeta(); return v; },
    loadMeta,
    setNav(id) { Object.entries(navEls).forEach(([k, el]) => el.classList.toggle('active', k === id)); },
    /** migalhas: [{label, href?}] (o último é o atual) */
    setCrumbs(items) {
      TA.util.clear(crumbsEl);
      // telas de detalhe: seta de voltar para a lista de origem, como o `pw-back` do Parser
      const parent = (items || []).slice(0, -1).reverse().find((it) => it.href);
      if (parent) crumbsEl.appendChild(h('a', { class: 'pt-back', href: parent.href, title: `Voltar: ${parent.label}`, 'aria-label': `Voltar: ${parent.label}` }, TA.ui.icon('back', 'lg')));
      (items || []).forEach((it, i) => {
        if (i) crumbsEl.appendChild(h('span', { class: 'sep' }, '/'));
        const last = i === items.length - 1;
        crumbsEl.appendChild(it.href && !last ? h('a', { href: it.href }, it.label) : h('span', { class: 'cur' }, it.label));
      });
    },
    setActions(nodes) { TA.util.clear(actionsEl); (nodes || []).forEach((n) => n && actionsEl.appendChild(n)); },
  };
})();
