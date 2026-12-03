"""quant/viz/lod.py -- fast candles for long windows. A figure with more candles than the cap draws
merged ones (open of the first, highest high, lowest low, close of the last) and keeps every candle
in layout.meta; one under the cap is left exactly as it was; open_in_browser adds the redraw script
only to a figure that carries the candles; and the script itself, run in node against a stand-in
chart, redraws the stretch on screen merged only as far as needed (every candle when few are on
screen), pads a stretch either side for panning, fits the price axis to the candles on screen
unless the user set it, ignores changes to the price axis alone, and never redraws twice at once."""
import json
import shutil
import subprocess

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from quant.viz.lod import LOD_JS, lod_candles, merge_candles


def _fig(n, meta=None):
    t = pd.date_range("2026-01-05", periods=n, freq="5min", tz="UTC")
    rng = np.random.default_rng(3)
    c = 4000 + np.cumsum(rng.normal(0, 1, n))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0, 1, n)
    l = np.minimum(o, c) - rng.uniform(0, 1, n)
    fig = go.Figure(go.Candlestick(x=t, open=o, high=h, low=l, close=c, name="price"))
    fig.add_scatter(x=[t[0], t[-1]], y=[4000, 4000], name="a level")
    if meta is not None:
        fig.update_layout(meta=meta)
    return fig, t, o, h, l, c


def test_merged_candles_take_the_first_open_the_extremes_and_the_last_close():
    t = np.arange(7)
    o = np.array([1., 2, 3, 4, 5, 6, 7])
    h = np.array([5., 9, 6, 7, 8, 4, 10])
    l = np.array([0., -1, 2, 1, 3, -5, 6])
    c = np.array([2., 3, 4, 5, 6, 7, 8])
    mt, mo, mh, ml, mc = merge_candles(t, o, h, l, c, 3)
    assert mt.tolist() == [0, 3, 6] and mo.tolist() == [1, 4, 7]
    assert mh.tolist() == [9, 8, 10] and ml.tolist() == [-1, -5, 6] and mc.tolist() == [4, 7, 8]
    assert [a.tolist() for a in merge_candles(t, o, h, l, c, 1)] == [a.tolist() for a in (t, o, h, l, c)]


def test_a_long_window_draws_merged_candles_and_keeps_every_candle_in_meta():
    fig, t, o, h, l, c = _fig(10_000, meta={"rewind": [1]})
    lod_candles(fig, 4000)                              # 10,000 / 4,000 -> every 3 merged
    tr = fig.data[0]
    assert len(tr.x) == 3334 <= 4000
    assert np.allclose(np.asarray(tr.high, float)[:2], [h[:3].max(), h[3:6].max()])
    assert np.allclose(np.asarray(tr.low, float)[:2], [l[:3].min(), l[3:6].min()])
    assert np.allclose(np.asarray(tr.open, float)[:2], [o[0], o[3]])
    assert np.allclose(np.asarray(tr.close, float)[:2], [c[2], c[5]])
    m = fig.layout.meta
    assert m["rewind"] == [1], "an existing meta key must survive"
    lod = m["lod"]
    assert lod["k"] == 0 and lod["max"] == 4000 and len(lod["t"]) == 10_000
    assert lod["t"][:2] == [int(x.value // 1_000_000) for x in t[:2]]
    assert np.allclose(lod["h"], h, atol=1e-3) and np.allclose(lod["c"], c, atol=1e-3)
    assert pd.to_datetime(tr.x[1], utc=True) == t[3]


def test_a_window_under_the_cap_is_left_exactly_as_it_was():
    fig, *_ = _fig(3000)
    before = fig.to_json()
    lod_candles(fig, 4000)
    assert fig.to_json() == before
    assert lod_candles(go.Figure(go.Scatter(x=[1, 2], y=[1, 2])), 1).to_json()   # no candles: fine


def test_the_browser_gets_the_redraw_script_only_with_the_candles(tmp_path):
    from quant.viz import open_in_browser
    short, *_ = _fig(500)
    p = open_in_browser(short, tmp_path / "short.html", show=False, extra_js="/*rewind*/")
    html = p.read_text(encoding="utf-8")
    assert "__quantLod" not in html and "/*rewind*/" in html
    long, *_ = _fig(9000)
    lod_candles(long, 4000)
    p = open_in_browser(long, tmp_path / "long.html", show=False, extra_js="/*rewind*/")
    html = p.read_text(encoding="utf-8")
    assert "__quantLod" in html and "/*rewind*/" in html


def test_plotly_js_is_written_once_per_folder_and_shared(tmp_path):
    import plotly
    from quant.viz import open_in_browser
    fig, *_ = _fig(200)
    bundle = tmp_path / f"plotly-{plotly.__version__}.min.js"
    a = open_in_browser(fig, tmp_path / "a.html", show=False)
    assert bundle.exists() and bundle.stat().st_size > 1_000_000
    stamp = bundle.stat().st_mtime_ns
    b = open_in_browser(fig, tmp_path / "b.html", show=False, extra_js="/*x*/")
    assert bundle.stat().st_mtime_ns == stamp, "written once, not per chart"
    for p in (a, b):
        html = p.read_text(encoding="utf-8")
        assert f'src="{bundle.name}"' in html and p.stat().st_size < 500_000
    assert b.read_text(encoding="utf-8").count("/*x*/") == 1
    c = open_in_browser(fig, tmp_path / "sub" / "c.html", show=False, plotlyjs="inline") \
        if (tmp_path / "sub").mkdir() is None else None
    assert c.stat().st_size > 1_000_000 and not list((tmp_path / "sub").glob("plotly-*.js"))
    with pytest.raises(ValueError, match="plotlyjs"):
        open_in_browser(fig, tmp_path / "d.html", show=False, plotlyjs="cdn")


HARNESS = r"""
const fs = require('fs');
const js = fs.readFileSync(process.argv[2], 'utf8');
const lod = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const cases = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
let handler = null; const calls = [];
const gd = {layout: {meta: {lod: lod}}, _fullLayout: {xaxis: {range: null}},
            on: (ev, f) => { if (ev === 'plotly_relayout') { handler = f; } }};
global.window = {};
global.document = {querySelector: () => gd};
global.Plotly = {
  restyle: (g, d, k) => { calls.push({what: 'restyle', d: d, k: k}); return Promise.resolve(); },
  relayout: (g, d) => { calls.push({what: 'relayout', d: d}); return Promise.resolve(); }};
window.Plotly = global.Plotly;
eval(js);
(async () => {
  const out = [];
  for (const cs of cases) {
    calls.length = 0;
    gd._fullLayout.xaxis.range = cs.range;
    for (let r = 0; r < (cs.repeat || 1); r++) { handler(cs.ev); }
    await new Promise(res => setTimeout(res, 0));
    await new Promise(res => setTimeout(res, 0));
    out.push(calls.slice());
  }
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_browser_script_redraws_what_is_on_screen(tmp_path):
    n, cap = 1000, 100
    fig, t, o, h, l, c = _fig(n)
    lod_candles(fig, cap)
    lod = fig.layout.meta["lod"]
    s = lambda i: t[i].strftime("%Y-%m-%d %H:%M:%S")
    X = {"xaxis.range[0]": 1, "xaxis.range[1]": 2}
    cases = [
        dict(range=[s(200), s(300)], ev=X),                       # 100 on screen: every candle
        dict(range=[s(0), s(n - 1)], ev={"xaxis.autorange": True}),   # all: merged by 10
        dict(range=[s(200), s(300)], ev=dict(X, **{"yaxis.range[0]": 1, "yaxis.range[1]": 2})),
        dict(range=[s(200), s(300)], ev={"yaxis.range[0]": 1}),   # the price axis alone: nothing
        dict(range=[s(200), s(300)], ev=X, repeat=3),             # never twice at once
    ]
    (tmp_path / "lod.js").write_text(LOD_JS, encoding="utf-8")
    (tmp_path / "lod.json").write_text(json.dumps(lod), encoding="utf-8")
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    (tmp_path / "harness.js").write_text(HARNESS, encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "harness.js"), str(tmp_path / "lod.js"),
                        str(tmp_path / "lod.json"), str(tmp_path / "cases.json")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    zoom, full, box, yonly, burst = json.loads(r.stdout)
    H, W = np.asarray(lod["h"]), np.asarray(lod["l"])

    # zoomed to 100 candles: the 100, plus 100 either side, one candle each, at their own times
    (rs, rl) = zoom
    d = rs["d"]
    assert rs["what"] == "restyle" and rs["k"] == [0]
    assert len(d["x"][0]) == 300 and d["x"][0][0] == s(100) and d["x"][0][-1] == s(399)
    assert np.allclose(d["high"][0], H[100:400]) and np.allclose(d["low"][0], W[100:400])
    # the price axis fits the candles on screen (the one open at the left edge included)
    lo, hi = W[199:300].min(), H[199:300].max()
    pad = 0.04 * (hi - lo)
    assert rl["what"] == "relayout" and np.allclose(rl["d"]["yaxis.range"], [lo - pad, hi + pad])

    # the whole window: 1,000 candles merged ten at a time
    d = full[0]["d"]
    assert len(d["x"][0]) == 100
    assert np.isclose(d["high"][0][0], H[:10].max()) and np.isclose(d["low"][0][-1], W[990:].min())

    assert [c_["what"] for c_ in box] == ["restyle"], "a box zoom keeps the price axis it set"
    assert yonly == []
    assert [c_["what"] for c_ in burst] == ["restyle", "relayout"]
