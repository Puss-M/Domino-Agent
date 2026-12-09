"""Independent, strictly matured release-text probabilistic challengers."""
from __future__ import annotations

import re
from collections import Counter

from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB

from .metrics import apply_platt, fit_platt, paired_bootstrap_difference

BASELINES = ("headline_logit", "calibrated_logit", "headline_nb", "matured_base_rate", "neutral")
TOKEN = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+", re.UNICODE)


def features(release_text, asset):
    """No gold annotations, Domino probabilities, outcomes, or generated explanations."""
    words = TOKEN.findall(release_text.lower())
    terms = set(words) | {f"{a}~{b}" for a, b in zip(words, words[1:])}
    return {f"asset={asset}": 1, **{f"w={t}": 1 for t in terms},
            **{f"{asset}:w={t}": 1 for t in terms}}


def predict(training, queries):
    """Fit vocabulary only on visible labels; Beta(1,1) cold-start for one class."""
    counts = Counter(r["y"] for r in training)
    if len(counts) < 2:
        p = (counts[1] + 1) / (len(training) + 2)
        return [(p, p)] * len(queries)
    vec = DictVectorizer()
    x = vec.fit_transform([features(r["release_text"], r["asset"]) for r in training])
    q = vec.transform([features(r["release_text"], r["asset"]) for r in queries])
    y = [r["y"] for r in training]
    logit = LogisticRegression(C=1.0, solver="lbfgs", random_state=7, max_iter=500)
    nb = MultinomialNB(alpha=1.0)
    return list(zip(logit.fit(x, y).predict_proba(q)[:, 1].tolist(),
                    nb.fit(x, y).predict_proba(q)[:, 1].tolist(), strict=True))


def walk_forward(rows, test_ids):
    """Group equal decision dates; previous holdout labels can enter only after maturity."""
    scored = []
    for day in sorted({r["day"] for r in rows if r["event_id"] in test_ids}):
        training = [r for r in rows if r["day"] < day and r["close"] < day and r["y"] is not None]
        queries = [r for r in rows if r["day"] == day and r["event_id"] in test_ids]
        for row, (logit, nb) in zip(queries, predict(training, queries), strict=True):
            scored.append({**row, "headline_logit": logit, "headline_nb": nb,
                           "n_train": len(training),
                           "latest_training_close": max((r["close"] for r in training), default=None)})
    return scored


def calibrate_logit(scored, fit_ids, first_test_day):
    """Single frozen mapping on out-of-time development predictions only."""
    train = [{**r, "p_up": r["headline_logit"]} for r in scored
             if r["event_id"] in fit_ids and r["close"] < first_test_day and r["y"] in (0, 1)]
    params = fit_platt(train)
    for row in scored:
        row["calibrated_logit"] = apply_platt(row["headline_logit"], params)
        row["neutral"] = .5
    return {"a": params[0], "b": params[1], "mature_fit_pairs": len(train)}


def compare(rows, samples=1000):
    eligible = [r for r in rows if r["y"] in (0, 1)]
    common = [r for r in eligible if r["domino"] is not None]
    results = {}
    for name, cohort in (("common_covered", common), ("all_neutral_abstention", eligible)):
        if not cohort:
            results[name] = {"n_pairs": 0, "n_events": 0, "scores": {}, "paired_vs_domino": {}}
            continue
        models = ("domino", *BASELINES)
        series = {
            model: [{**r, "p_up": r[model] if r[model] is not None else 0.5} for r in cohort]
            for model in models
        }
        scores = {
            model: sum((r["p_up"] - r["y"])**2 for r in scored) / len(scored)
            for model, scored in series.items()
        }
        diffs = {}
        for baseline in BASELINES:
            stats = paired_bootstrap_difference(series["domino"], series[baseline], samples=samples)
            # The helper suppresses estimates for <10 pairs. Keep the descriptive
            # point estimate, with no CI, but never silently substitute another cohort.
            diffs[baseline] = {
                "delta_brier": round(scores["domino"] - scores[baseline], 6),
                "ci95_event_bootstrap": stats["ci"],
                "skill": round(1 - scores["domino"] / scores[baseline], 6) if scores[baseline] else None,
            }
        results[name] = {"n_pairs": len(cohort), "n_events": len({r["event_id"] for r in cohort}),
                         "scores": {k: round(v, 6) for k, v in scores.items()}, "paired_vs_domino": diffs}
    return {"eligible_pairs": len(eligible), "abstentions": len(eligible)-len(common),
            "cohorts": results}
