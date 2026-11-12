import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from harness.curate_mem import CurateMem
from harness.fact_index import render
from test_fact_index import fact


def context(tmp_path, patches):
    (tmp_path / "memory").mkdir()
    async def chat(**kwargs):
        return SimpleNamespace(finish_reason="stop", content=json.dumps(patches))
    return SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=SimpleNamespace(chat_with_retry=chat), model="test")))


def patch(**changes):
    return dict(id="trip", value="temporary travel", conditions=["until 2026-11-01"],
                valid_from=None, valid_until="2026-11-01", source_turns=[], **changes)


@pytest.mark.asyncio
async def test_repair_corrects_expiry_without_losing_identity_or_provenance(tmp_path):
    original = [fact("trip", attribute="travel", value="temporary travel", conditions=["until 2026-11-01"]),
                fact("home")]
    before = deepcopy(original)
    result = await CurateMem().repair_existing(context(tmp_path, [patch()]), original,
        dict(history_cursor=2, source_messages=[]), "The travel fact is expired")
    assert original == before
    assert result[0]["sources"] == before[0]["sources"]
    assert (result[0]["id"], result[0]["subject"], result[0]["attribute"], result[0]["file"]) == (
        "trip", "user", "travel", "USER.md")
    assert result[1] == before[1]
    files, positions = render(result, "2026-11-02")
    assert "temporary travel" not in files["USER.md"]
    assert "trip" not in positions


@pytest.mark.asyncio
@pytest.mark.parametrize("variant", ["unknown", "duplicate", "assistant", "subject", "date"])
async def test_invalid_repair_cannot_mutate_committed_input(tmp_path, variant):
    original = [fact("trip")]
    before = deepcopy(original)
    edits = [patch()]
    if variant == "unknown":
        edits[0]["id"] = "unknown"
    elif variant == "duplicate":
        edits.append(patch())
    elif variant == "assistant":
        edits[0]["source_turns"] = [0]
    elif variant == "subject":
        edits[0]["subject"] = "sister"
    else:
        edits[0]["valid_until"] = "not a date"
    with pytest.raises((ValueError, TypeError)):
        await CurateMem().repair_existing(context(tmp_path, edits), original,
            dict(history_cursor=2, source_messages=[dict(role="assistant", content="advice")]), "repair")
    assert original == before
