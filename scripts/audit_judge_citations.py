"""Diagnose citation failures without changing responses or accepting normalized quotes."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.memory_metrics import validate_judgment

PUNCTUATION = str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'})


def citation_issues(packet, judgment):
    sources = {s['id']: s for s in packet['sources']}
    issues = []
    for section, rows in judgment.items():
        for row in rows:
            for citation in row.get('sources', []):
                source = sources.get(citation['source_id'])
                quote = citation['quote']
                if source and quote.strip() and quote in source['text']:
                    continue
                text = source['text'] if source else ''
                if not source:
                    kind = 'unknown_source_id'
                elif not quote.strip():
                    kind = 'empty_quote'
                elif quote.casefold() in text.casefold():
                    kind = 'case_only_difference'
                elif quote.translate(PUNCTUATION) in text.translate(PUNCTUATION):
                    kind = 'punctuation_only_difference'
                elif quote.translate(PUNCTUATION).casefold() in text.translate(PUNCTUATION).casefold():
                    kind = 'case_and_punctuation_difference'
                else:
                    kind = 'not_verbatim'
                issues.append(dict(section=section, row_id=row['id'], source_id=citation['source_id'],
                                   quote=quote, source_text=text, kind=kind, accepted=False))
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    audits = []
    for response_path in sorted(args.run.rglob('*.response.json')):
        response = json.loads(response_path.read_text(encoding='utf-8'))
        packet = json.loads(response_path.with_name(response_path.name.replace('.response.json', '.input.json')).read_text(encoding='utf-8'))
        judgment = response['tool_calls'][0]['arguments'] if len(response['tool_calls']) == 1 else None
        if not isinstance(judgment, dict):
            audits.append(dict(response=str(response_path), status='unparsed_no_repair'))
            continue
        try:
            validate_judgment(packet, judgment)
            error = None
        except (ValueError, KeyError, TypeError) as exc:
            error = str(exc)
        audits.append(dict(response=str(response_path), validation_error=error,
                           source_citation_issues=citation_issues(packet, judgment)))
    output = args.run / 'citation_audit.json'
    output.write_text(json.dumps(dict(api_calls=0, normalization_used_only_for_diagnosis=True,
        raw_outputs_changed=False, grades_created=False, audits=audits), ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(audits=len(audits), invalid_citations=sum(len(a.get('source_citation_issues', [])) for a in audits),
                         output=str(output), api_calls=0)))


if __name__ == '__main__':
    main()
