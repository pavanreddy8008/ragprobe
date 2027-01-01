"""Build an HTML report with charts from RAGProbe's saved results.

Run with:  uv run ragprobe report
Output:    docs/index.html and docs/charts/*.png, ready to publish with GitHub Pages.
No API calls: it only reads the JSON files in results/.
"""

import html
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw straight to image files; no window needed
import matplotlib.pyplot as plt  # noqa: E402

from ragprobe.compare import load_config  # noqa: E402

TEAL = "#0D9488"
ORANGE = "#EA580C"
SLATE = "#475569"
REPO_URL = "https://github.com/pavanreddy8008/ragprobe"

EXPERIMENTS = [
    ("E0", "Baseline: fixed 1000 chars, k=3", "results/answers_baseline.json"),
    ("E1", "Fixed 1000 chars, k=5", "results/experiments/e1_fixed1000_k5_answers.json"),
    ("E2", "Sentence 1000 chars, k=3", "results/experiments/e2_sent1000_k3_answers.json"),
    ("E3", "Sentence 500 chars, k=3", "results/experiments/e3_sent500_k3_answers.json"),
    ("E4", "Sentence 500 chars, k=6", "results/experiments/e4_sent500_k6_answers.json"),
]

CSS = """
body { margin: 0; font-family: Inter, system-ui, -apple-system, sans-serif; color: #0F172A; background: #F8FAFC; }
main { max-width: 900px; margin: 0 auto; padding: 48px 24px 64px; }
h1 { font-size: 34px; margin: 0 0 8px; }
h2 { font-size: 22px; margin: 48px 0 8px; }
p { line-height: 1.6; color: #334155; }
.lead { font-size: 18px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 16px; margin: 24px 0; }
.tile { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 20px; }
.num { font-size: 36px; font-weight: 700; color: #0D9488; }
.lbl { font-size: 14px; color: #475569; margin-top: 4px; }
figure { margin: 16px 0; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 16px; }
figure img { width: 100%; height: auto; }
figcaption { font-size: 14px; color: #475569; margin-top: 8px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 14px; background: #FFFFFF; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #E2E8F0; vertical-align: top; }
th { background: #F1F5F9; }
code { font-size: 13px; }
footer { margin-top: 48px; font-size: 14px; color: #475569; }
a { color: #0F766E; }
"""


def load_json(path: str | Path) -> dict | None:
    """Read a JSON results file, or return None if it doesn't exist."""
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def diagnosis_counts(answers: dict) -> dict[str, int]:
    """How many questions got each failure diagnosis, most common first."""
    counts = Counter(c["diagnosis"] for c in answers["cases"] if c["diagnosis"] != "ok")
    return dict(counts.most_common())


def failures(answers: dict) -> list[dict]:
    """Every case that did not pass, with the judge's matching reason."""
    rows = []
    for case in answers["cases"]:
        if case["diagnosis"] == "ok":
            continue
        reason = (
            case["faithfulness_reason"]
            if case["diagnosis"] == "unfaithful"
            else case["correctness_reason"]
        )
        rows.append(
            {
                "id": case["id"],
                "question": case["question"],
                "diagnosis": case["diagnosis"],
                "reason": reason,
            }
        )
    return rows


def experiment_rows(experiments: list[tuple[str, str, str]] = EXPERIMENTS) -> list[dict]:
    """One row per experiment whose results file exists."""
    rows = []
    for exp_id, label, path in experiments:
        data = load_json(path)
        if data is None:
            continue
        s = data["summary"]
        rows.append(
            {
                "id": exp_id,
                "label": label,
                "accuracy": s["answer_accuracy"],
                "faithfulness": s["faithfulness"],
                "false_refusal_rate": s["false_refusal_rate"],
                "refusal_accuracy": s["refusal_accuracy"],
            }
        )
    return rows


def _finish(fig, ax, title: str, path: Path) -> None:
    """Shared styling: left-aligned title, no top/right borders, save, close."""
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def chart_retrieval_by_type(retrieval: dict, path: Path) -> None:
    by_type = retrieval["by_type"]
    names = list(by_type)
    x = range(len(names))
    fig, ax = plt.subplots(figsize=(8, 4))
    hit3 = ax.bar([i - 0.2 for i in x], [by_type[n]["hit@3"] for n in names],
                  width=0.4, color=TEAL, label="Hit@3")
    mrr = ax.bar([i + 0.2 for i in x], [by_type[n]["mrr"] for n in names],
                 width=0.4, color=SLATE, label="MRR")
    ax.bar_label(hit3, fmt="%.2f", padding=2, fontsize=8)
    ax.bar_label(mrr, fmt="%.2f", padding=2, fontsize=8)
    ax.set_xticks(list(x), [f"{n}\n(n={by_type[n]['cases']})" for n in names])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Score (0 to 1)")
    ax.legend(frameon=False, loc="upper left", ncol=2)
    _finish(fig, ax, "Retrieval quality by question type", path)


def chart_diagnosis(counts: dict[str, int], path: Path) -> None:
    names = list(counts)[::-1]
    values = [counts[n] for n in names]
    fig, ax = plt.subplots(figsize=(8, 0.6 * len(names) + 1.4))
    ax.barh(names, values, color=ORANGE)
    for i, value in enumerate(values):
        ax.text(value + 0.05, i, str(value), va="center")
    ax.set_xlabel("Number of questions")
    ax.xaxis.get_major_locator().set_params(integer=True)
    _finish(fig, ax, "Why the failing answers failed", path)


def chart_agreement(agreement: dict, ragas: dict | None, path: Path) -> None:
    checks = ["faithful", "correct"]
    labels = ["Faithfulness", "Correctness"]
    series = [("RAGProbe judge", TEAL, [agreement["summary"][c]["kappa"] for c in checks])]
    if ragas:
        series.append(
            ("Ragas", SLATE, [ragas["checks"][c]["ragas_vs_human"]["kappa"] for c in checks])
        )
    width = 0.8 / len(series)
    fig, ax = plt.subplots(figsize=(8, 4))
    lowest = 0.0
    for i, (name, color, values) in enumerate(series):
        positions = [j - 0.4 + width * (i + 0.5) for j in range(len(checks))]
        bars = ax.bar(positions, values, width=width, color=color, label=name)
        ax.bar_label(bars, fmt="%.2f", padding=3)
        lowest = min(lowest, *values)
    ax.set_xticks(range(len(checks)), labels)
    ax.set_ylim(lowest - 0.05 if lowest < 0 else 0, 1.15)
    ax.set_ylabel("Cohen's kappa vs human grades")
    ax.legend(frameon=False, loc="upper right")
    _finish(fig, ax, "Which grader agrees with careful human grading?", path)


def chart_experiments(rows: list[dict], minimums: dict[str, float], path: Path) -> None:
    x = list(range(len(rows)))
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot([i - 0.08 for i in x], [r["accuracy"] for r in rows], "o",
            color=TEAL, markersize=9, label="Answer accuracy")
    ax.plot([i + 0.08 for i in x], [r["faithfulness"] for r in rows], "s",
            color=SLATE, markersize=8, label="Faithfulness")
    for key, color, name in [("answer_accuracy", TEAL, "accuracy floor"),
                             ("faithfulness", SLATE, "faithfulness floor")]:
        if key in minimums:
            ax.axhline(minimums[key], color=color, linestyle="--", linewidth=1)
            ax.text(len(rows) - 0.45, minimums[key] + 0.003, f"{name} {minimums[key]:.2f}",
                    va="bottom", color=color, fontsize=9)
    ax.set_xticks(x, [r["id"] for r in rows])
    ax.set_xlim(-0.5, len(rows) + 0.7)
    ax.set_ylim(0.75, 1.0)
    ax.set_ylabel("Score (axis starts at 0.75)")
    ax.legend(frameon=False, loc="lower left")
    _finish(fig, ax, "Experiments vs the baseline (E0), with the gate's floors", path)


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def build_html(summary: dict, rows: list[dict], failure_rows: list[dict],
               charts: dict[str, str]) -> str:
    """Assemble the whole report page. All text from data is HTML-escaped."""
    esc = html.escape

    tiles = "".join(
        f'<div class="tile"><div class="num">{esc(value)}</div>'
        f'<div class="lbl">{esc(label)}</div></div>'
        for value, label in [
            (_pct(summary["hit@3"]), "Right page in the top 3 search results"),
            (_pct(summary["accuracy"]), "Answers judged correct"),
            (_pct(summary["faithfulness"]), "Answers supported by the source text"),
            (_pct(summary["refusal_accuracy"]), "Unanswerable questions correctly refused"),
        ]
    )

    def figure(key: str, caption: str) -> str:
        if key not in charts:
            return ""
        return (f'<figure><img src="{esc(charts[key])}" alt="{esc(caption)}">'
                f"<figcaption>{esc(caption)}</figcaption></figure>")

    failure_table = "".join(
        f"<tr><td>{esc(f['id'])}</td><td>{esc(f['question'])}</td>"
        f"<td><code>{esc(f['diagnosis'])}</code></td><td>{esc(f['reason'])}</td></tr>"
        for f in failure_rows
    )
    experiment_table = "".join(
        f"<tr><td>{esc(r['id'])}</td><td>{esc(r['label'])}</td><td>{r['accuracy']:.3f}</td>"
        f"<td>{r['faithfulness']:.3f}</td><td>{r['false_refusal_rate']:.3f}</td>"
        f"<td>{r['refusal_accuracy']:.3f}</td></tr>"
        for r in rows
    )

    if rows:
        baseline = rows[0]["accuracy"]
        winners = [r["id"] for r in rows[1:] if r["accuracy"] >= baseline + 0.04 - 1e-9]
        decision = (
            f"{', '.join(winners)} improved answer accuracy by 0.04 or more."
            if winners
            else "No experiment improved answer accuracy by 0.04 or more, so the baseline was kept."
        )
        experiments_section = f"""
<h2>4. Experiments</h2>
<p>Each experiment changed one setting and was judged by a rule written down before running it:
adopt a change only if answer accuracy improves by 0.04 or more (two or more questions), the
regression gate passes, and refusal accuracy stays at 1.00. {esc(decision)}</p>
{figure("experiments", "Dots show each experiment's scores; dashed lines are the regression gate's floors. The axis starts at 0.75 to make small differences visible.")}
<div class="table-wrap"><table>
<tr><th>ID</th><th>Setting</th><th>Accuracy</th><th>Faithfulness</th><th>False refusals</th><th>Refusal accuracy</th></tr>
{experiment_table}
</table></div>"""
    else:
        experiments_section = ""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAGProbe evaluation report</title>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>RAGProbe evaluation report</h1>
<p class="lead">A RAG chatbot over the Medicare &amp; You handbook, evaluated on
{summary["golden_cases"]} human-verified test questions ({summary["answerable"]} answerable,
{summary["unanswerable"]} unanswerable).</p>
<div class="tiles">{tiles}</div>

<h2>1. Retrieval</h2>
<p>Search puts the right page in the top 3 results for {_pct(summary["hit@3"])} of answerable
questions (MRR {summary["mrr"]:.2f}).</p>
{figure("retrieval", "Hit@3 and MRR for each question type; n is the number of questions of that type.")}

<h2>2. Answers</h2>
<p>{summary["answerable_failures"]} answerable questions failed. In {summary["failures_with_page"]}
of them the right page had been retrieved, so the cause was chunking or answer generation,
not search. False refusal rate: {summary["false_refusal_rate"]:.2f}.</p>
{figure("diagnosis", "Each failing question is labelled with the most likely cause.")}
<div class="table-wrap"><table>
<tr><th>ID</th><th>Question</th><th>Diagnosis</th><th>Judge's reason</th></tr>
{failure_table}
</table></div>

<h2>3. Can the judge be trusted?</h2>
<p>The LLM judge was checked against blind human grading of 30 answers, after settling each
disagreement against the source document, and compared with Ragas on the same answers.
Cohen's kappa measures agreement beyond chance: 1.00 is perfect, 0 is no better than luck.</p>
{figure("agreement", "Agreement with human grades, measured as Cohen's kappa.")}
{experiments_section}

<footer>Generated by <code>ragprobe report</code> from the results in the repository.
Code, data and full notes: <a href="{REPO_URL}">{REPO_URL}</a></footer>
</main>
</body>
</html>
"""


def build_report(out_dir: str | Path = "docs") -> Path:
    """Read the saved results, draw the charts, and write index.html."""
    out = Path(out_dir)
    charts_dir = out / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    retrieval = load_json("results/retrieval_baseline.json")
    answers = load_json("results/answers_baseline.json")
    if retrieval is None or answers is None:
        raise FileNotFoundError("Run the baseline evaluations first (results/*_baseline.json).")
    agreement = load_json("results/judge_agreement.json")
    ragas = load_json("results/ragas_comparison.json")
    rows = experiment_rows()

    charts: dict[str, str] = {}
    chart_retrieval_by_type(retrieval, charts_dir / "retrieval_by_type.png")
    charts["retrieval"] = "charts/retrieval_by_type.png"
    counts = diagnosis_counts(answers)
    if counts:
        chart_diagnosis(counts, charts_dir / "diagnosis.png")
        charts["diagnosis"] = "charts/diagnosis.png"
    if agreement:
        chart_agreement(agreement, ragas, charts_dir / "agreement.png")
        charts["agreement"] = "charts/agreement.png"
    if rows:
        chart_experiments(rows, load_config().minimums, charts_dir / "experiments.png")
        charts["experiments"] = "charts/experiments.png"

    s = answers["summary"]
    answerable_failed = [
        c for c in answers["cases"]
        if c["question_type"] != "unanswerable" and c["diagnosis"] != "ok"
    ]
    summary = {
        "hit@3": retrieval["summary"]["hit@3"],
        "mrr": retrieval["summary"]["mrr"],
        "accuracy": s["answer_accuracy"],
        "faithfulness": s["faithfulness"],
        "false_refusal_rate": s["false_refusal_rate"],
        "refusal_accuracy": s["refusal_accuracy"],
        "golden_cases": s["answerable"] + s["unanswerable"],
        "answerable": s["answerable"],
        "unanswerable": s["unanswerable"],
        "answerable_failures": len(answerable_failed),
        "failures_with_page": sum(1 for c in answerable_failed if c.get("retrieval_hit")),
    }

    page = build_html(summary, rows, failures(answers), charts)
    index = out / "index.html"
    index.write_text(page, encoding="utf-8", newline="\n")
    return index