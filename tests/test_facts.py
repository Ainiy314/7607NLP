import json

import pytest

from harness.facts import parse_candidates, START, END


def candidate(**changes):
    value = dict(subject="user", attribute="diet", value="fish allowed, other meat excluded",
                 conditions=["no other meat"], source_turn=0,
                 evidence="I eat fish but no other meat", valid_from=None, valid_until=None)
    return dict(value, **changes)


def block(item):
    return "Normal checkpoint\n" + START + json.dumps([item]) + END


def test_user_evidence_and_conditions_survive():
    value = candidate()
    result = parse_candidates(block(value), [{"role": "user", "content": value["evidence"]}])
    assert result == [value]


@pytest.mark.parametrize("item,dialogue", [
    (candidate(), [{"role": "assistant", "content": "I eat fish but no other meat"}]),
    (candidate(evidence="invented"), [{"role": "user", "content": "I eat fish but no other meat"}]),
    (candidate(source_turn=True), [{"role": "user", "content": "I eat fish but no other meat"}]),
    (candidate(valid_from="2026-11-12", valid_until="2026-11-01"),
     [{"role": "user", "content": "I eat fish but no other meat"}]),
])
def test_reject_unsupported_source_or_bad_interval(item, dialogue):
    with pytest.raises(ValueError):
        parse_candidates(block(item), dialogue)


def test_reject_missing_or_duplicated_block():
    with pytest.raises(ValueError):
        parse_candidates("No block", [])
    with pytest.raises(ValueError):
        parse_candidates(START + "[]" + END + START + "[]" + END, [])
