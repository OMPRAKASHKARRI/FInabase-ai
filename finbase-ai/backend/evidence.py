"""Rank and compact evidence separately from retrieval and from benchmark labels."""
from functools import lru_cache
import re
import pymupdf
from indexer import DATA, clean, passage, words
from facts import numbers, supported_numbers, fee_table, schedule, is_foreclosure, MONTHS
from context import TIER, products

FAQ = re.compile(r'^Q\d+\b')
FILLER = set('what for in which when after before my this how can is a are does will to i '
             'of and if about on the it do with at an me its be there get that'.split())


def tokens(s):
    return {w.removesuffix('s') for w in words(s) if w not in FILLER and w.isalpha()}


def verification_intent(q):
    if products(q)-{'KYC'} or re.search(r'dorman|reactivat|inactive|inactivity',q,re.I):
        return ''
    video = re.search(r'\b(?:kyc|video verification|video agents?)\b',q,re.I)
    agents = re.search(r'(?:^|\b(?:are|the|when are|will|do)\s+)agents?\b',q,re.I)
    if video or agents:
        if re.search(r'when|hours?|timings?|available|availability|appointment|holiday|midnight|weekend|'
                     r'(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d\s*(?:am|pm)\b',q,re.I):
            return 'Operating Hours'
    if re.search(r'\bgps\b|geolocation|photocop\w*.*pan|pan.*photocop|documents?.*(?:ready|prepare)',q,re.I):
        return 'Prerequisites'
    return ''


def verification_policy(q,r):
    intent = verification_intent(q)
    return (intent and 'video kyc' in r['section_title'].lower() and
            intent.lower() in r['text'].lower() and not FAQ.match(r['section_title']))


def quality(q,r,position):
    expanded = re.sub(r'\bfds?\b','fixed deposit',q.lower())
    topic = tokens(expanded)
    body = tokens(passage(r))
    title = r['section_title']
    score = len(topic & body)/max(1,len(topic)) + .2/(position+1)
    if 'amount' in topic and '₹' in r['text']:
        score += .28
    if FAQ.match(title):
        # A directly matching worked example can contain a calculation or
        # interpretation absent from the general rule.
        question = title.split(' ',1)[-1].split('?')[0]
        exact = words(question)==words(q.rstrip('?'))
        score += .70 if exact and re.search(r'\d',q) else -.42
    elif 'schedule' in title.lower():
        score -= .18
    if TIER.search(q):
        name = TIER.search(q)[0].lower()
        score += .45 if name in words(title) else -.25
    if not FAQ.match(title):
        # Proximity on a single policy line helps distinguish a minimum
        # deposit from a minimum holding period with similar vocabulary.
        lines = r['text'].splitlines()
        span = max((len(tokens(line)&topic) for line in lines),default=0)
        score += .30*span/max(1,len(topic))
        content = [w for w in words(expanded) if w not in FILLER]
        if any(' '.join(content[j:j+3]) in r['text'].lower() for j in range(len(content)-2)):
            score += .12
    return score


def shortlist(q,hits):
    if not hits:
        return []
    if verification_intent(q):
        return [r for r in hits if verification_policy(q,r)][:1]
    if is_foreclosure(q) and (MONTHS.search(q) or re.search(r'charge|fee|rate|cost|penalty',q,re.I)):
        policy = schedule(hits)
        if policy:
            return [r for r in hits if r['chunk_id']==policy.source]
    ranked = sorted(enumerate(hits),key=lambda item:quality(q,item[1],item[0]),reverse=True)
    best = ranked[0][1]
    chosen = [best]
    covered = tokens(passage(best))
    named = products(q)
    tiers = {name.lower() for name in TIER.findall(q)}
    def scopes(r):
        # Look at the document subject, not incidental mentions in its text.
        title = r['document_title']+' '+r['section_title']
        return (products(title)&named) | ({t.lower() for t in TIER.findall(r['section_title'])}&tiers)
    subjects = scopes(best)
    for i,r in ranked[1:]:
        missing = tokens(re.sub(r'\bfds?\b','fixed deposit',q.lower()))-covered
        adds = missing & tokens(passage(r))
        related = quality(q,r,i)>.35
        new_subject = (len(named)>1 or len(tiers)>1) and scopes(r)-subjects
        if (new_subject and adds) or (related and len(adds)>=2 and tokens(q).intersection(tokens(r['section_title']+' '+r['category']))):
            chosen.append(r)
            subjects |= scopes(r)
            covered |= tokens(passage(r))
        if len(chosen)>=3:
            break
    # Tables may qualify a quoted percentage with an additional tax. Only
    # add one when the matching service row and product column verify it.
    if TIER.search(best['section_title']):
        for line in best['text'].splitlines():
            label,sep,description = line.partition(':')
            if not sep or len(tokens(label)&tokens(q))<2:
                continue
            for unit,rate in numbers(description):
                if unit=='%':
                    table = fee_table(rate,[best],hits)
                    if table and table not in chosen:
                        chosen.append(table)
    return chosen


def compact(answer,query,refs):
    """Keep evidence for new claims. Never drop a required number or a separate product."""
    if len(refs)<2:
        return refs
    keep = list(refs)
    relevant = tokens(answer)
    for r in reversed(refs):
        others = [x for x in keep if x!=r]
        if not others:
            break
        unique = relevant & tokens(passage(r))
        remainder = tokens(' '.join(passage(x) for x in others))
        if not unique-remainder and supported_numbers(answer,query,others):
            keep.remove(r)
    return keep


@lru_cache(maxsize=152)
def page_text(filename,page):
    with pymupdf.open(DATA/'documents'/filename) as pdf:
        return clean(pdf[page-1].get_text())


def preview_page(r,answer,q):
    if r['page_end']==r['page_number']:
        return r['page_number']
    def score(page):
        text = page_text(r['filename'],page)
        return (len(numbers(answer)&numbers(text)),len(tokens(answer+' '+q)&tokens(text)))
    return max(range(r['page_number'],r['page_end']+1),key=score)
