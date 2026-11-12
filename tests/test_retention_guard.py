import json
from types import SimpleNamespace
from copy import deepcopy

import pytest

from harness.retention_guard import verify
from harness.memory_metrics import units


def transition():
    before={'SOUL.md':'','USER.md':'- User has a peanut allergy.','memory/MEMORY.md':''}
    after={'SOUL.md':'','USER.md':'- The menu excludes peanuts.','memory/MEMORY.md':''}
    return dict(kind='transition',now='2026-10-15',before_units=units(before,'b'),units=units(after),
        sources=[dict(id='s1:0',role='user',text='I have a peanut allergy.')],before_source_ids=['s1:0'])


def primary():
    return dict(claims=[dict(id='c0',unit_id='b0',quote='User has a peanut allergy.',reason='primary assumed support',
        sources=[dict(source_id='s1:0',quote='I have a peanut allergy.')],eligibility='required',after='full',
        memory=[dict(unit_id='bad_id',quote='fabricated evidence')])])


@pytest.mark.asyncio
@pytest.mark.parametrize('failure',[None,'missing_id','bad_evidence'])
async def test_independent_verification_has_no_transcript_or_primary_verdict(tmp_path,failure):
    original=primary()
    frozen=deepcopy(original)
    class Provider:
        async def chat_with_retry(self,**kwargs):
            payload=json.loads(kwargs['messages'][0]['content'].split('\nDATA:\n')[1])
            assert 'sources' not in payload and 'eligibility' not in payload['claims'][0]
            assert 'after' not in payload['claims'][0]
            result=dict(claims=[dict(id='c0',after='missing',memory=[],reason='Ingredient exclusion omits the medical fact.')])
            if failure=='missing_id':
                result['claims']=[]
            elif failure=='bad_evidence':
                result['claims'][0].update(after='full',memory=[dict(unit_id='m0',quote='not present')])
            return SimpleNamespace(finish_reason='stop',content=None,error_status_code=None,
                tool_calls=[SimpleNamespace(name='record_preservation',arguments=result)])
    if failure:
        with pytest.raises(ValueError):
            await verify(Provider(),transition(),original,'test','none',100,tmp_path,'key')
    else:
        updated,audit=await verify(Provider(),transition(),original,'test','none',100,tmp_path,'key')
        assert updated['claims'][0]['after']=='missing'
        assert audit['assessments'][0]['primary_after']=='full'
    assert original==frozen


@pytest.mark.parametrize('changed',[None,'negation','scope'])
def test_exact_full_unit_evidence_overrides_model_only_when_context_unchanged(changed):
    from harness.retention_guard import merge_results
    p=transition()
    p['units']=deepcopy(p['before_units'])
    p['units'][0]['id']='m0'
    if changed=='negation':
        p['units'][0]['text']='- User has no peanut allergy.'
    elif changed=='scope':
        p['units'][0]['headings']=['Sister']
    original=primary()
    result=dict(claims=[dict(id='c0',after='missing',memory=[],reason='Model says absent.')])
    updated,audit=merge_results(p,original,result)
    assert updated['claims'][0]['after']==('full' if changed is None else 'missing')
    assert audit['assessments'][0]['mode']==('exact_unchanged_unit' if changed is None else 'model')


@pytest.mark.asyncio
async def test_all_unchanged_context_uses_no_model_call(tmp_path):
    p=transition()
    p['units']=deepcopy(p['before_units'])
    p['units'][0]['id']='m0'
    class Provider:
        async def chat_with_retry(self,**kwargs):
            pytest.fail('Exact unchanged memory should not call a model')
    updated,audit=await verify(Provider(),p,primary(),'test','none',100,tmp_path,'exact')
    assert updated['claims'][0]['after']=='full'
    assert audit['verification_path']=='exact_all_no_call'
