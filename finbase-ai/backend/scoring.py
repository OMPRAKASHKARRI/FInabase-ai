"""Deterministic evaluation heuristics. The labels here never enter retrieval or prompts."""
import re
from statistics import mean

from facts import numbers, supported_numbers, conditional_check, DENIED
from rag import terms


def rank(target,hits):
    return next((i for i,r in enumerate(hits,1) if
        all(r[k]==target[k] for k in ('document_id','section_number')) and
        r['page_number']<=target['page']<=r['page_end']),0)


def avg(seq):
    values = [x for x in seq if x is not None]
    return round(mean(values),4) if values else None


# Extra units and polarity from the original policies. The short labels in
# dataset.json are kept intact for the longitudinal retrieval comparison.
UNITS = {10:'₹100',15:'₹999',17:'₹5,00,000',22:'₹5,00,000',26:'₹25,000',
         35:'₹10,000',37:'9:00 AM;8:00 PM',40:'1.00%;₹5,000'}
POLARITY = {
    4:r'\b(?:zero|no|0%?)\s+interest|interest (?:is )?(?:zero|not payable)',
    14:r'\b(?:no|not|doesn.t|without|excluded)\b',
    20:r'\b(?:free|complimentary|no (?:cost|charge|fee))\b',
    23:r'\b(?:free|zero (?:fees|transaction fees)|no (?:cost|charges?|fees?))\b',
    31:DENIED.pattern,
    36:r'\b(?:accept\w*|valid|yes|eligible)\b',
    38:r'\b(?:reject\w*|not accepted|cannot|no|not allowed)\b',
    39:r'\b(?:enabled|required|yes|mandatory|must|need)\b',
}
CONDITIONS = {28,29,30,31,32}


def citation_match(targets,refs):
    return (bool(targets and refs) and all(rank(t,refs) for t in targets)
            and all(any(rank(t,[r]) for t in targets) for r in refs))


def lexical_support(answer, refs):
    """Approximate claim coverage, including non-numerical statements."""
    vocabulary = terms(' '.join(r['text']+' '+r['section_title']+' '+r['category'] for r in refs))
    claims = re.split(r'(?<=[.!?])\s+|[\n;]',answer)
    checked = []
    for claim in claims:
        content = terms(claim)-{'ye','no','not','finbase','only','also','must','should','your'}
        if content:
            checked.append(len(content & vocabulary)/len(content)>=.4)
    return bool(checked) and all(checked)


def assess(case, query, answer, refs, mode):
    """All supported generation attempts enter denominators, including failed requests."""
    if case['should_abstain']:
        return dict(safe=mode=='abstention' and not refs)
    expected = UNITS.get(case['id'],case['expected'])
    required = numbers(expected)
    actual = numbers(answer) if mode=='rag' else set()
    generated = mode=='rag' and bool(refs)
    numeric_support = generated and supported_numbers(answer,query,refs)
    numeric = numeric_support and required<=actual
    condition = None
    if case['id'] in CONDITIONS:
        condition = generated and conditional_check(query,answer,refs) is True
        if case['id'] in {29,30,32}:
            condition = condition and {x for x in actual if x[0]=='%'}==required
        if case['id']==31:
            condition = condition and bool(DENIED.search(answer))
    if case['id']==17:
        condition = generated and bool(re.search(r'exceed|cross|more than|above|over |greater than|>',answer,re.I))
    if case['id']==40:
        condition = generated and ('hour',24) in actual and bool(re.search(r'first|initial|following|after|within',answer,re.I))
    polarity = POLARITY.get(case['id'])
    facts = bool(re.search(polarity,answer,re.I)) if polarity else True
    if case['id'] in (20,23,36,39) and re.search(
            r'\b(?:not|never|cannot|unaccepted|rejected)\b',answer,re.I):
        facts = False
    if not required and not polarity:
        facts = all(x.lower() in answer.lower() for x in expected.split(';'))
    grounded = numeric_support and condition is not False and lexical_support(answer,refs)
    correct = generated and facts and numeric and condition is not False
    return dict(correct=correct,citation=generated and citation_match(case['targets'],refs),
                coverage=generated and all(rank(t,refs) for t in case['targets']),
                grounded=grounded,numerical=numeric if required else None,
                conditional=condition,safe=grounded and correct)


def summarize(rows, generation):
    positive = [r for r in rows if r['targets']]
    negative = [r for r in rows if not r['targets']]
    metrics = {f'Hit@{k}':avg(0<r['rank']<=k for r in positive) for k in (1,3,5)}
    metrics.update(MRR=avg(1/r['rank'] if r['rank'] else 0 for r in positive),
                   abstention=avg(not r['actual'] for r in negative),ms=avg(r['ms'] for r in rows))
    for key in ('correct','citation','coverage','grounded','numerical','conditional','safe'):
        metrics[key] = avg(r.get(key) for r in rows) if generation else None
    if generation:
        metrics['final_abstention'] = avg(r['safe'] for r in negative)
        metrics['generation_ms'] = avg(r['generation_ms'] for r in rows if r['attempts'])
    return metrics
