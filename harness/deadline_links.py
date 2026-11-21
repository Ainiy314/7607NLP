"""Evidence-link proposals requiring semantic review before memory updates.

A unique date reference is a candidate for semantic review, never authority to
merge projects, delete facts, infer a year or rescore old experiments.
"""
import re
from copy import deepcopy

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


def build_reviewed_deadline_atom(proposal,source,old_item_id,old_atom,review_verdict):
    """Create a new draft only after explicit link review; caller still reviews it.

    No journal writes, acceptance, scoring or inferred-year changes occur here.
    """
    if review_verdict!='supported' or proposal.get('status')!='unique_candidate_requires_semantic_review':
        raise ValueError('Unique evidence link and supported relationship review required')
    if source['role']!='user' or proposal['correction']['source_id']!=source['id']:
        raise ValueError('Correction must be owned by the current user source')
    prior=proposal['candidates'][0]['source_id']
    if prior not in old_atom['source_ids'] or old_atom['kind']!='user_fact' or old_atom['subject']!='user' or old_atom['slot']!='deadline':
        raise ValueError('Prior project deadline evidence does not match target atom')
    result=deepcopy(old_atom)
    old_month,old_day=proposal['old_month_day'];new_month,new_day=proposal['new_month_day']
    result.update(text=f'Project deadline moved from {old_month.title()} {old_day} to {new_month.title()} {new_day}.',
        source_ids=[source['id'],prior],supersedes=[old_item_id],since=None,until=None)
    return result
