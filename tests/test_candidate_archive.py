import json
from types import SimpleNamespace

import pytest

from harness.candidate_archive import attach_candidate_archive, _EXTRA
from harness.facts import START, END


@pytest.mark.asyncio
@pytest.mark.parametrize("valid", [True, False])
@pytest.mark.parametrize("persist", [True, False])
async def test_archive_separates_candidates_and_preserves_checkpoint(tmp_path, valid, persist):
    appended = []
    source = [{"role": "user", "content": "I live in Hong Kong"}]
    candidate = dict(subject="user", attribute="residence", value="Hong Kong", conditions=[],
                     source_turn=0, evidence="I live in Hong Kong", valid_from=None, valid_until=None)

    async def original(messages, **kwargs):
        assert kwargs["persist"] is False
        assert "SOURCE" in _EXTRA.get()
        return "Normal checkpoint\n" + START + (json.dumps([candidate]) if valid else "bad JSON") + END

    def append(text, **kwargs):
        appended.append(text)
        return 7

    archiver = SimpleNamespace(archive=original, store=SimpleNamespace(append_history=append))
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        consolidator=SimpleNamespace(archiver=archiver))))
    attach_candidate_archive(ctx)
    result = await archiver.archive(source, session_key="test", persist=persist)
    assert result == "Normal checkpoint"
    assert appended == (["Normal checkpoint"] if persist else [])
    assert _EXTRA.get() == ""
    audit = json.loads((tmp_path / "memory/candidate_archive.jsonl").read_text())
    assert audit["status"] == ("parsed" if valid else "fallback")
    assert len(audit["candidates"]) == int(valid)
