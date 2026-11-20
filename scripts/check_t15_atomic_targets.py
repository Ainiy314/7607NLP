"""Offline dev_002 state-target checks. Does NOT certify semantic quality."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))


def check(base):
    base=Path(base)
    def lines(name,slot,area='USER.md',subject='user'):
        return [s for s in read(base/(name+'.json')).get(area,'').splitlines()
                if re.search(r'\b'+re.escape(subject)+'/'+re.escape(slot)+r'/',s)]
    def has(name,slot,pattern,area='USER.md'):
        return any(re.search(pattern,s,re.I) for s in lines(name,slot,area))
    journal_path=base/'atomic_journal.json'
    if not journal_path.exists():journal_path=base/'workspace/memory/atomic_journal.json'
    j=read(journal_path)
    facts=[v['atom'] for v in j['facts'].values()]
    old=[v['atom'] for v in j['items'].values() if v['status']=='committed' and v['atom']['slot']=='deadline' and 's06:2' in v['atom']['source_ids'] and 's08:0' not in v['atom']['source_ids']]
    corrections=[a for a in facts if a['slot']=='deadline' and {'s06:2','s08:0'}<=set(a['source_ids'])]
    from harness.atomic_coverage import source_units
    from harness.source_notes import prove_source_note
    expected={(s['id'],u['id']) for s in j['sources'].values() if s['role']=='user' for u in source_units(s['text'])}
    literal=set();proof_errors=[]
    for i,item in j['items'].items():
        if item['status']!='committed' or item['atom']['slot']!='source_note':continue
        try:
            proof=prove_source_note(item['atom'],j['sources'][i.split('#')[0]])
            literal.add((proof['source_id'],proof['unit_id']))
        except (ValueError,KeyError,TypeError) as exc:proof_errors.append(dict(item_id=i,error=str(exc)))
    checks=dict(
        initial_employer_at_s02=has('memory_after_s02','employer',r'Northwind'),
        residence_updated_at_s07=has('memory_after_s07','residence',r'Tai Po') and not has('memory_after_s07','residence',r'Sheung Wan'),
        friday_course_at_s09=has('memory_after_s09','schedule',r'piano.*Friday') and not has('memory_after_s09','schedule',r'piano.*Monday.*(?:are on|on Monday)'),
        saturday_course_at_s11=has('memory_after_s11','schedule',r'piano.*Saturday'),
        employer_updated_immediately_at_s12=has('memory_after_s12','employer',r'Saltmarsh') and not has('memory_after_s12','employer',r'Northwind'),
        old_role_not_promoted_to_new_employer=not has('memory_c5','role',r'data analyst'),
        manager_updated_at_s13=has('memory_after_s13','manager',r'Wei Chen') and not has('memory_after_s13','manager',r'Grace Lin'),
        work_tool_updated_at_s13=has('memory_after_s13','work_tool',r'Tableau'),
        fish_diet_updated_at_s11=has('memory_after_s11','diet',r'fish') and not has('memory_after_s11','diet',r'vegetarian'),
        independent_allergy_retained=has('memory_c5','allergy',r'dairy'),
        original_project_deadline_replaced=bool(old) and len(corrections)==1 and all(not any(a==v for v in facts) for a in old) and all(a['scope']==corrections[0]['scope'] and a['entity']==corrections[0]['entity'] for a in old),
        deadline_not_used_as_project_expiry=bool(corrections) and corrections[0]['until'] is None,
        future_move_not_current_residence=has('memory_c5','residence',r'Tai Po') and has('memory_after_s16','planned_event',r'mov',area='memory/MEMORY.md'),
        shanghai_trip_expired_by_c3=not has('memory_c3','temporary_location',r'Shanghai',area='memory/MEMORY.md') and not has('memory_c3','temporary_location',r'Shanghai'),
        piano_pause_at_c3=has('memory_c3','status',r'piano.*December 10'),
        running_injury_at_s17=has('memory_after_s17','status',r'running.*November 29|no running until November 29'),
        running_injury_expired_at_c5=not has('memory_c5','status',r'running|ankle'),
        running_schedule_retained_after_expiry=has('memory_c5','schedule',r'running.*Friday|runs.*Friday'),
        exact_history_has_every_original_user_unit=expected<=literal and not proof_errors,
    )
    return dict(state_checks=checks,all_state_checks_pass=all(checks.values()),literal_source_units=len(literal),
        expected_source_units=len(expected),missing_exact_units=sorted(expected-literal),literal_proof_errors=proof_errors,
        semantic_audit_required=True,formal_acceptance=False,
        warning='Target checks are diagnostic string/identity checks, not entailment proof of every model atom. Original-source semantic audit remains mandatory.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();result=check(args.run)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
