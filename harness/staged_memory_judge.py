"""Opt-in two-stage checkpoint judge. Preview is offline; --call-api enables requests."""
import argparse
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path

from harness import memory_judge as joint, runtime
from harness.citation_protocol import SOURCE_ID, PROTOCOLS, transport_schema, materialize_sources
from harness.memory_metrics import VERSION, digest, read_json, write_json, semantic_score
from harness.redundancy_groups import prepare_review, finalize_groups

PROTOCOL = 'staged-checkpoint-v1'
FACT_INSTRUCTION = '''
Facts stage: submit exactly one record_facts call (supersedes record_metrics).
Assess the entire requested inventory and preserve every atomic claim. Every
duplicate_of MUST be null. Do not decide redundancy here. This stage alone is
not a complete evaluation and must not be reported as a final redundancy score.
Before submitting, check source roles for every supported non-task_history
claim: it MUST cite original user evidence. For a reminder derived from a user
constraint, cite that user's constraint, even if an assistant proposed the
reminder. An assistant suggestion alone does not satisfy this requirement.
Do not fabricate a source ID or infer user acceptance from assistant text.
'''
GROUP_INSTRUCTION = '''Assess semantic redundancy of eligible claims only. Submit
exactly one record_groups call with groups: disjoint arrays of at least two IDs.
Group ONLY equivalent assertions with the same subject, scope, negation, time
and conditions, considering source and memory context. Shared words, partial
overlap, umbrella goals and their detailed constraints are not equivalence.
Omit singleton groups. Do not invent IDs or put a claim in multiple groups.
Do not alter fact verdicts. Return groups=[] if no eligible equivalent groups.
'''


def facts_schema(packet, citation_protocol):
    schema = transport_schema('checkpoint', citation_protocol)
    schema['properties']['claims']['items']['properties']['duplicate_of'] = dict(type='null')
    return schema


def identity_for(packet, model, effort, max_tokens, policy, citation_protocol):
    if packet['kind'] != 'checkpoint':
        raise ValueError('Staged protocol supports checkpoints only')
    identity = joint.request_identity(packet, model, effort, max_tokens, policy, citation_protocol)
    identity.update(checkpoint_evaluation_protocol=PROTOCOL,
        facts_schema_hash=digest(facts_schema(packet, citation_protocol)),
        facts_prompt_hash=digest(joint.prompt_for('checkpoint', policy, citation_protocol)+FACT_INSTRUCTION),
        grouping_prompt_hash=digest(GROUP_INSTRUCTION), grouping_serializer='ordered-disjoint-groups-v1')
    return identity


def validate_pending(packet, pending, identity):
    if pending.get('identity') != identity or pending.get('status') != 'facts_checked_redundancy_pending':
        raise ValueError('Pending facts belong to another request or stage')
    if pending.get('facts_identity') != facts_identity(identity):
        raise ValueError('Facts-stage identity mismatch')
    raw = pending['raw_facts']
    from jsonschema import validate, ValidationError
    try:
        validate(raw, facts_schema(packet, pending['citation_protocol']))
    except ValidationError as exc:
        raise ValueError('Invalid facts-stage schema') from exc
    canonical, audit = materialize_sources(packet, raw, pending['citation_protocol'])
    if canonical != pending['facts'] or audit != pending['citation_materialization']:
        raise ValueError('Pending facts materialization changed')
    prepare_review(packet, canonical)
    if pending['facts_hash'] != digest(canonical):
        raise ValueError('Pending facts hash mismatch')
    return canonical


def facts_identity(identity):
    return dict(protocol=PROTOCOL, stage='facts', parent_identity_hash=digest(identity),
                schema_hash=identity['facts_schema_hash'], prompt_hash=identity['facts_prompt_hash'])


def grouping_identity(identity, facts, schema):
    return dict(protocol=PROTOCOL, stage='groups', parent_identity_hash=digest(identity),
                facts_hash=digest(facts), schema_hash=digest(schema), prompt_hash=digest(GROUP_INSTRUCTION))


def validate_cache(packet, saved, identity):
    if saved.get('identity') != identity or saved.get('status') != 'validated':
        raise ValueError('Staged cache identity/status mismatch')
    facts = validate_pending(packet, saved['facts_pending'], identity)
    schema = dict(type='object', properties=dict(groups=prepare_review(packet, facts)['group_schema']),
                  required=['groups'], additionalProperties=False)
    if saved['grouping_identity'] != grouping_identity(identity, facts, schema):
        raise ValueError('Grouping result belongs to different facts')
    final = finalize_groups(packet, facts, saved['groups'])
    if final != saved['judgment']:
        raise ValueError('Staged cache result mismatch')
    return final


async def invoke(provider, request, name, output, label):
    with runtime.stage('memory_evaluation', label):
        response = await provider.chat_with_retry(**request)
    write_json(output / (label+'.response.json'), dict(finish=response.finish_reason,
        raw=response.content, tool_calls=[dict(name=t.name, arguments=t.arguments) for t in response.tool_calls]))
    if response.finish_reason in {'error', 'cancelled', 'length'}:
        raise ValueError('Incomplete stage output')
    if len(response.tool_calls) != 1 or response.tool_calls[0].name != name:
        raise ValueError('Expected exactly one '+name+' call')
    return deepcopy(response.tool_calls[0].arguments)


async def assess_checkpoint(provider, packet, model, effort, max_tokens, policy, citation_protocol,
                            cache, output, resume=None):
    identity = identity_for(packet, model, effort, max_tokens, policy, citation_protocol)
    key = digest(identity)
    cache, output = Path(cache), Path(output)
    existing = cache/(key+'.json')
    if existing.exists():
        validate_cache(packet, read_json(existing), identity)
        return key
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / 'input.json', packet)
    write_json(output / 'identity.json', identity)
    write_json(output / 'facts.identity.json', facts_identity(identity))
    common = dict(model=model, reasoning_effort=effort, max_tokens=max_tokens, temperature=0.0,
                  tool_choice='auto')
    try:
        if resume:
            pending = read_json(resume)
            facts = validate_pending(packet, pending, identity)
        else:
            request = dict(common, messages=[dict(role='user', content=joint.prompt_for('checkpoint', policy, citation_protocol)
                + FACT_INSTRUCTION+'\nDATA:\n'+json.dumps(packet, ensure_ascii=False))],
                tools=[dict(type='function', function=dict(name='record_facts',
                    description='Record all fact assessments; redundancy remains pending.', parameters=facts_schema(packet, citation_protocol)))])
            write_json(output / 'facts.request.json', request)
            raw = await invoke(provider, request, 'record_facts', output, 'facts')
            facts, audit = materialize_sources(packet, raw, citation_protocol)
            pending = dict(identity=identity, status='facts_checked_redundancy_pending',
                facts_identity=facts_identity(identity),
                citation_protocol=citation_protocol, raw_facts=raw, facts=facts,
                facts_hash=digest(facts), citation_materialization=audit,
                complete=False, metrics=None, attempt_directory=str(output))
            validate_pending(packet, pending, identity)
            write_json(output / 'facts.pending.json', pending)
        review = prepare_review(packet, facts)
        group_schema = dict(type='object', properties=dict(groups=review['group_schema']),
                            required=['groups'], additionalProperties=False)
        group_identity = grouping_identity(identity, facts, group_schema)
        write_json(output / 'groups.identity.json', group_identity)
        if review['eligible_claims']:
            claims = [dict(id=c['id'], unit_id=c['unit_id'], quote=c['quote'], verdict=c['verdict'],
                           category=c['category'], reason=c['reason']) for c in review['eligible_claims']]
            request = dict(common, messages=[dict(role='user', content=GROUP_INSTRUCTION+'\nDATA:\n'+
                json.dumps(dict(eligible_claims=claims, memory=packet['units'], sources=packet['sources']), ensure_ascii=False))],
                tools=[dict(type='function', function=dict(name='record_groups',
                    description='Record disjoint semantic-equivalence groups.', parameters=group_schema))])
            write_json(output / 'groups.request.json', request)
            raw_groups = await invoke(provider, request, 'record_groups', output, 'groups')
            from jsonschema import validate, ValidationError
            try:
                validate(raw_groups, group_schema)
            except ValidationError as exc:
                raise ValueError('Invalid group-stage schema') from exc
            groups = raw_groups['groups']
        else:
            groups = []
            write_json(output / 'groups.skipped.json', dict(reason='no eligible claims', groups=[]))
        result = finalize_groups(packet, facts, groups)
        saved = dict(identity=identity, status='validated', judgment=result, facts_pending=pending,
                     grouping_identity=group_identity, groups=groups,
                     resumed_from=str(resume) if resume else None)
        write_json(cache / (key+'.json'), saved)
        write_json(output / 'metrics.json', dict(protocol=PROTOCOL, complete=True,
                   metrics=semantic_score(packet, result), identity=identity))
        return key
    except (ValueError, KeyError, TypeError, RuntimeError) as exc:
        write_json(output / 'invalid.json', dict(identity=identity, error=str(exc), complete=False))
        raise


async def main_async(args):
    manifest = read_json(args.manifest)
    if manifest.get('version') != VERSION:
        raise ValueError('Manifest version mismatch')
    from harness.budget import UsageBudget
    UsageBudget({}, args.budget_usd, args.max_calls)
    selected = set(args.events or [])
    known = {r['event'] for r in manifest['packets']}
    if not selected <= known:
        raise ValueError('Unknown requested event')
    jobs = []
    for row in manifest['packets']:
        if selected and row['event'] not in selected:
            continue
        packet = read_json(Path(args.manifest).parent / row['path'])
        if packet['kind'] != 'checkpoint':
            continue
        identity = identity_for(packet, args.model, args.effort, args.max_tokens, args.policy, args.citation_protocol)
        existing = Path(args.cache)/(digest(identity)+'.json')
        if existing.exists():
            validate_cache(packet, read_json(existing), identity)
            continue
        jobs.append((row['event'], packet, identity))
    jobs = jobs[:args.max_packets]
    if args.resume_facts and len(jobs) != 1:
        raise ValueError('Resume requires exactly one checkpoint')
    plan = dict(protocol=PROTOCOL, call_api=args.call_api, jobs=[dict(event=e, identity=i) for e,p,i in jobs],
        budget_usd=args.budget_usd, max_calls=args.max_calls,
        note='Up to two stage calls per checkpoint, plus provider retries; facts alone have no final metrics.')
    write_json(Path(args.out)/'plan.json', plan)
    print(json.dumps(plan, indent=2))
    if not args.call_api or not jobs:
        return
    from nanobot.config.loader import load_config, resolve_config_env_vars
    from nanobot.providers.factory import make_provider
    provider = make_provider(resolve_config_env_vars(load_config(Path(args.config))), model=args.model)
    attempt = Path(args.out)/datetime.now(timezone.utc).strftime('attempt_%Y%m%dT%H%M%S_%fZ')
    attempt.mkdir(parents=True, exist_ok=False)
    runtime.install_ledger(attempt/'ledger.jsonl')
    prices = read_json(args.prices)
    runtime.install_budget(prices, args.budget_usd, args.max_calls, attempt/'budget_status.json')
    start = len(runtime.LEDGER)
    try:
        for event, packet, identity in jobs:
            await assess_checkpoint(provider, packet, args.model, args.effort, args.max_tokens,
                args.policy, args.citation_protocol, args.cache, attempt/event, args.resume_facts)
    finally:
        write_json(attempt/'usage.json', joint.evaluation_usage(runtime.LEDGER[start:], prices, 'peak'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['manifest', 'cache', 'out']:
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--events', nargs='+')
    parser.add_argument('--max-packets', type=int, default=1)
    parser.add_argument('--model', default='deepseek-flash')
    parser.add_argument('--effort', default='low')
    parser.add_argument('--max-tokens', type=int, default=32768)
    parser.add_argument('--policy', choices=joint.CHECKPOINT_POLICIES, default=joint.SCOPED_CHECKPOINT_POLICY)
    parser.add_argument('--citation-protocol', choices=PROTOCOLS, default=SOURCE_ID)
    parser.add_argument('--config', default='config/nanobot.local.json')
    parser.add_argument('--prices', default='config/prices.json')
    parser.add_argument('--budget-usd', type=float)
    parser.add_argument('--max-calls', type=int)
    parser.add_argument('--resume-facts')
    parser.add_argument('--call-api', action='store_true')
    args = parser.parse_args()
    if args.max_packets < 1 or args.max_tokens < 1:
        parser.error('packet and token limits must be positive')
    asyncio.run(main_async(args))


if __name__ == '__main__':
    main()
