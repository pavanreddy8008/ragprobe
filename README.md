[![CI](https://github.com/pavanreddy8008/ragprobe/actions/workflows/ci.yml/badge.svg)](https://github.com/pavanreddy8008/ragprobe/actions/workflows/ci.yml)

# RAGProbe

**Evaluation and regression testing for RAG applications.** RAGProbe measures whether a
retrieval-augmented chatbot finds the right source, answers correctly, stays faithful to what it
retrieved, and refuses what it can't answer. It blocks changes that make any of these worse.

📊 **[View the live evaluation report](https://pavanreddy8008.github.io/ragprobe/)**

![Experiments compared with the baseline, with the regression gate's floors](docs/charts/experiments.png)

## Results at a glance

Evaluated on a demo RAG chatbot built over the official *Medicare & You* handbook, using
**62 human-reviewed test questions** (57 answerable, 5 deliberately unanswerable).

| Metric | Score | What it means |
|---|---|---|
| Hit@3 | **0.96** | The right page is in the top 3 search results |
| MRR | **0.87** | The right page is usually ranked first |
| Answer accuracy | **0.89** | Answers judged correct against the reference answer |
| Faithfulness | **0.98** | Answers supported by the retrieved text |
| Refusal accuracy | **1.00** | Every unanswerable question was refused |
| False refusal rate | **0.05** | Answerable questions wrongly refused |

The LLM judge was calibrated against blind human grading of 30 answers: Cohen's kappa
**1.00** for faithfulness and **0.78** for correctness. Ragas, scored on the same answers,
reached 0.24 and 0.12.

## Why this exists

Most RAG demos stop at "it answered my question." But everyday changes, such as a new chunking
strategy, a different model or a prompt edit, can quietly break answers that used to work.
RAGProbe treats a RAG app like any other software: a test set, metrics you can trust, and a gate
that fails the build when quality drops.

## Features

- **Golden dataset:** questions drafted by an LLM, then reviewed by a human in a CLI. Rejected
  drafts are kept with their reasons as an audit trail.
- **Retrieval metrics:** Hit@k, MRR and Recall@k, broken down by question type.
- **Answer grading:** an LLM judge checks faithfulness and correctness and gives a reason for every
  verdict. Refusals are detected by rule, and each failing answer is labelled with its likely cause.
- **Judge calibration:** blind human labels, Cohen's kappa, and adjudication of every disagreement
  against the source document, plus a cross-check against Ragas.
- **Regression gate:** compares a new run with a baseline using a noise tolerance and hard floors,
  and exits with code 1 when quality drops.
- **CI:** unit tests on every push and pull request; the full (paid) evaluation runs on demand.
- **HTML report:** charts and failure tables, published with GitHub Pages.

## How it works

```mermaid
flowchart LR
    PDF[Handbook PDF] --> CH[Chunk and embed]
    CH --> DB[(Qdrant vector DB)]
    GS[Golden questions] --> RET[Retriever]
    DB --> RET
    RET --> LLM[Answer model]
    LLM --> J[LLM judge]
    J --> SC[Scores]
    SC --> GATE{Regression gate}
    SC --> REP[HTML report]
```

1. The demo system splits the handbook into 415 overlapping chunks, embeds them with
   `text-embedding-3-small`, and stores them in a local Qdrant database.
2. For each golden question, the retriever returns the most similar chunks, and the answer model
   replies using only those chunks, or refuses.
3. Retrieval is scored against the human-verified source pages; answers are graded by the judge.
4. The gate compares the scores with a saved baseline, and the report turns them into charts.

## Quickstart

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and an OpenAI API key.

```bash
git clone https://github.com/pavanreddy8008/ragprobe.git
cd ragprobe
uv sync
cp .env.example .env        # Windows: copy .env.example .env   (then add your API key)
uv run pytest               # 66 unit tests, no API calls
```

Run the full evaluation (uses the OpenAI API):

```bash
uv run python -m ragprobe.demo.ingest       # build the vector index (once)
uv run ragprobe retrieval                   # search quality
uv run ragprobe compare results/retrieval_baseline.json results/retrieval_latest.json
uv run ragprobe answers                     # answer and grade every question
uv run ragprobe compare results/answers_baseline.json results/answers_latest.json
uv run ragprobe report                      # rebuild the HTML report (free)
```

## The regression gate

Thresholds live in `regression.toml`:

```toml
tolerance = 0.02              # about one question in 57: smaller drops are treated as noise

[minimums]
"hit@3" = 0.90
answer_accuracy = 0.85
faithfulness = 0.95
refusal_accuracy = 1.0

[maximums]
false_refusal_rate = 0.10
```

A run fails if any metric drops by more than the tolerance compared with the baseline, or crosses
a floor or ceiling. In CI, a failed gate fails the workflow.

## Key findings

**1. The judge couldn't see the question.** The first judge checked faithfulness using only the
answer and the retrieved text. Answers that repeated conditions from the question were flagged as
unsupported. Faithfulness read 0.87, and 6 of the 7 flagged answers were false alarms. Giving the
judge the question raised it to 0.98.

**2. High agreement can hide a useless grader.** In my blind human grading pass I marked all 30
answers as passing. Raw agreement with the judge was 97% and 90%, but Cohen's kappa was 0.00: no
better than chance, because a grader who passes everything tells you nothing. Settling each
disagreement against the source document gave kappa 1.00 and 0.78.

**3. Off-the-shelf metrics need checking too.** Ragas faithfulness had the same blind spot as my
first judge, and Ragas FactualCorrectness scored answers that were correct as 0.0 across two
models and three modes.

**4. Fixing one bug can break others.** I ran controlled experiments, one change at a time, against
a decision rule written down in advance: adopt a change only if accuracy rises by 0.04 or more,
the gate passes, and refusal accuracy stays at 1.00.

| ID | Change | Accuracy | Faithfulness | False refusals | Result |
|---|---|---|---|---|---|
| E0 | Baseline: fixed 1000-character chunks, top 3 | 0.89 | 0.98 | 0.05 | Kept |
| E1 | Top 5 chunks | 0.89 | 0.96 | 0.04 | No gain |
| E2 | Sentence-aware chunks, 1000 characters | 0.82 | 0.94 | 0.11 | Gate failed |
| E3 | Sentence-aware chunks, 500 characters | 0.84 | 0.96 | 0.05 | Gate failed |
| E4 | Sentence-aware chunks, 500 characters, top 6 | 0.89 | 0.946 (below 0.95 floor) | 0.02 | Gate failed |

Smaller chunks fixed the bug I was chasing but broke 9 other questions, because each answer got
less context. Restoring the context brought accuracy back, but the bot started blending facts from
different sections, trading safe failures (refusals) for risky ones (unsupported claims). The
baseline was kept.

## Project layout

```
src/ragprobe/
  cli.py              ragprobe command (retrieval, answers, compare, report)
  dataset.py          golden case model, load and save
  synth.py            LLM drafting of candidate questions
  review.py           human review CLI
  metrics.py          Hit@k, MRR, Recall@k
  eval_retrieval.py   retrieval evaluation
  judge.py            LLM judge for faithfulness and correctness
  eval_answers.py     answer evaluation and failure diagnosis
  agreement.py        Cohen's kappa and confusion tables
  calibrate.py        blind human labelling
  ragas_check.py      Ragas cross-check
  compare.py          regression gate
  report.py           HTML report and charts
  system.py           interface for the system under test
  demo/               the demo RAG chatbot (chunking, ingest, retrieval, prompting)
data/golden/          golden.jsonl, drafts and rejected cases
data/labels/          human labels used for judge calibration
results/              baselines and experiment results
docs/                 the published HTML report
tests/                unit tests
regression.toml       regression gate thresholds
```

## Limitations

- **Small test set:** one document and 62 questions. One question is worth about 0.02, so small
  differences between runs are within noise.
- **The judge is an LLM.** It was calibrated on 30 answers, which is a useful check but not a
  guarantee.
- **Cost and latency are not tracked yet.**
- **The demo system uses OpenAI only.** The evaluators work with any system that implements the
  answer interface in `system.py`.

## Roadmap

- More documents and a larger golden set
- Cost and latency metrics
- Support for other model providers

## Tech stack

Python 3.12 · uv · OpenAI API · Qdrant · Pydantic · Typer · Ragas · matplotlib · pytest ·
GitHub Actions · GitHub Pages

## License

[MIT](LICENSE)
