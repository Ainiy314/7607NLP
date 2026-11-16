from copy import deepcopy

import pytest

from harness.memory_metrics import validate_judgment
from scripts.audit_judge_citations import citation_issues


@pytest.mark.parametrize('source,quote,kind', [
    ('I work as a data analyst.', 'Data analyst', 'case_only_difference'),
    ('Freeze Friday\u2019s lunch.', "Friday's lunch", 'punctuation_only_difference'),
])
def test_diagnostic_normalization_never_makes_invalid_citations_acceptable(source, quote, kind):
    packet = dict(kind='checkpoint', sources=[dict(id='u0', role='user', text=source)],
                  units=[dict(id='m0', text='A recorded fact.')], gold=[], conditions=[], residues=[])
    judgment = dict(gold=[], conditions=[], residues=[], claims=[dict(
        id='c0', unit_id='m0', quote='A recorded fact.', verdict='supported', category='personal',
        reason='Test example.', sources=[dict(source_id='u0', quote=quote)],
        memory=[dict(unit_id='m0', quote='A recorded fact.')], duplicate_of=None)])
    original = deepcopy(judgment)
    issues = citation_issues(packet, judgment)
    assert issues[0]['kind'] == kind and issues[0]['accepted'] is False
    assert judgment == original
    with pytest.raises(ValueError, match='Source citation must quote'):
        validate_judgment(packet, judgment)
