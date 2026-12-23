const symbol = new URLSearchParams(location.search).get('s') || '';

function sma(bars, n) {
  let sum = 0;
  return bars.map((b, i) => { sum += b[4]; if (i >= n) sum -= bars[i - n][4]; return i >= n - 1 ? sum / n : null; });
}
function paint(d) {
  const c = document.getElementById('chart'), dpr = window.devicePixelRatio || 1;
  const W = c.clientWidth, H = c.clientHeight;
  c.width = W * dpr; c.height = H * dpr;
  const g = c.getContext('2d'); g.scale(dpr, dpr);
  const bars = d.bars, n = bars.length, right = 58, volH = 70, bottom = 18, top = 8;
  let lo = Math.min(...bars.map(b => b[3])), hi = Math.max(...bars.map(b => b[2]));
  const pad = (hi - lo) * 0.04 || 1; lo -= pad; hi += pad;
  const step = (W - right) / n, x = i => i * step + step / 2;
  const plot = H - volH - bottom - top, y = v => top + (hi - v) / (hi - lo) * plot;
  g.font = '11px Arial'; g.strokeStyle = '#eee'; g.fillStyle = '#666';
  for (let k = 0; k <= 5; k++) {
    const v = lo + (hi - lo) * k / 5;
    g.beginPath(); g.moveTo(0, y(v)); g.lineTo(W - right, y(v)); g.stroke();
    g.fillText(num(v, v > 100 ? 0 : 2), W - right + 4, y(v) + 4);
  }
  const maxV = Math.max(1, ...bars.map(b => b[5]));
  let month = '';
  bars.forEach((b, i) => {
    const up = b[4] >= b[1], color = up ? '#1a9b4b' : '#d33', w = Math.max(1, step * 0.7);
    g.fillStyle = g.strokeStyle = color; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x(i), y(b[2])); g.lineTo(x(i), y(b[3])); g.stroke();
    g.fillRect(x(i) - w / 2, y(Math.max(b[1], b[4])), w, Math.max(1, Math.abs(y(b[1]) - y(b[4]))));
    g.globalAlpha = .35; g.fillRect(x(i) - w / 2, H - bottom - b[5] / maxV * volH, w, b[5] / maxV * volH); g.globalAlpha = 1;
    const m = b[0].slice(0, 7);
    if (m !== month) { month = m; if (i > 3) { g.fillStyle = '#666'; g.fillText(m.slice(5) + '/' + m.slice(2, 4), x(i) - 12, H - 5); } }
  });
  g.save(); g.beginPath(); g.rect(0, 0, W - right, top + plot); g.clip();
  [[50, '#ff8f33'], [200, '#888']].forEach(([len, color]) => {
    g.strokeStyle = color; g.beginPath(); let started = false;
    sma(bars, len).forEach((v, i) => { if (v == null) return; started ? g.lineTo(x(i), y(v)) : g.moveTo(x(i), y(v)); started = true; });
    g.stroke();
  });
  [['support', '#0096dc'], ['resistance', '#b432c8']].forEach(([kind, color]) => {
    d.lines[kind].forEach(l => {
      const at = i => l.end - l.slope * (n - 1 - i);
      g.strokeStyle = color; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x(l.start), y(at(l.start))); g.lineTo(x(n - 1), y(at(n - 1))); g.stroke();
    });
  });
  g.restore();
}
fetch(`data/stocks/${fileName(symbol)}.json`, {cache: 'no-store'}).then(r => { if (!r.ok) throw new Error('not found'); return r.json(); }).then(d => {
  document.title = `${d.symbol} – ${d.name}`;
  document.getElementById('title').textContent = `${d.symbol} · ${d.name}`;
  document.getElementById('sub').textContent = `${d.sector || ''}  Last candle: ${d.date}`;
  document.getElementById('quote').innerHTML = `<b>${num(d.price)}</b><small>ILA</small>` +
    (d.change == null ? '' : `<span class="${d.change > 0 ? 'up' : d.change < 0 ? 'down' : ''}">${d.change > 0 ? '+' : ''}${num(d.change)}%</span>`);
  const stats = [['Price', num(d.price)], ['Change', perc(d.change)], ['Market Cap', big(d.marketCap)], ['Volume', big(d.volume)],
    ['Avg Volume', big(d.avgVolume)], ['Rel Volume', num(d.relVolume)], ['RSI (14)', num(d.rsi)], ['ATR (14)', num(d.atr)],
    ['SMA20', perc(d.sma20)], ['SMA50', perc(d.sma50)], ['SMA200', perc(d.sma200)], ['52W High', perc(d.high52)],
    ['52W Low', perc(d.low52)], ['Perf Week', perc(d.perfWeek)], ['Perf Month', perc(d.perfMonth)], ['Perf Year', perc(d.perfYear)],
    ['From Support', perc(d.supportDist)], ['From Resistance', perc(d.resistanceDist)],
    ['P/E', num(d.pe)], ['P/B', num(d.pb)], ['ROE', perc(d.roe)], ['Debt/Eq', num(d.debtEq)], ['Dividend', perc(d.divYield)],
    ['Revenue', big(d.revenue)], ['Net Income', big(d.income)],
    ['Pattern', esc(d.patterns.join(', ') || '-')], ['Candle', esc(d.candles.join(', ') || '-')]];
  document.getElementById('stats').innerHTML = stats.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join('');
  paint(d);
  window.onresize = () => paint(d);
}).catch(e => { document.getElementById('title').textContent = `No data for ${symbol} (${e.message})`; });
