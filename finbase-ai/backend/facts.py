"""Evidence-bound numerical checks for financial answers."""
from dataclasses import dataclass
from decimal import Decimal
import re

NUMBER = re.compile(
    r'(?<![\w.])(?P<prefix>₹\s*|rs\.?\s*|inr\s*|T\s*\+\s*)?'
    r'(?P<value>-?(?:\d+(?:,\d{2,3})*(?:\.\d+)?(?::\d\d)?|\.\d+))'
    r'(?:\s*(?:-(?=[a-z]))?(?P<unit>%|percent(?:age)?\b|rupees?\b|am\b|pm\b|'
    r'years? of age\b|(?:business |working |calendar )?days?\b|months?\b|years?\b|hours?\b|lakh[s]?\b))?',
    re.I,
)


CARDINALS = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
VALUES = {word:i for i,word in enumerate(CARDINALS)}
VALUES.update({w:i*10 for i,w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split(),2)})
WORD_VALUE = re.compile(r'\b('+'|'.join(VALUES)+r')(?:[ -]('+'|'.join(CARDINALS[1:10])+
                        r'))?(?=[ -]*(?:%|(?:percent|rupee|lakh|month|year|hour|day|business day|calendar day|working day)s?\b))',re.I)


# Expand a shared unit without dropping a range endpoint or treating its dash
# as a minus sign. A standalone negative value must retain its sign.
RANGE = re.compile(
    r'(?<![\w.])(\d+(?:\.\d+)?)\s*(%|years?|months?|days?)?\s*'
    r'(?:[-–—]|\bto\b)\s*(<|less than\s+)?(\d+(?:\.\d+)?)\s*'
    r'(%|years?\b|months?\b|days?\b)',re.I)


def normalize(text):
    def replace(m):
        first = VALUES[m[1].lower()]
        if m[2] and first < 20:
            return m[0]
        return str(first + VALUES.get((m[2] or '').lower(),0))
    text = text.replace('−','-').replace('‑','-').replace('‐','-').replace('**','')
    text = re.sub(r'\bper\s+cent\b','percent',text,flags=re.I)
    text = re.sub(r'(?<=\d)\s*yrs?\b',' years',text,flags=re.I)
    text = WORD_VALUE.sub(replace,text)
    # Eligibility ages and investment durations cannot substitute for each other.
    text = re.sub(r'\b(?:age(?:d| of)?\s+)?(\d+)(?:\s*\+\s*(?:yrs?|years?)\b|\+(?=\s*(?:[),.;]|$)))',
                  r'\1 years of age',text,flags=re.I)
    text = re.sub(r'\b(?:aged?|age of)\s+(\d+)(?!\s*(?:%|years? of age))(?:\s+years?)?\b',
                  r'\1 years of age',text,flags=re.I)
    text = re.sub(r'\b(\d+)\s+years?(?=\s+(?:or older|and older|and above))',
                  r'\1 years of age',text,flags=re.I)
    text = re.sub(r'(?<=\d)\s*percent\b','%',text,flags=re.I)
    return RANGE.sub(lambda m:f'{m[1]} {m[2] or m[5]} to {m[3] or ""}{m[4]} {m[5]}',text)


def numbers(text):
    """Return normalized (unit, value) pairs. Money and rates are never interchangeable."""
    facts = set()
    for m in NUMBER.finditer(normalize(text)):
        value = m['value'].replace(',', '')
        unit = (m['unit'] or '').lower().rstrip('s')
        if ':' in value:
            h, minute = value.split(':')
            facts.add(('clock', (int(h), int(minute), unit)))
            continue
        value = Decimal(value)
        if (m['prefix'] or '').lower().startswith('t'):
            unit = 'T+'
        elif unit.endswith(' of age'):
            unit = 'age'
        elif unit.startswith('percent'):
            unit = '%'
        elif unit == 'lakh':
            unit, value = 'money', value * 100000
        elif m['prefix'] or unit == 'rupee':
            unit = 'money'
        facts.add((unit, value))
    return facts


def deposit_rates(refs):
    for r in refs:
        body = r['text']
        if not re.search(r'fixed deposits?',body,re.I) or 'Senior Citizen Rate' not in body:
            continue
        for line in body.splitlines():
            columns = line.split('|')
            if len(columns)==4:
                rates = [re.match(r'\s*(\d+(?:\.\d+)?)%',c) for c in columns[1:3]]
                if all(rates):
                    yield tuple(Decimal(m[1]) for m in rates)


def cooling_limit(refs):
    for r in refs:
        if 'upi' in r['text'].lower():
            m = re.search(r'maximum cumulative limit of (₹[\d,]+) for the initial \d+ hours '
                          r'following the PIN reset',' '.join(r['text'].split()),re.I)
            if m:
                return next(iter(numbers(m[1])))


# Match the entire clause, including the object of the denial. A leading
# "No" alone, a hypothetical, or an additional assertion never qualifies.
FD_DENIAL = re.compile(
    r'(?:no[,\s]+)?(?:'
    r'finbase (?:does not|doesn[’\x27]t) (?:offer|pay|provide) (?:a |an )?'
    r'(?:(?:interest )?rate of )?#'
    r'(?: (?:fd |fixed[- ]deposit )?(?:interest(?: rate)?|rate))?'
    r'(?: (?:on|for) (?:its )?(?:fixed[- ]deposits?|fds?))?'
    r'|(?:a |the )?#(?: (?:fd |fixed[- ]deposit )?(?:interest(?: rate)?|rate))? '
    r'is (?:not (?:a listed fd rate|correct|offered|available|listed)|incorrect)'
    r'(?: by finbase)?(?: (?:on|for) (?:fixed[- ]deposits?|fds?))?)'
)


def claim_template(clause, match):
    masked = clause[:match.start()]+'#'+clause[match.end():]
    return ' '.join(masked.strip(' .!').lower().split())


def rejected_limit(clause, match, fact, query, limit):
    # Require a complete, narrowly scoped denial and a conflicting positive rule.
    if fact not in numbers(query):
        return False
    template = claim_template(clause,match)
    if fact[0]=='money' and re.search(r'\bUPI\b',query,re.I) and re.search(r'reset',query,re.I):
        return bool(limit and fact!=limit and re.fullmatch(
            r'(?:no,\s*)?(?:the )?immediate upi limit is not #',template))
    return False


def supported_numbers(answer, query, refs):
    evidence = numbers('\n'.join(r['text'] for r in refs))
    inputs = numbers(query)
    fd_query = re.search(r'\b(?:fds?|fixed[- ]deposits?)\b',query,re.I)
    rates = list(deposit_rates(refs)) if fd_query or re.search(r'\bfds?\b|fixed deposit',answer,re.I) else []
    listed = {value for pair in rates for value in pair}
    text = re.sub(r'\bRs\.(?=\s*\d)','Rs ',normalize(answer),flags=re.I)
    for clause in re.split(r'[;\n!?]|\.(?!\d)|,?\s+(?:but|and|however|so)\s+',text,flags=re.I):
        for m in NUMBER.finditer(clause):
            fact = next(iter(numbers(m[0])))
            unit,value = fact
            prefix = clause[:m.start()].lower()
            if unit=='%' and rates:
                # The same denial grammar must reject denials of listed rates.
                if FD_DENIAL.fullmatch(claim_template(clause,m)):
                    if not fd_query or fact not in inputs or value<=max(listed):
                        return False
                    continue
                if value>max(listed):
                    return False
                denied = re.search(r'\b(?:does not offer|is not|never offers?)\s*$',prefix)
                if denied:
                    return False
                if re.search(r'highest|max(?:imum)?\b',prefix):
                    column = 0 if 'regular' in prefix else 1
                    if value!=max(pair[column] for pair in rates):
                        return False
            if unit=='money' and re.search(r'immediate upi limit',prefix):
                limit = cooling_limit(refs)
                if not limit:
                    return False
                if fact!=limit:
                    if not rejected_limit(clause,m,fact,query,limit):
                        return False
                elif re.search(r'\bnot\s*$',prefix):
                    return False
                continue
            if fact in evidence:
                continue
            if fact==('money',0) and zero_fee_supported(clause,query,refs):
                continue
            if fact in inputs and unit in {'month','day','year','hour'}:
                if re.search(r'minimum|initial|first|lock[- ]?in|at least|must wait|only after|threshold|eligib|requires?|starts?|maximum',clause,re.I):
                    return False
                if re.search(r'\b(?:within|after|before|at|for|in|during|an?|your|completed|completing)\s*$',prefix):
                    continue
            if unit=='day' and any(u.endswith(' day') and v==value for u,v in evidence):
                continue
            return False
    return True


def zero_fee_supported(answer,query,refs):
    """Accept a monetary zero only for the same explicitly fee-free service."""
    claim = re.search(r'(?:free|no (?:transaction )?(?:charges?|fees?))\s*\(?\s*'
                      r'(?:₹|INR|Rs\.?)\s*0\b',answer,re.I)
    if not claim:
        return False
    services = set(re.findall(r'\b[A-Z]{3,}\b',query+' '+answer))-{'KYC','INR','GST'}
    if not services:
        return False
    return any(services <= set(re.findall(r'\b[A-Z]{3,}\b',line)) and
               re.search(r'\bzero (?:transaction )?(?:charges?|fees?)\b',line,re.I)
               for r in refs for line in r['text'].splitlines())


def verify_surcharge(answer, selected, hits):
    """A separate GST row must match the card tier, fee label and percentage."""
    match = re.search(r'(\d+(?:\.\d+)?)\s*%[^%.]{0,110}?(?:plus|\+)\s*GST\b',answer,re.I)
    if not match:
        return selected
    rate = Decimal(match[1])
    if any(tax_line(line,rate) for r in selected for line in r['text'].splitlines()):
        return selected
    table = fee_table(rate,selected,hits)
    if not table:
        raise ValueError('Unverified surcharge')
    return selected if table in selected else selected+[table]


def tax_line(line,rate):
    return ('%',rate) in numbers(line) and re.search(r'%\s*(?:plus|\+)\s*GST\b',line,re.I)


def fee_table(rate,selected,hits):
    # Use only a retrieved table whose column and row both identify the charge.
    for primary in selected:
        title = primary.get('section_title','')
        tier = re.search(r'FinBase \w+(?= Credit Card)',title)
        if not tier:
            continue
        for line in primary['text'].splitlines():
            if ('%',rate) not in numbers(line) or ':' not in line:
                continue
            label = line.split(':',1)[0].strip('• ')
            for table in hits:
                if table.get('document_id')!=primary.get('document_id'):
                    continue
                rows = table['text'].splitlines()
                if tier[0] not in rows or label not in rows:
                    continue
                columns = [x for x in rows if re.fullmatch(r'FinBase \w+',x)]
                pos = rows.index(label)+1+columns.index(tier[0])
                if pos<len(rows) and tax_line(rows[pos],rate):
                    return table
    return None


FORECLOSURE = re.compile(r'\b(?:foreclos\w*|forclos\w*|early payoff)\b', re.I)
DENIED = re.compile(
    r"\b(?:not (?:permitted|allowed|possible|available|eligible)|cannot|can't|prohibited|"
    r"disallowed|barred|not be (?:foreclosed|closed)|no (?:full )?foreclosure)\b", re.I)
MONTHS = re.compile(r'\b(\d+(?:\.\d+)?)(?:st|nd|rd|th)?[ -]+(?:completed )?months?\b', re.I)


def is_foreclosure(q):
    return bool(FORECLOSURE.search(q) or
                (re.search(r'\bloan\b',q,re.I) and re.search(r'\bclos(?:e|ing|ure)\b',q,re.I)))


@dataclass(frozen=True)
class Schedule:
    restriction: int
    change: int
    early: Decimal
    late: Decimal
    source: str

    def rate(self, query):
        """An ordinal month or 'within N months' precedes completion of month N."""
        query = normalize(query)
        match = list(MONTHS.finditer(query))[-1]
        elapsed = Decimal(match[1])
        before = bool(re.search(r'\b(?:within|before|during|first|initial|prior to|less than|under)'
                                r'(?: completing)?(?: the)?(?: exactly)?\s*$',
                                query[:match.start()], re.I) or
                      re.search(r'\d(?:st|nd|rd|th)\b',match[0],re.I))
        if elapsed < self.restriction or (before and elapsed == self.restriction):
            return None
        if elapsed < self.change or (before and elapsed == self.change):
            return self.early
        return self.late


def schedule(refs):
    """Require all three rules in one authoritative passage, not isolated FAQ rates."""
    for r in refs:
        if not FORECLOSURE.search(r.get('section_title','')):
            continue
        body = ' '.join(r['text'].lower().split())
        lock = re.search(r'not permitted within the initial (\d+) months', body)
        early = re.search(r'(\d+(?:\.\d+)?)% of the outstanding principal [^•]*?'
                          r'prior to completing (\d+) months',body)
        late = re.search(r'after completing (\d+) months[^•]*?(\d+(?:\.\d+)?)% '
                         r'of the outstanding principal',body)
        if lock and early and late and early[2]==late[1] and int(lock[1])<int(early[2]):
            return Schedule(int(lock[1]),int(early[2]),Decimal(early[1]),Decimal(late[2]),r['chunk_id'])
    return None


def conditional_check(query, answer, refs):
    """None means the charge schedule is outside the scope of this question."""
    query,answer = normalize(query),normalize(answer)
    if not is_foreclosure(query) or not (MONTHS.search(query) or
            re.search(r'charge|fee|rate|cost|penalty|how much',query,re.I) or '%' in answer):
        return None
    policy = schedule(refs)
    if not policy:
        return False
    rates = {v for u,v in numbers(answer) if u=='%'}
    answer = ' '.join(answer.split())
    months = {Decimal(m[1]) for m in MONTHS.finditer(answer)}
    if MONTHS.search(query):
        rate = policy.rate(query)
        elapsed = Decimal(list(MONTHS.finditer(query))[-1][1])
        if rate is None:
            return (bool(DENIED.search(answer)) and not rates and
                    months <= {elapsed,policy.restriction} and
                    not re.search(rf'(?:after|once|from|at)(?: completing)? {policy.restriction} months?',answer,re.I) and
                    not re.search(r'\b(?:yes|is allowed|is permitted|can foreclose)\b', answer, re.I))
        if rates!={rate} or DENIED.search(answer) or re.search(
                r'\b(?:not|waived|free|no (?:charge|fee)|original principal)\b',answer,re.I):
            return False
        # A scenario response may mention the actual cutover, but cannot reverse it.
        if not months <= {elapsed,policy.change,policy.restriction}:
            return False
        for m in MONTHS.finditer(answer):
            month = Decimal(m[1])
            prefix = answer[:m.start()].lower()
            before = re.search(r'(?:before|prior to|less than|within|under)(?: completing)?\s*$',prefix)
            if before and (month != policy.change or rate != policy.early):
                return False
            if not before and month!=elapsed and policy.rate(m[0])!=rate:
                return False
            if month>elapsed and not before:
                return False
        return True

    # For a schedule overview, require explicit direction, fee and boundary in each clause.
    clauses = re.split(r'[;\n]|(?<!\d)\.|\.(?!\d)',answer.lower())
    if rates!={policy.early,policy.late}:
        return False
    seen = set()
    for clause in clauses:
        fees = {v for u,v in numbers(clause) if u=='%'}
        if DENIED.search(clause) and re.search(
                rf'\b(?:first|initial|within|before|under) {policy.restriction} months?',clause):
            seen.add('restricted')
        if not fees:
            continue
        if not re.search(rf'\b{policy.change} months?',clause):
            return False
        if re.search(r'before|prior to|less than|under', clause):
            if fees!={policy.early}:
                return False
            seen.add('early')
        elif re.search(r'after|once|at least|or more|onwards|and above',clause):
            if fees!={policy.late}:
                return False
            seen.add('late')
        else:
            return False
    return seen=={'restricted','early','late'}
