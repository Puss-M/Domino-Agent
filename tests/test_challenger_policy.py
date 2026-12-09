import json
import sys

import pytest

from backend.app.evaluation.challenger_policy import inspect_inputs
from backend.app.evaluation.dataset import DATASETS
from backend.app.evaluation.temporal import load_point_in_time
from scripts import challenger_benchmark


def test_all_archived_datasets_are_retrospective():
    for dataset in DATASETS:
        decision = inspect_inputs(dataset)
        assert decision["strict_allowed"] is False
        assert any(b["role"] == "market_labels" and b["source"] == "yahoo" for b in decision["blockers"])
        ex_post = [b["source"] for b in decision["blockers"] if b["reason"] == "known_ex_post"]
        assert ex_post == (["brw"] if dataset == "fomc_surprise" else [])


def test_unknown_provenance_fails_closed():
    manifest = load_point_in_time()
    manifest["challenger_policy"]["inputs"]["curated"]["release_text"] = []
    with pytest.raises(ValueError, match="missing provenance"):
        inspect_inputs("curated", manifest)
    with pytest.raises(ValueError, match="no supported"):
        inspect_inputs("unregistered", manifest)


def test_strict_preflight_preserves_existing_files(tmp_path, monkeypatch, capsys):
    report = tmp_path / "report.json"
    rows = tmp_path / "rows.jsonl"
    report.write_text("existing")
    monkeypatch.setattr(sys, "argv", ["benchmark", "--availability", "strict", "--out", str(report),
                                     "--rows", str(rows)])
    monkeypatch.setattr(challenger_benchmark, "run", lambda _: pytest.fail("unexpected scoring"))
    assert challenger_benchmark.main() == 2
    error = json.loads(capsys.readouterr().err)
    assert error["error"] == "point_in_time_unverified"
    assert report.read_text() == "existing" and not rows.exists()
