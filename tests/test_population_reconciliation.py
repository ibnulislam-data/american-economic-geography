"""Phase 1 correction: population components must cover the same window as total change and include the residual.

Before the fix, build_data.parse_popest summed components for 2021 onward only (omitting Census's April-June 2020
period) and dropped RESIDUAL, so natural + international + domestic did not add up to the total change shown beside
them. All data here are SYNTHETIC fixtures built so that the Census identity holds; they are never written to the
website or data/processed."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_data as b
from test_pipeline import popest_fixture


def test_components_cover_full_window_and_include_residual():
    p = b.parse_popest(popest_fixture()).set_index("fips")
    c1 = p.loc["01001"]          # C1: hand-checked from the fixture table
    assert (c1.natural, c1.intl_mig, c1.dom_mig, c1.residual) == (4, 6, 3, 0)
    assert c1.pop_latest - c1.pop_base == 13 == c1.natural + c1.intl_mig + c1.dom_mig + c1.residual
    assert p.loc["01003", "residual"] == 3 and p.loc["02016", "residual"] == 3   # residual is kept, 2020 period included


def test_components_reconcile_exactly_in_every_county():
    df = b.derive(b.parse_popest(popest_fixture()), None, None, None, None)
    assert (df.components_gap == 0).all()
    assert "residual_rate" in df and abs(df.set_index("fips").loc["02016", "residual_rate"] - 3 / 400 * 100) < 1e-12


def test_old_definition_would_not_reconcile():
    """Guards the bug: summing 2021+ only and omitting the residual leaves a gap, so the test above is meaningful."""
    raw = popest_fixture()
    old = sum(pd.to_numeric(raw[f"{p}{y}"]) for p in ("DOMESTICMIG", "INTERNATIONALMIG", "NATURALCHG") for y in (2021, 2022))
    new = b.parse_popest(raw)
    old_by_fips = pd.Series(old.values[1:], index=new.fips.values)          # drop state row, align to counties
    gap_old = (new.pop_latest - new.pop_base).values - old_by_fips.values
    assert (gap_old != 0).any()


def test_gap_is_reported_not_hidden_when_identity_fails():
    df = b.derive(b.parse_popest(popest_fixture(bump_pop2022=5)), None, None, None, None)
    assert df.set_index("fips").loc["01003", "components_gap"] == 5
    r = b.reconcile(df)
    assert (r["n_checked"], r["n_exact"], r["max_abs_gap"]) == (4, 3, 5.0) and r["n_within_1"] == 3


def test_missing_component_or_residual_column_fails_loudly():
    for col in ("RESIDUAL2020", "DOMESTICMIG2022"):
        with pytest.raises(ValueError) as e:
            b.parse_popest(popest_fixture(drop=(col,)))
        assert col in str(e.value)


def test_summary_carries_residual_and_reconciliation():
    pop = b.parse_popest(popest_fixture())
    df = b.derive(pop, None, None, None, None)
    S = b.summarize(df, {"windows": {"pop_years": [2020, 2022]}, "typology_thresholds": None})
    # hand-computed from the fixture table: C1 0, C2 2+1=3, C3 -1, C4 3  ->  5
    assert S["national"]["residual_total"] == float(df.residual.sum()) == 5.0
    assert sum(r["residual"] for r in S["regions"]) == 5.0
    assert S["reconciliation"]["n_exact"] == S["reconciliation"]["n_checked"] == 4
    for r in S["regions"]:   # components + residual sum to total change in every region
        assert abs((r["pop_latest"] - r["pop_base"]) - (r["dom_mig"] + r["intl_mig"] + r["natural"] + r["residual"])) < 1e-9
