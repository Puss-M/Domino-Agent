# Can the macro model beat a text classifier?

**Task, not vendor ranking.** Predict the sign of the snapshot's market-model
cumulative abnormal return for an event/asset pair over trading-day offsets
[0,+1], excluding flat labels as in Domino's original protocol. The four
chronological splits were already examined during development. This is a
retrospective comparison, not an untouched test or a comparison with a
commercial research terminal. A research-search product or consensus feed
does not produce the same probabilistic outputs on this release corpus.

## What the challengers see

Every method gets the same bundled release headline and summary, asset universe
and outcome definition. The classifiers additionally see their asset identity
and prior matured labels, not Domino's mechanism probabilities, labels for the
current release, editorial event type/direction, or the realized return.
Features are binary lowercase unigrams/bigrams, asset identity, and
asset-specific text interactions. The dictionary is fitted separately on
available training rows at each decision date. A historical label is eligible
only when its outcome window closed **strictly before** that day; releases on
the same day are scored as a group. An empty/one-class training set uses the
Beta(1,1) posterior mean.

* **Regularized logistic:** scikit-learn L2 LogisticRegression, C=1, lbfgs.
* **Calibrated logistic (secondary):** same predictions, plus Domino's existing
  Platt mapping fitted once to *out-of-time* predictions for development
  releases whose labels matured before the first scored test day. No in-sample
  fitted predictions, held-out labels or tuning grid enter calibration. Added
  after the first descriptive run to give the challenger calibration parity;
  not a separately preregistered experiment.
* **Multinomial naive Bayes:** additive smoothing alpha=1; deliberately simple
  and not assumed well-calibrated.
* **Matured asset base rate and neutral 0.5:** low-variance comparators that a
  more elaborate model can fail to beat.
* **Domino:** existing calibrated stack, not changed or retuned for this
  comparison. We score the probabilities exposed in its per-event replay,
  including the rounded base rate. Baseline methods use the implementations in
  the [scikit-learn linear-model](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression)
  and [naive Bayes](https://scikit-learn.org/stable/modules/naive_bayes.html#multinomial-naive-bayes) documentation.

## How we score it

Brier score is the mean squared error of the up probability; **lower is better**.
The primary **full** cohort contains all eligible non-flat asset/event labels.
If Domino abstains, score it at a neutral 0.5 for that comparison; this is an
explicit evaluation convention, not a probability the API originally returned.
The separate **common** cohort scores all competitors on exactly the pairs
covered by Domino. Neither cohort drops losses for a challenger.

The JSON contains each Brier score, Domino-minus-challenger delta and relative
skill (1 minus the ratio of Brier scores). Percentile intervals resample entire
events together, 1,000 draws with seed 7; they are descriptive, not
multiple-comparison-adjusted and do not resolve temporal dependence across
events. Datasets overlap: do not pool them as independent trials.

## Results on the previously seen splits

Full cohort, Brier (lower is better); intervals are for Domino minus calibrated logistic.

| Dataset | Events / pairs | Abstain | Domino | Cal. logit | Raw logit | Naive Bayes | Base rate | Neutral | Paired 95% interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| curated | 25 / 275 | 10 | 0.2381 | 0.2485 | 0.2775 | 0.4352 | 0.2437 | 0.2500 | [-0.0216, +0.0010] |
| fomc | 29 / 319 | 22 | 0.2545 | 0.2492 | 0.3520 | 0.4535 | 0.2504 | 0.2500 | [+0.0010, +0.0091] |
| fomc_surprise | 23 / 256 | 2 | 0.2525 | 0.2491 | 0.3882 | 0.5168 | 0.2552 | 0.2500 | [-0.0000, +0.0070] |
| extended | 46 / 509 | 19 | 0.2484 | 0.2496 | 0.2895 | 0.4373 | 0.2533 | 0.2500 | [-0.0051, +0.0027] |

Calibrating the challenger changes the story. On curated events, Domino scores 4.2% lower Brier than calibrated logistic, but the paired interval includes zero. On action-only FOMC it scores 2.1% worse, with the descriptive interval entirely above zero. The calibrated text baseline has a lower point estimate on both FOMC datasets, whereas Domino has the lower point estimate on curated and extended. These four scores do not establish general superiority.

## Availability gate

The default mode is **retrospective** and reports its source blockers alongside
the scores. To inspect the machine-readable field/source mapping without
running any model or opening prices:

```bash
python -m scripts.challenger_benchmark --policy-only
python -m scripts.challenger_benchmark --availability strict --out report.json
```

The second command currently exits **2**, prints the rejection as JSON on
stderr, and leaves any existing output or trace untouched. All four bundled
datasets lack verified price vintages. For FOMC-surprise the gate separately
identifies `brw` as a known **ex-post release-text feature**, not just a caveat
about adjusted labels. No events are dropped and no text is silently redacted
to manufacture a passing score. Policy v1 cannot certify a live input even
if someone changes a provider flag to "yes". Admitting a future dataset
requires a separate verified vintage contract for both input roles.

## Reproduce and inspect

From the repository root, use Python 3.12 for the reference environment:

```bash
python -m pip install -r requirements-benchmark.txt
python -m scripts.challenger_benchmark --out report.json --rows trace.jsonl
python -m pytest tests/test_challengers.py tests/test_maturity.py
```

[Aggregate output](results/headline_challengers.json) ·
[Per-decision trace (gzip JSONL)](results/headline_challengers.jsonl.gz).
The trace records model probabilities, label, outcome-window close, training
size and latest eligible training close. Rows with a null label are
still available for inspection but excluded from the Brier denominator.

**Data limitation:** this is *not* verified event-time text. The curated
summaries are editorial; action-only FOMC summaries use compiled statement
excerpts; the surprise-aware FOMC summary explicitly appends a subsequently
assembled daily Bu–Rogers–Wu surprise for a release marked 14:00. That last
input cannot be assumed available at 14:00. All price histories are adjusted,
not frozen historical vintages. Strict filtering of outcome labels solves
neither issue. The next credible external result needs newly frozen releases,
as-published text and prices, a pre-declared score and no model changes until
after scoring. No claim of live skill, investment returns, or superiority to
a proprietary service follows.
