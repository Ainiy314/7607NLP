"""Exact D9 schema omission: recover metadata once, never repair facts by fiat."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.atomic_system import call
from harness.atomic_coverage import request_matches

ROOT=Path(__file__).resolve().parents[1]
D9=ROOT/'artifacts/t15/final_verification_package/diagnostic1'


@pytest.mark.asyncio
@pytest.mark.parametrize('metadata',[dict(complete=True,reason='Original three claims are covered'),
                                   dict(complete=False,reason='One source detail is not represented')])
async def test_actual_missing_metadata_response_preserves_every_atom(tmp_path,metadata):
    rows=[json.loads(line) for line in (D9/'judgments.jsonl').read_text(encoding='utf-8').splitlines()]
    raw=next(row['raw'] for row in rows if row['phase']=='extract' and row['source_id']=='s10:2')
    original=json.loads(raw);assert set(original)=={'atoms'}
    calls=[]
    class Provider:
        async def chat_with_retry(self,**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(finish_reason='stop',content=raw if len(calls)==1 else json.dumps(metadata))
    ctx=SimpleNamespace(session_index=10,workspace=tmp_path,bot=SimpleNamespace(_loop=SimpleNamespace(provider=Provider(),model='fixture')))
    result=await call(ctx,'extract',dict(source=dict(id='s10:2')),'Return full extraction schema',4096)
    assert result['atoms']==original['atoms'] and result['complete'] is metadata['complete']
    assert len(calls)==2
    records=[json.loads(line) for line in (tmp_path/'memory/atomic_model_calls.jsonl').read_text().splitlines()]
    assert [r['phase'] for r in records]==['extract','metadata_repair']


@pytest.mark.asyncio
@pytest.mark.parametrize('metadata',[dict(complete=None,reason='No null booleans'),dict(complete=True,reason=''),{'atoms':[]}])
async def test_bad_metadata_stays_invalid_without_retries(tmp_path,metadata):
    responses=iter([dict(atoms=[]),metadata]);calls=[]
    class Provider:
        async def chat_with_retry(self,**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(finish_reason='stop',content=json.dumps(next(responses)))
    ctx=SimpleNamespace(session_index=1,workspace=tmp_path,bot=SimpleNamespace(_loop=SimpleNamespace(provider=Provider(),model='fixture')))
    with pytest.raises(ValueError):await call(ctx,'extract',{},'Return full extraction schema',4096)
    assert len(calls)==2


def test_exact_generic_request_retains_its_concrete_qualifier():
    source='Can you help me build something realistic around that?'
    atom=dict(slot='task_requirement',text='Draft a realistic holiday schedule accounting for the first stretch of the break being work time.')
    assert request_matches(source,[atom])
    assert not request_matches('Can you help me build something unsafe around that?',[atom])
    assert not request_matches(source,[dict(slot='residence',text='Lives in a realistic house')])
