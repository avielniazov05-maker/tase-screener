const PAGE = 50;
const range = (key, label, opts) => ({key, label, opts});
const above = v => r => r != null && r > v, below = v => r => r != null && r < v;
const between = (a, b) => r => r != null && r >= a && r <= b;
const steps = (list, fmt) => list.flatMap(v => [[`Over ${fmt(v)}`, above(v)], [`Under ${fmt(v)}`, below(v)]]);
const sign = (label) => [[`Price above ${label}`, above(0)], [`Price below ${label}`, below(0)],
  [`Within 2% of ${label}`, between(-2, 2)]];
const has = name => r => r.includes(name);
const statusOpts = [['At line', v => v === 0], ['Just above', v => v === 1], ['Far above', v => v === 2],
  ['Just below', v => v === -1], ['Far below', v => v === -2]];
const FILTERS = [
  range('price', 'Price (ILA)', steps([100, 500, 1000, 5000, 20000], v => num(v, 0))),
  range('marketCap', 'Market Cap (ILS)', steps([1e8, 5e8, 1e9, 5e9, 2e10], big)),
  range('avgVolume', 'Average Volume', steps([1e4, 5e4, 1e5, 5e5, 1e6], big)),
  range('turnover', 'Avg Turnover (ILS)', steps([1e5, 5e5, 1e6, 5e6, 2e7], big)),
  range('relVolume', 'Relative Volume', steps([0.5, 1, 1.5, 2, 3], v => v)),
  range('sector', 'Sector', null),
  range('pe', 'P/E', [['Profitable', above(0)], ...steps([10, 15, 20, 30], v => v)]),
  range('pb', 'P/B', steps([1, 2, 3, 5], v => v)),
  range('roe', 'ROE', [['Positive', above(0)], ['Negative', below(0)], ...steps([10, 15, 20], v => v + '%')]),
  range('debtEq', 'Debt/Equity', steps([0.5, 1, 2], v => v)),
  range('divYield', 'Dividend Yield', [['Pays a dividend', above(0)], ...[2, 4, 6].map(v => [`Over ${v}%`, above(v)])]),
  range('change', 'Change', [['Up', above(0)], ['Down', below(0)], ...steps([3, -3, 5, -5], v => v + '%')]),
  range('sma20', 'SMA20', sign('SMA20')),
  range('sma50', 'SMA50', sign('SMA50')),
  range('sma100', 'SMA100', sign('SMA100')),
  range('sma200', 'SMA200', sign('SMA200')),
  range('rsi', 'RSI (14)', steps([30, 40, 50, 60, 70], v => v)),
  range('high52', '52-Week High', [['New high / within 1%', above(-1)], ['Within 5%', above(-5)], ['20% or more below', below(-20)]]),
  range('low52', '52-Week Low', [['New low / within 1%', below(1)], ['Within 5%', below(5)], ['20% or more above', above(20)]]),
  range('perfMonth', 'Performance (Month)', steps([10, -10, 20, -20], v => v + '%')),
  range('candles', 'Candlestick', ['Hammer', 'Inverted Hammer', 'Doji', 'Bullish Engulfing', 'Bearish Engulfing'].map(n => [n, has(n)])),
  range('patterns', 'Pattern', ['Channel Up', 'Channel', 'Channel Down', 'Wedge Up', 'Wedge', 'Wedge Down', 'Triangle Ascending', 'Triangle Descending'].map(n => [n, has(n)])),
  range('supportStatus', 'TL Support', statusOpts),
  range('resistanceStatus', 'TL Resistance', statusOpts),
  range('supportDist', 'Distance from Support', [['0% to 1% above', between(0, 1)], ['0% to 3% above', between(0, 3)], ['Below support', below(0)]]),
  range('green', 'Candle Color', [['Green', v => v === true], ['Red', v => v === false]]),
];
const pc = k => [k, perc];
const VIEWS = {
  Overview: [['sector', esc, 'Sector'], ['marketCap', big, 'Market Cap'], ['price', num, 'Price'], ['change', perc, 'Change'], ['volume', big, 'Volume']],
  Technical: [['price', num, 'Price'], ['change', perc, 'Change'], [...pc('sma20'), 'SMA20'], [...pc('sma50'), 'SMA50'], [...pc('sma100'), 'SMA100'], [...pc('sma200'), 'SMA200'], ['rsi', num, 'RSI'], [...pc('high52'), '52W High'], [...pc('low52'), '52W Low'], ['relVolume', num, 'Rel Vol']],
  Lines: [['price', num, 'Price'], ['change', perc, 'Change'], [...pc('supportDist'), 'From Support'], [...pc('resistanceDist'), 'From Resistance'], ['patterns', v => esc(v.join(', ') || '-'), 'Pattern'], ['candles', v => esc(v.join(', ') || '-'), 'Candle']],
  Financial: [['marketCap', big, 'Market Cap'], ['pe', num, 'P/E'], ['pb', num, 'P/B'], [...pc('roe'), 'ROE'], ['debtEq', num, 'Debt/Eq'], [...pc('divYield'), 'Dividend'], ['revenue', big, 'Revenue'], ['income', big, 'Net Income'], ['price', num, 'Price']],
  Performance: [['price', num, 'Price'], [...pc('perfWeek'), 'Week'], [...pc('perfMonth'), 'Month'], [...pc('perfYear'), 'Year'], ['avgVolume', big, 'Avg Volume'], ['turnover', big, 'Turnover']],
};
let rows = [], view = 'Overview', sortKey = 'symbol', dir = 1, page = 0, supportOnly = false, latest = '';
const MIN_TURNOVER = 1e6;
const KINDS = {rising: 'Rising line', horizontal: 'Horizontal', channel: 'Channel bottom', falling: 'Falling (check by eye)'};
const isOnSupport = r => r.onSupport && r.date === latest && r.turnover >= MIN_TURNOVER;
const SUPPORT_COLS = [['green', v => v ? '🟢' : '🔴', 'Candle'], ['onSupportHigh', v => v ? '<b class="up">High</b>' : 'Normal', 'Confidence'], ['onSupport', v => KINDS[v] || '-', 'Line'], ['onSupportDist', perc, 'From Line'], ['price', num, 'Price'], ['change', perc, 'Change'], ['turnover', big, 'Turnover']];
const $ = id => document.getElementById(id);

function selected() {
  const s = new URLSearchParams();
  FILTERS.forEach(f => { const v = $('f_' + f.key).value; if (v !== '') s.set(f.key, v); });
  if ($('search').value) s.set('q', $('search').value);
  s.set('view', view);
  if (supportOnly) s.set('onSupport', '1');
  return s;
}
function draw() {
  const q = $('search').value.trim().toLowerCase();
  const tests = FILTERS.map(f => [f, $('f_' + f.key).value]).filter(x => x[1] !== '')
    .map(([f, v]) => f.key === 'sector' ? r => r.sector === f.values[v] : r => f.opts[v][1](r[f.key]));
  const list = rows.filter(r => (!supportOnly || isOnSupport(r)) && tests.every(t => t(r)) && (!q || [r.symbol, r.name, r.nameHe, r.number].join(' ').toLowerCase().includes(q)));
  list.sort((a, b) => {
    const x = a[sortKey], y = b[sortKey];
    if (x == null || y == null) return (x == null) - (y == null);
    return (typeof x !== 'string' ? x - y : String(x).localeCompare(String(y))) * dir;
  });
  const pages = Math.max(1, Math.ceil(list.length / PAGE));
  page = Math.min(page, pages - 1);
  $('count').textContent = `${list.length} of ${rows.length} stocks`;
  $('page').textContent = `${page + 1} / ${pages}`;
  $('active').textContent = tests.length ? `(${tests.length} active)` : '';
  const cols = [['symbol', null, 'Ticker'], ['name', esc, 'Company'], ...(supportOnly ? SUPPORT_COLS : VIEWS[view])];
  $('onSupport').classList.toggle('on', supportOnly);
  $('supportNote').hidden = !supportOnly;
  $('tabs').hidden = supportOnly;
  $('head').innerHTML = '<tr>' + cols.map(c => `<th data-k="${c[0]}" class="${c[0] === 'symbol' || c[0] === 'name' ? 't' : ''}">${c[2]}</th>`).join('') + '</tr>';
  $('body').innerHTML = list.slice(page * PAGE, (page + 1) * PAGE).map(r => '<tr>' + cols.map(([k, f]) =>
    k === 'symbol' ? `<td class="t"><a href="stock.html?s=${encodeURIComponent(r.symbol)}">${esc(r.symbol)}</a></td>`
      : `<td class="${k === 'name' ? 't name' : ''}"${k === 'name' ? ` title="${esc(r.name)}"` : ''}>${f(r[k])}</td>`).join('') + '</tr>').join('');
  $('tabs').innerHTML = Object.keys(VIEWS).map(v => `<button class="${v === view ? 'on' : ''}">${v}</button>`).join('');
  history.replaceState(null, '', '?' + selected());
}
if (matchMedia('(max-width: 640px)').matches) $('filterBox').open = false;
fetch('data/screener.json', {cache: 'no-store'}).then(r => r.json()).then(d => {
  rows = d.rows;
  latest = rows.reduce((m, r) => r.date > m ? r.date : m, '');
  $('updated').textContent = `Updated ${d.updated} (Israel) · ${d.pricesAt ? `Prices as of ${d.pricesAt} · ` : ''}${d.source}` + (d.skipped ? ` · ${d.skipped} of ${d.total} listed stocks have no price history` : '');
  const sectors = [...new Set(rows.map(r => r.sector).filter(Boolean))].sort();
  const url = new URLSearchParams(location.search);
  $('filters').innerHTML = FILTERS.map(f => {
    if (f.key === 'sector') f.values = sectors;
    const names = f.key === 'sector' ? sectors : f.opts.map(o => o[0]);
    return `<label>${f.label}<select id="f_${f.key}"><option value="">Any</option>${names.map((n, i) => `<option value="${i}">${esc(n)}</option>`).join('')}</select></label>`;
  }).join('');
  FILTERS.forEach(f => { if (url.has(f.key)) $('f_' + f.key).value = url.get(f.key); $('f_' + f.key).onchange = () => { page = 0; draw(); }; });
  $('search').value = url.get('q') || '';
  if (VIEWS[url.get('view')]) view = url.get('view');
  if (url.has('onSupport')) { supportOnly = true; sortKey = 'onSupportHigh'; dir = -1; }
  draw();
}).catch(e => { $('updated').textContent = 'Could not load data: ' + e.message; });
$('search').oninput = () => { page = 0; draw(); };
$('onSupport').onclick = () => { supportOnly = !supportOnly; sortKey = supportOnly ? 'onSupportHigh' : 'symbol'; dir = supportOnly ? -1 : 1; page = 0; draw(); };
$('reset').onclick = () => { supportOnly = false; sortKey = 'symbol'; FILTERS.forEach(f => $('f_' + f.key).value = ''); $('search').value = ''; page = 0; draw(); };
$('prev').onclick = () => { page = Math.max(0, page - 1); draw(); };
$('next').onclick = () => { page++; draw(); };
$('tabs').onclick = e => { if (e.target.tagName === 'BUTTON') { view = e.target.textContent; draw(); } };
$('head').onclick = e => { const k = e.target.dataset.k; if (!k) return; dir = k === sortKey ? -dir : 1; sortKey = k; draw(); };
