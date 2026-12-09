/* Optional reverse links from territory maps to Google Sheets. */
(() => {
  'use strict';
  const links = new Map();
  let selected = null;
  function parse(data) {
    if (data?.version !== 1 || !data.links ||
        typeof data.links !== 'object' || Array.isArray(data.links)) {
      throw new Error('sheet-links.json: invalid schema');
    }
    const result = new Map();
    for (const [area, url] of Object.entries(data.links)) {
      if (!/^\d+(?:-\d+)+$/.test(area) || typeof url !== 'string' ||
          !/^https:\/\/docs\.google\.com\/spreadsheets\/d\/[A-Za-z0-9_-]+\/edit#gid=\d+$/.test(url)) continue;
      result.set(area, url);
    }
    return result;
  }
  function render() {
    const a = document.getElementById('sheetLink');
    if (!a) return;
    const url = links.get(selected);
    a.hidden = !url;
    if (url) a.href = url;
    else a.removeAttribute('href');
  }
  window.TerritorySheetLinks = {
    show(area) { selected = area ?? null; render(); }
  };
  if (!/^https?:$/.test(location.protocol)) return;
  fetch('./sheet-links.json', {cache: 'no-cache'})
    .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(data => { for (const [area, url] of parse(data)) links.set(area, url); render(); })
    .catch(e => console.warn('Optional sheet links unavailable:', e.message));
})();
