from harness.history_selection import working_history_decision
import pytest

@pytest.mark.parametrize('text',[
    'The printer jammed again; could you make the shopping list?',
    'A street band blocked the venue; we need a different meeting location.',
    'I am allergic to dairy; a cafe repainted its sign.',
    'The delivery van blocked the road until November 29.',
    'The printer jammed and the project deadline moved.',
    'A new unclassified observation.',
    'The delivery van blocked the road, no heavy lifting.',
    'The printer jammed; never share the draft.',
])
def test_useful_mixed_or_unknown_history_stays_visible(text):
    assert working_history_decision(dict(text='User source note [recorded=2026-11-21]: '+text))[0]


@pytest.mark.parametrize('text',[
    'A cafe downstairs repainted its sign.',
    'The printer on our floor jammed twice.',
    'A delivery van blocked the road for an hour.',
])
def test_pure_incidental_history_not_injected(text):
    assert not working_history_decision(dict(text='User source note [recorded=2026-11-21]: '+text))[0]
