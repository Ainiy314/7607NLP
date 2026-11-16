"""Exercise planner-to-editor constraints without claiming model compliance."""
from types import SimpleNamespace

import pytest
from nanobot.agent.memory import MemoryStore

from harness import revise_merge
from harness.systems import write_memory


@pytest.mark.asyncio
@pytest.mark.parametrize('overwrite', [False, True])
async def test_execution_constraints_reach_both_planning_policies(tmp_path, monkeypatch, overwrite):
    write_memory(tmp_path, {'USER.md': '- Prefer short paragraphs.\n- Trip ends 2026-10-15.\n',
                            'memory/MEMORY.md': '', 'SOUL.md': ''})
    store = MemoryStore(tmp_path)
    store.append_history('For the moving checklist, use grouped lines.', session_key='s12')
    observed = []

    async def planner(loop, candidates, instruction):
        observed.append(instruction)
        return [dict(candidate_id=c['candidate_id'], relation='unrelated', targets=[],
                     instruction='Add scoped checklist requirement.') for c in candidates], [], None

    monkeypatch.setattr(revise_merge, 'request_plan', planner)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        context=SimpleNamespace(memory=store))))
    text = await revise_merge.plan_batch(ctx, 1, always_overwrite=overwrite)
    assert 'inclusive end date is before the runtime current date' in text
    assert 'An end date equal to today' in text
    assert 'do not infer a return location' in text
    assert 'Preserve general answer defaults alongside task-specific' in text
    assert 'A new employer does not establish the old role or manager' in text
    assert 'retain their location and explicit validity through the inclusive end date' in text
    assert 'scan BOTH editable files for all old employer, role and' in text
    assert len(observed) == (0 if overwrite else 1)
    if observed:
        assert 'scope exception, not a superseding global' in observed[0]
        assert 'Temporary does not mean disposable' in observed[0]
    # Preparing a plan does not silently delete expired facts or change the cursor.
    assert 'Trip ends 2026-10-15' in (tmp_path/'USER.md').read_text()
    assert store.get_last_dream_cursor() == 0
