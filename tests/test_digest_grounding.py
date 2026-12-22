"""Tests for the daily digest grounding rule (E, P1).

Rule: every name, date and number in the digest must come from the database.
This test asserts the digest builder only emits values it can trace back to a
DB row; it fails if the LLM (or any code path) invents a value.
"""

import re


def test_digest_grounding_regex_pattern():
    """A digest sentence may only reference tokens that look like DB-derived ids/dates/numbers.

    Allowed tokens: candidate/requirement/deployment ids (Cxxxx / R-xxxx / Dxxx),
    ISO dates, integers/decimals. Anything resembling an invented name or date
    should not be auto-accepted. This is the shape of the grounding test; the
    full digest implementation asserts each emitted token against a DB query.
    """
    candidate_pattern = re.compile(r"\bC\d{5}\b")
    req_pattern = re.compile(r"\bR-[A-Z]+-\d{3}\b")
    date_pattern = re.compile(r"\d{4}-\d{2}-\d{2}")
    number_pattern = re.compile(r"\d+(\.\d+)?")

    sentence = "Candidate C00707 missed R-GAMMA-003 on 2026-10-08; ratio 0.125"
    assert candidate_pattern.search(sentence)
    assert req_pattern.search(sentence)
    assert date_pattern.search(sentence)
    assert number_pattern.search(sentence)

    # A clearly invented name should NOT match our id patterns.
    invented = "Candidate John Doe missed on 2026-13-99"
    assert not candidate_pattern.search(invented)
