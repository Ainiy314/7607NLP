"""Source-unit accountability, not a semantic entailment checker."""
import re


def source_units(text):
    # Offsets always refer to the immutable original, including punctuation.
    units=[]
    for match in re.finditer(r'[^.!?;\n]+(?:[.!?;]+|$)',text):
        start,end=match.span()
        while start<end and text[start].isspace(): start+=1
        if start<end:
            units.append(dict(id=len(units),start=start,end=end,text=text[start:end]))
    return units


STOP=set('how what when where why which who should could would can will do does did i we you my our me us a an the to for of in on at as is are be it this that and or with have has please help want need like'.split())
def words(text):
    def inflection_key(word):
        if word.endswith('ies') and len(word)>5:
            word=word[:-3]+'y'
        elif word.endswith('ing') and len(word)>5:
            word=word[:-3]
        elif word.endswith('ed') and len(word)>4:
            word=word[:-2]
        elif word.endswith('s') and not word.endswith('ss') and len(word)>4:
            word=word[:-1]
        if word.endswith('e') and len(word)>4:
            word=word[:-1]
        return word
    # Necessary correspondence only: structure/structuring share structur.
    # This is a small English heuristic, not an entailment or linguistic model.
    return {inflection_key(w) for w in set(re.findall(r'[a-z]{3,}',text.casefold()))-STOP}


def is_request(text):
    text=re.sub(r'^(?:(?:anyway|also|so|one more thing|last thing)\s*[,：:\u2014\u2013-]\s*|back to [^:：]{1,40}[:：]\s*)','',text.strip(),flags=re.I)
    return bool(re.match(r'(?:how|what|when|where|why|which|who|can|could|would|should|will|do|does|did|is|are|please)\b',text,re.I))


def request_matches(text,atoms):
    if any(not isinstance(a,dict) or not isinstance(a.get('text'),str) for a in atoms):
        return False
    content=words(text)
    # A generic anaphoric follow-up may add no new content beyond an already
    # reviewed task request. Trust coverage's referent judgement in this narrow
    # case; never let a biography atom or an empty list cover a request.
    linked=words(' '.join(a.get('text','') for a in atoms))
    generic=words('help put make shape give write draft build turn one it them this that these those together something around')
    if atoms and re.search(r'\b(it|them|one|this|that|these|those)\b',text,re.I) and all(a.get('slot')=='task_requirement' for a in atoms):
        specific=content-generic
        if not specific or specific<=linked:
            return True  # Every remaining concrete qualifier still must match.
    return bool(content) and len(content & linked)>=min(2,len(content))


def check_coverage(result,units,atoms):
    if not isinstance(result,dict) or set(result)!={'complete','reason','units'} or type(result['complete']) is not bool or not isinstance(result['reason'],str) or not result['reason'].strip() or not isinstance(result['units'],list):
        raise ValueError('Coverage requires explicit source-unit accounting')
    seen=set()
    complete=result['complete']
    for row in result['units']:
        if not isinstance(row,dict) or set(row)!={'id','status','atom_indices','reason'}:
            raise ValueError('Invalid source-unit coverage row')
        n=row['id']
        if type(n) is not int or n<0 or n>=len(units) or n in seen:
            raise ValueError('Unknown or duplicate source unit')
        seen.add(n)
        if row['status'] not in {'covered','irrelevant','uncertain'} or not isinstance(row['reason'],str) or not row['reason'].strip():
            raise ValueError('Coverage status and reason required')
        indices=row['atom_indices']
        if not isinstance(indices,list) or any(type(i) is not int or i<0 or i>=len(atoms) for i in indices) or len(indices)!=len(set(indices)):
            raise ValueError('Invalid coverage atom index')
        if row['status']=='covered' and not indices:
            raise ValueError('Covered source unit needs an atom')
        if row['status']!='covered' and indices:
            raise ValueError('Uncovered unit cannot claim atom links')
        text=units[n]['text']
        request=is_request(text)
        if row['status']=='uncertain' or (request and row['status']!='covered'):
            complete=False
        if request and row['status']=='covered':
            # Necessary lexical signal only. Paraphrases may conservatively stay
            # incomplete; overlap never establishes semantic correctness.
            if not request_matches(text,[atoms[i] for i in indices]):
                complete=False
    if seen!=set(range(len(units))):
        raise ValueError('Coverage omitted a source unit')
    return complete


def uncovered_requests(result,units,atoms):
    """Only valid accounting can nominate exact, explicit request spans."""
    check_coverage(result,units,atoms)
    targets=[]
    for row in result['units']:
        unit=units[row['id']]
        if is_request(unit['text']) and (row['status']!='covered' or not request_matches(
                unit['text'],[atoms[i] for i in row['atom_indices']])):
            targets.append(unit)
    return targets


def uncovered_declarations(result,units,atoms):
    """Only validated uncertain non-question spans, never invented dates/state."""
    check_coverage(result,units,atoms)
    return [units[row['id']] for row in result['units']
            if row['status']=='uncertain' and not is_request(units[row['id']]['text'])]
