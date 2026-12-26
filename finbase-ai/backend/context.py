"""Stateless resolution using only bounded questions and server-owned passage metadata."""
import re
from dataclasses import dataclass
from indexer import words, passage

# Product names and abbreviations are routing hints, never a source of policy facts.
PRODUCTS = {
    'fixed deposit': r'fixed deposits?|fds?',
    'UPI': r'upi|unified payments interface',
    'credit card': r'credit cards?|neo|luxe|metal',
    'savings account': r'savings?|debit cards?',
    'personal loan': r'loans?|foreclos\w*|prepayment|emi|noc',
    'KYC': r'kyc|know your customer',
    'transfer': r'neft|rtgs|imps|atm',
}
TIER = re.compile(r'\b(neo|luxe|metal)\b', re.I)
SCENARIO = re.compile(r'\b(?:(?:after|within|at|in|before|for|over|by)\s+)?'
                      r'(?:completing\s+)?(?:exactly\s+)?(?:₹\s*)?\d[\d,.]*'
                      r'(?:\s*(?:%|months?|days?|hours?|years?|weeks?|lakhs?|rupees?))?',re.I)
DURATION = re.compile(r'\b\d+(?:\.\d+)?[ -]*(hours?|days?|months?|years?|weeks?)\b',re.I)
REFERENCE = re.compile(r'\b(it|its|their|that|this|these|those|instead|actually|meant|same)\b',re.I)
FUNCTION = set('what about if i do does this that is are its it my how and in a for the can '
               'me will be to of within after at before when many much get there should '
               'any happen happens when would on then actually instead meant please'.split())
GENERIC = {'fee','fees','limit','charges','charge','rate','penalty','close','cost','allowed'}


def products(q):
    return {name for name,pattern in PRODUCTS.items() if re.search(r'\b(?:'+pattern+r')\b',q,re.I)}


def focus(q):
    return {w for w in words(SCENARIO.sub(' ',q)) if w.isalpha() and w not in FUNCTION}


def fragment(q):
    return not products(q) and not (focus(q)-GENERIC)


@dataclass
class Topic:
    label: str
    rows: list
    previous: str


def active(history, lookup, search):
    recent = history[-4:]
    legacy_product = any(isinstance(x,str) and products(x) for x in recent)
    for turn in reversed(recent):
        if isinstance(turn,str):
            q,rows = turn,[]
            if legacy_product and not products(turn) and REFERENCE.search(turn):
                continue
        else:
            q = turn.question
            rows = [lookup[i] for i in turn.chunk_ids if i in lookup]
        if not rows and fragment(q):
            continue
        if not rows:
            rows = search(q)[:1]
        if not rows:
            return None
        r = rows[0]
        # Resolve from the verified title, not an assistant answer or client-supplied labels.
        title = r['section_title']
        tier = TIER.search(title) or TIER.search(q)
        if tier:
            label = tier[0]+' credit card'
        elif re.search(r'\bvideo kyc\b',q+' '+title,re.I):
            label = 'Video KYC'
        elif re.search(r'\bforeclos\w*',q+' '+title,re.I):
            label = 'personal loan foreclosure'
        elif 'UPI' in title or 'UPI' in products(q):
            label = 'UPI '+('PIN reset cooling period' if 'cooling' in title.lower() else '')
        else:
            label = r['category']
            if 'deposit' in label.lower():
                label = 'fixed deposit'
            if 'saving' in label.lower():
                label = 'digital savings account'
        return Topic(label,rows,q)
    return None


def resolve_query(q,history,lookup,search,similarity):
    explicit = products(q)
    # A general feature (debit card) can belong to the active savings product.
    feature = explicit=={'savings account'} and 'saving' not in q.lower()
    if explicit and not feature:
        return q
    vague = fragment(q)
    # A reference to an unspecified object is not a product.
    needs_anchor = vague or (REFERENCE.search(q) and len(focus(q))<=1)
    if not history:
        return '' if needs_anchor else q
    topic = active(history,lookup,search)
    if topic is None:
        return '' if needs_anchor else q
    if len({r['document_id'] for r in topic.rows})>1 and vague:
        return ''
    if feature and 'saving' not in topic.label:
        return q
    current = focus(q)
    vocab = set(words(' '.join(passage(r) for r in topic.rows)))
    overlap = {w for w in current if w in vocab or w.rstrip('s') in vocab}
    anchor = topic.rows[0]
    timing = DURATION.search(q)
    unit = timing[1].lower().rstrip('s') if timing else ''
    compatible_time = unit and (unit in vocab or unit+'s' in vocab)
    if compatible_time and not vague:
        # Time alone must never imply that an unrelated subject is supported.
        subjects = current - GENERIC
        family = {w.rstrip('s') for r in lookup.values() if r['document_id']==anchor['document_id']
                  for w in words(r['section_title']+' '+r['text'])}
        if subjects and not any(any(x.startswith(w.rstrip('s')) for x in family) for w in subjects):
            return q
    if not vague and not compatible_time:
        # Semantic similarity is local to the previous passage. Do not pull a new
        # subject into context just because it has a common price/fee word.
        shared = overlap-GENERIC
        sim = similarity(q,anchor)
        related = any(
            r['document_id']==anchor['document_id']
            and set(words(topic.label)) <= set(words(r['section_title']))
            and current.intersection(words(r['section_title']))-GENERIC
            for r in lookup.values())
        if not related and not shared and not (REFERENCE.search(q) and len(current)<=2):
            if sim<.31 or not overlap:
                return q
        if not related and not REFERENCE.search(q) and len(shared)<len(current)/2 and sim<.24:
            return q
    if unit and not compatible_time and vague:
        return ''
    # Backwards compatibility for clean, single-topic legacy anchors. Never
    # carry previous scenarios, corrections or multiple earlier questions.
    prior = topic.previous
    if (all(isinstance(x,str) for x in history) and fragment(q) and
            len(products(prior))==1 and not SCENARIO.search(prior) and
            len(prior)<90 and not re.search(r'\b(without|before|unless|within|after)\b',prior,re.I)):
        return prior+' '+q
    label = topic.label
    # Use a server title only for anaphora and elapsed-time references.
    title = anchor['section_title']
    if (vague or REFERENCE.search(q) or compatible_time) and not re.match(r'Q\d+:?',title):
        title = SCENARIO.sub('',title).replace('-Hour','hour')
        if not set(words(title)).intersection(words(label)) or REFERENCE.search(q):
            label += ' '+title
    return label.strip()+' '+q
