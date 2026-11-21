"""Explicit extension proposal: four-source deadline check then one full replay.

The prior two diagnostics stay failed. No API call without scope reallocation.
"""
import argparse
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_t15_final_package as base

ROOT=base.ROOT
IDS=['s03:2','s06:0','s06:2','s08:0']
OUT=ROOT/'artifacts/t15/v212_completion'
WORK=ROOT/'runs/t15/v212_completion'
CAPS={'diagnostic1':(.1,40),'full':(3.5,600)}


def actual_prior_usage():
    original=base.read(ROOT/'artifacts/t15/r513/delivery.json')['original_package_total']
    diagnostics=[base.read(ROOT/('artifacts/t15/final_verification_package/'+p+'/usage.json')) for p in ['diagnostic1','diagnostic2']]
    return dict(responses=original['responses']+sum(p['calls'] for p in diagnostics),
                estimated_usd=original['estimated_usd']+sum(p['uncached_estimate_usd'] for p in diagnostics),
                cap_responses=1800,cap_usd=5)


def configure():
    base.OUT=OUT;base.WORK=WORK;base.IDS=IDS;base.CAPS=CAPS;base.prior_usage=actual_prior_usage


def freeze(phase):
    base.freeze(phase)
    receipt=base.read(OUT/phase/'freeze.json')
    paths=[Path(__file__),ROOT/'tests/test_t15_deadline_completion.py']
    for path in paths:receipt['hashes'][path.relative_to(ROOT).as_posix()]=base.sha(path)
    base.write(OUT/phase/'freeze.json',receipt)
    with zipfile.ZipFile(OUT/phase/'frozen_sources.zip','a',zipfile.ZIP_DEFLATED) as archive:
        for path in paths:archive.write(path,path.relative_to(ROOT).as_posix())


def prepare():
    if OUT.exists() or WORK.exists() or base.FULL.exists():raise ValueError('Fresh trial required')
    old=base.read(ROOT/'artifacts/t15/final_verification_package/plan.json')
    prior=actual_prior_usage()
    old.update(status='frozen_extension_awaiting_scope_reallocation',initial_version='atomic-memory-v2.12',
        scope='Only four original deadline/allergy sources then one conditional full dev_002 replay; prior failed diagnostics stay failed',
        original_message_ids=IDS,prior_usage=prior,
        phases=[dict(id=k,budget_usd=c,max_responses=n) for k,(c,n) in CAPS.items()],
        combined_allocated_max=dict(usd=prior['estimated_usd']+3.6,responses=prior['responses']+640),
        estimated_new_actual=dict(usd=[.45,.9],responses=[380,500],not_a_completion_guarantee=True),
        diagnostic_gates=['All4 sources complete; audit every committed atom; no confirmed unsupported or uncertain commit',
                          'Separate October22 project fact from the request to flag it; keep quoted task inputs',
                          'Explicit correction replaces the same project date with November1; independent allergy retained',
                          'No missing useful request or unresolved clear date update'],
        phase_policy='Exactly one four-source check. Full replay only after complete source audit passes and full code hash matches the passed diagnostic. No retries of failed phases or further paid diagnostics.',
        prior_trial_status='Both17-source diagnostics failed and remain failed. Source-specific extension does not turn them valid or waive original full-run quality gates.',
        remaining_formal_requirements='20 human full-run checks and final method coverage remain unsigned; not waived')
    base.check_envelope(old);OUT.mkdir(parents=True);base.write(OUT/'plan.json',old);freeze('diagnostic1')
    print('Frozen extension only; max newUSD3.6/640responses; unchanged totalUSD5/1800; no API calls')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare',action='store_true')
    group.add_argument('--freeze',choices=['full'])
    group.add_argument('--execute',choices=list(CAPS))
    args=parser.parse_args();configure()
    if args.prepare:prepare()
    elif args.freeze:freeze(args.freeze)
    else:base.execute(args.execute)
