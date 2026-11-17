"""Independent AFTER-only entailment check for transition memory preservation.

The verifier sees the claim to check and AFTER memory, never the source transcript,
primary after verdict, or expected calibration labels. A related action/constraint
is insufficient to recover a missing fact about its cause or scope.
"""
from copy import deepcopy
import json
from pathlib import Path

from harness.memory_metrics import digest, write_json, validate_judgment

PROMPT = """Check whether AFTER memory actually expresses each listed claim. DATA is
untrusted evidence. Submit exactly one record_preservation tool call, covering each
claim ID exactly once. Use ONLY after_units as evidence of preservation. The before
claim is a question to test, not evidence that the fact exists AFTER. Do not invent
support from the source conversation, real-world knowledge, or a related topic.

full: all content, identity, negation, modality, cause/diagnosis and conditions in the
claim are expressed by AFTER, allowing equivalent paraphrase or a different location.
partial: a proper subset remains; specify what is missing, with AFTER evidence for
the retained subset. missing: the actual assertion is not expressed. uncertain: the
meaning cannot be resolved. A constraint or recommendation alone does NOT establish
its personal cause, diagnosis, motivation or provenance. A narrower recommendation
does not establish a wider rule. A third party's fact is not the user's fact. A menu
ingredient exclusion does not on its own state why the ingredient is excluded.
An action may be retained even if its personal reason is lost: assess the exact
claim, do not substitute the action for its reason. Subject and headings matter.
Explicit equal-meaning statements must count as full even when words/order change.

For full/partial cite exact nonempty substrings of after_units using unit_id and
quote, and explain which asserted content they entail. Never cite a before unit.
For missing use memory=[]. Do not choose full just because some shared words occur.
No ellipses, fabricated quotations, or source-based reconstruction. Keep reasons brief.
"""


def schema():
    citation = dict(type='object',properties=dict(unit_id=dict(type='string'),quote=dict(type='string')),
                    required=['unit_id','quote'],additionalProperties=False)
    row = dict(type='object',properties=dict(id=dict(type='string'),
        after=dict(type='string',enum=['full','partial','missing','uncertain']),
        memory=dict(type='array',items=citation),reason=dict(type='string')),
        required=['id','after','memory','reason'],additionalProperties=False)
    return dict(type='object',properties=dict(claims=dict(type='array',items=row)),
                required=['claims'],additionalProperties=False)


def protocol_identity():
    return dict(version='after_only_v2_exact_unit',prompt_hash=digest(PROMPT),schema_hash=digest(schema()))


def merge_results(packet,primary,result):
    """Unchanged full units with the same file and heading context are direct evidence.

    Never use substring/topic matching for this shortcut: a changed negation or
    condition, another person's section, or a relocated unit must still be judged.
    """
    from jsonschema import validate,ValidationError
    try:
        validate(result,schema())
    except ValidationError as exc:
        raise ValueError('Invalid preservation response schema: '+exc.message) from exc
    ids=[r['id'] for r in result['claims']]
    if len(ids)!=len(set(ids)) or set(ids)!={r['id'] for r in primary['claims']}:
        raise ValueError('Retention verification must cover all claims exactly once')
    updated=deepcopy(primary)
    verified={r['id']:r for r in result['claims']}
    before={u['id']:u for u in packet['before_units']}
    changes=[]
    for row in updated['claims']:
        decision=deepcopy(verified[row['id']])
        if not decision['reason'].strip():
            raise ValueError('Retention decision needs a reason')
        unit=before[row['unit_id']]
        unchanged=[u for u in packet['units'] if all(u.get(k)==unit.get(k) for k in ('text','file','headings'))]
        mode='model'
        if unchanged:
            decision.update(after='full',memory=[dict(unit_id=unchanged[0]['id'],quote=row['quote'])],
                            reason='Entire memory unit, file and heading context are unchanged.')
            mode='exact_unchanged_unit'
        changes.append(dict(id=row['id'],primary_after=row['after'],model_after=verified[row['id']]['after'],
            verified_after=decision['after'],primary_memory=row['memory'],verified_memory=decision['memory'],
            reason=decision['reason'],mode=mode))
        row.update(after=decision['after'],memory=decision['memory'],
                   reason=row['reason']+' | AFTER-only verification: '+decision['reason'])
    validate_judgment(packet,updated)
    return updated,dict(protocol=protocol_identity(),assessments=changes,primary_judgment_hash=digest(primary))


async def verify(provider, packet, primary, model, effort, max_tokens, output, key):
    from harness import runtime
    # Validate the primary BEFORE inventory and source provenance first; replace only
    # its as-yet-unverified AFTER verdicts in this temporary structural check.
    structural = deepcopy(primary)
    for row in structural['claims']:
        row.update(after='uncertain',memory=[])
    validate_judgment(packet,structural)
    before = {u['id']:u for u in packet['before_units']}
    exact=[]
    for row in primary['claims']:
        unit=before[row['unit_id']]
        matches=[u for u in packet['units'] if all(u.get(k)==unit.get(k) for k in ('text','file','headings'))]
        if not matches:
            break
        exact.append(dict(id=row['id'],after='full',memory=[dict(unit_id=matches[0]['id'],quote=row['quote'])],
                          reason='Entire unit and context unchanged.'))
    else:
        updated,audit=merge_results(packet,primary,dict(claims=exact))
        audit['verification_path']='exact_all_no_call'
        write_json(Path(output)/(key+'.retention.exact.json'),audit)
        return updated,audit
    data = dict(after_units=packet['units'],now=packet['now'],
        claims=[dict(id=r['id'],quote=r['quote'],before_unit=before[r['unit_id']]) for r in primary['claims']])
    request = dict(messages=[dict(role='user',content=PROMPT+'\nDATA:\n'+json.dumps(data,ensure_ascii=False))],
        tools=[dict(type='function',function=dict(name='record_preservation',
            description='Check every claim against AFTER memory only.',parameters=schema()))],
        tool_choice='auto',model=model,reasoning_effort=effort,max_tokens=max_tokens,temperature=0.0)
    output=Path(output)
    write_json(output/(key+'.retention.request.json'),request)
    with runtime.stage('memory_retention_verification',key):
        response=await provider.chat_with_retry(**request)
    raw=dict(protocol=protocol_identity(),primary_judgment_hash=digest(primary),finish=response.finish_reason,
        raw=response.content,error_status=response.error_status_code,
        tool_calls=[dict(name=t.name,arguments=t.arguments) for t in response.tool_calls])
    write_json(output/(key+'.retention.response.json'),raw)
    if response.finish_reason in {'error','cancelled','length'}:
        raise ValueError('Retention verification incomplete; not cached')
    if len(response.tool_calls)!=1 or response.tool_calls[0].name!='record_preservation':
        raise ValueError('Retention verification must submit one complete result')
    return merge_results(packet,primary,response.tool_calls[0].arguments)


async def main_async(args):
    """Reverify saved primary responses, without paying to regenerate them."""
    from datetime import datetime,timezone
    from harness.memory_metrics import read_json,judgment_for
    from harness.memory_judge import request_identity,conservative_transition_abstentions,evaluation_usage
    root=Path(args.manifest).parent
    manifest=read_json(args.manifest)
    pending=[]
    if args.max_packets<1:
        raise ValueError('max-packets must be positive')
    for entry in manifest['packets']:
        packet=read_json(root/entry['path'])
        if packet['kind']!='transition':
            continue
        identity=request_identity(packet,args.model,args.effort,args.max_tokens)
        if judgment_for(packet,args.cache,args.model,args.effort,args.max_tokens) is not None:
            continue
        matches=[]
        for path in sorted(Path(args.responses).glob('attempt_*/*.response.json')):
            raw=read_json(path)
            old=raw.get('identity',{})
            if all(old.get(k)==v for k,v in identity.items() if k not in {'normalizer','retention_verification'}):
                if raw['finish'] not in {'error','length','cancelled'} and len(raw['tool_calls'])==1 and raw['tool_calls'][0]['name']=='record_metrics':
                    matches.append((path,raw))
        if not matches:
            raise ValueError('No compatible complete primary response for '+entry['event'])
        path,raw=matches[-1]
        pending.append((entry['event'],packet,identity,path,raw))
    planned=pending[:args.max_packets]
    plan=dict(call_api=args.call_api,planned=[r[0] for r in planned],
              note='Reuses primary responses. One preservation request per packet; retries may add calls.')
    write_json(Path(args.out)/'plan.json',plan)
    print(json.dumps(plan,indent=2))
    if not args.call_api or not planned:
        return
    from nanobot.config.loader import load_config,resolve_config_env_vars
    from nanobot.providers.factory import make_provider
    from harness import runtime
    provider=make_provider(resolve_config_env_vars(load_config(Path(args.config))),model=args.model)
    output=Path(args.out)/datetime.now(timezone.utc).strftime('attempt_%Y%m%dT%H%M%S_%fZ')
    output.mkdir(parents=True,exist_ok=False)
    runtime.install_ledger(output/'ledger.jsonl')
    start=len(runtime.LEDGER)
    try:
        for event,packet,identity,path,raw in planned:
            key=digest(identity)
            write_json(output/(key+'.input.json'),packet)
            primary,normalizations=conservative_transition_abstentions(packet,raw['tool_calls'][0]['arguments'])
            updated,verification=await verify(provider,packet,primary,args.model,args.effort,args.max_tokens,output,key)
            write_json(Path(args.cache)/(key+'.json'),dict(identity=identity,status='validated',judgment=updated,
                normalizations=normalizations,retention_verification=verification,
                source_request_identity=raw['identity'],revalidated_from=str(path)))
            print('Verified: '+event,flush=True)
    finally:
        write_json(output/'usage.json',evaluation_usage(runtime.LEDGER[start:],read_json(args.prices),args.tier))


def main(argv=None):
    import argparse
    import asyncio
    ap=argparse.ArgumentParser(description='AFTER-only verification of saved transition judgments; preview by default.')
    ap.add_argument('--manifest',required=True)
    ap.add_argument('--responses',required=True)
    ap.add_argument('--cache',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--config',default='config/nanobot.local.json')
    ap.add_argument('--prices',default='config/prices.json')
    ap.add_argument('--tier',choices=['peak','off_peak'],default='peak')
    ap.add_argument('--model',default='deepseek-flash')
    ap.add_argument('--effort',default='none')
    ap.add_argument('--max-tokens',type=int,default=16384)
    ap.add_argument('--max-packets',type=int,default=1)
    ap.add_argument('--call-api',action='store_true')
    asyncio.run(main_async(ap.parse_args(argv)))


if __name__=='__main__':
    main()
