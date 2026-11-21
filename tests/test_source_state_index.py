"""State-index projection keeps original requests without paraphrase commits."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from harness.atomic_memory import AtomicMemory
from harness.atomic_coverage import source_units
from harness.source_proposals import propose_source_atoms

J=json.loads((Path(__file__).resolve().parents[1]/'artifacts/t15/r520/atomic_journal.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('company',['Saltmarsh Digital','Orchid Robotics'])
def test_first_week_report_has_pure_employer_without_inferred_dates_or_title(company):
    source=deepcopy(J['sources']['s12:2']);source['text']=source['text'].replace('Saltmarsh Digital',company)
    original=deepcopy(J['items']['s12:2#0']['atom']);original['text']=original['text'].replace('Saltmarsh Digital',company)
    original['since']='2026-10-26'
    proposed,notes=propose_source_atoms(source,[original],[])
    assert proposed[0]['text']=='Works at '+company+'.'
    assert proposed[0]['since'] is None and proposed[0]['until'] is None
    assert proposed[0]['supersedes']==original['supersedes']
    assert original['since']=='2026-10-26'


def test_missing_employer_is_nominated_but_ambiguous_or_assistant_report_is_not():
    source=J['sources']['s12:2'];old=dict(item_id='s02:0#0',atom=J['items']['s02:0#0']['atom'])
    proposed,_=propose_source_atoms(source,[],[old])
    assert proposed[0]['slot']=='employer' and proposed[0]['supersedes']==['s02:0#0']
    assert propose_source_atoms(dict(source,role='assistant'),[],[old])[0]==[]
    assert propose_source_atoms(dict(source,text='My first week at Alpha or Beta went well.'),[],[old])[0]==[]


@pytest.mark.asyncio
async def test_task_paraphrase_is_delegated_to_literal_history_but_state_is_reviewed(tmp_path,monkeypatch):
    from harness import atomic_system as system
    source=J['sources']['s01:0'];j=AtomicMemory(tmp_path,'2026-09-07');j.register(source)
    raw=[deepcopy(J['items']['s01:0#0']['atom']),deepcopy(J['items']['s01:0#1']['atom'])]
    phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract':
            assert data['state_index_only'] is True
            return dict(atoms=deepcopy(raw),complete=True,reason='Controlled factual style plus redundant task paraphrase')
        if phase=='review':
            assert data['atom']['slot']=='answer_style'
            return dict(verdict='supported',reason='Explicit generic preference')
        if phase=='coverage':return dict(complete=True,reason='Requests exactly retained; style separately reviewed',units=[
            dict(id=u['id'],status='covered',atom_indices=[next(i for i,a in enumerate(data['atoms']) if a['slot']=='source_note' and a['text'].endswith(u['text']))],reason='Independent original quote proof') for u in data['source_units']])
        pytest.fail('Unexpected phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    await system.process_source(None,j,source['id'],allow_source_notes=True,preserve_all_sources=True,state_index_only=True)
    atoms=[v['atom'] for v in j.state['items'].values() if v['status']=='committed']
    assert phases==['extract','review','coverage']
    assert any(a['slot']=='answer_style' for a in atoms)
    assert not any(a['slot']=='task_requirement' for a in atoms)
    assert 'I want a four-week 10k training plan.' in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')


@pytest.mark.asyncio
async def test_state_only_cannot_discard_history_without_preservation_mode(tmp_path):
    from harness.atomic_system import process_source
    j=AtomicMemory(tmp_path,'2026-09-07');j.register(J['sources']['s01:0'])
    with pytest.raises(ValueError,match='complete original-source preservation'):
        await process_source(None,j,'s01:0',state_index_only=True)
