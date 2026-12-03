"""experiments/prop_pathways.py (notebook 27): the routes table is the two studies' own numbers at
the risks they chose -- FLEX at home first in 2020-24, Audacity the best on a rented server -- the
instant accounts at the risk prop_instant.verdict chose, filtered by where the program may run and
cut to TOP; a bad setting is refused by name; and the notebook states no setting and defines no
function."""
import ast
import json
import pathlib
import re

import pandas as pd
import pytest

from experiments import prop_firm as PF
from experiments import prop_pathways as P

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
SAVED = all((PF.OUT / f).exists() for f in ("bots_programs.csv", "bots_verdict.csv", "instant.csv",
                                            "instant_bench.csv"))


def config(**over) -> dict:
    cfg = {}
    exec((NOTEBOOKS / "nb27_config.py").read_text(encoding="utf-8"), cfg)
    return dict({k: v for k, v in cfg.items() if k.isupper()}, **over)


def test_notebook_27_states_no_setting_and_defines_no_function():
    nb = json.loads((NOTEBOOKS / "27_prop_firm_pathways.ipynb").read_text(encoding="utf-8"))
    bad = []
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        bad += [l for l in src.splitlines() if re.match(r"\s*[A-Z][A-Z0-9_]*\s*=[^=]", l)]
        bad += [n.name for n in ast.walk(ast.parse(src))
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert not bad, bad


def test_the_config_has_exactly_the_settings_and_a_bad_one_is_refused_by_name():
    assert set(config()) == set(P.CONFIG_NAMES)
    for bad, says in ((dict(ERA="2021"), "ERA"), (dict(RUNS_ON="cloud"), "RUNS_ON"),
                      (dict(TOP=0), "TOP"), (dict(SHOW_INSTANT="yes"), "SHOW_INSTANT"),
                      (dict(SOMETHING=1), "unknown")):
        with pytest.raises(ValueError, match=says):
            P.settings(config(**bad))
    with pytest.raises(ValueError, match="missing"):
        P.settings({k: v for k, v in config().items() if k != "ERA"})


@pytest.mark.skipif(not SAVED, reason="needs the saved prop-firm runs")
def test_the_routes_are_the_studies_own_numbers_best_first():
    r = P.routes(config(ERA="2020-24", RUNS_ON=None, TOP=50, SHOW_INSTANT=True))
    flex, auda = r.loc["FundingPips 1-Step FLEX"], r.loc["Audacity Ability Challenge"]
    assert r.index[0] == "FundingPips 1-Step FLEX" and flex["place"] == "home"
    assert (flex["risk"], flex["passed %"], flex["months to pass"], flex["a month $"]) == \
        ("2.5 / 1.5", 93.6, 5.0, 605.0)
    assert flex["a month 2016-19"] == 59.0 and auda["a month $"] == 439.0
    assert r["a month $"].is_monotonic_decreasing
    goat = r.loc["GFT Instant GOAT"]
    assert (goat["kind"], goat["risk"], goat["a month $"], goat["lost in a year %"]) == \
        ("instant", "1.25", 252.0, 72.0)
    assert pd.isna(goat["passed %"])
    # the instant risks are the ones prop_instant's own verdict chose on 2006-15
    from experiments import prop_instant as I
    T = P.load()
    v = I.verdict(T["instant"], T["bench"])
    for prog, q in v["risk chosen %"].items():
        assert r.loc[prog, "risk"] == f"{float(q):g}", prog


@pytest.mark.skipif(not SAVED, reason="needs the saved prop-firm runs")
def test_the_filters_keep_what_they_say():
    home = P.routes(config(RUNS_ON="home", TOP=50))
    assert set(home["place"]) == {"home"} and "FundingPips 1-Step FLEX" in home.index
    assert {i for i in home.index if i.startswith("GFT")} == {"GFT Instant GOAT",
                                                              "GFT Instant Premium",
                                                              "GFT Instant HERO"}
    server = P.routes(config(RUNS_ON="server", TOP=50))
    assert "FundingPips 1-Step FLEX" not in server.index
    assert server.index[0] == "Audacity Ability Challenge"
    assert len(P.routes(config(TOP=3))) == 3
    assert not (P.routes(config(SHOW_INSTANT=False, TOP=50))["kind"] == "instant").any()
    quiet = P.routes(config(ERA="2016-19", TOP=50))
    assert quiet.loc["FundingPips 1-Step FLEX", "a month $"] == 59.0
    shown = P.pathways(config(TOP=2))
    assert list(shown.loc["FundingPips 1-Step FLEX", ["passed", "a month"]]) == ["94%", "$605"]
