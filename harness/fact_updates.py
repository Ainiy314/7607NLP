"""Apply explicit relation decisions to indexed facts without implicit overwrites."""
from copy import deepcopy

from harness.fact_index import validate_entries


def apply_update(entries, incoming, relation, target_ids, replacement=None):
    """Replacement must be supplied and semantically checked by the caller.

    This layer enforces provenance and subject boundaries, not entailment.
    """
    validate_entries(entries)
    validate_entries([incoming])
    if relation not in {"duplicate", "complement", "supersede", "refine", "scope", "unrelated"}:
        raise ValueError("unknown relation")
    by_id = {e["id"]: e for e in entries}
    if not isinstance(target_ids, list) or len(set(target_ids)) != len(target_ids):
        raise ValueError("invalid targets")
    if any(i not in by_id for i in target_ids):
        raise ValueError("unknown target")
    if relation == "unrelated" and target_ids:
        raise ValueError("unrelated cannot replace old facts")
    if relation != "unrelated" and not target_ids:
        raise ValueError("related update requires targets")
    targets = [by_id[i] for i in target_ids]
    if any(e["subject"].casefold().strip() != incoming["subject"].casefold().strip() for e in targets):
        raise ValueError("cross-subject update rejected")
    result = deepcopy(entries)
    if relation == "duplicate":
        # Keep valid wording and dates. Accumulate supporting source references.
        for entry in result:
            if entry["id"] in target_ids:
                for source in incoming["sources"]:
                    if source not in entry["sources"]:
                        entry["sources"].append(deepcopy(source))
    elif relation in {"scope", "unrelated"}:
        if incoming["id"] in by_id:
            raise ValueError("new fact ID already exists")
        result.append(deepcopy(incoming))
    else:
        if replacement is None:
            raise ValueError("explicit replacement required")
        validate_entries([replacement])
        if replacement["subject"].casefold().strip() != incoming["subject"].casefold().strip():
            raise ValueError("replacement subject changed")
        # Keep every source even when its old value is superseded.
        replacement = deepcopy(replacement)
        sources = [s for e in [*targets, incoming] for s in e["sources"]]
        for source in sources:
            if source not in replacement["sources"]:
                replacement["sources"].append(deepcopy(source))
        result = [e for e in result if e["id"] not in target_ids]
        result.append(replacement)
    validate_entries(result)
    return result
