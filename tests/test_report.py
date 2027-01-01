import json

from ragprobe.report import build_html, diagnosis_counts, experiment_rows, failures

ANSWERS = {
    "summary": {
        "answerable": 2,
        "unanswerable": 1,
        "answer_accuracy": 0.5,
        "faithfulness": 0.5,
        "false_refusal_rate": 0.5,
        "refusal_accuracy": 1.0,
    },
    "cases": [
        {"id": "q001", "question": "What does Part B cover?", "question_type": "coverage",
         "diagnosis": "refused_but_page_found", "faithfulness_reason": "",
         "correctness_reason": "Refused to answer an answerable question.", "retrieval_hit": True},
        {"id": "q002", "question": "Best plan in Connecticut?", "question_type": "unanswerable",
         "diagnosis": "ok", "faithfulness_reason": "", "correctness_reason": "", "retrieval_hit": None},
        {"id": "q003", "question": "Is <b>this</b> escaped?", "question_type": "fact",
         "diagnosis": "unfaithful", "faithfulness_reason": "Unsupported claim.",
         "correctness_reason": "Looks fine.", "retrieval_hit": True},
    ],
}

SUMMARY = {
    "hit@3": 0.96, "mrr": 0.87, "accuracy": 0.89, "faithfulness": 0.98,
    "false_refusal_rate": 0.05, "refusal_accuracy": 1.0, "golden_cases": 62,
    "answerable": 57, "unanswerable": 5, "answerable_failures": 6, "failures_with_page": 5,
}


def test_diagnosis_counts_leave_out_passing_cases():
    assert diagnosis_counts(ANSWERS) == {"refused_but_page_found": 1, "unfaithful": 1}


def test_failures_use_the_matching_reason():
    rows = failures(ANSWERS)
    assert [r["id"] for r in rows] == ["q001", "q003"]
    assert rows[1]["reason"] == "Unsupported claim."


def test_experiment_rows_skip_missing_files(tmp_path):
    present = tmp_path / "e0.json"
    present.write_text(json.dumps(ANSWERS), encoding="utf-8")
    rows = experiment_rows(
        [("E0", "Baseline", str(present)), ("E1", "Missing", str(tmp_path / "nope.json"))]
    )
    assert [r["id"] for r in rows] == ["E0"]
    assert rows[0]["accuracy"] == 0.5


def test_html_shows_headline_numbers_and_escapes_text():
    page = build_html(SUMMARY, [], failures(ANSWERS), charts={})
    assert "96%" in page and "89%" in page
    assert "&lt;b&gt;this&lt;/b&gt;" in page
    assert "<b>this</b>" not in page