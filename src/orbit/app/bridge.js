'use strict';
// Injected into index.html by the desktop server. Loaded after app.js, calendar.js and integration.js.
// Their files are not modified.
(() => {
  // 1. Work sessions live in the app's database, not in browser localStorage
  //    (which would be tied to the window's storage and a random local port).
  const post = (path, body) => fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  storeSessions = () => {
    post('/api/sessions', sessions).then(r => { if (!r.ok) throw Error(); })
      .catch(() => { $('status').textContent = 'Could not save sessions.'; });
  };
  fetch('/api/sessions', {cache: 'no-store'}).then(r => r.json()).then(data => {
    if (Array.isArray(data)) { sessions = data; render(); }
  }).catch(() => {});

  // 2. "Export CSV" uses a blob download link, which a native window may ignore.
  //    Route it through a native Save dialog when running inside the desktop window.
  const nativeClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download && this.href.startsWith('blob:') && window.pywebview && window.pywebview.api) {
      const name = this.download;
      fetch(this.href).then(r => r.text())
        .then(text => window.pywebview.api.save_file(name, text))
        .then(saved => { if (saved) $('status').textContent = 'Saved to ' + saved; });
      return;
    }
    return nativeClick.call(this);
  };
})();
