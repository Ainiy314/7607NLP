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
    return set(re.findall(r'[a-z]{3,}',text.casefold()))-STOP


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
        request=bool(re.match(r'(?:how|what|when|where|why|which|can|could|would|please)\b',text,re.I))
        if row['status']=='uncertain' or (request and row['status']!='covered'):
            complete=False
        if request and row['status']=='covered':
            # Necessary lexical signal only. Paraphrases may conservatively stay
            # incomplete; overlap never establishes semantic correctness.
            content=words(text)
            linked=words(' '.join(atoms[i].get('text','') for i in indices))
            if len(content & linked)<min(2,len(content)) or not content:
                complete=False
    if seen!=set(range(len(units))):
        raise ValueError('Coverage omitted a source unit')
    return complete
