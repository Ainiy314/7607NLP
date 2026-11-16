from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness import memory_judge as judge
from harness import memory_metrics as mm


def memory(text):
    return {"SOUL.md": "", "USER.md": text, "memory/MEMORY.md": ""}


def user_data():
    return dict(format_version="0.1", user_id="u", sessions=[
        dict(session_id="s1", date="2026-10-01", items=[
            dict(item_id="i1", category="key_fact", subject="user", attribute="class", value="Tuesday"),
            dict(item_id="i2", category="temporary", subject="user", attribute="city", value="Shanghai",
                 valid_from="2026-10-01", valid_until="2026-10-03"),
            dict(item_id="i3", category="distractor", subject="sister", attribute="diet", value="vegan")],
            dialogue=[dict(role="user", content="My class is Tuesday. My sister is vegan. Shanghai until October 3."),
                      dict(role="assistant", content="You could eat tofu.")]),
        dict(session_id="s2", date="2026-10-04", items=[
            dict(item_id="i4", category="explicit_update", subject="user", attribute="class",
                 value="Wednesday", refers_to="i1")],
            dialogue=[dict(role="user", content="Wednesday replaces Tuesday. Short except full derivations.")]),
        dict(session_id="future", date="2026-10-10", items=[],
             dialogue=[dict(role="user", content="SECRET FUTURE FACT")])],
        checkpoints=[dict(checkpoint_id="c1", after_session="s1", now="2026-10-03",
            gold_state=[], memory_gold=dict(must_contain=["My class is Tuesday."],
                must_not_contain=["vegan"], noise_markers=["Noisemark"])),
            dict(checkpoint_id="c2", after_session="s2", now="2026-10-05",
                gold_state=[dict(attribute="style", value="short", conditions=["except full derivations"])],
                memory_gold=dict(must_contain=["My class is Wednesday."],
                    must_not_contain=["Tuesday", "vegan"], noise_markers=["Noisemark"]))])


def packet():
    u = user_data()
    return mm.checkpoint_packet(u, u["checkpoints"][1], memory(
        "# Profile\nMy class is Wednesday, not Tuesday.\n- My sister is vegan.\n- Short replies.\n"))


def citation(source="s2:0", quote="Wednesday"):
    return dict(source_id=source, quote=quote)


def evidence(unit="m0", quote="Wednesday"):
    return dict(unit_id=unit, quote=quote)


def judgment(p):
    return dict(gold=[dict(id="g0", reason="latest class", sources=[citation()],
                         memory=[evidence()], status="full")],
        conditions=[dict(id="k0", reason="exception omitted", sources=[citation(quote="Short except full derivations")],
            memory=[evidence("m2", "Short")], status="partial", base_present=True)],
        residues=[dict(id=r["id"], reason="not active", status="absent", sources=[], memory=[])
                  for r in p["residues"]],
        claims=[dict(id=f"a{i}", unit_id=u["id"], quote=u["text"], reason="source supports",
            sources=[citation("s1:0", "My sister is vegan") if i == 1 else citation()],
            memory=[], verdict="supported", category="third_party" if i == 1 else "personal",
            duplicate_of=None) for i, u in enumerate(p["units"])])


def test_packet_uses_only_past_evidence_and_inclusive_expiry():
    u = user_data()
    p = mm.checkpoint_packet(u, u["checkpoints"][0], memory("- Shanghai"))
    assert not any(r["kind"] == "expired" for r in p["residues"])
    assert "SECRET" not in str(p) and "Wednesday replaces" not in str(p)
    assert [r["text"] for r in packet()["residues"] if r["kind"] == "expired"] == ["Shanghai"]


def test_offline_hits_do_not_claim_sister_or_negation_is_an_error():
    p = packet()
    scores = mm.offline_score(p)
    assert scores["noise_marker_hits"]["value"] == 0
    assert any(r["text"] == "vegan" and r["hits"] for r in scores["residue_marker_hits"])
    assert "stale_current" not in scores
    j = judgment(p)
    for row, candidate in zip(j["residues"], p["residues"]):
        if candidate["text"] == "vegan":
            row.update(status="other_subject", sources=[citation("s1:0", "My sister is vegan")],
                       memory=[evidence("m1", "vegan")])
        elif candidate["text"] == "Tuesday":
            row.update(status="negated", sources=[citation()], memory=[evidence(quote="not Tuesday")])
    result = mm.semantic_score(p, j)
    assert result["forbidden_current"]["value"] == 0
    assert result["stale_current"]["value"] == 0
    assert result["condition_retention"]["value"] == 0
    assert result["retention"]["value"] == 1


def test_historical_residue_is_separate_from_current_error():
    p = packet()
    p["memory"] = memory("Previously Tuesday; now Wednesday.")
    p["units"] = mm.units(p["memory"])
    p["conditions"] = []
    j = judgment(p)
    j["conditions"] = []
    old = next(r for r in p["residues"] if r["kind"] == "stale")
    row = next(r for r in j["residues"] if r["id"] == old["id"])
    row.update(status="historical", sources=[citation()], memory=[evidence(quote="Previously Tuesday")])
    result = mm.semantic_score(p, j)
    assert result["stale_current"]["value"] == 0
    assert result["historical_residue"]["numerator"] == 1


@pytest.mark.parametrize("change", ["missing_id", "duplicate_id", "fake_quote", "assistant_only", "missing_unit", "bad_enum"])
def test_invalid_judgments_fail_closed(change):
    p = packet()
    j = judgment(p)
    if change == "missing_id":
        j["gold"] = []
    elif change == "duplicate_id":
        j["gold"] *= 2
    elif change == "fake_quote":
        j["gold"][0]["memory"][0]["quote"] = "Friday"
    elif change == "assistant_only":
        j["gold"][0]["sources"] = [citation("s1:1", "tofu")]
    elif change == "missing_unit":
        j["claims"].pop()
    else:
        j["claims"][0]["verdict"] = "maybe"
    with pytest.raises(ValueError):
        mm.semantic_score(p, j)


def test_uncertainty_and_conflicts_reduce_coverage_not_become_success():
    p = packet()
    j = judgment(p)
    j["gold"][0].update(status="conflict", sources=[], memory=[])
    j["claims"][0]["verdict"] = "uncertain"
    score = mm.semantic_score(p, j)
    assert score["retention"] == mm.ratio(0, 0, 1)
    assert score["precision"]["denominator"] == 2
    assert score["precision"]["total"] == 3
    assert mm.ratio(0, 0)["value"] is None


def write_run(root, u, missing=()):
    result = dict(user_id="u", system="base", replay=1,
        sessions=[dict(session_id=s["session_id"]) for s in u["sessions"]],
        checkpoints=[dict(checkpoint_id=c["checkpoint_id"], now=c["now"]) for c in u["checkpoints"]])
    mm.write_json(root / "result.json", result)
    for s in u["sessions"]:
        event = f"after_{s['session_id']}"
        if event not in missing:
            mm.write_json(root / f"memory_{event}.json", memory("- My class is Tuesday."))
    for c in u["checkpoints"]:
        if c["checkpoint_id"] not in missing:
            mm.write_json(root / f"memory_{c['checkpoint_id']}.json", memory("- My class is Tuesday."))


def test_missing_snapshot_is_reported_and_breaks_transition_adjacency(tmp_path):
    u = user_data()
    write_run(tmp_path, u, missing=("c1",))
    report = mm.score_run(u, tmp_path)
    assert report["input_issues"][0]["event"] == "c1"
    assert not any(r["event"] == "after_s1--after_s2" for r in report["rows"])
    assert all(r["semantic"] is None for r in report["rows"])
    assert not any(r["event"] == "c1" for r in report["rows"])


def test_transitions_detect_only_prior_still_required_facts(tmp_path):
    u = user_data()
    write_run(tmp_path, u)
    _, packets, _ = mm.collect_packets(u, tmp_path)
    p = next(p for _, p in packets if p["kind"] == "transition")
    p["before_memory"] = memory("- My class is Tuesday.\n- Shanghai until October 3.\n- Bogus never stated.")
    p["before_units"] = mm.units(p["before_memory"], "b")
    j = dict(claims=[dict(id=f"a{i}", unit_id=f"b{i}", quote=unit["text"], reason="explanation",
        sources=[citation("s1:0", "Tuesday")], memory=[], eligibility="required" if i == 0 else "not_required",
        after="missing") for i, unit in enumerate(p["before_units"])])
    score = mm.semantic_score(p, j)
    assert score["false_deletion"] == mm.ratio(1, 1, 1)
    assert score["not_required"] == 2
    # An empty before-memory provides no basis for a false-deletion rate.
    p.update(before_memory=memory(""), before_units=[])
    assert mm.semantic_score(p, dict(claims=[]))["false_deletion"]["value"] is None


def test_future_sources_cannot_support_before_fact(tmp_path):
    u = user_data()
    write_run(tmp_path, u)
    _, packets, _ = mm.collect_packets(u, tmp_path)
    p = next(p for _, p in packets if p["kind"] == "transition" and p["after_event"] == "after_s2")
    j = dict(claims=[dict(id="a0", unit_id="b0", quote="Tuesday", reason="wrong evidence",
        sources=[citation()], memory=[], eligibility="required", after="missing")])
    with pytest.raises(ValueError, match="available before"):
        mm.validate_judgment(p, j)


def test_cache_invalidates_on_evidence_prompt_model_or_settings(tmp_path, monkeypatch):
    p = packet()
    j = judgment(p)
    ident = judge.request_identity(p, "model", "low", 100)
    mm.write_json(tmp_path / (mm.digest(ident) + ".json"), dict(identity=ident, status="validated", judgment=j))
    assert mm.judgment_for(p, tmp_path, "model", "low", 100) == j
    changed = deepcopy(p)
    changed["sources"][0]["text"] += " New evidence."
    assert mm.judgment_for(changed, tmp_path, "model", "low", 100) is None
    assert mm.judgment_for(p, tmp_path, "other-model", "low", 100) is None
    assert mm.judgment_for(p, tmp_path, "model", "none", 100) is None
    monkeypatch.setattr(judge, "PROMPT", judge.PROMPT + " revision")
    assert mm.judgment_for(p, tmp_path, "model", "low", 100) is None


def test_user_macro_mean_does_not_overweight_more_replays():
    def report(uid, value):
        return dict(system="base", user_id=uid, input_issues=[], rows=[dict(status="validated",
                    semantic=dict(retention=mm.ratio(value, 1)), kind="checkpoint")])
    result = mm.summarize_runs([report("u1", 1), report("u1", 1), report("u2", 0)])
    assert result["base"]["retention"]["value"] == .5


@pytest.mark.asyncio
async def test_judge_preview_never_constructs_provider_or_calls_api(tmp_path, monkeypatch):
    p = packet()
    mm.write_json(tmp_path / "packet.json", p)
    mm.write_json(tmp_path / "manifest.json", dict(version=mm.VERSION,
        packets=[dict(event="c2", path="packet.json")]))
    async def forbidden(*a, **kw):
        pytest.fail("Preview attempted paid evaluation")
    monkeypatch.setattr(judge, "assess_packet", forbidden)
    args = SimpleNamespace(manifest=str(tmp_path / "manifest.json"), cache=str(tmp_path / "cache"),
        out=str(tmp_path / "out"), events=None, max_packets=1, max_tokens=100,
        model="test", effort="low", call_api=False)
    await judge.main_async(args)
    assert mm.read_json(tmp_path / "out/plan.json")["call_api"] is False


@pytest.mark.asyncio
async def test_invalid_paid_response_preserves_evidence_but_is_not_cached(tmp_path):
    class Provider:
        async def chat_with_retry(self, **kw):
            return SimpleNamespace(finish_reason="length", content="truncated", tool_calls=[], error_status_code=None)
    with pytest.raises(ValueError, match="incomplete"):
        await judge.assess_packet(Provider(), packet(), "test", "low", 100, tmp_path / "cache", tmp_path / "attempt")
    assert list((tmp_path / "attempt").glob("*.response.json"))
    assert list((tmp_path / "attempt").glob("*.invalid.json"))
    assert not (tmp_path / "cache").exists()


@pytest.mark.asyncio
async def test_valid_judgment_round_trip_to_evaluate(tmp_path):
    from harness.evaluate import analyse_memory
    u = user_data()
    write_run(tmp_path / "run", u)
    user_path = tmp_path / "u.json"
    mm.write_json(user_path, u)
    result, packets, _ = mm.collect_packets(u, tmp_path / "run")
    p = next(p for name, p in packets if name == "c1")
    j = dict(gold=[dict(id="g0", reason="class retained", status="full",
                       sources=[citation("s1:0", "Tuesday")], memory=[evidence(quote="Tuesday")])],
             conditions=[], residues=[dict(id="r0", reason="no vegan in memory", status="absent", sources=[], memory=[])],
             claims=[dict(id="a0", unit_id="m0", quote="Tuesday", reason="supported class",
                 sources=[citation("s1:0", "Tuesday")], memory=[], category="personal",
                 verdict="supported", duplicate_of=None)])

    class Provider:
        async def chat_with_retry(self, **kw):
            assert kw["tool_choice"] == "auto"
            return SimpleNamespace(finish_reason="tool_calls", content=None, error_status_code=None,
                tool_calls=[SimpleNamespace(name="record_metrics", arguments=j)])

    await judge.assess_packet(Provider(), p, "test", "low", 100, tmp_path / "cache", tmp_path / "attempt")
    result["_dir"] = tmp_path / "run"
    summary, reports, review = analyse_memory([result], [str(user_path)], str(tmp_path / "cache"), "test", "low", 100)
    assert summary["base"]["retention"]["value"] == 1
    assert summary["base"]["retention"]["users"] == 1
    assert summary["base"]["retention"]["ci95"] == [None, None]
    assert summary["base"]["assessment_coverage"]["validated"] == 1
    assert any(r["kind"] == "unjudged" for r in review)
    assert reports[0]["dataset_hash"] == mm.digest(u)


def test_invalid_cached_judgment_is_queued_not_reported_as_success(tmp_path):
    u = user_data()
    write_run(tmp_path / "run", u)
    _, packets, _ = mm.collect_packets(u, tmp_path / "run")
    p = next(p for name, p in packets if name == "c1")
    identity = judge.request_identity(p, "test", "low", 100)
    mm.write_json(tmp_path / "cache" / (mm.digest(identity) + ".json"),
        dict(identity=identity, status="validated", judgment={}))
    report = mm.score_run(u, tmp_path / "run", tmp_path / "cache", "test", "low", 100)
    row = next(r for r in report["rows"] if r["event"] == "c1")
    assert row["status"] == "invalid_judgment" and row["semantic"] is None


def test_duplicate_groups_count_only_extra_claims_and_reject_cycles():
    p = packet()
    j = judgment(p)
    j["claims"][1]["duplicate_of"] = "a0"
    assert mm.semantic_score(p, j)["redundancy"]["numerator"] == 1
    j["claims"][0]["duplicate_of"] = "a1"
    with pytest.raises(ValueError, match="Duplicate target"):
        mm.validate_judgment(p, j)


def test_evaluation_cost_prices_each_model_and_exposes_unknown_prices():
    ledger = [dict(model=m, input=100, output=10, cache_read=50, ok=True) for m in ("cheap", "dear")]
    prices = dict(models={m: dict(peak=dict(input_cache_miss=p, input_cache_hit=0, output=p))
                          for m, p in (("cheap", 1), ("dear", 10))})
    usage = judge.evaluation_usage(ledger, prices, "peak")
    assert usage["uncached_estimate_usd"] == pytest.approx(1210 / 1e6)
    assert usage["cache_adjusted_estimate_usd"] == pytest.approx(660 / 1e6)
    del prices["models"]["dear"]
    usage = judge.evaluation_usage(ledger, prices, "peak")
    assert usage["missing_prices"] == ["dear"]
    assert usage["uncached_estimate_usd"] is None


def test_evaluate_does_not_load_test_artifacts_as_experiment_runs(tmp_path):
    from harness.evaluate import load_runs
    mm.write_json(tmp_path / "pytest_temp/test_case/run/result.json", {"not": "an experiment"})
    mm.write_json(tmp_path / "nanobot_default/u/r1/result.json", dict(system="nanobot_default"))
    assert len(load_runs(tmp_path)) == 1


@pytest.mark.parametrize('problem', [None, 'stale_hash', 'changed_identity', 'fake_evidence'])
def test_review_overlay_is_explicit_bound_and_revalidated(tmp_path, problem):
    p = packet()
    original = judgment(p)
    frozen = deepcopy(original)
    identity = judge.request_identity(p, 'test', 'none', 100)
    review = dict(identity=identity, original_judgment_hash=mm.digest(original),
        reviewer=dict(name='test reviewer', kind='assistant'),
        patches=[dict(section='gold', id='g0', reason='An omitted qualifier was found.',
            changes=dict(status='partial', reason='Qualifier absent.'))], additional_claims=[])
    if problem == 'stale_hash':
        review['original_judgment_hash'] = 'stale'
    elif problem == 'changed_identity':
        review['patches'][0]['changes']['id'] = 'other'
    elif problem == 'fake_evidence':
        review['patches'][0]['changes']['sources'] = [citation(quote='not in source')]
    mm.write_json(tmp_path / (mm.digest(identity) + '.json'), review)
    if problem:
        with pytest.raises(ValueError):
            mm.reviewed_for(p, original, tmp_path, 'test', 'none', 100)
    else:
        corrected, info = mm.reviewed_for(p, original, tmp_path, 'test', 'none', 100)
        assert corrected['gold'][0]['status'] == 'partial'
        assert info['reviewer']['kind'] == 'assistant'
    assert original == frozen


def test_repeated_atomic_anchor_cannot_inflate_metric_denominator():
    p = packet()
    j = judgment(p)
    j['claims'].append(dict(j['claims'][0], id='another_id'))
    with pytest.raises(ValueError, match='distinct quote'):
        mm.validate_judgment(p, j)


def test_transition_request_is_separate_and_cache_tracks_its_prompt(monkeypatch):
    p = dict(kind='transition', data='same evidence')
    before = judge.request_identity(p, 'test', 'none', 100)
    monkeypatch.setattr(judge, 'TRANSITION_PROMPT', judge.TRANSITION_PROMPT+' revision')
    assert judge.request_identity(p, 'test', 'none', 100) != before
    assert judge.prompt_for('checkpoint') == judge.PROMPT + judge.CHECKPOINT_POLICY_PROMPT
    assert judge.prompt_for('checkpoint', policy='legacy-v1') == judge.PROMPT


def test_unsupported_transition_eligibility_abstains_without_altering_raw(tmp_path):
    u=user_data()
    write_run(tmp_path,u)
    _, packets, _=mm.collect_packets(u,tmp_path)
    p=next(p for _,p in packets if p['kind']=='transition')
    raw=dict(claims=[dict(id='a0',unit_id='b0',quote='Tuesday',reason='unproved',eligibility='required',
        after='missing',memory=[],sources=[citation('s1:1','tofu')])])
    result,changes=judge.conservative_transition_abstentions(p,raw)
    assert result['claims'][0]['eligibility']=='uncertain'
    assert mm.semantic_score(p,result)['false_deletion']['value'] is None
    assert raw['claims'][0]['eligibility']=='required' and len(changes)==1
    raw['claims'][0]['sources']=[citation('s1:1','fabricated')]
    result,changes=judge.conservative_transition_abstentions(p,raw)
    assert not changes
    with pytest.raises(ValueError,match='Source citation'):
        mm.validate_judgment(p,result)
