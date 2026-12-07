"""Tests for pipeline/inflation.py (Phase 1 proposal: pure functions, not yet wired into outputs).
Index values below are SYNTHETIC toy numbers chosen to make the arithmetic easy to verify; they are not real CPI data."""
import math, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import inflation as inf


def test_factor_is_target_over_source():
    assert inf.adjustment_factor(150.0, 120.0) == 1.25


def test_dollars_convert_and_missing_stays_missing():
    out = inf.to_target_dollars(pd.Series([100.0, np.nan]), 1.25)
    assert out.iloc[0] == 125.0 and np.isnan(out.iloc[1])


def test_real_change_removes_general_inflation():
    # a value that merely keeps pace with prices (+25% when prices rose 25%) has zero real change
    assert abs(float(inf.real_pct_change(125.0, 100.0, 1.25))) < 1e-12
    # +50% nominal when prices rose 25% -> +20% real; matches ((1+nominal)/factor - 1)
    assert abs(float(inf.real_pct_change(150.0, 100.0, 1.25)) - 20.0) < 1e-9
    assert abs(float(inf.real_pct_change(150.0, 100.0, 1.25)) - ((1.5 / 1.25) - 1) * 100) < 1e-9


def test_real_change_vectorised_and_nonpositive_base_is_nan():
    new, old = pd.Series([150.0, 10.0, 5.0]), pd.Series([100.0, 0.0, np.nan])
    r = inf.real_pct_change(new, old, 1.25)
    assert abs(r.iloc[0] - 20.0) < 1e-9 and np.isnan(r.iloc[1]) and np.isnan(r.iloc[2])


def test_invalid_index_values_are_rejected_not_guessed():
    for bad in (0, -1, None, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            inf.adjustment_factor(bad, 100.0)
        with pytest.raises(ValueError):
            inf.adjustment_factor(100.0, bad)


def test_module_contains_no_embedded_price_index_values():
    """Index values must come from BLS at run time; the helper module may not hard-code any."""
    src = (Path(__file__).resolve().parents[1] / "pipeline" / "inflation.py").read_text()
    import re
    code = re.sub(r'""".*?"""', "", src, flags=re.S)
    assert not re.search(r"\b\d{3}\.\d{2,}\b", code)
