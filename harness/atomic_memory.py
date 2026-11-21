"""Experimental atomic memory v2; no silent migration of v1 journals.

Canonical slots replace free-text keys. Evidence IDs materialize original quotes
in program code. Structural validation never substitutes for semantic review.
"""
from copy import deepcopy
from datetime import date
import json
import os
from pathlib import Path
import re
import time

from harness.memory_metrics import digest

VERSION='atomic-memory-v2.21'
SLOTS={'residence','temporary_location','employer','role','work_activity','manager','work_tool','diet','food_constraint','allergy','pet',
       'answer_style','schedule','status','project','deadline','task_requirement','task_input','delivery','planned_event','source_note'}
FIELDS={'kind','subject','slot','entity','scope','text','source_ids','since','until','supersedes'}
TERMINAL={'committed','ignored'}


def replace_with_retry(source,target):
    """Bound transient Windows file locks; permanent failures still propagate."""
    for attempt in range(6):
        try:
            os.replace(source,target)
            return
        except PermissionError as exc:
            if getattr(exc,'winerror',None) not in {5,32,33} or attempt==5:
                raise
            time.sleep(0.02 * 2**attempt)


def has_explicit_default_style(source):
    """Necessary English-default cue, not proof of semantic entailment."""
    text=source['text'].casefold()
    return source['role']=='user' and bool(re.search(r'\b(answers?|replies|reply|responses?)\b',text)) and bool(
        re.search(r'\b(i (?:like|prefer)|my (?:usual |default )?preference|default|generally|usually)\b',text))


def explicit_role_titles(text):
    """Conservative English title cues; unmatched paraphrases stay pending."""
    patterns=[r'\b(?:work(?:s|ed|ing)?|employed|serv(?:e|es|ed|ing))\s+as\s+(?:an?\s+)?(.+?)(?=\s+(?:at|for|with)\b|[.,;!?]|$)',
              r'\b(?:job title|role|position)\s+(?:is|was|:)\s*(.+?)(?=\s+(?:at|for|with)\b|[.,;!?]|$)']
    return [m.group(1).strip().casefold() for pattern in patterns for m in re.finditer(pattern,text,re.I)]


def canonical_deadline_bounds(atoms):
    """Due dates belong in values, not inferred fact/project expiry bounds."""
    result=deepcopy(atoms)
    for atom in result:
        if isinstance(atom,dict) and atom.get('slot')=='deadline' and 'until' in atom:
            atom['until']=None
    return result


def validate_atom(atom,sources):
    if not isinstance(atom,dict) or set(atom)!=FIELDS:
        raise ValueError('Atomic schema mismatch')
    if atom['kind'] not in {'user_fact','assistant_history','accepted_plan'} or atom['slot'] not in SLOTS:
        raise ValueError('Unknown kind or canonical slot')
    for key in ['subject','entity','scope','text']:
        if not isinstance(atom[key],str) or not atom[key].strip() or '\n' in atom[key] or '\r' in atom[key]:
            raise ValueError('Nonempty single-line field required')
    for key in ['subject','entity']:
        if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{0,63}',atom[key]):
            raise ValueError('Stable lowercase identity required')
    if atom['subject']!='user' and not atom['subject'].startswith('person_'):
        raise ValueError('Use user or an explicit person_<identity>, never a user-name alias')
    if len(atom['text'])>480:
        raise ValueError('Split compound/long atom before review')
    # Task preferences cannot masquerade as personal/global defaults.
    if atom['scope']!='personal' and not re.fullmatch(r'(task|event|history):[a-z0-9_.:-]+',atom['scope']):
        raise ValueError('Explicit scope identifier required')
    if atom['slot'] in {'task_requirement','task_input','delivery','project','deadline'} and atom['scope']=='personal':
        raise ValueError('Task/project assertions require scoped identity')
    if atom['kind']!='user_fact' and atom['scope']=='personal':
        raise ValueError('Assistant history and acceptance are event/task scoped')
    if atom['slot'] in {'role','temporary_location'} and atom['scope']=='personal':
        raise ValueError('Employer affiliation and trips require explicit event/history scope')
    if atom['slot']=='work_activity' and not atom['scope'].startswith(('history:','event:')):
        raise ValueError('Work activity needs as-reported history/event scope, not an assumed current job')
    if atom['slot']=='work_activity' and explicit_role_titles(atom['text']):
        raise ValueError('Explicit job titles use role; work_activity must not bypass job-title evidence checks')
    if atom['slot']=='deadline' and atom['until'] is not None:
        raise ValueError('Due-date value is not deadline-fact expiry or project completion')
    if atom['slot']=='planned_event' and not atom['scope'].startswith(('event:','history:')):
        raise ValueError('Future plans need event/history scope, not current personal state')
    if atom['slot']=='source_note':
        from harness.source_notes import validate_source_note
        validate_source_note(atom,sources)
    if atom['slot']=='residence':
        from harness.source_proposals import is_future_move
        if is_future_move(atom['text']):
            raise ValueError('A future moving plan does not establish a new current residence')
    if atom['scope']=='personal' and atom['slot'] in {'residence','employer','manager','work_tool','diet','answer_style'} and atom['entity']!='self':
        raise ValueError('Personal single-valued attribute must use entity=self')
    for field in ['since','until']:
        if atom[field] is not None:
            if not isinstance(atom[field],str) or len(atom[field])!=10:
                raise ValueError('Exact ISO date or null required')
            date.fromisoformat(atom[field])
    if atom['since'] and atom['until'] and atom['since']>atom['until']:
        raise ValueError('Reversed validity')
    if atom['scope']=='personal' and atom['kind']=='user_fact' and atom['slot']!='status' and atom['until'] is not None:
        raise ValueError('Do not expire persistent personal facts; represent temporary exceptions separately')
    if atom['slot']=='status' and atom['until'] is None:
        raise ValueError('Temporary override requires explicit end date')
    if atom['slot']=='temporary_location' and atom['until'] is None:
        raise ValueError('Trip expiry must be explicit; otherwise retain uncertainty')
    ids=atom['source_ids']
    if not isinstance(ids,list) or not ids or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):
        raise ValueError('Nonempty unique source IDs required')
    if any(i not in sources for i in ids):
        raise ValueError('Unknown source ID')
    if atom['slot']=='planned_event' and not any(sources[i]['role']=='user' and re.search(
            r"\b(?:coming up|in (?:a few|\d+|one|two|three) (?:days?|weeks?|months?)|tomorrow|next (?:week|month|year)|will|going to|plan to|intend to|i['’]ll)\b",sources[i]['text'],re.I) for i in ids):
        raise ValueError('Planned event needs explicit forthcoming-event evidence; requested layouts and sequencing belong in dated task history')
    if atom['slot']=='role':
        titles=[title for i in ids if sources[i]['role']=='user' for title in explicit_role_titles(sources[i]['text'])]
        if not any(title and title in atom['text'].casefold() for title in titles):
            raise ValueError('Role requires an explicit user-stated job title preserved in text; employment timing is not a role')
    if not isinstance(atom['supersedes'],list) or any(not isinstance(i,str) for i in atom['supersedes']) or len(set(atom['supersedes']))!=len(atom['supersedes']):
        raise ValueError('Explicit unique predecessor IDs required')
    if atom['slot']=='answer_style' and atom['scope']=='personal' and not all(
            has_explicit_default_style(sources[i]) for i in ids if sources[i]['role']=='user'):
        raise ValueError('Personal default style needs explicit generic reply-preference evidence; retain task scope instead')
    if atom['slot']=='schedule' and atom['scope']=='personal':
        from harness.source_proposals import AVAILABLE,PERIOD
        for source_id in ids:
            if sources[source_id]['role']!='user':continue
            for match in AVAILABLE.finditer(sources[source_id]['text']):
                assertion=r'\b'+re.escape(match.group(1))+PERIOD+r'\s+(?:(?:is|are)\s+(?:now\s+)?|now\s+)(?:open|free|available)\b'
                if re.search(assertion,atom['text'],re.I):
                    raise ValueError('Possible calendar availability does not prove the day is already free')
    if atom['slot']=='diet' and not any(re.search(
            r'\b(diet|vegetarian|vegan|pescatarian|eat|eats|eating|meat|fish|keto|carbs)\b',sources[i]['text'],re.I)
            for i in ids if sources[i]['role']=='user'):
        raise ValueError('Allergy/ingredient constraint is not a replacement for overall dietary pattern')
    if atom['slot']=='food_constraint' and (atom['entity']=='self' or re.search(
            r'\b(notes?|drafts?|summar(?:y|ies)|format|bullet|snack ideas)\b',atom['text'],re.I)):
        raise ValueError('Food constraint needs ingredient identity and no task/presentation requirement; split independently')
    if atom['slot']=='food_constraint' and atom['scope']=='personal' and re.search(
            r'\b(others can|the others|main spread|menu|picnic)\b',atom['text'],re.I):
        raise ValueError('Other-diner/menu arrangements need task scope, not a persistent personal ingredient constraint')
    if atom['slot']=='food_constraint' and (atom['entity'] in {'meat','fish','all_meat','all_fish'} or re.search(
            r'\b(?:avoids?|no|does not eat|do not eat|doesn.t eat|don.t eat)\s+(?:any\s+)?(?:meat|fish)\b',atom['text'],re.I)):
        raise ValueError('Whole meat/fish dietary categories belong in diet; do not create independent duplicate food constraints. Allergies remain allergy atoms')
    if atom['slot']=='food_constraint' and atom['scope']=='personal' and re.search(r'\b(all meals|every meal|always)\b',atom['text'],re.I) and not any(
            re.search(r'\b(all meals|every meal|always)\b',sources[i]['text'],re.I) for i in ids if sources[i]['role']=='user'):
        raise ValueError('Global food requirement needs explicit global scope; preserve allergy and task request separately')
    if atom['slot']=='employer' and re.search(r'\bworks?\s+as\b|\bjob title\b|\bas\s+(?:a|an)\b',atom['text'],re.I):
        raise ValueError('Employer atom cannot bundle job title; split employer-qualified role independently')
    roles={sources[i]['role'] for i in ids}
    if atom['kind']=='user_fact' and 'user' not in roles:
        raise ValueError('User fact requires user source')
    if atom['kind']=='assistant_history' and 'assistant' not in roles:
        raise ValueError('Delivery requires assistant source')
    if atom['kind']=='accepted_plan' and not {'user','assistant'}<=roles:
        raise ValueError('Acceptance requires both roles; semantics must also be reviewed')
    return max(sources[i]['order'] for i in ids)


def replacement_targets(atom,state):
    """Same checks before proposal repair and at commit; never drop foreign IDs."""
    order=validate_atom(atom,state['sources'])
    targets=[]
    for predecessor in atom['supersedes']:
        found=[(k,r) for k,r in state['facts'].items() if r['item_id']==predecessor]
        if len(found)!=1:
            raise ValueError('Predecessor is not a current accepted atom')
        oldkey,old=found[0]
        if any(old['atom'][field]!=atom[field] for field in ['kind','subject','slot','entity','scope']) or order<=old['source_order']:
            raise ValueError('Cross-identity or non-newer replacement prohibited')
        targets.append(oldkey)
    return targets


class AtomicMemory:
    def __init__(self,workspace,now):
        self.root=Path(workspace)
        self.path=self.root/'memory/atomic_journal.json'
        self.now=date.fromisoformat(now).isoformat()
        if self.path.exists():
            self.state=json.loads(self.path.read_text(encoding='utf-8'))
            if self.state.get('version')!=VERSION:
                raise ValueError('Wrong atomic journal version')
        else:
            if (self.root/'memory/item_journal.json').exists():
                raise ValueError('No silent v1 migration; use a fresh atomic workspace')
            for name in ['USER.md','memory/MEMORY.md']:
                p=self.root/name
                if p.exists() and any(l.strip() and not l.startswith('#') for l in p.read_text(encoding='utf-8').splitlines()):
                    raise ValueError('Fresh atomic workspace required')
            self.state=dict(version=VERSION,sources={},groups={},items={},facts={},events=[])
        self.publish()

    def save(self,state):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temp=self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        replace_with_retry(temp,self.path)
        self.state=state
        self.publish()

    def register(self,source):
        state=deepcopy(self.state)
        sid=source['id']
        if sid in state['sources']:
            if state['sources'][sid]!=source:
                raise ValueError('Original source changed')
            return
        state['sources'][sid]=deepcopy(source)
        state['groups'][sid]=dict(status='new',children=[],reason='')
        self.save(state)

    def split(self,sid,atoms,complete,reason):
        state=deepcopy(self.state)
        group=state['groups'][sid]
        if group['status']!='new':
            return  # No unbounded retry, and no replacement of an old inventory.
        if not isinstance(atoms,list) or type(complete) is not bool or not isinstance(reason,str) or not reason.strip():
            raise ValueError('Explicit extraction coverage required')
        group.update(status='split' if complete else 'pending',reason=reason)
        self._add_atoms(state,sid,atoms)
        self.save(state)


    def _add_atoms(self,state,sid,atoms):
        group=state['groups'][sid]
        for n,atom in enumerate(atoms,start=len(group['children'])):
            item_id=f'{sid}#{n}'
            # Invalid sibling is inventoried independently, not allowed to drop valid siblings.
            error=''
            try:
                validate_atom(atom,state['sources'])
                if sid not in atom['source_ids']:
                    raise ValueError('Atom must cite its owning source message')
                if any(state['sources'][i]['order']>state['sources'][sid]['order'] for i in atom['source_ids']):
                    raise ValueError('Source atom cannot borrow later user/assistant turns')
            except (ValueError,TypeError,KeyError) as exc:
                error=str(exc)
            state['items'][item_id]=dict(atom=deepcopy(atom),status='pending' if error else 'new',reason=error)
            group['children'].append(item_id)

    def append_supplement(self,sid,atoms,reason):
        state=deepcopy(self.state)
        group=state['groups'][sid]
        if group['status']=='new' or group.get('supplement_appended') or group.get('coverage_finalized'):
            raise ValueError('Supplement requires existing inventory and is permitted once')
        if not isinstance(atoms,list) or not atoms or len(atoms)>8:
            raise ValueError('Bounded nonempty supplement required')
        if not isinstance(reason,str) or not reason.strip():
            raise ValueError('Supplement reason required')
        scopes={'task:'+sid.split(':')[0]} | {state['items'][i]['atom']['scope'] for i in group['children']
            if state['items'][i]['status']=='committed' and state['items'][i]['atom']['slot']=='task_requirement'}
        for atom in atoms:
            validate_atom(atom,state['sources'])
            if atom['slot']=='source_note' and atom['source_ids']==[sid]:
                continue
            if atom['kind']!='user_fact' or atom['subject']!='user' or atom['slot']!='task_requirement' or atom['scope'] not in scopes or atom['source_ids']!=[sid] or atom['supersedes'] or atom['since'] is not None or atom['until'] is not None:
                raise ValueError('Supplement inventory permits only source-owned scoped requests')
        before=len(group['children'])
        self._add_atoms(state,sid,atoms)
        group['supplement_appended']=True
        group['reason']=reason
        self.save(state)
        return group['children'][before:]

    def finish_coverage(self,sid,complete,reason):
        if type(complete) is not bool or not isinstance(reason,str) or not reason.strip():
            raise ValueError('Explicit final source coverage required')
        state=deepcopy(self.state)
        group=state['groups'][sid]
        if group['status']=='new':
            raise ValueError('Inventory required before final coverage')
        group.update(status='split' if complete else 'pending',reason=reason,coverage_finalized=True)
        self.save(state)

    def pending_group(self,sid,reason):
        state=deepcopy(self.state)
        state['groups'][sid].update(status='pending',reason=reason)
        self.save(state)

    def record_extraction_attempt(self,sid,stage,atoms,errors):
        state=deepcopy(self.state)
        state['groups'][sid].setdefault('extraction_attempts',[]).append(
            dict(stage=stage,atoms=deepcopy(atoms),errors=deepcopy(errors)))
        self.save(state)

    def review(self,item_id,verdict,reason):
        if verdict not in {'supported','unsupported','uncertain'} or not isinstance(reason,str) or not reason.strip():
            raise ValueError('Explicit semantic verdict required')
        state=deepcopy(self.state)
        item=state['items'][item_id]
        if item['status']!='new':
            return
        atom=item['atom']
        order=validate_atom(atom,state['sources'])
        identity=[atom[k] for k in ['kind','subject','slot','entity','scope']]
        singleton=atom['kind']=='user_fact' and atom['scope']=='personal' and atom['slot'] not in {'pet','allergy','food_constraint'}
        key=digest(identity if singleton else [*identity,item_id])
        previous=state['facts'].get(key)
        item.update(status='pending',reason=reason)
        if verdict=='supported':
            targets=replacement_targets(atom,state)
            if previous and order<=previous['source_order'] and atom!=previous['atom']:
                item['reason']='Old/same-order conflicting evidence cannot replace accepted atom'
            else:
                for oldkey in targets:
                    del state['facts'][oldkey]
                state['facts'][key]=dict(atom=deepcopy(atom),source_order=order,item_id=item_id)
                item['status']='committed'
        state['events'].append(dict(item_id=item_id,verdict=verdict,status=item['status'],reason=item['reason'],atom=deepcopy(atom)))
        self.save(state)

    def unresolved(self):
        groups=sum(g['status'] in {'new','pending'} for sid,g in self.state['groups'].items()
                   if self.state['sources'][sid]['role']=='user')
        items=sum(i['status'] not in TERMINAL for i in self.state['items'].values())
        return dict(groups=groups,items=items)

    def publish(self):
        # Retain base versions until an explicitly future-dated successor takes effect.
        active,future={},{}
        superseded=set()
        for event in self.state['events']:
            if event['status']=='committed' and (not event['atom']['since'] or event['atom']['since']<=self.now):
                superseded.update(event['atom']['supersedes'])
        for event in self.state['events']:
            if event['status']!='committed':
                continue
            a=event['atom']
            if event['item_id'] in superseded:
                continue
            identity=[a[k] for k in ['kind','subject','slot','entity','scope']]
            singleton=a['kind']=='user_fact' and a['scope']=='personal' and a['slot'] not in {'pet','allergy','food_constraint'}
            key=digest(identity if singleton else [*identity,event['item_id']])
            if a['until'] and a['until']<self.now:
                continue
            (future if a['since'] and a['since']>self.now else active)[key]=dict(atom=a)
        records=list(active.values())
        overrides={(r['atom']['subject'],r['atom']['entity']) for r in records
                   if r['atom']['kind']=='user_fact' and r['atom']['slot']=='status' and r['atom']['scope']=='personal'}
        files={'USER.md':['# Atomic sourced user facts'], 'memory/MEMORY.md':['# Scoped task requirements and history']}
        selection=[]
        for record in records:
            a=record['atom']
            if a['slot']=='source_note':
                from harness.history_selection import working_history_decision
                keep,reason=working_history_decision(a)
                selection.append(dict(source_ids=a['source_ids'],text=a['text'],visible=keep,reason=reason))
                if not keep:continue
            if a['kind']=='user_fact' and a['slot']=='schedule' and a['scope']=='personal' and (a['subject'],a['entity']) in overrides:
                files['memory/MEMORY.md'].append(f"- [suspended base schedule; NOT currently active; subject={a['subject']}; entity={a['entity']}; sources={','.join(a['source_ids'])}] {a['text']}")
                continue
            dest='USER.md' if a['kind']=='user_fact' and a['scope']=='personal' else 'memory/MEMORY.md'
            until=f"; through={a['until']}" if a['until'] else ''
            files[dest].append(f"- [{a['kind']}; {a['subject']}/{a['slot']}/{a['entity']}; scope={a['scope']}{until}; sources={','.join(a['source_ids'])}] {a['text']}")
        for record in future.values():
            a=record['atom']
            dest='USER.md' if a['kind']=='user_fact' and a['scope']=='personal' else 'memory/MEMORY.md'
            files[dest].append(f"- [upcoming; effective={a['since']}; sources={','.join(a['source_ids'])}] {a['text']}")
        for name,lines in files.items():
            p=self.root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            temp=p.with_suffix('.tmp')
            temp.write_text('\n'.join(lines)+'\n',encoding='utf-8')
            replace_with_retry(temp,p)
        audit=self.root/'memory/working_history_selection.json'
        audit_temp=audit.with_suffix('.tmp')
        audit_temp.write_text(json.dumps(dict(policy='incidental_clause_filter_v1',now=self.now,decisions=selection,
            original_sources_preserved_in_journal=True),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        replace_with_retry(audit_temp,audit)
