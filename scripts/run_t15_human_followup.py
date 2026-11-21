"""Human-rejected candidate follow-up within the existing USD6/5000 envelope."""
import argparse,csv,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import run_t15_final_continuation as previous
from scripts import run_t15_continuation as engine
OUT=ROOT/'artifacts/t15/human_followup'

def setup():
    previous.setup()
    baseline=engine.observed_usage();plan=engine.read(engine.OUT/'plan.json')
    review=ROOT/'artifacts/t15/final_verification_package/selected_20_development_reviews.csv'
    with review.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    last=next(r for r in rows if r['run_path'].endswith('/r522'))
    if last['full_run_reviewed']!='true' or last['verdict']!='不通过':raise ValueError('Genuine human rejection required; missing signatures alone cannot reopen paid trials')
    if (OUT/'plan.json').exists():
        saved=engine.read(OUT/'plan.json')
        if saved['prior_usage']!=baseline or saved['human_review_sha256']!=engine.sha(review):raise ValueError('Historical usage or human review changed')
    engine.OUT=OUT;engine.actual_prior=lambda:baseline
    return plan,baseline,review

def freeze(replay):
    engine.freeze(replay)
    directory=OUT/f'r{replay}';receipt=engine.read(directory/'freeze.json')
    extra=[Path(__file__),ROOT/'scripts/run_t15_final_continuation.py']
    with zipfile.ZipFile(directory/'frozen_sources.zip','a',zipfile.ZIP_DEFLATED) as archive:
        for p in extra:
            name=p.relative_to(ROOT).as_posix();receipt['hashes'][name]=engine.sha(p);archive.write(p,name)
    engine.write(directory/'freeze.json',receipt)

def prepare(plan,baseline,review):
    if OUT.exists():raise ValueError('Fresh follow-up package required')
    OUT.mkdir();new=dict(plan)
    new.update(status='authorized_human_quality_followup_existing_ceiling',prior_usage=baseline,
        human_review_sha256=engine.sha(review),initial_version='atomic-memory-v2.20',initial_replay=523,
        scope='Same dev_002 and original dataset. Genuine human-reported noise defect reopens development quality work; not a rerun merely for absent signatures. No other user or formal set.',
        quality_gates=plan['quality_gates']+[
            'Irrelevant standalone incidental utterances excluded from working memory; full original evidence preserved separately',
            'Mixed useful/noise clauses conservatively retained; no benchmark markers or gold labels in runtime selection',
            'Paused base schedule explicitly labelled NOT active, preserved and restored after inclusive expiry'],
        expected_first_full=dict(responses=[240,330],uncached_estimate_usd=[.28,.4],not_guaranteed=True))
    engine.write(OUT/'plan.json',new);engine.write(OUT/'budget_identity.json',dict(plan_sha256=engine.sha(OUT/'plan.json')))
    engine.write(OUT/'authorization.json',dict(status='explicitly_authorized',total_max_usd=6,total_max_responses=5000,
        date='2026-11-21',basis='Existing explicit USD6/5000 authorization plus subsequent instruction to continue fixing confirmed human-reported defects until T15 acceptance; no new money or responses added',
        latest_user_instruction='继续进行下一步 直到T15验收完成 不要一直停止',human_review_is_completed_and_rejected=True))
    freeze(523);print(json.dumps(dict(prepared=True,prior=baseline['estimated_usd'],remaining_usd=6-baseline['estimated_usd'],new_API_calls=0)))

if __name__=='__main__':
    parser=argparse.ArgumentParser();g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument('--prepare',action='store_true');g.add_argument('--freeze',type=int);g.add_argument('--execute',type=int)
    args=parser.parse_args();plan,baseline,review=setup()
    if args.prepare:prepare(plan,baseline,review)
    elif args.freeze is not None:freeze(args.freeze)
    else:engine.execute(args.execute)
