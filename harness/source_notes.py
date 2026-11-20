"""Exact dated user quotations for missing useful declarations, not state updates."""
from harness.atomic_coverage import source_units


def source_note(source,unit):
    if source.get('role')!='user' or unit not in source_units(source['text']):
        raise ValueError('Source note requires an immutable original user unit')
    stamp=source.get('timestamp')
    prefix=('User source note [recorded='+stamp+']: ') if isinstance(stamp,str) and stamp else 'User source note: '
    text=prefix+unit['text']
    if len(text)>480 or '\n' in text or '\r' in text:
        raise ValueError('Whole source unit exceeds note bounds; never truncate evidence')
    return dict(kind='user_fact',subject='user',slot='source_note',entity='source_'+source['id'].replace(':','_'),
        scope='history:'+source['id'],text=text,source_ids=[source['id']],since=None,until=None,supersedes=[])


def validate_source_note(atom,sources):
    ids=atom.get('source_ids')
    if not isinstance(ids,list) or len(ids)!=1 or ids[0] not in sources:
        raise ValueError('Source note must cite exactly one original user message')
    source=sources[ids[0]]
    for unit in source_units(source['text']):
        try:
            if atom==source_note(source,unit):return
        except ValueError:
            continue
    raise ValueError('Source note must be an exact dated source unit, never paraphrased or personal state')
