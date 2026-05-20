(() => {
  if (window.__ytviewsSnifferInstalled) {
    console.log('ytviews sniffer already installed');
    return;
  }
  window.__ytviewsSnifferInstalled = true;
  window.__ytviewsNetworkLog = [];

  const pushLog = (entry) => {
    window.__ytviewsNetworkLog.push({ ts: new Date().toISOString(), ...entry });
    if (window.__ytviewsNetworkLog.length > 300) window.__ytviewsNetworkLog.shift();
  };

  const origFetch = window.fetch;
  window.fetch = async (...args) => {
    const [resource, config] = args;
    const method = (config && config.method) || 'GET';
    const url = typeof resource === 'string' ? resource : (resource && resource.url) || '';
    const body = config && config.body ? String(config.body).slice(0, 800) : '';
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
    const safeBody = body ? String(body).slice(0, 800) : '';
    this.addEventListener('loadend', () => {
      pushLog({ kind: 'xhr', method, url, status: this.status, body: safeBody, response: String(this.responseText || '').slice(0, 800) });
    });
    return origSend.call(this, body);
  };

  console.log('ytviews sniffer installed');
  console.log('Use window.__ytviewsNetworkLog to inspect captured requests');
})();
