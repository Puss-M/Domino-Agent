"""Run fixed challengers vs existing Domino on all four previously seen splits."""
import argparse
import json
from pathlib import Path

import sklearn

from backend.app.evaluation.backtest import BacktestEngine
from backend.app.evaluation.challengers import calibrate_logit, compare, walk_forward
from backend.app.evaluation.dataset import DATASETS, load_events, split_by_date
from backend.app.schemas import BacktestConfig


def run(dataset):
    cfg = BacktestConfig(dataset=dataset, window_end=1)
    result = BacktestEngine(config=cfg).run()
    events = load_events(dataset=dataset)
    _, test = split_by_date(events, cfg.train_fraction)
    texts = {e.id: f"{e.headline}. {e.summary}" for e in events}
    rows = []
    for event in result.events:
        for asset, outcome in event.realized.items():
            p = event.predictions[asset]
            rows.append(dict(event_id=event.event_id, release_text=texts[event.event_id], asset=asset,
                             day=event.date.isoformat(), close=outcome["window_end"],
                             y={"up": 1, "down": 0}.get(outcome["direction"]),
                             domino=p["stacked_calibrated"], matured_base_rate=p["base_rate"]))
    test_ids = {e.id for e in test}
    scored = walk_forward(rows, {r["event_id"] for r in rows})
    audit = result.fit_audit
    calibration = calibrate_logit(scored, set(audit.fit_event_ids), audit.first_test_day.isoformat())
    heldout = [r for r in scored if r["event_id"] in test_ids]
    return {**compare(heldout), "logit_calibration": calibration}, heldout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--rows", type=Path, help="optional auditable JSONL of all test queries")
    args = parser.parse_args()
    report = {"protocol": "release-text-challengers-v1", "sklearn": sklearn.__version__,
              "bootstrap_samples": 1000, "seed": 7, "datasets": {}}
    detail = []
    for dataset in DATASETS:
        report["datasets"][dataset], rows = run(dataset)
        detail.extend({"dataset": dataset, **r} for r in rows)
    output = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    if args.rows:
        args.rows.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in detail),
                             encoding="utf-8")


if __name__ == "__main__":
    main()
