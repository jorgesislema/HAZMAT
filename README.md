# HAZMAT · SHIELD

**A budgeted, three-level content-moderation pipeline with a human-review queue and an auditable receipt.**

HAZMAT·SHIELD is a prototype that routes online text through a cheap deterministic classifier (Tier 0),
escalates low-confidence cases to a paid large language model (Tier 1), and sends high-severity cases to a
simulated human review queue (Tier 2). Every decision is written to an auditable receipt. The whole pipeline
runs under a hard budget and is fully reproducible from public datasets.

---

## ⚠️ Content warning

This project displays potentially harmful, toxic, or disturbing text **for research and moderation purposes only**.
Content is **hidden by default** in the demo; use the reveal button to show it. It is not intended for casual reading.

---

## What it does

A single comment is classified along three levels:

| Level | What runs | Cost | Output |
|---|---|---|---|
| **Tier 0** | Hard rules (self-harm, credible threat/extortion → Tier 2) + TF-IDF (1–2 grams) + Logistic Regression, threshold `0.85` | $0 | label + confidence |
| **Tier 1** | Lyber `qwen4-35b-a3b-abliterated`, called only on Tier-0 escalations | paid | JSON: `categoria`, `severidad` (1–5), `span` (literal), `clausula` |
| **Tier 2** | Human review (simulated by the QUEUE duel screen) | — | final decision |

Tier 0 decides confident cases for free. The rest are escalated to Tier 1, which labels them and assigns a
severity. Cases with severity ≥ 4 are escalated to the human queue; everything else is resolved automatically.

### Key numbers (test split, config `tier0_1_thr085`)

| Metric | Value |
|---|---|
| Rows processed | 23,395 |
| Eyes (human review) saved | 22,474 (96.1%) |
| Escalated to human | 921 (3.9%) |
| Cohen's kappa (pred vs gold) | 0.59 |
| Span-F1 (IoU, Tier 1) | 0.36 |
| Lyber cost | $0.12061 (per 1k rows: $0.0052) |

*Span-F1 is the mean IoU between the predicted span and the gold rationale spans, computed over **merged**
intervals (overlapping/duplicated gold spans are fused first), so it is bounded in [0, 1].*

Five configurations are evaluated and compared on the SHIELD screen (`tier0_thr070`, `tier0_thr085`,
`tier0_1_thr070`, `tier0_1_thr085`, `tier0_1_thr095`).

---

## Demo

There is no backend — the demo is static. To run it locally:

```bash
cd web
python -m http.server 8000 --bind 127.0.0.1
# open http://127.0.0.1:8000
```

The three screens:

- **QUEUE** — the human-review duel: two escalated cases, 15 s to pick which needs attention first.
  Text is masked until you reveal it.
- **SHIELD** — KPIs, the coverage-vs-risk frontier, **The Cliff** (the operating threshold with the lowest
  false-negative risk, `0.85`), and the per-configuration metrics table.
- **RECEIPT** — one row per decision with the predicted label, tier, severity, span, and the model's
  justifying clause. Toxic text is masked.

Screenshots of the three screens (captured with headless Chrome + Playwright):

| QUEUE | SHIELD | RECEIPT |
|---|---|---|
| ![QUEUE](demo/screens/queue.png) | ![SHIELD](demo/screens/shield.png) | ![RECEIPT](demo/screens/receipt.png) |

The label taxonomy, crosswalk, severity scale, and quality gates are documented in [`codebook.md`](codebook.md).

---

## Taxonomy and crosswalk

Six categories have gold labels. Each source is mapped to the canonical taxonomy:

| Source | Label rule | Categories |
|---|---|---|
| CivilComments (Jigsaw) | `civilcomments:*` (direct columns) | toxic, severe_toxic, threat, obscene, insult, identity_hate, sexual_explicit |
| HateXplain | `hatexplain:majority` (majority of 3 annotators) | hate, toxic (offensive), benign |
| SMS Spam | `sms:track` | spam, benign |
| Davidson | `davidson:class` | hate, toxic (offensive), benign |
| Toxic Spans (SemEval-2021 T5) | `toxic_spans:type` | toxic, benign |

An **ambiguous** bucket holds rows that map to more than one canonical label (2,565 rows).

### NOT EVALUATED

- `selfharm` and `extortion` are **synthetic demo-only cases** (24 rows). They are **excluded from all metrics**
  and reported as **NOT EVALUATED**. They exist to show the hard rules routing to human review, not to claim
  model performance on them.

---

## Data provenance and reproducibility

| Source | License | Reference |
|---|---|---|
| CivilComments | CC0 | Borkan et al., 2019 (Jigsaw) |
| HateXplain | MIT | Mathew et al., 2021 |
| Toxic Spans | see repo | Pavlopoulos et al., 2021 (SemEval-2021 Task 5) |
| Davidson | see repo | Davidson et al., 2017 |
| SMS Spam | public | Almeida et al., 2011 |

**Reproducible sample:** a deterministic 50,000-row CivilComments sample (seed `20261222`) plus a
reproducible supplement of 5,127 CivilComments rows with `sexual_explicit ≥ 0.5` (to meet the ≥150-per-category
gate). Deduplication (sha256 of normalized text) runs **before** the 80/20 split, so there are no duplicates
between train and test. Every file's SHA-256 is recorded in `data/datacard.json`.

**Quality gates:** ≥2,500 usable rows and ≥150 per category were required. 119,536 rows were used;
2,196 were excluded (marked, not deleted): 1,992 duplicate hash, 198 language mismatch, 5 out-of-range length,
1 rationale misaligned.

---

## Honesty and limitations

- The Tier-0 + Tier-1 automation resolves ~96% of test rows, but **1,572 positive gold rows are predicted
  `benign` by Tier 1** (a real false-negative signal). It concentrates in the `sexual` supplement (contextual
  gold from `sexual_explicit ≥ 0.5` on text that is not explicitly sexual) and in contextual `toxic` cases.
  The residual risk at the operating threshold is ~19% (see the frontier on the SHIELD screen).
- `severity` is **model output only** — it is never used as gold.
- Tier 2 is **simulated** by the queue; no human actually labeled these rows in this prototype.
- Budget: hard cap **$3.00**. Actual Lyber spend for the full Tier-1 run: **$0.181827**.
- `selfharm` / `extortion` are NOT EVALUATED (see above).

---

## Project layout

```
web/            static demo (index.html + web/data/*.json baked by P11)
demo/           demo screenshots (QUEUE / SHIELD / RECEIPT)
codebook.md     label taxonomy, crosswalk, severity scale, quality gates
prereg.yaml     pre-registration of the pipeline
data/           gold.db, results.db, datacard.json  (gitignored)
PROMPTS.md      the hackathon brief (gitignored)
```

## References

- Borkan, D., Dixon, L., Sorensen, J., Thain, N., & Vasserman, L. (2019). *Nuanced Metrics for Evaluating
  Unintended Bias with Real Data for Text Classification.* WWW 2019.
- Mathew, B., Saha, P., Yimam, S. M., Biemann, C., Goyal, P., & Mukherjee, A. (2021). *HateXplain: A Benchmark
  Dataset for Explainable Hate Speech Detection.* AAAI 2021.
- Pavlopoulos, J., Sorensen, J., Laugier, L., & Androutsopoulos, I. (2021). *SemEval-2021 Task 5: Toxic Spans
  Detection.* SemEval 2021.
- Davidson, T., Warmsley, D., Macy, M., & Weber, I. (2017). *Automated Hate Speech Detection and the Problem of
  Offensive Language.* ICWSM 2017.
- Almeida, T., Hidalgo, J. M. G., & Yamakami, A. (2011). *Contributions to the Study of SMS Spam Filtering.*
- Arditi, D. (2024). *[extortion/self-harm synthetic case design]*.
