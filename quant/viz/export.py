"""
Chart export / display helpers.

These live here (not in notebooks) so a research notebook stays a sequence of declarations:
data -> indicators -> rules -> run -> view, with no helper definitions cluttering the narrative.
"""
from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import Optional, Union

import pandas as pd

from ..indicators import add_heikin_ashi


def heikin_ashi_candles(df: pd.DataFrame, *, prefix: str = "ha") -> pd.DataFrame:
    """Return a frame whose OHLC columns ARE the Heikin Ashi values (real OHLC kept as `real_*`).

    Feed this to `ResearchChart.add_candle_alt(...)` to get the on-plot Real/Heikin-Ashi toggle.
    """
    out = add_heikin_ashi(df, prefix=prefix)
    return out.rename(columns={
        "open": "real_open", "high": "real_high", "low": "real_low", "close": "real_close",
        f"{prefix}_open": "open", f"{prefix}_high": "high",
        f"{prefix}_low": "low", f"{prefix}_close": "close",
    })


def plotlyjs_bundle(folder: Union[str, Path]) -> str:
    """plotly.js as a file of its own in `folder`, written once and named by plotly's version (a
    newer plotly never reads an older bundle). Returns the name a chart's <script src> uses."""
    import plotly
    from plotly.offline import get_plotlyjs
    name = f"plotly-{plotly.__version__}.min.js"
    path = Path(folder) / name
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(get_plotlyjs(), encoding="utf-8")
        tmp.replace(path)                     # whole or not at all: a chart never reads half a file
    return name


def open_in_browser(fig, filename: Union[str, Path] = "chart.html", *, show: bool = True,
                    extra_js: Optional[str] = None, plotlyjs: str = "shared") -> Path:
    """Write `fig` to an HTML file and open it in a new browser tab.

    Reliable across notebook front-ends whose inline renderer won't draw candlestick traces.
    `extra_js` (e.g. `quant.viz.CROSSHAIR_JS`) is injected as a <script> after the plot — used to
    add a full-height cursor crosshair spanning all subplot panes. A figure with fast candles
    (quant.viz.lod) gets their script by itself. Returns the path.

    plotly.js itself (4.6 MB) is SHARED: written once beside the chart and read by every chart in
    that folder (`plotlyjs_bundle`). Inlined, each chart wrote it again -- and on this PC every
    write of a file that size costs ~4 s (the antivirus reads it), so a 20-day chart took 21 s to
    open after a 16 s build (3 Dec 2026). plotlyjs="inline" keeps the old self-contained file, for
    a chart that has to travel without its folder. The page is written once, script included.
    """
    import plotly.io as pio
    out = Path(filename).resolve()
    inline = plotlyjs == "inline"
    if not inline and plotlyjs != "shared":
        raise ValueError(f"plotlyjs: 'shared' or 'inline', got {plotlyjs!r}")
    src = True if inline else plotlyjs_bundle(out.parent)
    html = pio.to_html(fig, include_plotlyjs=src, full_html=True)
    meta = getattr(fig.layout, "meta", None)
    if isinstance(meta, dict) and "lod" in meta:
        # fast candles (quant.viz.lod): the figure carries every candle, this script redraws them
        from .lod import LOD_JS
        extra_js = LOD_JS + "\n" + (extra_js or "")
    if extra_js:
        html = html.replace("</body>", f"<script>{extra_js}</script></body>", 1)
    out.write_text(html, encoding="utf-8")
    if show:
        webbrowser.open(out.as_uri())
    return out
