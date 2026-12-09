import pytest

from backend.app.evaluation.challengers import calibrate_logit, compare, predict, walk_forward


def case(event, d, end, y, domino=.5):
    return dict(event_id=event, day=f"2022-01-{d:02d}", close=f"2022-01-{end:02d}",
                release_text="policy rates rise" if d%2 else "prices rise",
                asset="TLT", y=y, domino=domino, matured_base_rate=.5)


def test_maturity_and_same_day_invariance():
    rows = [case("old",1,2,0), case("same_close",2,5,1), case("open",3,8,1),
            case("target",5,6,1), case("second",5,6,0), case("later",9,10,0)]
    scored = walk_forward(rows, {"target","second","later"})
    assert [r["n_train"] for r in scored] == [1,1,5]
    assert scored[0]["headline_logit"] == scored[1]["headline_nb"] == pytest.approx(1/3)
    contaminated = [r if r["event_id"]=="old" else {**r, "y":1-r["y"]} for r in rows]
    assert walk_forward(contaminated, {"target"})[0]["headline_logit"] == scored[0]["headline_logit"]
    assert all(r["latest_training_close"] < r["day"] for r in scored)


def test_two_class_fit_and_independence_from_domino_and_query_labels():
    training = [case("a",1,1,0), case("b",2,2,1)]
    query = case("target",4,5,0,.01)
    assert predict([], [query]) == [(.5,.5)]
    a = predict(training, [query])
    assert a == predict(training, [{**query, "y":1, "domino":.99, "matured_base_rate":.99}])
    assert all(0 < p < 1 for p in a[0])


def test_compare_uses_same_pairs_and_prices_abstentions():
    rows = [case("a",1,2,1,1.), case("b",2,3,0,None), case("flat",3,4,None,.1)]
    stats = compare([{**r,"neutral":.5,"headline_nb":.5,"headline_logit":.5,"calibrated_logit":.5} for r in rows])
    assert stats["eligible_pairs"] == 2 and stats["abstentions"] == 1
    common, full = stats["cohorts"]["common_covered"], stats["cohorts"]["all_neutral_abstention"]
    assert common["n_pairs"] == 1 and common["scores"]["domino"] == 0
    assert full["n_pairs"] == 2 and full["scores"]["domino"] == .125
    assert full["paired_vs_domino"]["headline_logit"]["skill"] == .5
    assert full["paired_vs_domino"]["headline_nb"]["ci95_event_bootstrap"] is None

def test_calibration_excludes_holdout_and_same_close():
    scored = [{**case("eligible", 1, 2, 1), "headline_logit":.4},
              {**case("cross", 2, 5, 0), "headline_logit":.1},
              {**case("test", 5, 6, 1), "headline_logit":.9}]
    audit = calibrate_logit(scored, {"eligible", "cross"}, "2022-01-05")
    assert audit == {"a":1., "b":0., "mature_fit_pairs":1}
    assert scored[-1]["calibrated_logit"] == .9
