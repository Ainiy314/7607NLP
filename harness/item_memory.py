"""Versioned per-item journal and deterministic publication for an opt-in candidate."""
from copy import deepcopy
from datetime import date
import json
import os
from pathlib import Path

from harness.memory_metrics import digest

VERSION = 'item-memory-v1'
TERMINAL = {'committed', 'ignored'}


def verify_proposal(proposal, sources):
    required = {'action', 'kind', 'subject', 'attribute', 'scope', 'text', 'sources', 'valid_until'}
    if not isinstance(proposal, dict) or set(proposal) != required:
        raise ValueError('Unexpected proposal fields')
    if proposal['action'] not in {'upsert', 'ignore'}:
        raise ValueError('Unknown action')
    if proposal['kind'] not in {'user_fact', 'assistant_history', 'accepted_plan'}:
        raise ValueError('Unknown fact type')
    for field in ('subject', 'attribute', 'scope', 'text'):
        if not isinstance(proposal[field], str) or not proposal[field].strip():
            raise ValueError('Empty fact field')
        if '\n' in proposal[field] or '\r' in proposal[field]:
            raise ValueError('One line per fact field')
    if proposal['valid_until'] is not None:
        date.fromisoformat(proposal['valid_until'])
    refs = proposal['sources']
    if not isinstance(refs, list) or not refs:
        raise ValueError('Source evidence required, including ignored items')
    roles, orders, seen = set(), [], set()
    for cite in refs:
        if not isinstance(cite, dict) or set(cite) != {'id', 'quote'}:
            raise ValueError('Invalid citation')
        source = sources.get(cite['id'])
        if (source is None or cite['id'] in seen or not isinstance(cite['quote'], str)
                or not cite['quote'].strip() or cite['quote'] not in source['text']):
            raise ValueError('Unknown, duplicate or fabricated source')
        seen.add(cite['id'])
        roles.add(source['role'])
        orders.append(source['order'])
    if proposal['kind'] == 'user_fact' and 'user' not in roles:
        raise ValueError('User facts require user evidence')
    if proposal['kind'] == 'assistant_history' and 'assistant' not in roles:
        raise ValueError('Assistant delivery history requires assistant evidence')
    if proposal['kind'] == 'accepted_plan' and not {'user', 'assistant'} <= roles:
        raise ValueError('Accepted plans require user acceptance and assistant plan evidence')
    return max(orders)


class ItemMemory:
    def __init__(self, workspace, now):
        self.workspace = Path(workspace)
        self.path = self.workspace/'memory/item_journal.json'
        self.now = date.fromisoformat(now).isoformat()
        if self.path.exists():
            self.state = json.loads(self.path.read_text(encoding='utf-8'))
            if self.state.get('version') != VERSION:
                raise ValueError('Wrong journal version')
        else:
            for rel in ('USER.md', 'memory/MEMORY.md'):
                p = self.workspace/rel
                if p.exists() and any(l.strip() and not l.lstrip().startswith('#') for l in p.read_text(encoding='utf-8').splitlines()):
                    raise ValueError('Fresh candidate workspace required; no silent legacy migration')
            self.state = dict(version=VERSION, entries={}, items={}, facts={}, events=[])
        self.publish()  # Recover publication after interrupted writes from durable journal.

    def save(self, state):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temporary, self.path)
        self.state = state
        self.publish()

    def register(self, entries):
        state = deepcopy(self.state)
        for entry in entries:
            cursor = str(entry['cursor'])
            content_hash = digest(entry['content'])
            if cursor in state['entries']:
                if state['entries'][cursor]['hash'] != content_hash:
                    raise ValueError('Archive identity changed')
                continue
            ids = []
            for index, line in enumerate(entry['content'].splitlines()):
                if not line.strip() or line.lstrip().startswith('#'):
                    continue
                key = f'{cursor}:{index}'
                ids.append(key)
                state['items'][key] = dict(text=line, status='new', attempts=0, cursor=entry['cursor'])
            state['entries'][cursor] = dict(hash=content_hash, items=ids)
        self.save(state)

    def apply(self, item_id, proposal, verdict, reason, sources):
        proposal = deepcopy(proposal)
        state = deepcopy(self.state)
        item = state['items'][item_id]
        if item['status'] in TERMINAL:
            return item['status']
        if verdict not in {'supported', 'unsupported', 'uncertain'}:
            raise ValueError('Invalid reviewer verdict')
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError('Review reason required')
        source_order = verify_proposal(proposal, sources) if proposal is not None else None
        bindings = state.setdefault('source_fingerprints', {})
        for source_id, source in sources.items():
            fingerprint = digest(source)
            if source_id in bindings and bindings[source_id] != fingerprint:
                raise ValueError('Source identity changed')
            bindings[source_id] = fingerprint
        item['attempts'] += 1
        item.update(proposal=proposal, reason=reason, status='pending')
        if verdict == 'supported' and proposal is not None:
            if proposal['action'] == 'ignore':
                item['status'] = 'ignored'
            else:
                # kind and scope prevent a delivered plan from replacing a user preference.
                key = digest([proposal[k] for k in ('kind', 'subject', 'attribute', 'scope')])
                previous = state['facts'].get(key)
                if previous and source_order <= previous['source_order'] and proposal != previous['proposal']:
                    item['reason'] = 'Older or same-order evidence cannot replace a newer different assertion'
                else:
                    state['facts'][key] = dict(proposal=proposal, source_order=source_order, item_id=item_id)
                    item['status'] = 'committed'
        state['events'].append(dict(item_id=item_id, verdict=verdict, status=item['status'],
                                    reason=item['reason'], proposal=proposal))
        self.save(state)
        return item['status']

    def contiguous_cursor(self):
        cursor = 0
        while str(cursor+1) in self.state['entries']:
            ids = self.state['entries'][str(cursor+1)]['items']
            if any(self.state['items'][i]['status'] not in TERMINAL for i in ids):
                break
            cursor += 1
        return cursor

    def publish(self):
        files = {'USER.md':['# Verified user assertions'],
                 'memory/MEMORY.md':['# Sourced task history and accepted plans']}
        for record in self.state['facts'].values():
            p = record['proposal']
            if p['valid_until'] and p['valid_until'] < self.now:
                continue  # Journal retains expired records; active rendering excludes them.
            dest = 'USER.md' if p['kind'] == 'user_fact' else 'memory/MEMORY.md'
            refs = ', '.join(c['id'] for c in p['sources'])
            until = f"; through {p['valid_until']}" if p['valid_until'] else ''
            files[dest].append(f"- [{p['kind']}; scope={p['scope']}{until}; sources={refs}] {p['text']}")
        for rel, lines in files.items():
            target = self.workspace/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix('.tmp')
            temporary.write_text('\n'.join(lines)+'\n', encoding='utf-8')
            os.replace(temporary, target)
