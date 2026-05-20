(() => {
  const text = (v) => (v || '').replace(/\s+/g, ' ').trim();
  const abs = (u) => {
    try { return new URL(u, location.href).href; } catch { return u || ''; }
  };

  const menus = Array.from(document.querySelectorAll('a, button'))
    .map((el) => ({
      tag: el.tagName.toLowerCase(),
      text: text(el.innerText || el.textContent || ''),
      href: el.tagName.toLowerCase() === 'a' ? abs(el.getAttribute('href')) : '',
      id: el.id || '',
      cls: el.className || '',
      aria: el.getAttribute('aria-label') || '',
    }))
    .filter((x) => x.text || x.href)
    .slice(0, 1200);

  const forms = Array.from(document.querySelectorAll('form')).map((form, idx) => ({
    index: idx,
    action: abs(form.getAttribute('action') || location.pathname),
    method: (form.getAttribute('method') || 'GET').toUpperCase(),
    id: form.id || '',
    cls: form.className || '',
    inputs: Array.from(form.querySelectorAll('input, textarea, select')).map((field) => ({
      tag: field.tagName.toLowerCase(),
      type: field.getAttribute('type') || '',
      name: field.getAttribute('name') || '',
      id: field.id || '',
      placeholder: field.getAttribute('placeholder') || '',
      value: field.getAttribute('type') === 'password' ? '***' : String(field.value || '').slice(0, 120),
      required: !!field.required,
    })),
  }));

  const tables = Array.from(document.querySelectorAll('table')).map((table, idx) => {
    const headers = Array.from(table.querySelectorAll('thead th, tr th')).map((th) => text(th.innerText));
    const rows = Array.from(table.querySelectorAll('tbody tr, tr')).slice(0, 10).map((tr) =>
      Array.from(tr.querySelectorAll('td')).map((td) => text(td.innerText).slice(0, 200))
    ).filter((r) => r.length);
    return { index: idx, headers, rows };
  }).filter((t) => t.headers.length || t.rows.length);

  const cards = Array.from(document.querySelectorAll('section, .card, .panel, .widget, .box')).slice(0, 200).map((el, idx) => ({
    index: idx,
    tag: el.tagName.toLowerCase(),
    id: el.id || '',
    cls: el.className || '',
    title: text(el.querySelector('h1,h2,h3,h4,.card-title,.panel-title,.widget-title')?.innerText || ''),
    text: text(el.innerText || '').slice(0, 400),
  })).filter((x) => x.title || x.text);

  const links = Array.from(document.querySelectorAll('a[href]')).map((a) => ({
    text: text(a.innerText),
    href: abs(a.getAttribute('href')),
  })).filter((x) => x.href).slice(0, 1000);

  const scripts = Array.from(document.scripts).map((s) => abs(s.src || '')).filter(Boolean);

  const payload = {
    meta: {
      title: document.title,
      url: location.href,
      origin: location.origin,
      ts: new Date().toISOString(),
    },
    menus,
    forms,
    tables,
    cards,
    links,
    scripts,
  };

  console.log('=== 1DG SCRAPE START ===');
  console.log(JSON.stringify(payload, null, 2));
  console.log('=== 1DG SCRAPE END ===');
  return payload;
})();
