"""Versioned checkpoint citation transport; semantic and memory checks stay strict."""
from copy import deepcopy

VERBATIM = 'verbatim-v1'
SOURCE_ID = 'source-id-v1'
PROTOCOLS = (VERBATIM, SOURCE_ID)

SOURCE_ID_INSTRUCTIONS = """
Checkpoint citation transport source-id-v1:
For every sources entry return ONLY {"source_id":"<exact available message ID>"}.
Do not include a quote field in sources. This wire format supersedes the generic
source-quote output instruction. The application will attach the ENTIRE original
message verbatim for audit, not a model-selected minimal excerpt. You must still
check that the cited message supports the actual assertion, subject and scope;
an existing ID alone is not semantic evidence. Supported user facts/rules require
USER messages, not assistant advice alone. All memory citations and top-level
claim quotes STILL require exact nonempty substrings of the correct memory unit.
No invented IDs, no guessed source text, no changed verdicts or omitted inventory.
Existing duplicate-reference validation also applies: duplicate_of may only point
to an EARLIER claim with duplicate_of=null and verdict supported or error. Never
point to an uncertain/nonfactual claim or form a chain. If no eligible prior
representative exists, use null; do not change an uncertain verdict to supported
just to create a duplicate link. Keep the repeated claims in the inventory.
This is checkpoint-only; transition requests retain the original verbatim protocol.
"""


def effective_protocol(kind, requested=None):
    requested = VERBATIM if requested is None else requested
    if requested not in PROTOCOLS:
        raise ValueError('Unknown citation protocol')
    return requested if kind == 'checkpoint' else VERBATIM


def transport_schema(kind, requested=None):
    from harness.memory_metrics import judgment_schema
    schema = deepcopy(judgment_schema(kind))
    if effective_protocol(kind, requested) == SOURCE_ID:
        for section in schema['properties'].values():
            section['items']['properties']['sources']['items'] = dict(
                type='object', properties=dict(source_id=dict(type='string')),
                required=['source_id'], additionalProperties=False)
    return schema


def materialize_sources(packet, raw, requested=None):
    """Return a separate canonical judgment; never modify or repair old raw output."""
    if effective_protocol(packet['kind'], requested) == VERBATIM:
        return deepcopy(raw), []
    from jsonschema import validate, ValidationError
    try:
        validate(raw, transport_schema(packet['kind'], requested))
    except ValidationError as exc:
        raise ValueError(f'Invalid source-id wire schema: {exc.message}') from exc
    sources = {s['id']: s for s in packet['sources']}
    if len(sources) != len(packet['sources']):
        raise ValueError('Ambiguous duplicate source IDs in input')
    canonical, audit = deepcopy(raw), []
    for section, rows in canonical.items():
        for row in rows:
            citations = []
            for citation in row['sources']:
                source_id = citation['source_id']
                if source_id not in sources:
                    raise ValueError(f'Unknown source ID: {source_id}')
                text = sources[source_id]['text']
                if not isinstance(text, str) or not text.strip():
                    raise ValueError('Referenced source message must have nonempty text')
                citations.append(dict(source_id=source_id, quote=text))
                audit.append(dict(section=section, row_id=row['id'], source_id=source_id,
                                  scope='entire_original_message', characters=len(text)))
            row['sources'] = citations
    return canonical, audit
