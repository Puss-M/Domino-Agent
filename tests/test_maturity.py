"""Regression: two nearby releases cannot see each other's future closes."""
import pytest

from backend.app.evaluation.backtest import BacktestEngine
from backend.app.schemas import BacktestConfig


@pytest.mark.parametrize("horizon, close", [(3, "2022-06-15"), (5, "2022-06-17")])
def test_june_cpi_window_is_not_visible_at_fomc(horizon, close):
    ids = ["cpi-2022-06-10", "fomc-2022-06-15", "cpi-2022-11-10"]
    config = BacktestConfig(
        include_events=ids, assets=["TLT"], window_end=horizon, bootstrap_samples=20,
    )
    result = BacktestEngine(config=config).run()
    cpi, fomc, november = result.events
    assert [e.event_id for e in result.events] == ids
    assert cpi.realized["TLT"]["window_end"] == close
    assert close >= fomc.date.isoformat()
    assert cpi.realized["TLT"]["direction"] in {"up", "down"}
    assert fomc.predictions["TLT"]["base_rate"] == 0.5
    assert fomc.predictions["TLT"]["base_rate_n"] == 0
    previous = [e.realized["TLT"]["direction"] for e in (cpi, fomc)]
    n = sum(d != "flat" for d in previous)
    assert november.predictions["TLT"]["base_rate_n"] == n
    assert november.predictions["TLT"]["base_rate"] == round((1 + previous.count("up")) / (2 + n), 4)
    assert result.fit_audit.first_test_day == fomc.date
    assert result.fit_audit.purged_event_ids == [cpi.event_id]
    assert result.fit_audit.fit_event_ids == []
