(() => {
  if (window.__ytviewsAutoCollectRunning) {
    console.log('ytviews auto collect is already running');
    return;
  }
  window.__ytviewsAutoCollectRunning = true;

  const text = (v) => (v || '').replace(/\s+/g, ' ').trim();
  const abs = (u) => {
    try { return new URL(u, location.href).href; } catch { return u || ''; }
  };
  const sameOrigin = (u) => {
    try { return new URL(u, location.href).origin === location.origin; } catch { return false; }
  };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  if (!window.__ytviewsSnifferInstalled) {
    window.__ytviewsSnifferInstalled = true;
    window.__ytviewsNetworkLog = [];

    const pushLog = (entry) => {
      window.__ytviewsNetworkLog.push({ ts: new Date().toISOString(), ...entry });
      if (window.__ytviewsNetworkLog.length > 1000) window.__ytviewsNetworkLog.shift();
    };

    const origFetch = window.fetch;
    window.fetch = async (...args) => {
      const [resource, config] = args;
      const method = (config && config.method) || 'GET';
      const url = typeof resource === 'string' ? resource : (resource && resource.url) || '';
      const body = config && config.body ? String(config.body).slice(0, 1200) : '';
      try {
        const res = await origFetch(...args);
        pushLog({ kind: 'fetch', method, url, status: res.status, body });
        return res;
      } catch (err) {
        pushLog({ kind: 'fetch', method, url, status: 'ERR', body, error: String(err) });
        throw err;
      }
    };

    const origOpen = XMLHttpRequest.prototype.open;
    const origSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function(method, url, ...rest) {
      this.__yt_method = method;
      this.__yt_url = url;
      return origOpen.call(this, method, url, ...rest);
    };
    XMLHttpRequest.prototype.send = function(body) {
      const method = this.__yt_method || 'GET';
      const url = this.__yt_url || '';
      const safeBody = body ? String(body).slice(0, 1200) : '';
      this.addEventListener('loadend', () => {
        pushLog({ kind: 'xhr', method, url, status: this.status, body: safeBody, response: String(this.responseText || '').slice(0, 1200) });
      });
      return origSend.call(this, body);
    };
  }

  const scrapeCurrentPage = () => {
    const menus = Array.from(document.querySelectorAll('a, button'))
      .map((el) => ({
        tag: el.tagName.toLowerCase(),
        text: text(el.innerText || el.textContent || ''),
        href: el.tagName.toLowerCase() === 'a' ? abs(el.getAttribute('href')) : '',
        id: el.id || '',
        cls: String(el.className || '').slice(0, 300),
        aria: el.getAttribute('aria-label') || '',
      }))
      .filter((x) => x.text || x.href)
      .slice(0, 1500);

    const forms = Array.from(document.querySelectorAll('form')).map((form, idx) => ({
      index: idx,
      action: abs(form.getAttribute('action') || location.pathname),
      method: (form.getAttribute('method') || 'GET').toUpperCase(),
      id: form.id || '',
      cls: String(form.className || '').slice(0, 300),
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
      const rows = Array.from(table.querySelectorAll('tbody tr, tr')).slice(0, 12).map((tr) =>
        Array.from(tr.querySelectorAll('td')).map((td) => text(td.innerText).slice(0, 220))
      ).filter((r) => r.length);
      return { index: idx, headers, rows };
    }).filter((t) => t.headers.length || t.rows.length);

    const cards = Array.from(document.querySelectorAll('section, .card, .panel, .widget, .box, .col, .row')).slice(0, 250).map((el, idx) => ({
      index: idx,
      tag: el.tagName.toLowerCase(),
      id: el.id || '',
      cls: String(el.className || '').slice(0, 300),
      title: text(el.querySelector('h1,h2,h3,h4,.card-title,.panel-title,.widget-title')?.innerText || ''),
      text: text(el.innerText || '').slice(0, 500),
    })).filter((x) => x.title || x.text);

    const links = Array.from(document.querySelectorAll('a[href]')).map((a) => ({
      text: text(a.innerText),
      href: abs(a.getAttribute('href')),
    })).filter((x) => x.href).slice(0, 1500);

    const scripts = Array.from(document.scripts).map((s) => abs(s.src || '')).filter(Boolean);

    return {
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
  };

  const candidateLinks = () => {
    const raw = Array.from(document.querySelectorAll('a[href]'))
      .map((a) => abs(a.getAttribute('href')))
      .filter((u) => u && sameOrigin(u));
    const dedup = [...new Set(raw)]
      .filter((u) => !u.includes('/logout'))
      .filter((u) => !u.includes('#'))
      .slice(0, 40);
    return dedup;
  };

  const downloadJson = (name, data) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  };

  (async () => {
    const result = {
      root: scrapeCurrentPage(),
      discovered: [],
      network: [],
      note: 'Open downloaded JSON files and send them back to Codex/OpenClaw to map features.',
    };

    const links = candidateLinks();
    console.log('ytviews auto collect started, link count =', links.length);

    for (const url of links) {
      try {
        const res = await fetch(url, { credentials: 'include' });
        const html = await res.text();
        const titleMatch = html.match(/<title[^>]*>(.*?)<\/title>/i);
        const forms = [...html.matchAll(/<form\b/gi)].length;
        const tables = [...html.matchAll(/<table\b/gi)].length;
        const buttons = [...html.matchAll(/<button\b/gi)].length;
        const inputs = [...html.matchAll(/<input\b/gi)].length;
        result.discovered.push({
          url,
          status: res.status,
          title: titleMatch ? titleMatch[1].replace(/\s+/g, ' ').trim() : '',
          counts: { forms, tables, buttons, inputs },
          sample: html.replace(/\s+/g, ' ').slice(0, 1000),
        });
        await sleep(120);
      } catch (err) {
        result.discovered.push({ url, error: String(err) });
      }
    }

    result.network = window.__ytviewsNetworkLog || [];

    console.log('=== 1DG AUTO COLLECT START ===');
    console.log(JSON.stringify(result, null, 2));
    console.log('=== 1DG AUTO COLLECT END ===');

    downloadJson('1dg-auto-collect.json', result);
    downloadJson('1dg-network-log.json', result.network);

    window.__ytviewsAutoCollectResult = result;
    window.__ytviewsAutoCollectRunning = false;
  })().catch((err) => {
    console.error('auto collect failed', err);
    window.__ytviewsAutoCollectRunning = false;
  });
})();
