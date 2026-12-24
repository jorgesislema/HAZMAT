# HAZMAT · SHIELD

**A budgeted, three-level content-moderation pipeline with a human-review queue and an auditable receipt.**

HAZMAT·SHIELD is a prototype that routes online text through a cheap deterministic classifier (Tier 0),
escalates low-confidence cases to a paid large language model (Tier 1), and sends high-severity cases to a
simulated human review queue (Tier 2). Every decision is written to an auditable receipt. The whole pipeline
runs under a hard budget. The demo and baked metrics are reproducible from public datasets via the documented
pipeline (see **Data provenance**); the pipeline scripts themselves were kept out of this repo per the
hackathon's gitignore rules (`scratch/`), so a clone runs the demo and inspects the baked outputs but does
not regenerate `gold.db`/`results.db`.

---

## ⚠️ Content warning

This project displays potentially harmful, toxic, or disturbing text **for research and moderation purposes only**.
Content is **visually masked (blur) by default** in the demo; use the reveal button to show it. The masking is
visual only — the static demo JSON served to the browser contains the underlying text. It is not intended for casual reading.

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
| Lyber cost (config) | $0.12624 (per 1k rows: $0.0054) |

*Definitions.* Span-F1 is the mean IoU between the predicted span and the gold rationale spans, computed over
**merged** intervals (overlapping/duplicated gold spans are fused first), so it is bounded in [0, 1]. It is
computed only on rows resolved by Tier 1 that emit a span and have a parseable gold span (`n=3,265` at
threshold 0.85, out of 5,134 test rows with a gold span). Cohen's kappa is computed over **auto-decided rows
only** (human-escalated rows excluded). Per-configuration cost includes **all** Tier-1 calls simulated at
that threshold, including calls whose severity ≥ 4 escalates to a human. Frontier **risk is the false-negative
rate only**: positives resolved with a non-positive label ÷ all positives (positives escalated to humans are
not counted as risk); at 0.85 it is **12.5%**.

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

The screens:

- **QUEUE** — a review table over a stratified sample of test decisions (`web/data/review.json`):
  select rows, filter by category/severity/level/source/state (plus “model doubted” and “disagrees with
  gold”), sort, and export the selection as CSV/JSON. Model phrases are highlighted yellow and human
  (gold) phrases green — overlap means a hit. Text is masked until revealed; opening a row shows a side
  panel with the full highlighted text, clause, per-level outputs, cost and time. Selection and states
  persist in the browser (`localStorage`); there is no backend. The side panel offers direct decisions
  (confirm block / false positive / escalate, keyboard 1–3) and an optional moderator-wellbeing mode
  that masks profanity everywhere (table and panel) and shows a break timer.
- **SHIELD** — business-first KPIs (moderation hours saved ≈187 h under stated assumptions; plain-language
  labels with technical tooltips for kappa/Span-F1), the coverage-vs-risk frontier, **The Cliff** as an
  interactive safety-threshold slider (live cost, coverage and false negatives; optimum ≈0.85), and the
  per-configuration metrics table.
- **RECEIPT** — one row per decision with the predicted label, tier, severity, span, and the model's
  justifying clause. Toxic text is masked. Includes a downloadable audit certificate (JSON / print-PDF)
  with a visible SHA-256 fingerprint of the metrics payload.
- **TRY (PRUEBA)** — upload your own CSV/TSV/Parquet file (max 20 MB / 5,000 rows) to test the pipeline:
  it is read locally in the browser (“Your data never leaves your device”), with a progress bar, a column
  picker (text / optional label / optional ID), an automatic quality report (duplicates, length, nulls,
  language — nothing silently dropped), Tier-0 classification in-browser (reduced exported model), and
  optional Tier-1 via a local helper (`python helper.py` → `127.0.0.1:8765`; the Lyber key stays in
  `.env`, never in the browser, and spend is budget-capped). With labels it shows per-category accuracy,
  a confusion matrix and coverage; results land in the QUEUE table. A downloadable
  `web/ejemplo_prueba.csv` (60 synthetic rows, ES/EN) is included, plus three more synthetic demo sets (`ejemplo_videojuego.csv` 120 rows, `ejemplo_restaurante.csv` 100, `ejemplo_comunidad.csv` 150; generated by `scripts/make_demo_datasets.py`, fixed seed; they never enter the official metrics), plus one-click examples
  (benign e-commerce, subtle hate, critical threat), a live 3-step cascade (rules $0 → LLM → result),
  a PII-anonymization toggle before Tier 1, and footer privacy / data-deletion windows
  (zero-retention, GDPR/LOPDP/Meta alignment, one-click local purge) — the demo stores no user data.

Screenshots of the three screens (captured with headless Chrome + Playwright):

| QUEUE | SHIELD | RECEIPT |
|---|---|---|
| ![QUEUE](demo/screens/queue.png) | ![SHIELD](demo/screens/shield.png) | ![RECEIPT](demo/screens/receipt.png) |

TRY screen (upload your own file, progress bar, quality report):

![TRY](demo/screens/try.png)

Appeal file (“Ban-with-Proof”) modal:

![Appeal file](demo/screens/expediente.png)

The REPORT screen builds a print-ready A4 client report (cover, executive summary, methodology,
category results, error analysis, charts, users, ban files, limits, annexes and a SHA-256
fingerprint) from the same in-browser computation — the default “Percentages only” template
contains no message text:

![Report](demo/screens/informe.png)

Telemetry (tokens, cost and time, each figure labelled MEASURED / ESTIMATED / not recorded)
is itself part of the product — see the TELEMETRY screen and `demo/screens/telemetria.png`.

The label taxonomy, crosswalk, severity scale, and quality gates are documented in [`codebook.md`](codebook.md).

---

## Taxonomy and crosswalk

Six categories have gold labels. Each source is mapped to the canonical taxonomy:

| Source | Label rule | Categories |
|---|---|---|
| CivilComments (Jigsaw) | `civilcomments:*` | `toxicity`→toxic, `identity_attack`→hate, `sexual_explicit ≥0.5`→sexual, `threat`→threat, none→benign |
| HateXplain | `hatexplain:majority` (majority of 3 annotators) | hate, toxic (offensive), benign |
| SMS Spam | `sms:track` | spam, benign |
| Davidson | `davidson:class` | hate, toxic (offensive), benign |
| Toxic Spans (SemEval-2021 T5) | `toxic_spans:type` | toxic, hate, threat |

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
  The false-negative risk at the operating threshold (0.85) is **12.5%** (1,415 of 11,282 positives resolved
  as non-positive; a further 774 positives are escalated to humans and are not counted as false negatives).
- Per-category results are uneven. In `web/data/metrics.json` (config `tier0_1_thr085`) the `threat`
  category has `tp=13` out of `n=291` test rows, and `hate` has `tp=826` out of `n=2050`. Do not read
  the 96.1% "eyes saved" as 96% correct: overall accuracy of that configuration is 0.7536.
- The demo sets `ejemplo_*.csv` are synthetic and are **not** part of the reported metrics.
- `severity` is **model output only** — it is never used as gold.
- Tier 2 is **simulated** by the queue; no human actually labeled these rows in this prototype.
- Budget: hard cap **$3.00**. Actual Lyber spend for the full Tier-1 run: **$0.181827**.
- `selfharm` / `extortion` are NOT EVALUATED (see above).

---

## Roadmap (not done in this version)

These are planned improvements. None of them is part of the reported numbers.

- **Weak categories.** Threat detection is the weakest result (see *Honesty and limitations*). Next
  version: look for additional public threat-labelled data and study whether adding it to the
  **training split only** helps. The test split would stay untouched.
- **Self-harm and extortion.** No public gold exists. We are investigating how to build a small,
  clearly labelled synthetic set, with human review of a sample, to test that the hard rules fire.
  It would stay marked `synthetic` and would never enter the reported metrics.
- **Circularity.** Data written by a model must not be graded by the same model. Any future synthetic
  set will be checked by people and kept out of the test split.
- **Human check.** Replace the simulated Tier 2 with real reviewers to measure agreement.

---

## Project layout

```
web/            static demo (index.html + web/data/*.json baked by P11)
demo/           demo screenshots (QUEUE / SHIELD / RECEIPT / TRY / appeal file)
codebook.md     label taxonomy, crosswalk, severity scale, quality gates
prereg.yaml     pre-registration of the pipeline
LICENSE         MIT license for this repo's own materials (datasets keep their own licenses)
requirements.txt pinned Python environment used for the (unversioned) pipeline scripts
helper.py       local Tier-1 helper for the TRY screen (127.0.0.1:8765, reads .env, budget-capped)
scripts/        reproducible generators for the synthetic demo users (P15)
data/           gold.db, results.db, datacard.json  (gitignored)
PROMPTS.md      the hackathon brief (gitignored)
```

---

## Ban-with-Proof (P15)

Same engine, same evidence — plus a user-grouping layer that builds a **ban file (“Expediente de Impugnación”)** a non-technical operator (game studio, restaurant chain) understands in 10 seconds.

**Honesty rules (also shown on screen):**
- Public datasets carry **no user**. The `hazmat:<source>:<id>` identifier is the **message** ID, not a person.
- Example users are **invented** (`web/data/users_demo.json`, fixed seed, `scripts/gen_users_demo.py`):
  “Example users (synthetic). Not real people.”
- Reported metrics remain **per-message**; no per-person ban accuracy is claimed.
- **A ban is approved by a person (Tier 2).** The program recommends and assembles the evidence file.

**How it works**
- QUEUE/RECEIPT gain **User** and **Channel** columns (`Chat Juego | Reseña Restaurante | Chat Soporte`),
  a user filter and a “Group by user” view (cases, max severity, recommended sanction per person).
- Fixed policy clauses (`web/data/policy.json`: 4.1 Spam, 4.2 Threats, 4.3 Hate, 4.4 Sexual, 4.5 Toxicity) —
  the AI does not invent clauses. Editable sanction rules (`web/data/sanctions.json`):
  severity 2–3 → warning; severity 4–5 (or 3+ severity-4 cases) → ban; credible threat/self-harm →
  urgent human review, **never** an automatic ban. The applied rule is shown next to the recommendation.
- **“Issue warning” / “Ban and generate proof”** (side panel and RECEIPT) open the Appeal File modal after
  approver confirmation: user, channel, date, violated clause, category, severity, **exact highlighted
  phrase** (real span only — if the span is not in the text, no file is generated), message ID, deciding
  level, **SHA-256** of `user_id + message_id + text + span + clause + date`, and its 12-char audit ID —
  plus copy-ready notice text and JSON / printable-PDF downloads. Message text stays hidden until revealed.
- TRY uploads now accept `user_id, canal, timestamp, comentario` columns
  (`web/ejemplo_prueba.csv`, 60 synthetic rows ES/EN), group by user, apply the sanction rules and hand
  off to the same QUEUE/appeal flow. Tier 1 still requires the local helper; Tier 0 runs locally.

---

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
- Arditi, A., Obeso, O., Syed, A., Paleka, D., Panickssery, N., Gurnee, W., & Nanda, N. (2024). *Refusal in
  Language Models Is Mediated by a Single Direction.* NeurIPS 2024.
