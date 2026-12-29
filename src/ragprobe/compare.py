"""Compare a new evaluation run with a saved baseline and flag regressions."""

import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

METRICS = {
    "retrieval": ["hit@1", "hit@3", "hit@5", "mrr", "recall@5"],
    "answers": ["answer_accuracy", "faithfulness", "false_refusal_rate", "refusal_accuracy"],
}
LOWER_IS_BETTER = {"false_refusal_rate"}


@dataclass
class Config:
    """The rules from regression.toml."""

    tolerance: float = 0.02
    minimums: dict[str, float] = field(default_factory=dict)
    maximums: dict[str, float] = field(default_factory=dict)


def load_config(path: str | Path = "regression.toml") -> Config:
    path = Path(path)
    if not path.exists():
        return Config()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(
        tolerance=data.get("tolerance", 0.02),
        minimums=data.get("minimums", {}),
        maximums=data.get("maximums", {}),
    )


def load_results(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def detect_kind(summary: dict) -> str:
    """Work out whether a results file is from retrieval or answer evaluation."""
    if "hit@3" in summary:
        return "retrieval"
    if "answer_accuracy" in summary:
        return "answers"
    raise ValueError("unrecognised results file")


def case_passed(kind: str, case: dict) -> bool:
    if kind == "retrieval":
        return case["hit_at_3"] == 1.0
    return case["diagnosis"] == "ok"


@dataclass
class MetricChange:
    name: str
    baseline: float
    current: float
    regressed: bool
    reason: str = ""

    @property
    def delta(self) -> float:
        return self.current - self.baseline


@dataclass
class Comparison:
    kind: str
    metrics: list[MetricChange]
    newly_failing: list[str]
    newly_passing: list[str]

    @property
    def passed(self) -> bool:
        return not any(metric.regressed for metric in self.metrics)


def compare_metric(name: str, baseline: float, current: float, config: Config) -> MetricChange:
    """Check one metric against the tolerance and any minimum or maximum."""
    worsening = (current - baseline) if name in LOWER_IS_BETTER else (baseline - current)
    reasons = []
    if worsening > config.tolerance + 1e-9:
        reasons.append(f"worse than baseline by {worsening:.2f} (tolerance {config.tolerance:.2f})")
    if name in config.minimums and current < config.minimums[name]:
        reasons.append(f"below minimum {config.minimums[name]:.2f}")
    if name in config.maximums and current > config.maximums[name]:
        reasons.append(f"above maximum {config.maximums[name]:.2f}")
    return MetricChange(name, baseline, current, bool(reasons), "; ".join(reasons))


def compare(baseline: dict, current: dict, config: Config) -> Comparison:
    kind = detect_kind(baseline["summary"])
    if detect_kind(current["summary"]) != kind:
        raise ValueError("cannot compare retrieval results with answer results")

    metrics = [
        compare_metric(name, baseline["summary"][name], current["summary"][name], config)
        for name in METRICS[kind]
    ]
    before = {case["id"]: case_passed(kind, case) for case in baseline["cases"]}
    after = {case["id"]: case_passed(kind, case) for case in current["cases"]}
    common = sorted(before.keys() & after.keys())
    return Comparison(
        kind=kind,
        metrics=metrics,
        newly_failing=[i for i in common if before[i] and not after[i]],
        newly_passing=[i for i in common if not before[i] and after[i]],
    )


def print_comparison(result: Comparison) -> None:
    print(f"\nRegression check ({result.kind})\n")
    print(f"  {'metric':<20}{'baseline':>9}{'current':>9}{'change':>9}  status")
    for m in result.metrics:
        status = f"REGRESSED: {m.reason}" if m.regressed else "ok"
        print(f"  {m.name:<20}{m.baseline:>9.2f}{m.current:>9.2f}{m.delta:>+9.2f}  {status}")
    print(f"\n  Newly failing cases: {', '.join(result.newly_failing) or 'none'}")
    print(f"  Newly passing cases: {', '.join(result.newly_passing) or 'none'}")
    print("\nRESULT: " + ("PASS - no regressions" if result.passed else "FAIL - quality dropped"))