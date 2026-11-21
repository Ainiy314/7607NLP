"""Successor budget proposal; preserves the ended USD5 package byte-for-byte.

Preparation/freezing is offline. Execution requires a separate explicit receipt;
all earlier paid/interrupted usage remains in the aggregate ceiling.
"""
import argparse
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import run_t15_continuation as engine
OUT=ROOT/'artifacts/t15/final_continuation'


def setup():
    previous=engine.OUT
    engine.check_previous()
    prior=engine.observed_usage()
    original=engine.read(previous/'plan.json')
    if (OUT/'plan.json').exists():
        plan=engine.read(OUT/'plan.json')
        if plan['prior_usage']!=prior:raise ValueError('Historical usage changed')
        if plan['quality_gates']!=original['quality_gates'] or plan['technical_gates']!=original['technical_gates']:
            raise ValueError('Acceptance criteria changed')
        if plan['previous_plan_sha256']!=engine.sha(previous/'plan.json'):
            raise ValueError('Historical plan changed')
    engine.OUT=OUT
    engine.actual_prior=lambda:prior
    return original,prior


def freeze(replay):
    engine.freeze(replay)
    directory=OUT/f'r{replay}'
    receipt=engine.read(directory/'freeze.json')
    name=Path(__file__).relative_to(ROOT).as_posix()
    receipt['hashes'][name]=engine.sha(Path(__file__))
    engine.write(directory/'freeze.json',receipt)
    with zipfile.ZipFile(directory/'frozen_sources.zip','a',zipfile.ZIP_DEFLATED) as archive:
        archive.write(Path(__file__),name)


def prepare(original,prior):
    if OUT.exists():raise ValueError('Never replace a prepared package')
    OUT.mkdir()
    plan=dict(original)
    plan.update(status='prepared_awaiting_explicit_USD6_authorization',
        total_max_usd=6,total_max_responses=5000,prior_usage=prior,
        previous_plan_sha256=engine.sha(ROOT/'artifacts/t15/continuation/plan.json'),
        initial_version='atomic-memory-v2.19',initial_replay=522,
        initial_fix='Split-repair children validate independently; invalid role/null siblings cannot veto valid employer. History coverage accepts exact requests without inventing active obligations.',
        expected_first_full=dict(responses=[240,320],uncached_estimate_usd=[.28,.4],not_guaranteed=True),
        scope='Same dev_002 original data and gates. Offline repair, separately frozen complete replays only until technical+quality pass or combined USD6/5000. No other users/formal set; no human signoff substitution.',
        stop='Stop paid work at candidate technical+quality pass, combined USD6/5000, unrecoverable error or user stop. Ordinary item errors continue; no in-run changes.',
        authorization_reason='Prior USD5 envelope has only about USD0.072 left, insufficient for one complete replay; this proposal adds USD1 to the combined ceiling, not an already granted budget.')
    engine.write(OUT/'plan.json',plan)
    engine.write(OUT/'budget_identity.json',dict(plan_sha256=engine.sha(OUT/'plan.json')))
    freeze(522)
    assert engine.observed_usage()==dict(responses=prior['responses'],estimated_usd=prior['estimated_usd'],trial_receipts=[])
    print(json.dumps(dict(status='prepared_only_no_API',prior_responses=prior['responses'],prior_estimated_usd=prior['estimated_usd'],proposed_combined_usd=6)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare',action='store_true');group.add_argument('--freeze',type=int);group.add_argument('--execute',type=int)
    args=parser.parse_args();original,prior=setup()
    if args.prepare:prepare(original,prior)
    elif args.freeze is not None:freeze(args.freeze)
    else:engine.execute(args.execute)
