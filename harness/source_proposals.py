"""Conservative, source-grounded drafts; every result still needs semantic review.

No gold labels, user-specific names, dates, activity IDs or answer options.
These rules resolve three observed representation failures, not semantic truth.
"""
from copy import deepcopy
import re

MONTH=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)'
DUE=re.compile(r'\b(?:my|the)\s+(?:new\s+)?project\s+(?:is\s+)?due\s+(?:on\s+)?('+MONTH+r'\s+\d{1,2})\b',re.I)
DAY=r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)'
PERIOD=r'(?:\s+(?:mornings?|afternoons?|evenings?|nights?))?'
SCHEDULE_CHANGE=re.compile(r'\bmy\s+([a-z][a-z ]{0,60}?)\s+(?:(?:have|has)\s+)?moved\s+from\s+('+DAY+PERIOD+r')\s+to\s+('+DAY+PERIOD+r')\b',re.I)
FUTURE_MOVE=re.compile(r"\b(?:(?:i(?:'|’)m|i am|is|am)\s+moving\s+(?:flats|houses?|homes?)\s+in\s+(?:a few|\w+)\s+(?:days?|weeks?|months?)|(?:plans?|planning)\s+to\s+move\s+(?:flats|houses?|homes?)|will\s+move\s+(?:flats|houses?|homes?))\b",re.I)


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
            if proposal!=atom:
                result[index]=proposal;notes.append(dict(index=index,kind='explicit_due_date_property_only'))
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
