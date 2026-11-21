"""Exact dated user quotations for missing useful declarations, not state updates."""
from harness.atomic_coverage import source_units
import hashlib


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


def prove_source_note(atom,source):
    """Independent exact-source check; proves utterance only, never world state.

    Deliberately does not call the constructor or its validator. A personal
    fact, paraphrase, inferred date, third-party source or replacement cannot
    obtain this proof.
    """
    expected=dict(kind='user_fact',subject='user',slot='source_note',entity='source_'+source['id'].replace(':','_'),
                  scope='history:'+source['id'],source_ids=[source['id']],since=None,until=None,supersedes=[])
    if source.get('role')!='user' or set(atom)!=set(expected)|{'text'} or any(atom.get(k)!=v for k,v in expected.items()):
        raise ValueError('Exact-quote proof forbids non-user evidence, dates, state or replacement')
    stamp=source.get('timestamp')
    prefix='User source note [recorded='+stamp+']: ' if isinstance(stamp,str) and stamp else 'User source note: '
    text=atom.get('text')
    if not isinstance(text,str) or not text.startswith(prefix):raise ValueError('Recorded timestamp/prefix mismatch')
    quotation=text[len(prefix):]
    matches=[u for u in source_units(source['text']) if quotation==source['text'][u['start']:u['end']]]
    if len(matches)!=1 or len(text)>480 or '\n' in text or '\r' in text:
        raise ValueError('Quotation is not one exact original bounded unit')
    return dict(verifier='exact_user_utterance_v1',source_id=source['id'],unit_id=matches[0]['id'],
                start=matches[0]['start'],end=matches[0]['end'],
                source_sha256=hashlib.sha256(source['text'].encode('utf-8')).hexdigest(),
                recorded_timestamp=stamp,asserts_current_world_state=False,allows_replacement=False)
