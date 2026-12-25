const symbol = new URLSearchParams(location.search).get('s') || '';

function sma(bars, n) {
  let sum = 0;
  return bars.map((b, i) => { sum += b[4]; if (i >= n) sum -= bars[i - n][4]; return i >= n - 1 ? sum / n : null; });
}
const AXIS = 58, BOTTOM = 20, TOP = 8, VOLUME = 70, YEAR = 250, MIN_BARS = 10;

// גרף: גרירה מזיזה, גלגלת או שתי אצבעות מקרבות, גרירת ציר המחיר/התאריך מותחת, לחיצה כפולה מאפסת
function chart(d) {
  const c = document.getElementById('chart'), info = document.getElementById('info'), g = c.getContext('2d');
  const bars = d.bars, n = bars.length, averages = [[20, '#ffe14d'], [50, '#ff8f33'], [100, '#2fd6b5'], [200, '#ff9ec4']].map(([len, color]) => [sma(bars, len), color]);
  let from, to, manual = null, cursor = null, box;   // from..to: אינדקסים; manual: [נמוך, גבוה] או null = אוטומטי

  const show = count => { to = n + Math.max(1, Math.min(count, n) * 0.02); from = to - Math.min(count, n) * 1.02; manual = null; draw(); };
  const width = () => c.clientWidth - AXIS, height = () => c.clientHeight - BOTTOM;
  const plot = () => height() - VOLUME - TOP;
  function autoRange() {
    const seen = bars.slice(Math.max(0, Math.floor(from)), Math.max(1, Math.ceil(to)));
    const list = seen.length ? seen : bars.slice(-1);
    const lo = Math.min(...list.map(b => b[3])), hi = Math.max(...list.map(b => b[2])), pad = (hi - lo) * 0.04 || hi * 0.01;
    return [lo - pad, hi + pad];
  }
  function limit() {   // לא מאבדים את הגרף מחוץ למסך
    const span = Math.min(Math.max(to - from, MIN_BARS), n * 1.5);
    to = Math.min(Math.max(to, MIN_BARS / 2), n + span * 0.5);
    from = to - span;
    if (from > n - 3) { from = n - 3; to = from + span; }
  }
  function zoomX(factor, at) {   // at: האינדקס שנשאר במקום
    const span = Math.min(Math.max((to - from) * factor, MIN_BARS), n * 1.5), part = (at - from) / (to - from);
    from = at - span * part; to = from + span; limit(); draw();
  }
  function zoomY(factor, range) {
    const [lo, hi] = range || manual || autoRange(), mid = (lo + hi) / 2, half = (hi - lo) / 2 * factor;
    manual = [mid - half, mid + half]; draw();
  }
  function tag(text, x, y, w) {
    g.fillStyle = '#3a404c'; g.fillRect(x, y - 9, w, 18); g.fillStyle = '#fff'; g.fillText(text, x + 4, y + 4);
  }
  function draw() {
    const dpr = window.devicePixelRatio || 1, W = c.clientWidth, H = c.clientHeight, w = width(), h = height();
    c.width = W * dpr; c.height = H * dpr; g.scale(dpr, dpr); g.font = '11px Arial';
    const [lo, hi] = manual || autoRange(), step = w / (to - from), digits = hi - lo > 50 ? 0 : 2;
    const x = i => (i - from + 0.5) * step, y = v => TOP + (hi - v) / (hi - lo) * plot();
    box = {lo, hi, step};
    const first = Math.max(0, Math.floor(from) - 1), last = Math.min(n - 1, Math.ceil(to));
    for (let k = 0; k <= 5; k++) {
      const v = lo + (hi - lo) * k / 5;
      g.fillStyle = '#9aa0aa'; g.fillText(num(v, digits), w + 4, y(v) + 4);
    }
    const daily = to - from < 70; let labelled = -1e9;
    for (let i = Math.max(1, first); i <= last; i++) {
      const day = bars[i][0], text = daily ? day.slice(8) + '/' + day.slice(5, 7) : day.slice(5, 7) + '/' + day.slice(2, 4);
      if ((daily || day.slice(0, 7) !== bars[i - 1][0].slice(0, 7)) && x(i) - labelled > 48 && x(i) > 14 && x(i) < w - 14) {
        g.fillStyle = '#9aa0aa'; g.fillText(text, x(i) - 14, H - 6); labelled = x(i);
      }
    }
    g.save(); g.beginPath(); g.rect(0, 0, w, h); g.clip();
    let top = 1; for (let i = first; i <= last; i++) top = Math.max(top, bars[i][5]);
    const body = Math.max(1, step * 0.7);
    for (let i = first; i <= last; i++) {
      const b = bars[i];
      g.fillStyle = g.strokeStyle = b[4] >= b[1] ? '#26b765' : '#f04848'; g.lineWidth = 1;
      g.globalAlpha = .45; g.fillRect(x(i) - body / 2, h - b[5] / top * VOLUME, body, b[5] / top * VOLUME); g.globalAlpha = 1;
      g.beginPath(); g.moveTo(x(i), y(b[2])); g.lineTo(x(i), y(b[3])); g.stroke();
      g.fillRect(x(i) - body / 2, y(Math.max(b[1], b[4])), body, Math.max(1, Math.abs(y(b[1]) - y(b[4]))));
    }
    averages.forEach(([values, color]) => {
      g.strokeStyle = color; g.beginPath(); let started = false;
      for (let i = first; i <= last; i++) if (values[i] != null) { started ? g.lineTo(x(i), y(values[i])) : g.moveTo(x(i), y(values[i])); started = true; }
      g.stroke();
    });
    [['support', '#29b0ff'], ['resistance', '#d764ea']].forEach(([kind, color]) => d.lines[kind].forEach(l => {
      const at = i => l.end - l.slope * (n - 1 - i);
      g.strokeStyle = color; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x(l.start), y(at(l.start))); g.lineTo(x(n - 1), y(at(n - 1))); g.stroke();
    }));
    g.restore();
    g.font = 'bold 12px Arial'; g.fillStyle = '#e4e6ea';
    g.fillText(`${d.symbol}  ${d.date}${d.time ? ' ' + d.time : ''}`, 8, 18); g.font = '11px Arial';
    const i = cursor ? Math.min(n - 1, Math.max(0, Math.round(from + cursor.x / step - 0.5))) : n - 1, b = bars[i];
    if (cursor && cursor.x < w && cursor.y < h) {
      g.strokeStyle = '#8a909b'; g.lineWidth = 1; g.setLineDash([4, 3]);
      g.beginPath(); g.moveTo(x(i), 0); g.lineTo(x(i), h); g.moveTo(0, cursor.y); g.lineTo(w, cursor.y); g.stroke(); g.setLineDash([]);
      if (cursor.y <= TOP + plot()) tag(num(hi - (cursor.y - TOP) / plot() * (hi - lo), digits), w, cursor.y, AXIS);
      tag(b[0], Math.min(Math.max(0, x(i) - 34), w - 68), h + 10, 68);
    }
    const change = i ? (b[4] / bars[i - 1][4] - 1) * 100 : null;
    info.innerHTML = `<b>${b[0]}${i === n - 1 && d.time ? ' ' + d.time : ''}</b> O ${num(b[1])} H ${num(b[2])} L ${num(b[3])} C ${num(b[4])} ${perc(i === n - 1 && d.change != null ? d.change : change)} Vol ${big(b[5])}`;
  }

  const place = e => { const r = c.getBoundingClientRect(); return {x: e.clientX - r.left, y: e.clientY - r.top}; };
  const zone = p => p.x >= width() ? 'price' : p.y >= height() ? 'date' : 'plot';
  const CURSORS = {price: 'ns-resize', date: 'ew-resize', plot: 'crosshair'};
  const pointers = new Map(); let drag = null, pinch = null;
  c.onpointerdown = e => {
    const p = place(e); pointers.set(e.pointerId, p); c.setPointerCapture(e.pointerId);
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()], mid = (a.x + b.x) / 2;
      pinch = {gap: Math.max(20, Math.abs(a.x - b.x)), from, to, at: from + mid / box.step}; drag = null; return;
    }
    drag = {zone: zone(p), p, from, to, range: manual || [box.lo, box.hi]};
  };
  c.onpointermove = e => {
    const p = place(e); if (pointers.has(e.pointerId)) pointers.set(e.pointerId, p);
    cursor = p;
    if (pinch && pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      ({from, to} = pinch); zoomX(pinch.gap / Math.max(20, Math.abs(a.x - b.x)), pinch.at); return;
    }
    if (!drag) { c.style.cursor = CURSORS[zone(p)]; draw(); return; }
    const dx = p.x - drag.p.x, dy = p.y - drag.p.y;
    if (drag.zone === 'price') zoomY(Math.exp(dy / 150), drag.range);
    else if (drag.zone === 'date') { ({from, to} = drag); zoomX(Math.exp(-dx / 200), to); }
    else {
      const move = dx / width() * (drag.to - drag.from); from = drag.from - move; to = drag.to - move; limit();
      if (manual) { const v = dy / plot() * (drag.range[1] - drag.range[0]); manual = [drag.range[0] + v, drag.range[1] + v]; }
      c.style.cursor = 'grabbing'; draw();
    }
  };
  c.onpointerup = c.onpointercancel = e => { pointers.delete(e.pointerId); drag = null; if (pointers.size < 2) pinch = null; if (e.pointerType !== 'mouse') cursor = null; draw(); };
  c.onpointerleave = () => { if (!drag && !pinch) { cursor = null; draw(); } };
  c.ondblclick = e => { if (zone(place(e)) === 'price') { manual = null; draw(); } else show(YEAR); };
  c.addEventListener('wheel', e => {
    e.preventDefault();
    const p = place(e), factor = Math.exp(Math.max(-100, Math.min(100, e.deltaY)) / 500);
    if (zone(p) === 'price') zoomY(factor); else zoomX(factor, from + Math.min(p.x, width()) / box.step);
  }, {passive: false});
  // בטלפון: גלילה רגילה של הדף נשארת, חוץ מציר המחיר ומשתי אצבעות
  c.addEventListener('touchstart', e => { if (e.touches.length > 1 || zone(place(e.touches[0])) === 'price') e.preventDefault(); }, {passive: false});
  document.getElementById('tools').onclick = e => {
    const action = e.target.dataset.do; if (!action) return;
    if (action === 'in' || action === 'out') zoomX(action === 'in' ? 0.7 : 1.4, to);
    else show(+action);
  };
  window.onresize = draw;
  show(YEAR);
}
// בטלפון הקישור נפתח באפליקציה של TradingView אם היא מותקנת, אחרת באתר
function linkTradingView(symbol) {
  const a = document.getElementById('tv'), android = /Android/i.test(navigator.userAgent);
  const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  // האפליקציה באייפון פותחת את /symbols/ אבל לא את /chart/?symbol= (apple-app-site-association שלהם)
  const path = android || ios ? `www.tradingview.com/symbols/TASE-${encodeURIComponent(symbol)}/`
    : 'www.tradingview.com/chart/?symbol=' + encodeURIComponent('TASE:' + symbol);
  const web = 'https://' + path;
  a.href = android
    ? `intent://${path}#Intent;scheme=https;package=com.tradingview.tradingviewapp;S.browser_fallback_url=${encodeURIComponent(web)};end`
    : web;
  if (android || ios) a.removeAttribute('target');   // קישור בלשונית חדשה עלול להישאר בדפדפן
}
fetch(`data/stocks/${fileName(symbol)}.json`, {cache: 'no-store'}).then(r => { if (!r.ok) throw new Error('not found'); return r.json(); }).then(d => {
  document.title = `${d.symbol} – ${d.name}`;
  linkTradingView(d.symbol);
  document.getElementById('title').textContent = `${d.symbol} · ${d.name}`;
  document.getElementById('sub').textContent = [d.sector, `Last candle: ${d.date}${d.time ? ' ' + d.time : ''}`].filter(Boolean).join(' · ') + (d.unreliable ? ' · ⚠ Price history does not match the official close, so lines and averages may be wrong' : '');
  document.getElementById('quote').innerHTML = `<b>${num(d.price)}</b><small>ILA</small>` +
    (d.change == null ? '' : `<span class="${d.change > 0 ? 'up' : d.change < 0 ? 'down' : ''}">${d.change > 0 ? '+' : ''}${num(d.change)}%</span>`);
  const stats = [['Price', num(d.price)], ['Change', perc(d.change)], ['Market Cap', big(d.marketCap)], ['Volume', big(d.volume)],
    ['Avg Volume', big(d.avgVolume)], ['Rel Volume', num(d.relVolume)], ['RSI (14)', num(d.rsi)], ['ATR (14)', num(d.atr)],
    ['SMA20', perc(d.sma20)], ['SMA50', perc(d.sma50)], ['SMA100', perc(d.sma100)], ['SMA200', perc(d.sma200)], ['52W High', perc(d.high52)],
    ['52W Low', perc(d.low52)], ['Perf Week', perc(d.perfWeek)], ['Perf Month', perc(d.perfMonth)], ['Perf Year', perc(d.perfYear)],
    ['From Support', perc(d.supportDist)], ['From Resistance', perc(d.resistanceDist)],
    ['P/E', num(d.pe)], ['P/B', num(d.pb)], ['ROE', perc(d.roe)], ['Debt/Eq', num(d.debtEq)], ['Dividend', perc(d.divYield)],
    ['Revenue', big(d.revenue)], ['Net Income', big(d.income)],
    ['Pattern', esc(d.patterns.join(', ') || '-')], ['Candle', esc(d.candles.join(', ') || '-')]];
  document.getElementById('stats').innerHTML = stats.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join('');
  chart(d);
}).catch(e => { document.getElementById('title').textContent = `No data for ${symbol} (${e.message})`; });
