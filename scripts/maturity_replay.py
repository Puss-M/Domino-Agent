"""Print a fixed three-release replay from the bundled snapshot; no API keys."""
from __future__ import annotations

import json

from backend.app.evaluation.backtest import BacktestEngine
from backend.app.schemas import BacktestConfig


def main() -> None:
    config = BacktestConfig(
        include_events=["cpi-2022-06-10", "fomc-2022-06-15", "cpi-2022-11-10"],
        assets=["TLT"], window_end=5, bootstrap_samples=20,
    )
    result = BacktestEngine(config=config).run()
    rows = []
    for event in result.events:
        prediction = event.predictions["TLT"]
        observed = event.realized["TLT"]
        rows.append({
            "release": event.event_id, "decision_day": event.date.isoformat(),
            "visible_nonflat_labels": prediction["base_rate_n"],
            "smoothed_base_rate": prediction["base_rate"],
            "label_known_after_close": observed["window_end"],
            "eventual_label": observed["direction"],
        })
    print(json.dumps({"asset": "TLT", "rows": rows, "fit_audit": result.fit_audit.model_dump(mode="json")}, indent=2))


if __name__ == "__main__":
    main()
