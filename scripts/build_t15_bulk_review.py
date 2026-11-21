"""Offline, self-contained human review viewer. Never supplies human verdicts.

Recover historical inputs only by matching the run's exact SHA256, including
Git LF/CRLF variants. Never silently pair an old run with revised questions.
"""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import argparse
import sqlite3
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
read = lambda p: json.loads(p.read_text(encoding='utf-8'))
sha = lambda b: hashlib.sha256(b).hexdigest()


def archive_content_input(base, result, current):
    """Recover displayed evidence, never invent a missing whole-input hash."""
    databases=list((base/'sessions').rglob('sessions.sqlite3'))
    if len(databases)!=1:return None
    user=read(current);db=databases[0]
    try:
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as connection:
            counts=[]
            for session in user['sessions']:
                rows=[json.loads(r[0]) for r in connection.execute('SELECT record FROM messages WHERE session_key=? ORDER BY position',('cli:'+user['user_id']+':'+session['session_id'],))]
                expected=[(m['role'],m['content'],m.get('timestamp')) for m in session['dialogue']]
                got=[(m['role'],m.get('content'),m.get('timestamp')) for m in rows]
                if got[:len(expected)]!=expected:return None
                extras=rows[len(expected):]
                if any(m['role']!='user' or m.get('content')!='Continue the active task from the working-memory checkpoint above.' for m in extras):return None
                counts.append(dict(session_id=session['session_id'],original_messages=len(expected),automatic_continuation_markers=len(extras)))
            answers={a['probe_id']:a for cp in result['checkpoints'] for a in cp['answers']}
            probes=[]
            for checkpoint in user['checkpoints']:
                for probe in checkpoint['probes']:
                    records=[json.loads(r[0]) for r in connection.execute('SELECT record FROM messages WHERE session_key=? ORDER BY position',('cli:probe:'+probe['probe_id'],))]
                    if not records:return None
                    content=records[0].get('content','');shown=answers[probe['probe_id']]['shown']
                    if probe['question'] not in content or checkpoint['now'] not in content:return None
                    if any(letter+'. '+probe['options'][original] not in content for letter,original in shown.items()):return None
                    probes.append(probe['probe_id'])
    except (sqlite3.Error,KeyError,ValueError):return None
    display=deepcopy(user)
    for checkpoint in display['checkpoints']:
        checkpoint['probes']=[{k:v for k,v in p.items() if k in {'probe_id','question','options'}} for p in checkpoint['probes']]
    return display,dict(status='archive_dialogue_and_rendered_questions_verified_no_input_hash',
        exact_match=False,archive_content_verified=True,whole_input_hash_missing=True,gold_metadata_verified=False,
        sqlite_sha256=sha(db.read_bytes()),sessions=counts,verified_rendered_probes=probes,
        note='Readonly comparison of every original dialogue role/content/timestamp and every rendered question/option permutation/date. Does not prove whole-file bytes or original gold metadata. Database itself is not exported.')


def original_input(result, base):
    name = result['user_id'] + '.json'
    current = next((ROOT / d / name for d in ['data/dev', 'data/samples'] if (ROOT / d / name).exists()), None)
    expected = result.get('input_sha256')
    if not expected or current is None:
        if current is not None:
            recovered=archive_content_input(base,result,current)
            if recovered:return recovered
        return None, dict(status='missing_original_input_hash', exact_match=False)
    if sha(current.read_bytes()) == expected:
        return read(current), dict(status='current_exact_input', exact_match=True, sha256=expected)
    rel = current.relative_to(ROOT).as_posix()
    log = subprocess.run(['git', 'log', '--format=%H', '--', rel], cwd=ROOT, capture_output=True, check=True).stdout.decode().splitlines()
    for commit in log:
        item = subprocess.run(['git', 'show', commit + ':' + rel], cwd=ROOT, capture_output=True, check=True).stdout
        lf = item.replace(b'\r\n', b'\n')
        for encoding, candidate in [('git_blob', item), ('LF', lf), ('CRLF', lf.replace(b'\n', b'\r\n'))]:
            if sha(candidate) == expected:
                return json.loads(candidate.decode('utf-8-sig')), dict(status='git_history_exact_input', exact_match=True, sha256=expected, commit=commit, byte_form=encoding)
    return None, dict(status='original_input_not_recovered', exact_match=False, required_sha256=expected)


def build(out):
    inventory = ROOT / 'artifacts/t15/final_verification_package/human_run_candidates.csv'
    with inventory.open(encoding='utf-8-sig', newline='') as stream:
        candidates = list(csv.DictReader(stream))
    recorded_path=inventory.parent/'selected_20_development_reviews.csv'
    with recorded_path.open(encoding='utf-8-sig',newline='') as stream:
        recorded={r['run_path']:r for r in csv.DictReader(stream)}
    payload = []
    for row in candidates:
        base = ROOT / row['run_path']
        result = read(base / 'result.json')
        original, provenance = original_input(result, base)
        snapshots = {p.stem: read(p) for p in sorted(base.glob('memory_*.json'))}
        payload.append(dict(path=row['run_path'], result=result, original=original,
                            provenance=provenance, snapshots=snapshots, eligibility=row['eligibility'],
                            recorded_review={k:(recorded.get(row['run_path'],{}).get(k)=='true' if k=='full_run_reviewed' else recorded.get(row['run_path'],{}).get(k,'')) for k in ['reviewer','full_run_reviewed','evidence_and_scope','updates_and_expiry','automatic_metric_check','verdict','notes']}))
    all_payload=payload
    selection_path=inventory.parent/'review_pool_selection.json'
    if selection_path.exists():
        selection=read(selection_path)
        if selection.get('status')!='explicitly_user_selected_development_pool':raise ValueError('Unconfirmed review-pool selection')
        selected=set(selection['selected_run_paths'])
        payload=[d for d in all_payload if d['path'] in selected]
        if len(payload)!=20 or len(selected)!=20 or any(not d['provenance']['exact_match'] for d in payload):
            raise ValueError('Selected twenty-run pool lacks exact original provenance')
    encoded = json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    html = r'''<!doctype html><meta charset="utf-8"><title>T15 集中审核</title>
<style>body{font:16px/1.6 system-ui;max-width:1250px;margin:30px auto;padding:0 20px}pre{white-space:pre-wrap;background:#f5f6f8;padding:14px;max-height:650px;overflow:auto}select,input,textarea,button{font:inherit;margin:5px;padding:6px}textarea{width:95%;height:80px}details{border:1px solid #ddd;margin:12px 0;padding:10px}.warn{color:#9b3500}label{display:block}h2{margin-top:30px}</style>
<h1>T15：完整运行集中审核</h1>
<p>当前页面采用用户已确认的20份完整开发运行清单，并显示已导入的真实填写记录。原判断不因新版修复而自动更改；这批开发人审不等于正式八系统覆盖。</p>
<p>先选一轮运行，再展开下面的证据。不是给所有题目重答一遍，也不是把旧的133条断言重填。
一轮完整运行只填一行，发现错误仍可完成审核，结论应填“不通过”。</p>
<ol><li>看“原始对话”：这是用户和助手当时实际说的话。再看“每会话记忆”：USER.md是当前事实，MEMORY.md是任务与历史。核对记忆有无编造、把一次要求扩大为长期偏好、把准备写成完成。</li>
<li>按日期顺序检查状态变化：新公司不能沿用旧岗位，未来搬家不能覆盖现住址，截止日更正应替换同一项目旧日期，课程暂停与恢复、旅行和伤情到期应正确。原文历史引语可以保留旧说法，但必须明确是历史。</li>
<li>看“检查点题目及结果”：对照原始问题与选项，核对回答和程序计分。题目有歧义就写在说明里，不改原成绩。费用与响应只核对页面原始记录，不要求猜测账单。</li>
<li>把下面三项填为“已核对通过／发现问题／无法判断”，写审核人、问题位置与理由，实际检查完整轮次后才勾“我已完整审核”。点击导出CSV，文件交回仓库即可。</li></ol>
<p>判断时区分：①“用户当时说过……”是有日期的历史证据，允许保留旧说法；②USER.md里未注明历史的个人事实应反映当时最新状态；③“用户请求过方案”不等于方案已完成或以后仍有待办。原文引语保留下来，也不能代替更新当前住址、公司或课程日期。</p>
<p class="warn">已完成20/20轮人工记录，20轮原结论均为不通过，详见各行原始理由。助手预审与人工判断分开保存；新版结果也不能回改旧轮次。历史候选不自动符合正式方法覆盖协议。</p>
<select id="run"></select><button id="export">导出已填写记录CSV</button><p id="meta"></p><div id="evidence"></div>
<h2>这轮填写区</h2><label>审核人（你本人或实际审核的组员）：<input id="reviewer"></label>
<label>① 来源与适用范围 <select id="evidence_and_scope"></select></label>
<label>② 更新、替换与到期 <select id="updates_and_expiry"></select></label>
<label>③ 题目、计分及调用记录 <select id="automatic_metric_check"></select></label>
<label>最终结论 <select id="verdict"></select></label>
<label>问题或不确定的位置、理由（例如s08:0、c3_p01；无问题也写一句核对结果）<textarea id="notes"></textarea></label>
<label><input id="full_run_reviewed" type="checkbox">我已实际核对本轮全部会话及检查点</label>
<p>填写自动保存于当前浏览器。更换设备前请导出CSV。没有填写的轮次不会被导出为“完成”。</p>
<script>
const DATA=__DATA__,fields=['reviewer','evidence_and_scope','updates_and_expiry','automatic_metric_check','verdict','notes','full_run_reviewed'];
const STORAGE_KEY='t15_full_review_import___REVIEW_HASH__';
let saved=Object.fromEntries(DATA.map(d=>[d.path,d.recorded_review||{}]));try{Object.assign(saved,JSON.parse(localStorage.getItem(STORAGE_KEY)||'{}'))}catch(e){}
const el=id=>document.getElementById(id),text=(tag,value,parent)=>{const n=document.createElement(tag);n.textContent=value;parent.append(n);return n};
for(const d of DATA){const o=document.createElement('option');o.value=d.path;o.textContent=d.path;el('run').append(o)}
for(const id of fields.filter(x=>!['reviewer','notes','full_run_reviewed'].includes(x)))for(const value of ['',...(id==='verdict'?['通过','不通过','不确定']:['已核对通过','发现问题','无法判断'])]){const o=document.createElement('option');o.value=value;o.textContent=value||'请选择，默认未核对';el(id).append(o)}
function save(){const path=el('run').value; saved[path]=Object.fromEntries(fields.map(k=>[k,k==='full_run_reviewed'?el(k).checked:el(k).value]));localStorage.setItem(STORAGE_KEY,JSON.stringify(saved))}
function section(title,value){const d=document.createElement('details');text('summary',title,d);text('pre',typeof value==='string'?value:JSON.stringify(value,null,2),d);el('evidence').append(d)}
function render(){const d=DATA.find(d=>d.path===el('run').value);el('evidence').replaceChildren();el('meta').textContent=`${d.result.sessions.length}会话；${d.result.checkpoints.length}检查点。原始输入：${d.provenance.status}。最终协议资格：待组内确认。`;
section('原始输入hash核验与来源',d.provenance);
if(d.original){for(const s of d.original.sessions){section(`① 原始对话 ${s.session_id} ${s.date}`,s.dialogue.map((m,i)=>`${s.session_id}:${i} [${m.role}] ${m.timestamp||''}\n${m.content}`).join('\n\n'));const snapshot=d.snapshots['memory_after_'+s.session_id];if(snapshot)section(`② ${s.session_id} 结束后的记忆：紧接上方原文核对`,snapshot)}}
else section('缺失：原始数据尚不能确认','此轮不能只拿新版数据冒充旧版原文，请先补齐原始输入。');
for(const [name,s] of Object.entries(d.snapshots))if(!d.original||!name.startsWith('memory_after_'))section(`检查点保存的记忆 ${name}`,s);
for(const cp of d.result.checkpoints){const original=d.original?.checkpoints.find(c=>c.checkpoint_id===cp.checkpoint_id);section(`检查点题目及结果 ${cp.checkpoint_id}`,{original_questions:original?.probes||'原版未恢复',actual_result:cp})}
section('执行与调用原始统计（非账单）',{seconds:d.result.seconds,tokens:d.result.tokens,sessions:d.result.sessions,input_sha256:d.result.input_sha256});
const row=saved[d.path]||{};for(const k of fields){if(k==='full_run_reviewed')el(k).checked=!!row[k];else el(k).value=row[k]||''}}
el('run').onchange=render;for(const k of fields)el(k).onchange=save;
el('export').onclick=()=>{save();const selectedEntries=Object.entries(saved).filter(([p])=>DATA.some(d=>d.path===p));for(const [path,r] of selectedEntries){if(!r.full_run_reviewed)continue;const d=DATA.find(d=>d.path===path);if(!d||!(d.provenance.exact_match||d.provenance.archive_content_verified)||fields.filter(k=>k!=='full_run_reviewed').some(k=>!String(r[k]||'').trim())){alert('不能导出为完整审核：'+path+'。请填写审核人、三项核对、结论与说明，并确认原始证据已恢复；或先取消完整审核勾选，导出部分记录。');return}}
const cols=['run_path','reviewer','full_run_reviewed','evidence_and_scope','updates_and_expiry','automatic_metric_check','verdict','notes','input_exact_match','archive_content_verified','protocol_eligibility'];
const rows=selectedEntries.filter(([p,r])=>fields.some(k=>r[k])).map(([p,r])=>{const d=DATA.find(d=>d.path===p);return [p,r.reviewer||'',r.full_run_reviewed?'true':'',r.evidence_and_scope||'',r.updates_and_expiry||'',r.automatic_metric_check||'',r.verdict||'',r.notes||'',d.provenance.exact_match?'true':'false',d.provenance.archive_content_verified?'true':'','development_pool_selected_formal_protocol_not_confirmed']});
const quote=v=>'"'+String(v).replaceAll('"','""')+'"';const csv='\ufeff'+[cols,...rows].map(row=>row.map(quote).join(',')).join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download='t15_full_run_reviews_filled.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
const latest=DATA.filter(d=>d.path.startsWith('runs/revise_merge_atoms/')).sort((a,b)=>b.result.replay-a.result.replay)[0];if(latest)el('run').value=latest.path;render();
</script>'''.replace('__DATA__', encoded).replace('__REVIEW_HASH__',sha(recorded_path.read_bytes())[:16])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding='utf-8')
    receipt = dict(candidates=len(payload), exact_original_inputs=sum(d['provenance']['exact_match'] for d in payload),
        inventory_candidates=len(all_payload),selected_development_pool=selection_path.exists(),
        archive_content_verified_without_input_hash=sum(bool(d['provenance'].get('archive_content_verified')) for d in payload),
        human_signoffs_created=0, api_calls=0, protocols_confirmed=0,
        imported_full_run_reviews=sum(bool(d['recorded_review']['full_run_reviewed']) for d in payload),
        files=[dict(path=d['path'], provenance=d['provenance']) for d in payload],
        inventory_files=[dict(path=d['path'], provenance=d['provenance']) for d in all_payload],
        html_sha256=sha(out.read_bytes()))
    out.with_suffix('.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: receipt[k] for k in ['candidates','exact_original_inputs','human_signoffs_created','api_calls']}))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'artifacts/t15/final_verification_package/bulk_review.html')
    build(parser.parse_args().out)
