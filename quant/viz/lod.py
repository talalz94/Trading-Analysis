"""
FAST CANDLES FOR LONG WINDOWS -- a candle chart that stays smooth at any length.

plotly draws candlesticks as SVG, and past a few thousand of them every pan and zoom crawls: three
months of 5m candles is 26,000. `lod_candles(fig, max_candles)` keeps the figure's candle trace at
most `max_candles` long by merging neighbours -- the open of the first, the highest high, the
lowest low, the close of the last -- and stores every candle of the window once, in
`layout.meta["lod"]`. LOD_JS, which `quant.viz.open_in_browser` adds by itself whenever a figure
carries that meta, redraws the candles after every zoom or pan: the stretch on screen plus one more
of it on each side (so a pan never shows empty edges), merged only as far as needed. Zoom in far
enough and every single candle is back. It also fits the price axis to the candles on screen --
a fixed axis over two years of gold leaves a week a flat line -- unless you dragged the price axis
yourself.

A figure with at most `max_candles` candles is left exactly as it was.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

__all__ = ["lod_candles", "merge_candles", "LOD_JS"]


def merge_candles(t_ms, o, h, l, c, f: int):
    """Every `f` neighbouring candles as one, counted from the first: (times, open, high, low,
    close), the time and open of each group's first candle, the close of its last."""
    t_ms, o, h, l, c = (np.asarray(a) for a in (t_ms, o, h, l, c))
    n = len(t_ms)
    if f <= 1 or n == 0:
        return t_ms, o, h, l, c
    idx = np.arange(0, n, int(f))
    last = np.minimum(idx + int(f), n) - 1
    return (t_ms[idx], o[idx], np.maximum.reduceat(h, idx), np.minimum.reduceat(l, idx), c[last])


def _decimals(*arrays) -> int:
    """Enough decimals for 7 significant digits at the largest price (gold 3, EUR/USD 6, BTC 1)."""
    top = max(float(np.nanmax(np.abs(a))) for a in arrays)
    return max(0, 7 - int(math.ceil(math.log10(max(top, 1e-9)))))


def lod_candles(fig, max_candles: int = 4000):
    """Keep `fig`'s candle trace at most `max_candles` long, with every candle in layout.meta for
    LOD_JS (see the module). Returns `fig`; one with fewer candles is not touched."""
    k = next((i for i, d in enumerate(fig.data) if d.type == "candlestick"), None)
    if k is None or max_candles is None or max_candles <= 0:
        return fig
    tr = fig.data[k]
    n = 0 if tr.x is None else len(tr.x)
    if n <= int(max_candles):
        return fig
    x = pd.to_datetime(pd.Series(np.asarray(tr.x)), utc=True)
    t_ms = (x.astype("int64") // 1_000_000).to_numpy(np.int64)
    o, h, l, c = (np.asarray(getattr(tr, a), dtype=float) for a in ("open", "high", "low", "close"))
    f = int(math.ceil(n / int(max_candles)))
    mt, mo, mh, ml, mc = merge_candles(t_ms, o, h, l, c, f)
    tr.update(x=pd.to_datetime(mt, unit="ms", utc=True), open=mo, high=mh, low=ml, close=mc)
    dp = _decimals(o, h, l, c)
    meta = dict(fig.layout.meta) if isinstance(fig.layout.meta, dict) else {}
    meta["lod"] = dict(k=k, max=int(max_candles), t=t_ms.tolist(),
                       **{a: np.round(v, dp).tolist() for a, v in zip("ohlc", (o, h, l, c))})
    fig.update_layout(meta=meta)
    return fig


# The browser half. Reads gd.layout.meta.lod; inert on a figure without it. `busy` stops its own
# axis change (the price fit) from starting another redraw; a box zoom that sets the price axis
# keeps the price axis the user chose.
LOD_JS = r"""
(function () {
  var gd = document.querySelector('.plotly-graph-div');
  if (!gd || !gd.layout || !gd.layout.meta || !gd.layout.meta.lod || !window.Plotly) { return; }
  var L = gd.layout.meta.lod, T = L.t, O = L.o, H = L.h, W = L.l, C = L.c;
  var N = T.length, MAX = L.max, K = L.k, busy = false;
  function lower(v) { var a = 0, b = N; while (a < b) { var m = (a + b) >> 1; if (T[m] < v) { a = m + 1; } else { b = m; } } return a; }
  function ms(v) {
    if (typeof v === 'number') { return v; }
    var s = String(v).trim().replace(' ', 'T');
    if (!/([zZ]|[+\-]\d\d:?\d\d)$/.test(s)) { s += 'Z'; }
    return Date.parse(s);
  }
  function iso(v) { return new Date(v).toISOString().slice(0, 19).replace('T', ' '); }
  function draw(a, b) {
    // v0..v1 = the candles opening on screen; the one open at the left edge is on screen too
    var v0 = lower(a), v1 = lower(b);
    var span = Math.max(1, v1 - v0), f = Math.max(1, Math.ceil(span / MAX));
    var p0 = Math.max(0, v0 - span), p1 = Math.min(N, v1 + span);
    p0 = p0 - (p0 % f);
    var s0 = Math.max(0, v0 - 1), s1 = Math.max(s0 + 1, v1);
    var x = [], o = [], h = [], l = [], c = [], lo = Infinity, hi = -Infinity;
    for (var i = p0; i < p1; i += f) {
      var j = Math.min(p1, i + f), mh = -Infinity, ml = Infinity;
      for (var q = i; q < j; q++) {
        if (H[q] > mh) { mh = H[q]; }
        if (W[q] < ml) { ml = W[q]; }
        if (q >= s0 && q < s1) { if (H[q] > hi) { hi = H[q]; } if (W[q] < lo) { lo = W[q]; } }
      }
      x.push(iso(T[i])); o.push(O[i]); h.push(mh); l.push(ml); c.push(C[j - 1]);
    }
    return {x: x, o: o, h: h, l: l, c: c, lo: lo, hi: hi, f: f};
  }
  function update(ev) {
    if (busy) { return; }
    var keys = Object.keys(ev || {});
    var moved = keys.some(function (k) { return k.indexOf('xaxis') === 0; });
    var ownY = keys.some(function (k) { return k.indexOf('yaxis.range') === 0; });
    if (!moved) { return; }
    var r = gd._fullLayout.xaxis.range;
    var d = draw(ms(r[0]), ms(r[1]));
    busy = true;
    var done = function () { busy = false; };
    Promise.resolve(Plotly.restyle(gd, {x: [d.x], open: [d.o], high: [d.h], low: [d.l], close: [d.c]}, [K]))
      .then(function () {
        if (!ownY && isFinite(d.lo) && isFinite(d.hi)) {
          var pad = 0.04 * Math.max(d.hi - d.lo, 1e-9);
          return Plotly.relayout(gd, {'yaxis.range': [d.lo - pad, d.hi + pad]});
        }
      })
      .then(done, done);
  }
  gd.on('plotly_relayout', update);
  window.__quantLod = {draw: draw, update: update};
})();
"""
