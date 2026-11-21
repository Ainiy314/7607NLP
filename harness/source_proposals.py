"""Conservative, source-grounded drafts; every result still needs semantic review.

No gold labels, user-specific names, dates, activity IDs or answer options.
These rules resolve three observed representation failures, not semantic truth.
"""
from copy import deepcopy
import re
from harness.atomic_coverage import source_units,words
from harness.source_notes import source_note

MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
DUE=re.compile(r'\b(?:my|the)\s+(?:new\s+)?project\s+(?:is\s+)?due\s+(?:on\s+)?('+MONTH+r'\s+\d{1,2})\b',re.I)
DAY=r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)'
PERIOD=r'(?:\s+(?:mornings?|afternoons?|evenings?|nights?))?'
SCHEDULE_CHANGE=re.compile(r'\bmy\s+([a-z][a-z ]{0,60}?)\s+(?:(?:have|has)\s+)?moved\s+from\s+('+DAY+PERIOD+r')\s+to\s+('+DAY+PERIOD+r')\b',re.I)
FUTURE_MOVE=re.compile(r"\b(?:(?:i(?:'|’)m|i am|is|am)\s+moving\s+(?:flats|houses?|homes?)\s+in\s+(?:a few|\w+)\s+(?:days?|weeks?|months?)|(?:plans?|planning)\s+to\s+move\s+(?:flats|houses?|homes?)|will\s+move\s+(?:flats|houses?|homes?))\b",re.I)
QUOTED_NOTES=re.compile(r"\b(?:here are|these are)\s+(?:the|my)\s+notes\s*:\s*['‘](.+?)['’](?=\s|[.,!?]|$)",re.I|re.S)
REFERENCE_PERMISSION=re.compile(r'\b((?:the|this|that)\s+[a-z][a-z -]{0,30}?)\s+can\s+reference\s+([^.!?]+)',re.I)
FLAG_DEADLINE=re.compile(r'\bI\s+want\s+(?:the|this)\s+([a-z][a-z -]{0,30}?)\s+to\s+flag\s+the\s+deadline\b',re.I)
PREFERENCE=re.compile(r"\bI(?:['’]d| would)\s+rather\s+[^.!?]+[.!?]?",re.I)
AVAILABLE=re.compile(r'\b('+DAY+r')\s+(?:can|may)\s+(?:stay|remain|be)\s+(?:open|free|available)\b',re.I)
FIRST_WEEK=re.compile(r'(?i:\bmy\s+first\s+week\s+at\s+)([A-Z][A-Za-z0-9&.\'’-]*(?:\s+[A-Z][A-Za-z0-9&.\'’-]*){0,7})(?=\s+(?i:went|was|is|has|seems|feels)\b)')


def is_future_move(text):
    return bool(FUTURE_MOVE.search(text))


def current_schedule_matches(text,old):
    # A retained "moved from Friday to Saturday" is currently Saturday.
    # The historical Friday mention cannot authorize another Friday successor.
    current=re.findall(r'\bto\s+('+DAY+PERIOD+r')\b',text,re.I)
    if current:
        return current[-1].casefold()==old.casefold()
    return old.casefold() in text.casefold()


def propose_source_atoms(source,atoms,known_records):
    """Normalize unpublished drafts and nominate unrepresented explicit changes.

    Ambiguous identity never produces an extra state update. Existing published
    facts are not mutated; raw extraction is retained by the caller.
    """
    result=deepcopy(atoms)
    if source['role']!='user':
        return result,[]
    notes=[];records=list(known_records)
    employment=list(FIRST_WEEK.finditer(source['text']))
    if len(employment)==1:
        company=employment[0].group(1)
        existing=[(i,a) for i,a in enumerate(result) if isinstance(a,dict) and a.get('kind')=='user_fact'
                  and a.get('subject')=='user' and a.get('slot')=='employer' and a.get('entity')=='self'
                  and a.get('scope')=='personal' and company in a.get('text','')]
        for index,atom in existing:
            # Preserve replacement references, but never infer an exact start
            # date or title from a first-week report. Original timing survives
            # in dated source history. This draft still needs semantic review.
            proposal=deepcopy(atom)
            proposal.update(text='Works at '+company+'.',since=None,until=None)
            result[index]=proposal
            if proposal!=atom:notes.append(dict(index=index,kind='first_week_employer_only'))
        if not existing:
            previous=[r for r in records if all(r['atom'].get(k)==v for k,v in dict(
                kind='user_fact',subject='user',slot='employer',entity='self',scope='personal').items())]
            if len(previous)<=1:
                result.append(dict(kind='user_fact',subject='user',slot='employer',entity='self',scope='personal',
                    text='Works at '+company+'.',source_ids=[source['id']],since=None,until=None,
                    supersedes=[r['item_id'] for r in previous]))
                notes.append(dict(index=len(result)-1,kind='explicit_first_week_employer_update'))
    preferences=list(PREFERENCE.finditer(source['text']))
    if len(preferences)==1:
        literal=preferences[0].group(0)
        for index,atom in enumerate(result):
            if isinstance(atom,dict) and atom.get('slot')=='task_requirement' and len(words(literal)&words(atom.get('text','')))>=2:
                text='User said: '+literal
                if len(text)<=480 and atom['text']!=text:
                    atom['text']=text;notes.append(dict(index=index,kind='retain_exact_preference_qualifiers'))
    availability=list(AVAILABLE.finditer(source['text']))
    if len(availability)==1:
        weekday=availability[0].group(1).casefold()
        units=[u for u in source_units(source['text']) if availability[0].group(0) in u['text']]
        for index,atom in enumerate(result):
            if isinstance(atom,dict) and atom.get('slot')=='schedule' and atom.get('scope')=='personal':
                # A merged schedule draft can smuggle in a stronger calendar
                # claim even when its main activity has the correct weekday.
                # Remove only a trailing unsupported empty-calendar clause;
                # the original conditional remains in exact source history.
                tail=re.compile(r'(?:\s*[;,]\s*|\s+(?:and|so)\s+)'+re.escape(weekday)+r'\s+(?:is\s+(?:now\s+)?|now\s+)(?:open|free|available)[.!]?\s*$',re.I)
                text=tail.sub('',atom.get('text','')).rstrip(' .;')+'.'
                if text!=atom.get('text') and tail.search(atom.get('text','')):
                    atom['text']=text;notes.append(dict(index=index,kind='remove_unsupported_empty_calendar_tail'))
            if len(units)==1 and isinstance(atom,dict) and atom.get('slot')=='schedule' and atom.get('scope')=='personal' and atom.get('entity','').casefold()==weekday and not atom.get('supersedes'):
                try:
                    result[index]=source_note(source,units[0]);notes.append(dict(index=index,kind='permission_is_not_empty_calendar_state'))
                except ValueError:
                    pass
    # A repeated ingredient restriction can refer back to an established
    # allergy. Retain its actual user source instead of pretending the current
    # "no dairy" wording independently states an allergy diagnosis.
    for index,atom in enumerate(result):
        if not isinstance(atom,dict) or atom.get('kind')!='user_fact' or atom.get('slot')!='allergy' or 'source_ids' not in atom:
            continue
        prior=[r for r in records if all(r['atom'].get(k)==atom.get(k) for k in ['kind','subject','slot','entity','scope'])]
        anchors=(words(prior[0]['atom']['text'])-words('allergy allergic avoids user no intolerance constraint')) if len(prior)==1 else set()
        same_ingredient=bool(anchors & words(source['text']))
        if len(prior)==1 and 'allerg' not in source['text'].casefold() and same_ingredient:
            ids=list(dict.fromkeys([source['id'],*atom['source_ids'],*prior[0]['atom']['source_ids']]))
            if ids!=atom['source_ids']:
                atom['source_ids']=ids;notes.append(dict(index=index,kind='retain_prior_allergy_evidence_for_reference'))
    permission=list(REFERENCE_PERMISSION.finditer(source['text']))
    if len(permission)==1:
        subject,value=permission[0].groups()
        for index,atom in enumerate(result):
            if isinstance(atom,dict) and atom.get('slot')=='task_requirement' and not atom.get('supersedes') and 'reference' in atom.get('text','').casefold() and value.casefold() in atom['text'].casefold():
                text=subject.capitalize()+' may reference '+value+'.'
                if atom['text']!=text:
                    atom['text']=text;notes.append(dict(index=index,kind='preserve_permission_not_requirement'))
    dates=list(DUE.finditer(source['text']))
    if len(dates)==1:
        date=dates[0].group(1)
        for index,atom in enumerate(result):
            if not isinstance(atom,dict) or atom.get('kind')!='user_fact' or atom.get('subject')!='user' or atom.get('slot') not in {'deadline','project'}:
                continue
            if atom.get('supersedes') or date.casefold() not in atom.get('text','').casefold():
                continue  # Do not silently erase replacement references.
            linked=[r for r in records if all(r['atom'].get(k)==atom.get(k) for k in ['kind','subject','entity','scope']) and r['atom']['slot']=='project']
            if atom['slot']=='project' and len(linked)!=1:
                continue
            proposal=deepcopy(atom)
            proposal.update(slot='deadline',text='Project due '+date+'.',since=None,until=None)
            if linked:
                proposal['source_ids']=list(dict.fromkeys([source['id'],*atom['source_ids'],*linked[0]['atom']['source_ids']]))
            elif re.search(r'\bmy\s+project\s+',dates[0].group(0),re.I):
                # An unnamed work project is not the summary document itself.
                # Scope still identifies this interaction; no title is invented.
                proposal['entity']='project'
            if proposal!=atom:
                result[index]=proposal;notes.append(dict(index=index,kind='explicit_due_date_property_only'))
        flag=list(FLAG_DEADLINE.finditer(source['text']))
        if len(flag)==1 and not any(isinstance(a,dict) and a.get('slot')=='task_requirement' and 'flag' in a.get('text','').casefold() and 'deadline' in a['text'].casefold() for a in result):
            # Decomposition must preserve both sides of a bundled statement.
            owners={(a.get('entity'),a.get('scope')) for a in result if isinstance(a,dict)
                    and a.get('subject')=='user' and a.get('slot') in {'task_requirement','task_input'}
                    and a.get('scope')=='task:'+source['id'].split(':')[0]}
            if not owners:
                owners={(r['atom']['entity'],r['atom']['scope']) for r in records
                        if r['atom'].get('subject')=='user' and r['atom'].get('slot')=='task_requirement'
                        and r['atom'].get('scope')=='task:'+source['id'].split(':')[0]}
            if len(owners)==1:
                entity,scope=next(iter(owners))
                result.append(dict(kind='user_fact',subject='user',slot='task_requirement',entity=entity,scope=scope,
                    text='Wants the '+flag[0].group(1)+' to flag the project deadline of '+date+'.',
                    source_ids=[source['id']],since=None,until=None,supersedes=[]))
                notes.append(dict(index=len(result)-1,kind='preserve_deadline_presentation_requirement'))
    # Preserve quoted notes as scoped task INPUT, never as personal facts or
    # completed actions. Only one unambiguous already-proposed task owns them.
    quoted=list(QUOTED_NOTES.finditer(source['text']))
    owners={(a.get('entity'),a.get('scope')) for a in result if isinstance(a,dict)
            and a.get('kind')=='user_fact' and a.get('subject')=='user' and a.get('slot')=='task_requirement'
            and isinstance(a.get('scope'),str) and a['scope'].startswith('task:')}
    if len(quoted)==1 and len(owners)==1:
        entity,scope=next(iter(owners))
        for clause in quoted[0].group(1).split(';'):
            clause=' '.join(clause.split()).strip()
            if not clause or len(clause)>430:
                continue
            text='Quoted task input: '+clause
            clause_words=set(re.findall(r'[a-z0-9]+',clause.casefold()))
            if any(isinstance(a,dict) and a.get('slot')=='task_input' and a.get('scope')==scope
                   and clause_words<=set(re.findall(r'[a-z0-9]+',a.get('text','').casefold())) for a in result):
                continue
            result.append(dict(kind='user_fact',subject='user',slot='task_input',entity=entity,scope=scope,
                text=text,source_ids=[source['id']],since=None,until=None,supersedes=[]))
            notes.append(dict(index=len(result)-1,kind='preserve_quoted_task_input'))
    move=FUTURE_MOVE.search(source['text'])
    if move:
        for index,atom in enumerate(result):
            if isinstance(atom,dict) and atom.get('kind')=='user_fact' and atom.get('subject')=='user' and atom.get('slot')=='residence' and is_future_move(atom.get('text','')) and not atom.get('supersedes'):
                proposal=deepcopy(atom)
                proposal.update(slot='planned_event',entity='housing_move',scope='event:'+source['id'].split(':')[0],
                    text='Planned move: '+move.group(0)+'.',since=None,until=None)
                result[index]=proposal;notes.append(dict(index=index,kind='future_move_is_not_current_residence'))
    changes=list(SCHEDULE_CHANGE.finditer(source['text']))
    if len(changes)==1:
        match=changes[0];activity,old,new=match.groups()
        owners=[r for r in records if r['atom'].get('kind')=='user_fact' and r['atom'].get('subject')=='user'
                and r['atom'].get('slot')=='schedule' and r['atom'].get('scope')=='personal'
                and r['atom'].get('entity','').replace('_',' ') in activity.casefold()
                and current_schedule_matches(r['atom'].get('text',''),old)]
        if len(owners)==1:
            previous=owners[0];old_atom=previous['atom']
            present=any(isinstance(a,dict) and all(a.get(k)==old_atom.get(k) for k in ['kind','subject','slot','entity','scope']) for a in result)
            if not present:
                proposal=deepcopy(old_atom)
                proposal.update(text=activity.capitalize()+' moved from '+old+' to '+new+'.',
                    source_ids=[source['id']],since=None,until=None,supersedes=[previous['item_id']])
                result.append(proposal);notes.append(dict(index=len(result)-1,kind='explicit_known_activity_schedule_change'))
    return result,notes
