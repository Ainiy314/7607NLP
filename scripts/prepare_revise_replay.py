"""Export evidence packets for scoped replay, never a runnable session restore."""
import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def prepare(run, user_path, out, sessions=(10, 15)):
    result = read(run/'result.json')
    assert result['input_sha256'] == hashlib.sha256(user_path.read_bytes()).hexdigest()
    user = read(user_path)
    history_path = run/'workspace/memory/history.jsonl'
    plan_path = run/'workspace/memory/revise_merge_plans.jsonl'
    history = [json.loads(s) for s in history_path.read_text(encoding='utf-8').splitlines() if s.strip()]
    plans = [json.loads(s) for s in plan_path.read_text(encoding='utf-8').splitlines() if s.strip()]
    packets = []
    for index in sessions:
        if not 2 <= index <= len(user['sessions']):
            raise ValueError('Replay session must have a saved predecessor')
        previous = result['sessions'][index-2]
        assert previous['dream'][-1].startswith('completed'), 'Prior session did not commit'
        before_path = run/f'memory_after_s{index-1:02}.json'
        before = read(before_path)
        plan = next(r for r in plans if r['cursor'] == index)
        # Validate retrieved line identities against the saved pre-session snapshot.
        for candidate in plan['candidates']:
            for target in candidate['related']:
                file, number = target['id'].rsplit(':', 1)
                assert before[file].splitlines()[int(number)-1] == target['text']
        packet = dict(session_id=f's{index:02}', now=user['sessions'][index-1]['date'],
            before_memory=before, archived_history=[h for h in history if h['cursor'] <= index],
            pending_history=[h for h in history if h['cursor'] == index],
            original_plan=plan, original_dialogue=user['sessions'][:index],
            evidence_only=True, api_calls=0, complete_runtime_restore=False,
            limitations=['Pre-session Markdown and saved archive/plan inputs are available.',
                        'Rejected intermediate edits and exact ephemeral Dream/provider state are not restored.',
                        'A new isolated stage replay is a development diagnostic, not continuation or full-run acceptance.'],
            source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in (user_path, before_path, history_path, plan_path)})
        out.mkdir(parents=True, exist_ok=True)
        target = out/f's{index:02}.json'
        if target.exists() and read(target) != packet:
            raise ValueError('Refusing to overwrite a different evidence packet')
        target.write_text(json.dumps(packet, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        packets.append(str(target))
    return packets


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--user', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--sessions', nargs='+', type=int, default=[10, 15])
    args = parser.parse_args()
    print(json.dumps(prepare(args.run, args.user, args.out, args.sessions), indent=2))
