"""How often two graders agree, with and without correcting for chance.

Each list holds pass/fail verdicts (True = pass) for the same cases, in the same order.
"""


def _check(a: list[bool], b: list[bool]) -> None:
    if not a or len(a) != len(b):
        raise ValueError("need two non-empty lists of the same length")


def percent_agreement(a: list[bool], b: list[bool]) -> float:
    """Share of cases where both graders gave the same verdict."""
    _check(a, b)
    return sum(x == y for x, y in zip(a, b)) / len(a)


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Agreement beyond what chance alone would produce.

    1.0 = perfect, 0.0 = no better than chance, below 0 = worse than chance.
    """
    _check(a, b)
    observed = percent_agreement(a, b)
    a_pass = sum(a) / len(a)
    b_pass = sum(b) / len(b)
    expected = a_pass * b_pass + (1 - a_pass) * (1 - b_pass)
    if expected == 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1 - expected)


def confusion(judge: list[bool], human: list[bool]) -> dict[str, int]:
    """Count the four combinations of judge and human verdicts."""
    _check(judge, human)
    pairs = list(zip(judge, human))
    return {
        "both_pass": pairs.count((True, True)),
        "both_fail": pairs.count((False, False)),
        "judge_pass_human_fail": pairs.count((True, False)),
        "judge_fail_human_pass": pairs.count((False, True)),
    }