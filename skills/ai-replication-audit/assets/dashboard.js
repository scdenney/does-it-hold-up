(() => {
  const one = (selector, root = document) => root.querySelector(selector);
  const all = (selector, root = document) => [...root.querySelectorAll(selector)];
  const original = '<!doctype html>' + document.documentElement.outerHTML;
  const images = JSON.parse(one('#images').textContent);
  const papers = all('article.view');
  const panels = all('.view');
  const options = {limit: 'all', scope: 'all', spacing: 'compact', ...document.body.dataset};

  function update() {
    Object.assign(document.body.dataset, options);
    for (const k of ['limit', 'scope', 'spacing']) {
      for (const button of all('button[data-' + k + ']')) {
        button.setAttribute('aria-pressed', String(options[k] === button.dataset[k]));
        button.onclick = () => { options[k] = button.dataset[k]; update(); };
      }
    }
    for (const hint of all('.recentHint')) hint.textContent = options.limit === 'top' ? 'Most recent papers' : '';
    const name = [options.scope, options.limit, options.spacing].join('-');
    const asset = images[name];
    one('#png').hidden = !asset;
    one('#size').hidden = !!asset;
    if (asset) {
      const link = one('#png');
      link.href = asset.png;
      link.download = 'does-it-hold-up-' + name + '.png';
    }
  }

  one('#save').onclick = () => {
    // Start with the original document so open disclosures and navigation do not leak.
    const copy = new DOMParser().parseFromString(original, 'text/html');
    Object.assign(copy.body.dataset, options);
    if (options.scope === 'solo') {
      // Strip both mixed-group counts and embedded downloads from the saved copy.
      for (const el of all('.aggregate, .aggregate + .bounds', copy)) el.remove();
      for (const el of all('.soloKey', copy)) el.replaceWith(...el.childNodes);
      one('button[data-scope]', copy).closest('fieldset').remove();
      copy.body.dataset.scope = 'all';
      const subset = {};
      for (const [key, asset] of Object.entries(images)) {
        if (key.startsWith('solo-')) subset[key.replace(/^solo-/, 'all-')] = asset;
      }
      one('#images', copy).textContent = JSON.stringify(subset);
      for (const link of all('#png', copy)) link.removeAttribute('href');
    }
    if (!one('button[data-scope]',copy)) {
      for (const link of all('#png',copy)) link.removeAttribute('href');
    }
    const output = '<!doctype html>' + copy.documentElement.outerHTML;
    const url = URL.createObjectURL(new Blob([output], {type:'text/html;charset=utf-8'}));
    const link = document.createElement('a');
    link.href = url;
    link.download = options.scope === 'solo' ? 'Does It Hold Up - solo scorecard.html'
                                              : 'Does It Hold Up - linked scorecard.html';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  };
  for (const toggleSolo of all('.soloToggle')) {
    toggleSolo.onclick = () => {
      toggleSolo.setAttribute('aria-expanded', String(toggleSolo.getAttribute('aria-expanded') !== 'true'));
    };
  }
  const wide = matchMedia('(min-width:1120px)');
  const disclosure = one('.settings .disclosure');
  const setPanel = () => { disclosure.open = wide.matches; };
  wide.addEventListener('change', setPanel);
  setPanel();

  // Only the scorecard uses a single Letter sheet. Preserve the user's view
  // and measure the actual selected rows again on every print.
  const main = one('main');
  function fitCard() {
    if (one('#scorecard').hidden) return;
    document.body.classList.add('fittingCard');
    main.style.setProperty('--card-fit', '1');
    // 96 CSS pixels per inch and 3/8 inch margins. Leave room for rounding.
    const fit = Math.min(738 / main.offsetWidth, 970 / main.offsetHeight);
    main.style.setProperty('--card-fit', String(fit));
  }
  function restoreCard() {
    document.body.classList.remove('fittingCard');
    main.style.removeProperty('--card-fit');
  }
  window.addEventListener('beforeprint', fitCard);
  window.addEventListener('afterprint', restoreCard);
  one('#print').onclick = () => window.print();

  for (const paper of papers) {
    const expand = one('.expand', paper);
    const list = all('.result', paper);
    if (expand) {
      const label = () => { expand.textContent = list.every(d => d.open) ? 'Collapse all' : 'Expand all'; };
      expand.onclick = () => {
        const state = !list.every(d => d.open);
        for (const item of list) item.open = state;
        label();
      };
      for (const item of list) item.addEventListener('toggle', label);
    }
    const select = one('select', paper);
    if (select) select.onchange = e => move('#' + e.target.value);
  }

  function show() {
    let target = document.getElementById(location.hash.slice(1));
    if (!target || !target.matches('.view,.item,.repair')) target = one('#scorecard');
    const active = target.closest('.view');
    for (const el of panels) el.hidden = el !== active;
    one('.settings').hidden = active.id !== 'scorecard';
    if (target.matches('details.repair')) target.open = true;
    const select = one('select', active);
    if (select) select.value = active.id;
    document.title = (active.dataset.name || (active.id === 'papers' ? one('h1', active).textContent : 'Scorecard')) + ' · Does It Hold Up?';
    if (target.classList.contains('item')) one('.result', target).open = true;
    if (target === active) {
      window.scrollTo(0, 0);
      const heading = all('h1', active).find(el => el.getClientRects().length) || one('h1', active);
      heading.tabIndex = -1;
      heading.focus({preventScroll: true});
    } else {
      target.scrollIntoView({block: 'start'});
      (one('.result>summary', target) || target).focus({preventScroll: true});
    }
  }

  function move(hash) {
    if (hash !== location.hash) {
      try { history.pushState(null, '', hash); } catch { location.hash = hash; }
    }
    show();
  }
  document.addEventListener('click', e => {
    const link = e.target.closest('a[href^="#"]');
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    move(link.hash);
  });
  window.addEventListener('hashchange', show);
  window.addEventListener('popstate', show);
  update();
  show();
})();
