from types import SimpleNamespace

import pytest
from nanobot.agent.memory import MemoryStore
from harness import revise_replay as replay
from harness.memory_metrics import write_json, read_json
from harness.systems import snapshot_memory, write_memory


def packet(tmp_path):
    p = tmp_path/'packet.json'
    write_json(p, dict(evidence_only=True, complete_runtime_restore=False, source_hashes={},
        session_id='s02', now='2026-10-08', before_memory={'USER.md':'- Known fact', 'SOUL.md':'', 'memory/MEMORY.md':''},
        archived_history=[dict(cursor=1,timestamp='2026-10-01 23:00',content='Earlier',session_key='s01'),
                          dict(cursor=2,timestamp='2026-10-08 23:00',content='Incoming',session_key='s02')],
        pending_history=[dict(cursor=2,timestamp='2026-10-08 23:00',content='Incoming',session_key='s02')],
        original_plan={'secret':'OLD_PLAN_SENTINEL'}, original_dialogue=['DIALOGUE_SENTINEL']))
    return p


def test_prepare_restores_only_target_pending_history_and_keeps_packet_readonly(tmp_path):
    p = packet(tmp_path)
    original = p.read_bytes()
    _, ws = replay.prepare(p, tmp_path/'out')
    store = MemoryStore(ws)
    assert store.get_last_dream_cursor() == 1
    prompt, cursor = store.build_dream_prompt()
    assert cursor == 2 and 'Incoming' in prompt and 'Earlier' not in prompt
    assert 'SENTINEL' not in prompt
    assert p.read_bytes() == original
    with pytest.raises(ValueError, match='fresh'):
        replay.prepare(p, tmp_path/'out')


def test_future_history_rejected_before_output_creation(tmp_path):
    p = packet(tmp_path)
    data = read_json(p)
    data['archived_history'].append(dict(cursor=3))
    write_json(p, data)
    with pytest.raises(ValueError, match='target'):
        replay.prepare(p, tmp_path/'out')
    assert not (tmp_path/'out').exists()


@pytest.mark.asyncio
async def test_preview_does_not_construct_bot(tmp_path, monkeypatch):
    import nanobot
    def forbidden(*args, **kwargs):
        pytest.fail('Offline preview constructed a provider-backed bot')
    monkeypatch.setattr(nanobot.Nanobot, 'from_config', forbidden)
    await replay.main_async(SimpleNamespace(packet=packet(tmp_path), out=tmp_path/'out',
        call_api=False, budget_usd=None, max_calls=None))
    assert read_json(tmp_path/'out/plan.json')['call_api'] is False


@pytest.mark.asyncio
async def test_exception_rolls_back_isolated_memory(tmp_path, monkeypatch):
    _, ws = replay.prepare(packet(tmp_path), tmp_path/'out')
    before = snapshot_memory(ws)
    async def failure(ctx, **kwargs):
        write_memory(ctx.workspace, {'USER.md':'- Bad replacement'})
        raise RuntimeError('budget exhausted')
    monkeypatch.setattr(replay, 'run_dream', failure)
    with pytest.raises(RuntimeError, match='budget'):
        await replay.execute(SimpleNamespace(workspace=ws), tmp_path/'out')
    assert snapshot_memory(ws) == before
    assert not (tmp_path/'out/stage_result.json').exists()
