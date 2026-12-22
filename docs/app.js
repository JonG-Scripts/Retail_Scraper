'use strict';
const COLUMNS = ['Retailer', 'Brand', 'Model', 'CPU', 'CPU Family', 'RAM', 'Storage', 'Screen Size', 'Screen Type', 'Touch Screen', 'Graphics', 'NPU (Tops)', 'OS', 'Bundle', 'RRP', 'Promo'];
const FIELDS = { cpu: 'CPU', gpu: 'Graphics', brand: 'Brand', screen_type: 'Screen type', os: 'Operating system', bundle: 'Bundle', touch: 'Touch screen', model: 'Model words' };
const LABELS = { cpu: 'CPU', ram: 'RAM', storage: 'Storage', screen_size: 'Screen size', screen_type: 'Screen type', touch: 'Touch screen', gpu: 'Graphics', npu: 'NPU', os: 'Operating system', brand: 'Brand', bundle: 'Bundle' };
const S = { tab: 'results', data: {}, sort: [null, 1], filter: {}, field: 'cpu', running: false, log: [], dirty: {} };
const $ = s => document.querySelector(s), view = $('#view');
const store = { get(k) { try { return localStorage.getItem(k) || ''; } catch { return ''; } }, set(k, v) { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch { } } };

// Build elements safely: scraped text is always inserted as text, never as HTML.
function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'value' || k === 'checked' || k === 'disabled' || k === 'hidden') e[k] = v;
    else e.setAttribute(k === 'cls' ? 'class' : k, v);
  }
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
const web = u => /^https?:\/\//i.test(u || '') ? u : null;
const when = t => t ? new Date(t).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : 'never';
function notice(msg, bad) { const n = $('#notice'); n.hidden = !msg; n.className = bad ? 'bad' : ''; n.replaceChildren(...(msg ? [].concat(msg) : [])); }
const field = (label, input) => h('label', {}, h('span', {}, label), input);

// ------------------------------------------------------------- where data lives
const guess = () => { const m = location.hostname.match(/^(.+)\.github\.io$/); return m ? `${m[1]}/${location.pathname.split('/')[1] || location.hostname}` : ''; };
const GH = {
  name: 'github', get repo() { return store.get('lps_repo') || guess(); }, get token() { return store.get('lps_token'); }, branch: 'main',
  async call(path, opt = {}) {
    const r = await fetch(`https://api.github.com/repos/${this.repo}${path}`, { cache: 'no-store', ...opt, headers: { Authorization: `Bearer ${this.token}`, Accept: opt.raw ? 'application/vnd.github.raw+json' : 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' } });
    if (!r.ok) {
      const e = new Error({ 401: 'GitHub did not accept the token. It may have expired.', 403: 'The token is missing a permission. It needs Actions and Contents set to "Read and write".', 404: `GitHub could not find ${this.repo}, or the token has no access to it.`, 409: 'The file changed while you were editing.' }[r.status] || `GitHub answered with an error (${r.status}).`);
      e.status = r.status; throw e;
    }
    return r.status === 204 ? null : opt.raw ? r.json() : r.text().then(t => t ? JSON.parse(t) : null);
  },
  async init() { this.branch = (await this.call('')).default_branch; },
  load(n) { return this.call(`/contents/docs/data/${n}?ref=${this.branch}`, { raw: true }); },
  async save(n, data) {
    const bytes = new TextEncoder().encode(JSON.stringify(data, null, 1) + '\n'); let bin = '';
    for (let i = 0; i < bytes.length; i += 8192) bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
    for (let t = 0; ; t++) {
      const sha = (await this.call(`/contents/docs/data?ref=${this.branch}`)).find(f => f.name === n)?.sha;
      try { return await this.call(`/contents/docs/data/${n}`, { method: 'PUT', body: JSON.stringify({ message: `Update ${n} from the website`, content: btoa(bin), sha, branch: this.branch }) }); }
      catch (e) { if (e.status !== 409 || t > 2) throw e; }
    }
  },
  async latest() { return (await this.call('/actions/workflows/scrape.yml/runs?per_page=1')).workflow_runs[0]; },
  async run(links, quick) {
    this.before = (await this.latest())?.id; this.asked = Date.now();
    await this.call('/actions/workflows/scrape.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: this.branch, inputs: { links: links.join(','), mode: quick ? 'quick' : 'full' } }) });
  },
  async status() {
    const r = await this.latest(), waiting = this.asked && r?.id === this.before && Date.now() - this.asked < 90000;
    const running = waiting || !!r && r.status !== 'completed';
    if (!waiting) this.asked = 0;
    return { running, url: waiting ? null : r?.html_url, failed: !running && r?.conclusion === 'failure', log: [] };
  }
};
const post = async (path, body) => { const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); const j = await r.json(); if (!r.ok) throw new Error(j.error); return j; };
const LOCAL = { name: 'local', load: n => fetch(`data/${n}`, { cache: 'no-store' }).then(r => r.json()), save: (name, data) => post('/api/save', { name, data }), run: (links, quick) => post('/api/run', { links, quick }), status: () => fetch('/api/status', { cache: 'no-store' }).then(r => r.json()) };
const READ = { name: 'read', load: LOCAL.load };
let api = READ;
const can = () => api !== READ;

async function connect() {
  api = READ;
  if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) try { const s = await LOCAL.status(); if (s.local) api = LOCAL; } catch { }
  if (api === READ && GH.token && GH.repo) try { await GH.init(); api = GH; } catch (e) { notice(e.message + ' Check the Connection tab.', true); }
  $('#mode').textContent = { local: 'Running on this computer', github: `Connected to ${GH.repo}`, read: 'View only: connect on the Connection tab to scrape or edit' }[api.name];
  await reload();
  if (can()) poll();
}
async function reload() {
  const names = ['results', 'retailers', 'library'].filter(n => !S.dirty[n]);
  const got = await Promise.all(names.map(n => api.load(n + '.json')));
  names.forEach((n, i) => S.data[n] = got[i]);
  render();
}
let timer;
async function poll() {
  clearTimeout(timer);
  try {
    const s = await api.status(), was = S.running;
    S.running = s.running; S.log = s.log || []; S.url = s.url;
    if (S.running) notice(['Scraping. You can leave this page; the table updates when it finishes. ', S.url ? h('a', { href: web(S.url), target: '_blank', rel: 'noopener' }, 'Watch the live log') : '']);
    else if (was) {
      await reload();
      notice(s.failed ? ['The run stopped with an error. ', h('a', { href: web(s.url), target: '_blank', rel: 'noopener' }, 'See what happened')] : `Finished. The table now has ${S.data.results.rows.length} laptops.`, s.failed);
    }
    if (was !== S.running || S.running && S.tab === 'retailers' && api === LOCAL) { const l = $('#log'); l && was === S.running ? (l.textContent = S.log.join('\n'), l.scrollTop = 1e9) : render(); }
  } catch (e) { if (S.running) notice(e.message, true); }
  if (S.running) timer = setTimeout(poll, api === LOCAL ? 2000 : 8000);
}
async function start(links, quick) {
  try {
    if (S.dirty.retailers && !await save('retailers')) return;
    await api.run(links, quick); S.running = true; notice('Starting the scrape…'); render(); clearTimeout(timer); timer = setTimeout(poll, 1500);
  } catch (e) { notice(e.message, true); }
}
async function save(name) {
  try {
    await api.save(name + '.json', S.data[name]); delete S.dirty[name];
    notice(api === GH ? 'Saved. The table refreshes with these changes in about a minute.' : 'Saved and applied to the table.');
    if (api === LOCAL) await reload(); else { render(); S.running = false; GH.before = undefined; clearTimeout(timer); timer = setTimeout(poll, 9000); }
    return true;
  } catch (e) { notice(e.message, true); return false; }
}
const touch = n => { S.dirty[n] = true; const b = $('#save'); if (b) b.disabled = false; };

// ------------------------------------------------------------- results
const CARDS = { Retailer: 'Retailer', Brand: 'Brand', 'CPU Family': 'CPU family', RAM: 'RAM' };
function rows() {
  const f = S.filter, q = (f.q || '').toLowerCase().split(/\s+/).filter(Boolean);
  let r = S.data.results.rows.filter(x => Object.keys(CARDS).every(k => !f[k] || x[k] === f[k]) && (!f.promo || x.Promo) && (!f.check || x.notes.length)
    && q.every(w => COLUMNS.some(c => String(x[c] ?? '').toLowerCase().includes(w)) || x.title.toLowerCase().includes(w)));
  const [c, d] = S.sort;
  if (c) r = [...r].sort((a, b) => { const x = a[c], y = b[c]; return x == null ? 1 : y == null ? -1 : (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true })) * d; });
  return r;
}
function download() {
  const list = rows(), t = new Date(), p = n => String(n).padStart(2, '0'), shops = [...new Set(list.map(r => r.Retailer))];
  const sheets = [{ name: 'Sheet 1', columns: COLUMNS, rows: list.map(r => COLUMNS.map(c => r[c])) }];
  if (S.filter.links) sheets.push({ name: 'Links', columns: ['Retailer', 'Model', 'Product title', 'Link', 'Scraped', 'Check'], rows: list.map(r => [r.Retailer, r.Model, r.title, r.url, (r.seen || '').replace('T', ' ').replace('Z', ' UTC'), r.notes.join(' ')]) });
  const a = h('a', { href: URL.createObjectURL(makeXlsx(sheets)), download: `${shops.length === 1 ? shops[0].replace(/[^\w]+/g, '_') : 'All_Retailers'}_${t.getFullYear()}${p(t.getMonth() + 1)}${p(t.getDate())}_${p(t.getHours())}${p(t.getMinutes())}${p(t.getSeconds())}.xlsx` });
  document.body.append(a); a.click(); a.remove();
}
function results() {
  const all = S.data.results.rows, body = h('div');
  if (!all.length) return h('div', { cls: 'panel empty' }, h('h2', {}, 'No laptops yet'), h('p', { cls: 'soft' }, 'Add your retailer links, then run a scrape. The table appears here when it finishes.'), h('button', { cls: 'main', onclick: () => go('retailers') }, 'Go to retailers'));
  const draw = () => {
    const r = rows();
    count.textContent = `${r.length} of ${all.length} laptops. Last scraped ${when(S.data.results.updated)}.`; dl.disabled = !r.length;
    body.replaceChildren(h('div', { cls: 'scroll results', tabindex: 0 }, h('table', {},
      h('thead', {}, h('tr', {}, COLUMNS.map(c => h('th', { cls: /RRP|Promo|NPU/.test(c) ? 'num' : '', 'aria-sort': S.sort[0] === c ? (S.sort[1] > 0 ? 'ascending' : 'descending') : null },
        h('button', { onclick: () => { S.sort = [c, S.sort[0] === c ? -S.sort[1] : 1]; draw(); } }, c + (S.sort[0] === c ? (S.sort[1] > 0 ? ' ▲' : ' ▼') : '')))))),
      h('tbody', {}, r.map(x => h('tr', {}, COLUMNS.map(c => {
        if (c === 'Model') return h('td', {}, web(x.url) ? h('a', { href: x.url, target: '_blank', rel: 'noopener noreferrer', title: x.title }, x.Model) : x.Model, x.notes.length ? h('span', { cls: 'flag', title: x.notes.join('\n'), tabindex: 0, 'aria-label': 'Check: ' + x.notes.join(' ') }, 'check') : null);
        if (c === 'RRP' || c === 'Promo') return h('td', { cls: 'num' + (c === 'Promo' ? ' promo' : '') }, x[c] ? x[c].toLocaleString('en-US').replace(/,/g, ' ') : '');
        return h('td', { cls: c === 'NPU (Tops)' ? 'num' : '' }, String(x[c] ?? ''));
      })))))));
  };
  const count = h('p', { cls: 'soft small' }), dl = h('button', { cls: 'main', onclick: download }, 'Download Excel');
  const pick = k => field(CARDS[k], h('select', { onchange: e => { S.filter[k] = e.target.value; draw(); } }, h('option', { value: '' }, 'All'), [...new Set(all.map(r => r[k]).filter(Boolean))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true })).map(v => h('option', { value: v, ...(S.filter[k] === v ? { selected: '' } : {}) }, v))));
  const box = (k, t) => h('label', { cls: 'check' }, h('input', { type: 'checkbox', checked: !!S.filter[k], onchange: e => { S.filter[k] = e.target.checked; draw(); } }), t);
  const out = h('div', {}, h('div', { cls: 'bar' }, field('Search', h('input', { type: 'search', value: S.filter.q || '', placeholder: 'Model, CPU, anything', oninput: e => { S.filter.q = e.target.value; draw(); } })),
    Object.keys(CARDS).map(pick), box('promo', 'On promo'), box('check', 'Needs checking'), h('div', { cls: 'push bar', style: 'margin-top:0;margin-bottom:0' }, box('links', 'Add sheet with links'), dl)), count, body);
  draw(); return out;
}

// ------------------------------------------------------------- retailers
const STATES = { ok: 'Done', partial: 'Partly done', blocked: 'Blocked by the site', error: 'Problem', empty: 'Nothing found' };
function retailers() {
  const d = S.data.retailers, st = S.data.results.status || {}, lock = !can();
  const name = h('input', { required: '', list: 'names', placeholder: 'Incredible Connection' }), url = h('input', { type: 'url', required: '', placeholder: 'https://…', style: 'width:100%' });
  const quick = h('select', { 'aria-label': 'Type of scrape' }, h('option', { value: '' }, 'Full scrape (prices and specs)'), h('option', { value: '1' }, 'Quick price refresh'));
  const add = e => {
    e.preventDefault(); const u = url.value.trim();
    if (d.links.some(l => l.url === u)) return notice('That link is already in the list.', true);
    const base = name.value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'shop'; let n = 1; while (d.links.some(l => l.id === `${base}-${n}`)) n++;
    d.links.push({ id: `${base}-${n}`, name: name.value.trim(), url: u, enabled: true }); touch('retailers'); render(); $('#newname')?.focus();
  };
  name.id = 'newname';
  return h('div', {},
    h('form', { cls: 'panel', onsubmit: add }, h('h2', {}, 'Add a retailer link'), h('p', { cls: 'soft' }, 'Paste the page that lists the laptops, or a single laptop’s page. A retailer can have several links; give each the same name.'),
      h('div', { cls: 'bar' }, h('div', { style: 'flex:3 1 340px' }, field('Product page link', url)), h('div', { style: 'flex:1 1 200px' }, field('Retailer name in the table', name)), h('button', { disabled: lock }, 'Add to list')),
      h('datalist', { id: 'names' }, [...new Set(d.links.map(l => l.name))].map(n => h('option', { value: n })))),
    h('div', { cls: 'bar' }, h('h2', {}, 'Links to scrape'), h('div', { cls: 'push bar', style: 'margin-top:0;margin-bottom:0' }, h('button', { id: 'save', disabled: lock || !S.dirty.retailers, onclick: () => save('retailers') }, 'Save list'), quick,
      h('button', { cls: 'main', disabled: lock || S.running || !d.links.some(l => l.enabled), onclick: () => start([], !!quick.value) }, S.running ? 'Scraping…' : 'Scrape all that are on'))),
    d.links.length ? h('div', { cls: 'scroll' }, h('table', {}, h('thead', {}, h('tr', {}, ['On', 'Retailer', 'Link', 'Last scrape', ''].map(t => h('th', {}, t)))),
      h('tbody', {}, d.links.map((l, i) => { const s = st[l.id]; return h('tr', {},
        h('td', {}, h('input', { type: 'checkbox', checked: l.enabled, disabled: lock, 'aria-label': `Include ${l.name}`, onchange: e => { l.enabled = e.target.checked; touch('retailers'); } })),
        h('td', { cls: 'mid' }, h('input', { value: l.name, disabled: lock, 'aria-label': 'Retailer name', oninput: e => { l.name = e.target.value; touch('retailers'); } })),
        h('td', { cls: 'wide' }, h('input', { value: l.url, disabled: lock, 'aria-label': 'Link', oninput: e => { l.url = e.target.value.trim(); touch('retailers'); } })),
        h('td', { cls: 'mid state' + (s && s.state !== 'ok' ? ' bad' : '') }, s ? [h('b', {}, STATES[s.state] || s.state), ` ${when(s.at)}`, h('div', {}, `${s.rows ?? 0} laptops` + (s.expected ? `, ${s.found} of ${s.expected} products reached` : '') + (s.skipped ? `, ${s.skipped} not laptops` : '')), s.message ? h('div', {}, s.message) : null, s.state === 'blocked' && api === GH ? h('div', {}, 'Try this one from your own computer: see the guide, step 7.') : null] : 'Not scraped yet'),
        h('td', { style: 'white-space:nowrap' }, h('button', { disabled: lock || S.running, onclick: () => start([l.id], !!quick.value) }, 'Scrape'), h('button', { cls: 'link', disabled: lock, 'aria-label': `Remove ${l.name}`, onclick: () => { d.links.splice(i, 1); touch('retailers'); render(); } }, 'Remove'))); }))))
      : h('div', { cls: 'panel empty soft' }, 'No links yet. Add your first one above.'),
    api === LOCAL && S.log.length ? h('pre', { id: 'log' }, S.log.join('\n')) : null);
}

// ------------------------------------------------------------- spec library
const split = s => [...new Set(s.split(/[,\n]/).map(x => x.trim()).filter(Boolean))];
function library() {
  const lib = S.data.library, lock = !can(), f = S.field, list = lib.fields[f];
  const inLib = r => lib.fields[r.field]?.some(e => [`${e.family || ''} ${e.name}`.trim(), e.name, ...e.aliases].some(n => n.toLowerCase() === r.raw.toLowerCase()));
  const todo = S.data.results.review.filter(r => lib.fields[r.field] && !inLib(r));
  const accept = (r, name, fam) => {
    name = name.trim(); if (!name) return;
    const e = lib.fields[r.field].find(x => x.name.toLowerCase() === name.toLowerCase() && (r.field !== 'cpu' || !fam || x.family === fam));
    if (e) e.aliases.push(r.raw); else lib.fields[r.field].unshift({ name, ...(r.field === 'cpu' ? { family: fam } : {}), aliases: [r.raw] });
    touch('library'); render();
  };
  const table = h('div');
  const draw = () => {
    const q = (S.libq || '').toLowerCase();
    table.replaceChildren(h('div', { cls: 'scroll', style: 'max-height:60vh' }, h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, 'Name in your table'), f === 'cpu' ? h('th', {}, 'CPU family') : null, h('th', {}, 'Also written as (separate with commas)'), h('th', {}))),
      h('tbody', {}, list.map((e, i) => q && !JSON.stringify(e).toLowerCase().includes(q) ? null : h('tr', {},
        h('td', { cls: 'mid' }, h('input', { value: e.name, disabled: lock, 'aria-label': 'Name', oninput: x => { e.name = x.target.value; touch('library'); } })),
        f === 'cpu' ? h('td', { cls: 'mid' }, h('input', { value: e.family || '', disabled: lock, 'aria-label': 'CPU family', oninput: x => { e.family = x.target.value; touch('library'); } })) : null,
        h('td', { cls: 'wide' }, h('input', { value: e.aliases.join(', '), disabled: lock, 'aria-label': `Other ways of writing ${e.name}`, oninput: x => { e.aliases = split(x.target.value); touch('library'); } })),
        h('td', {}, h('button', { cls: 'link', disabled: lock, onclick: () => { list.splice(i, 1); touch('library'); draw(); } }, 'Remove'))))))));
  };
  // Renaming keeps recognising the old wording, so a rename never breaks a match.
  table.addEventListener('focusin', e => { if (e.target.getAttribute('aria-label') === 'Name' || e.target.getAttribute('aria-label') === 'CPU family') e.target.dataset.old = e.target.value; });
  table.addEventListener('focusout', e => {
    const t = e.target, old = t.dataset?.old; if (old === undefined || old === t.value) return;
    const isName = t.getAttribute('aria-label') === 'Name', en = list.find(x => (isName ? x.name : x.family) === t.value && t.closest('tr').contains(t) && [...t.closest('tr').querySelectorAll('input')][0].value === x.name);
    if (!en) return; const full = f === 'cpu' ? (isName ? `${en.family} ${old}` : `${old} ${en.name}`) : old;
    if (old && !en.aliases.includes(full)) { en.aliases.push(full); touch('library'); draw(); }
  });
  draw();
  return h('div', {},
    todo.length ? h('div', { cls: 'panel' }, h('h2', {}, `Names to review (${todo.length})`), h('p', { cls: 'soft' }, 'Wording the scraper found that is not in your library. Set the name you want in the table and add it once; it is used for every retailer from then on.'),
      h('div', { cls: 'scroll', style: 'max-height:320px' }, h('table', {}, h('thead', {}, h('tr', {}, ['Type', 'Found on the page', 'Laptops', 'Name in your table', ''].map(t => h('th', {}, t)))), h('tbody', {}, todo.map(r => {
        const fam = r.field === 'cpu' && r.used ? r.raw.slice(0, r.raw.toLowerCase().lastIndexOf(r.used.toLowerCase())).trim() : '';
        const n = h('input', { value: r.used || '', disabled: lock, list: 'known-' + r.field, 'aria-label': `Name for ${r.raw}` }), m = r.field === 'cpu' ? h('input', { value: fam, disabled: lock, 'aria-label': 'CPU family', placeholder: 'CPU family' }) : null;
        return h('tr', {}, h('td', {}, FIELDS[r.field]), h('td', {}, web(r.url) ? h('a', { href: r.url, target: '_blank', rel: 'noopener noreferrer' }, r.raw) : r.raw), h('td', { cls: 'num' }, String(r.count)), h('td', { cls: 'mid' }, n, m), h('td', {}, h('button', { disabled: lock, onclick: () => accept(r, n.value, m?.value.trim()) }, 'Add')));
      })))), Object.keys(FIELDS).map(k => h('datalist', { id: 'known-' + k }, lib.fields[k].map(e => h('option', { value: e.name }))))) : null,
    h('div', { cls: 'bar' }, field('Spec', h('select', { onchange: e => { S.field = e.target.value; S.libq = ''; render(); } }, Object.entries(FIELDS).map(([k, v]) => h('option', { value: k, ...(k === f ? { selected: '' } : {}) }, v)))),
      field('Find', h('input', { type: 'search', value: S.libq || '', oninput: e => { S.libq = e.target.value; draw(); } })),
      h('button', { disabled: lock, onclick: () => { S.libq = ''; list.unshift({ name: '', ...(f === 'cpu' ? { family: '' } : {}), aliases: [] }); touch('library'); render(); table.querySelector('input')?.focus(); } }, 'Add a name'),
      h('div', { cls: 'push' }, h('button', { cls: 'main', id: 'save', disabled: lock || !S.dirty.library, onclick: () => { for (const k in lib.fields) lib.fields[k] = lib.fields[k].filter(e => e.name.trim()); save('library'); } }, 'Save library'))),
    f === 'screen_type' ? h('p', { cls: 'soft small' }, 'Order matters here: if a page mentions both IPS and FHD, the one higher in this list is used.') : f === 'cpu' ? h('p', { cls: 'soft small' }, 'A new CPU is recognised even before it is listed here. RAM, storage and screen size are standardised automatically (1024GB becomes 1TB).') : null,
    table,
    h('details', {}, h('summary', {}, 'Which spec-table headings mean what'), h('p', { cls: 'soft' }, 'If a retailer calls RAM something unusual, add that heading here. Most specific first, one per line.'),
      h('div', { cls: 'grid' }, Object.entries(LABELS).map(([k, v]) => field(v, h('textarea', { disabled: lock, value: lib.labels[k].join('\n'), oninput: e => { lib.labels[k] = split(e.target.value); touch('library'); } }))))),
    h('details', {}, h('summary', {}, 'Products to leave out'), field('Skip anything whose title contains one of these, one per line', h('textarea', { disabled: lock, value: lib.not_laptops.join('\n'), oninput: e => { lib.not_laptops = split(e.target.value); touch('library'); } }))));
}

// ------------------------------------------------------------- connection
function connection() {
  if (api === LOCAL) return h('div', { cls: 'panel' }, h('h2', {}, 'Running on this computer'), h('p', {}, 'Nothing to connect. Scrapes use your own internet connection and your changes are saved in this project folder.'));
  const repo = h('input', { value: GH.repo, required: '', pattern: '[^/\\s]+/[^/\\s]+', placeholder: 'your-name/laptop-price-scraper' }), token = h('input', { type: 'password', required: '', autocomplete: 'off', placeholder: GH.token ? 'Saved in this browser' : 'github_pat_…' });
  const link = 'https://github.com/settings/personal-access-tokens/new?name=Laptop+Price+Table&description=Lets+the+price+table+website+run+scrapes&contents=write&actions=write&expires_in=365';
  return h('form', { cls: 'panel', onsubmit: async e => { e.preventDefault(); store.set('lps_repo', repo.value.trim()); store.set('lps_token', token.value.trim()); notice('Connecting…'); await connect(); if (api === GH) { notice('Connected. You can now add retailers and scrape.'); go('retailers'); } } },
    h('h2', {}, api === GH ? 'Connected' : 'Connect to GitHub'), h('p', {}, 'The website needs a GitHub token to start scrapes and save your lists. You do this once per browser.'),
    h('ol', {}, h('li', {}, h('a', { href: link, target: '_blank', rel: 'noopener' }, 'Open GitHub’s token page'), '. The name and permissions are already filled in.'), h('li', {}, 'Under Repository access choose “Only select repositories” and pick this project.'), h('li', {}, 'Check that Permissions shows Actions and Contents, both “Read and write”.'), h('li', {}, 'Press Generate token, copy it, and paste it below.')),
    h('div', { cls: 'bar' }, field('Project (owner/name)', repo), h('div', { style: 'flex:1 1 280px' }, field('Token', h('div', {}, token))), h('button', { cls: 'main' }, 'Connect'),
      GH.token ? h('button', { type: 'button', onclick: () => { store.set('lps_token', ''); connect(); } }, 'Forget token') : null),
    h('p', { cls: 'soft small' }, 'The token is kept only in this browser and sent only to GitHub. Never put it in a file in the project, and don’t save it on a shared computer.'));
}

const VIEWS = { results, retailers, library, connect: connection };
function render() {
  document.querySelectorAll('nav button').forEach(b => b.toggleAttribute('aria-current', false));
  $(`nav button[data-tab=${S.tab}]`).setAttribute('aria-current', 'page');
  view.replaceChildren(S.data.results && S.data.library ? VIEWS[S.tab]() : S.tab === 'connect' ? connection() : h('p', { cls: 'soft' }, 'Loading…'));
}
function go(t) { S.tab = t; history.replaceState(null, '', '#' + t); render(); }
$('#tabs').addEventListener('click', e => e.target.dataset.tab && go(e.target.dataset.tab));
addEventListener('beforeunload', e => { if (Object.keys(S.dirty).length) e.preventDefault(); });
S.tab = VIEWS[location.hash.slice(1)] ? location.hash.slice(1) : 'results';
render();
connect().catch(e => notice('The data files could not be loaded. ' + e.message, true));
