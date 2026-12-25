"""Regression expectations are independent of the production schedule parser."""
from uuid import uuid4
import json
import pytest
from fastapi.testclient import TestClient

import rag
from main import app
from facts import supported_numbers, conditional_check
from scoring import assess, summarize, citation_match

TOPIC = 'What are the personal loan foreclosure charges?'


@pytest.fixture(scope='module')
def clause():
    rows = rag.store()[1]
    return next(r for r in rows if r['document_id']=='sample_5' and r['section_number']=='6.2')


def validate(query,answer,row):
    return rag.validate(dict(answer=answer,ids=[row['chunk_id']]),[row],query)[0]


@pytest.mark.parametrize('months,expected',[(3,None),(6,'3%'),(12,'3%'),(18,'3%'),
                                             (23,'3%'),(24,'1.5%'),(30,'1.5%')])
def test_foreclosure_completed_months(months,expected,clause):
    q = f'What if I foreclose my loan after {months} months?'
    assert rag.search(q)[0]['chunk_id']==clause['chunk_id']
    for fee in [None,'3%','1.5%']:
        result = 'full foreclosure is not permitted' if fee is None else f'the charge is {fee} of outstanding principal'
        answer = f'After {months} months, {result}.'
        if fee==expected:
            assert validate(q,answer,clause)==answer
        else:
            with pytest.raises(ValueError):
                validate(q,answer,clause)


@pytest.mark.parametrize('when,expected',[
    ('within 6 months','Full foreclosure is not permitted.'),
    ('before completing 6 months','Full foreclosure is not permitted.'),
    ('during the 6th month','Full foreclosure is not permitted.'),
    ('after completing 6 months','3% of the outstanding principal.'),
    ('during the 24th month','3% of the outstanding principal.'),
    ('prior to completing 24 months','3% of the outstanding principal.'),
    ('after completing 24 months','1.5% of the outstanding principal.')])
def test_wording_at_boundary(when,expected,clause):
    assert validate('Loan foreclosure '+when,expected,clause)==expected


def test_policy_source_is_dynamic(clause):
    changed = dict(clause,text=clause['text'].replace('3%','4.25%').replace('24 months','20 months'))
    assert validate('Loan foreclosure at 18 months','4.25% of outstanding principal',changed)
    assert validate('Loan foreclosure at 20 months','1.5% of outstanding principal',changed)
    with pytest.raises(ValueError):
        validate('Loan foreclosure after 18 months','3% of outstanding principal',changed)


def test_overview_and_wrong_conditions(clause):
    answer = ('Full foreclosure is not permitted within the first 6 months.\n'
              'Before completing 24 months the charge is 3% of outstanding principal.\n'
              'After completing 24 months the charge is 1.5% of outstanding principal.')
    assert validate(TOPIC,answer,clause)
    swapped = answer.replace('3%','x').replace('1.5%','3%').replace('x','1.5%')
    with pytest.raises(ValueError):
        validate(TOPIC,swapped,clause)


@pytest.mark.parametrize('bad',[
    'After 18 months, there is an 18% fee.',
    '3% of the original principal.',
    'After completing 24 months the charge is 3%.',
    'At 24 months the charge is 3%.',
    'At 18 months the charge is -3%.',
    '3% applies only after 18 months.',
    'The charge is not 3%.',
    'A 3% charge and a ₹18 processing fee apply.',
    'The charge is 1.5% before 24 months and 3% thereafter.',
    'Full foreclosure is prohibited after 18 months.'])
def test_reject_conflicting_claims(bad,clause):
    with pytest.raises(ValueError):
        validate('Loan foreclosure after 18 months, is it 18%?',bad,clause)


def test_policy_requires_primary_evidence(clause):
    assert conditional_check('Loan foreclosure at 18 months','3%',[
        dict(clause,section_title='FAQ',text='Charge of 3%')]) is False


@pytest.mark.parametrize('text,ok',[
    ('INR 100000 at 1.50% for 3 business days',True),
    ('₹1,00,000 at 1.5 percent for 3 business days',True),
    ('₹1,00,000 at 15% for 3 business days',False),
    ('₹1,00,000 at 1.5% for 3 calendar days',False),
    ('₹1,00,001 at 1.5%',False),
    ('1.5% plus 100000%',False),
    ('1.5% plus .25% tax',False),
    ('An 18-month period at 1.50%',True),
    ('1.5% starting at 8:00 AM',False),
    ('1.5% within 18 months',True),
    ('1.5% within 18 days',False)])
def test_typed_amounts(text,ok):
    refs = [dict(text='₹1,00,000 | 1.50% | 3 business days | 8:00 PM')]
    assert supported_numbers(text,'what happens within 18 months?',refs)==ok


@pytest.mark.parametrize('query',[
    'What is the mortgage refinance rate?', 'What is the home loan interest rate?',
    'What is the student loan interest rate?', 'What is the pet insurance premium?',
    'How do I renew my passport?', 'What is the price of gold today?'])
def test_unsupported_products(query):
    assert not rag.search(query)


@pytest.mark.parametrize('q',['Can I take a loan against agricultural farmland?',
                              'What are personal loan charges?', 'Are deposits insured?',
                              'What is the interest rate for senior citizens on FDs?'])
def test_supported_neighbors(q):
    assert rag.search(q)


def test_sequential_raw_history_and_switch():
    history = [TOPIC]
    for months in (18,30,3):
        q = f'What about after {months} months?'
        resolved = rag.resolve(q,history)
        assert resolved==TOPIC+' '+q
        assert rag.search(resolved)[0]['section_number']=='6.2'
        history.append(q)
    for switch in ['What about UPI limits?','What about mortgage refinance rates?','What about Neo?']:
        assert rag.resolve(switch,history)==switch
    assert rag.resolve('What is the limit?',history+['UPI transfers?']).startswith('UPI transfers?')


def test_no_stale_numeric_context():
    q = rag.resolve('And after 30 months?', ['Loan foreclosure after 18 months?'])
    assert '18' not in q and '30' in q


def test_isolated_sessions_and_ambiguity(monkeypatch):
    monkeypatch.delenv('GROQ_API_KEY',raising=False)
    a,b = str(uuid4()),str(uuid4())
    client = TestClient(app)
    def ask(sid,q,history):
        response = client.post('/api/chat',json=dict(question=q,session_id=sid,history=history))
        assert response.status_code==200
        data = response.json()
        assert data['session_id']==sid
        return data
    assert ask(a,TOPIC,[])['sources'][0]['document_id']=='sample_5'
    assert ask(b,'What about after 30 months?',[])['mode']=='clarification'
    assert ask(b,'What is the limit?',['UPI payments'])['sources'][0]['document_id']=='sample_2'
    assert ask(a,'What about after 30 months?',[TOPIC])['sources'][0]['section_number']=='6.2'
    assert not ask(b,'Can I close it?',[])['sources']


def test_generation_scoring_counts_failures(clause):
    target = dict(document_id='sample_5',section_number='6.2',page=3)
    c = dict(id=29,expected='3%',targets=[target],should_abstain=False)
    q = 'Loan foreclosure after 18 months'
    def score(a,mode='rag'):
        return assess(c,q,a,[clause],mode)
    assert not score('13% of outstanding principal')['correct']
    assert not score('3% of outstanding principal and 2.75% tax')['grounded']
    assert not score('3% of outstanding principal after 24 months')['conditional']
    assert not citation_match([target],[clause,dict(clause,section_number='2')])
    good = score('After 18 months the charge is 3% of outstanding principal.')
    assert all(good.values())
    failed = score('3% of outstanding principal','retrieval')
    assert not any(failed.values())
    rows = [dict(**c,rank=1,attempts=1,ms=1,generation_ms=1,**r) for r in (good,failed)]
    result = summarize(rows,True)
    for metric in ('correct','conditional','numerical','citation','grounded','safe'):
        assert result[metric]==.5
    assert summarize(rows,False)['correct'] is None


def test_groq_validation_with_mocked_success(monkeypatch):
    hits = rag.search(TOPIC)
    monkeypatch.setenv('GROQ_API_KEY','test')
    answer = 'After 18 months the charge is 3% of the outstanding principal.'
    def post(url,**kwargs):
        context = json.loads(kwargs['json']['messages'][1]['content'])
        assert len(context['evidence'])==1
        assert context['question']=='What about after 18 months?'
        assert 'foreclosure' in context['topic']
        assert TOPIC not in context['question']
        message = json.dumps(dict(answer=answer,ids=[hits[0]['chunk_id']]))
        return rag.httpx.Response(200,request=rag.httpx.Request('POST',url),
            json={'choices':[{'message':{'content':message}}]})
    monkeypatch.setattr(rag.httpx,'post',post)
    current = 'What about after 18 months?'
    assert rag.respond(TOPIC+' '+current,hits,current_question=current)==(answer,[hits[0]],'rag')


def test_redundant_citation_coverage_differs_from_exact_set(clause):
    target = dict(document_id='sample_5',section_number='6.2',page=3)
    case = dict(id=29,expected='3%',targets=[target],should_abstain=False)
    score = assess(case,'Loan foreclosure after 18 months','3% of outstanding principal',
                   [clause,dict(clause,section_number='23')],'rag')
    assert score['coverage'] and not score['citation']


def test_independent_fee_threshold_check():
    target = dict(document_id='sample_3',section_number='1.3',page=2)
    case = dict(id=17,expected='5,00,000',targets=[target],should_abstain=False)
    clause = next(r for r in rag.store()[1] if r['document_id']=='sample_3' and r['section_number']=='1.3')
    for phrase,ok in [('at exactly',False),('upon crossing',True)]:
        result = assess(case,'Annual fee waiver?',f'Annual fee waived {phrase} ₹5,00,000 in annual retail spending.',
                        [clause],'rag')
        assert result['conditional']==ok and result['correct']==ok


def test_rate_limit_and_skips_do_not_inflate_scores(monkeypatch):
    import evaluate
    monkeypatch.setenv('GROQ_API_KEY','test')
    def denied(q,hits,*,audit,current_question):
        audit.update(error='rate_limit',retry_after=90,attempts=1)
        return 'Source excerpt only',hits,'retrieval'
    monkeypatch.setattr(evaluate,'respond',denied)
    rows = [dict(id=29,question='Loan foreclosure after 18 months',targets=[{}],should_abstain=False,
                 expected='3%',rank=1,attempts=0,ms=1) for _ in range(2)]
    report = dict(metrics={})
    evaluate.generate(report,[(row,row['question'],[{}]) for row in rows])
    assert report['generation']['modes']=={'retrieval':1,'skipped':1}
    assert report['metrics']['hybrid']['correct']==0


def test_long_rate_limit_is_not_retried(monkeypatch):
    calls = []
    monkeypatch.setenv('GROQ_API_KEY','test')
    def limited(url,**kwargs):
        calls.append(1)
        return rag.httpx.Response(429,headers={'retry-after':'90'})
    monkeypatch.setattr(rag.httpx,'post',limited)
    audit = {}
    assert rag.respond(TOPIC,rag.search(TOPIC),audit=audit)[2]=='retrieval'
    assert calls==[1] and audit['retry_after']==90


def test_verbal_zero_matches_only_the_relevant_transfer_fee():
    row = next(r for r in rag.store()[1] if r['document_id']=='sample_4' and r['section_number']=='3')
    q = 'NEFT and RTGS charges for full KYC?'
    assert validate(q,'NEFT & RTGS transfers are free (₹0) for Full‑KYC accounts.',row)
    assert not supported_numbers('ATM withdrawals are free (₹0).','ATM charges?',[row])
    assert not supported_numbers('NEFT is free (₹0).','NEFT charges?',[dict(text='No upper limit for NEFT.')])


def test_tax_requires_matching_fee_and_tier():
    hits = rag.search('Luxe foreign currency markup?')
    source = next(r for r in hits if r['section_number']=='1.2')
    data = dict(answer='The Luxe markup is 1.50% on foreign transactions (plus GST).',
                ids=[source['chunk_id']])
    _,refs = rag.validate(data,hits,'Luxe foreign currency markup?')
    assert [r['section_number'] for r in refs]==['1.2','21']
    with pytest.raises(ValueError):
        rag.validate(data,[source],'Luxe foreign currency markup?')
