const num = (v, d = 2) => v == null ? '-' : v.toLocaleString('en-US', {minimumFractionDigits: d, maximumFractionDigits: d});
const big = v => v == null ? '-' : v < 0 ? '-' + big(-v) : v >= 1e9 ? num(v / 1e9) + 'B' : v >= 1e6 ? num(v / 1e6) + 'M' : v >= 1e3 ? num(v / 1e3) + 'K' : num(v, 0);
const perc = v => v == null ? '-' : `<span class="${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${num(v)}%</span>`;
const esc = s => String(s ?? '-').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fileName = s => s.replace(/[^A-Za-z0-9.\-]/g, '_');
