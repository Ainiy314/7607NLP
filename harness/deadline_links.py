"""Offline evidence-link proposals only; NOT enabled in a memory system.

A unique date reference is a candidate for semantic review, never authority to
merge projects, delete facts, infer a year or rescore old experiments.
"""
import re

DATE=r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})\b'
CORRECTION=re.compile(r'\bmy deadline\s+(?:(?:has|had|was|got|is)\s+)?(?:moved|pushed|extended)(?:\s+back)?\s+from\s+'+DATE+r'\s+to\s+'+DATE,re.I)
OLD=re.compile(r'\bmy project\s+(?:is\s+)?due\s+(?:on\s+)?'+DATE,re.I)


def propose_deadline_correction(source,prior_sources):
    if source['role']!='user':
        return dict(status='no_user_correction',candidates=[],auto_commit=False)
    match=CORRECTION.search(source['text'])
    if not match:
        return dict(status='no_explicit_date_correction',candidates=[],auto_commit=False)
    old=(match[1].lower(),int(match[2])); new=(match[3].lower(),int(match[4]))
    candidates=[]
    for prior in prior_sources:
        if prior['role']!='user' or prior['order']>=source['order']:
            continue
        for stated in OLD.finditer(prior['text']):
            if (stated[1].lower(),int(stated[2]))==old:
                candidates.append(dict(source_id=prior['id'],span=list(stated.span()),text=stated[0]))
    return dict(status='unique_candidate_requires_semantic_review' if len(candidates)==1 else 'ambiguous_or_missing_owner',
        candidates=candidates,correction=dict(source_id=source['id'],span=list(match.span()),text=match[0]),
        old_month_day=list(old),new_month_day=list(new),auto_commit=False,
        policy='Do not bind a project deadline to the current interaction task. Do not infer unique current project from a new project alone.')
