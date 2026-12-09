"""Run fixed challengers vs existing Domino on all four previously seen splits."""
import argparse
import json
import sys
from pathlib import Path

import sklearn

from backend.app.evaluation.backtest import BacktestEngine
from backend.app.evaluation.challenger_policy import inspect_inputs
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
    parser.add_argument("--availability", choices=("retrospective", "strict"), default="retrospective",
                        help="strict refuses datasets without verified as-of evidence")
    parser.add_argument("--policy-only", action="store_true", help="inspect inputs without scoring")
    args = parser.parse_args()
    decisions = {dataset: inspect_inputs(dataset) for dataset in DATASETS}
    if args.availability == "strict" and any(not d["strict_allowed"] for d in decisions.values()):
        print(json.dumps({"error": "point_in_time_unverified", "datasets": decisions},
                         indent=2, sort_keys=True), file=sys.stderr)
        return 2
    if args.policy_only:
        print(json.dumps(decisions, indent=2, sort_keys=True))
        return 0
    report = {"protocol": "release-text-challengers-v1", "sklearn": sklearn.__version__,
              "availability": {"mode": args.availability, "datasets": decisions},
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
    raise SystemExit(main())
