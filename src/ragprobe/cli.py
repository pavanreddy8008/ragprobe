"""RAGProbe command-line interface.

    ragprobe retrieval            evaluate retrieval on the golden set
    ragprobe answers              answer and grade every golden question
    ragprobe compare BASE NEW     flag regressions against a baseline
    ragprobe report               build the HTML report with charts
"""

import typer

app = typer.Typer(help="Evaluate and regression-test RAG systems.", no_args_is_help=True)


@app.command()
def retrieval(
    golden: str = "data/golden/golden.jsonl",
    out: str = "results/retrieval_latest.json",
    collection: str = "medicare",
) -> None:
    """Measure how often the retriever finds the right pages."""
    from ragprobe.dataset import load_cases
    from ragprobe.eval_retrieval import demo_retriever, evaluate, print_report, save_results

    cases = load_cases(golden)
    results = evaluate(cases, demo_retriever(collection))
    print_report(results, skipped=len(cases) - len(results))
    save_results(results, out)
    typer.echo(f"\nSaved to {out}")


@app.command()
def answers(
    golden: str = "data/golden/golden.jsonl",
    out: str = "results/answers_latest.json",
    top_k: int = 3,
    collection: str = "medicare",
) -> None:
    """Answer every golden question and grade it with the LLM judge."""
    import os

    from dotenv import load_dotenv
    from openai import OpenAI

    from ragprobe.dataset import load_cases
    from ragprobe.eval_answers import (
        DEFAULT_JUDGE_MODEL,
        demo_system,
        evaluate,
        print_report,
        save_results,
    )
    from ragprobe.judge import Judge

    load_dotenv()
    judge_model = os.getenv("OPENAI_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)
    answer_fn, refusal_text = demo_system(top_k=top_k, collection=collection)
    cases = load_cases(golden)
    typer.echo(
        f"Answering and grading {len(cases)} questions "
        f"(collection={collection}, top_k={top_k}, judge: {judge_model})..."
    )
    results = evaluate(cases, answer_fn, Judge(OpenAI(), judge_model), refusal_text)
    print_report(results)
    save_results(results, out)
    typer.echo(f"\nSaved to {out}")


@app.command("compare")
def compare_runs(baseline: str, current: str, config: str = "regression.toml") -> None:
    """Compare a new run with a baseline. Exits with code 1 if quality dropped."""
    from ragprobe.compare import compare, load_config, load_results, print_comparison

    result = compare(load_results(baseline), load_results(current), load_config(config))
    print_comparison(result)
    if not result.passed:
        raise typer.Exit(code=1)


@app.command()
def report(out_dir: str = "docs") -> None:
    """Build the HTML report with charts from saved results (free, no API calls)."""
    from ragprobe.report import build_report

    index = build_report(out_dir)
    typer.echo(f"Report written to {index}")