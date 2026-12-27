import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
import main
import rag
from facts import supported_numbers
from evidence import shortlist

FD = 'I heard FinBase offers 25% interest on fixed deposits.'
UPI = 'Is the UPI limit ₹5 lakh immediately after resetting my PIN?'
LOAN = 'Can I foreclose my personal loan within two months by paying 3%?'
VIDEO = 'Can I complete video KYC on Sunday at midnight?'


@pytest.mark.parametrize('query,answer,ok',[
    (FD,'FinBase does not offer 25% FD interest.',True),
    (FD,'No, FinBase does not offer 25% interest. The highest listed rate is 8.00%.',True),
    (FD,'FinBase offers 25% FD interest.',False),
    (FD,'No, FinBase offers 25% FD interest.',False),
    (FD,'FinBase does not offer 25%, but offers 30%.',False),
    (FD,'FinBase does not offer 25%, but offers 25%.',False),
    (FD,'FinBase does not offer 35% FD interest.',False),
    (FD,'The highest listed senior citizen FD rate is 8%.',True),
    (FD,'The highest listed senior citizen FD rate is 7.5%.',False),
    (FD,'FinBase does not offer 8% FD interest.',False),
    (FD,'FinBase offers twenty five percent FD interest.',False),
    (UPI,'The immediate UPI limit is not ₹5 lakh.',True),
    (UPI,'The immediate UPI limit is ₹5 lakh.',False),
    (UPI,'The immediate UPI limit is ₹1,00,000.',False),
    (UPI,'The immediate UPI limit is not ₹5,000.',False),
    (LOAN,'Full foreclosure is not permitted within two months.',True),
    ('Can I foreclose within 3 months?',
     'No, full foreclosure is not permitted within the first 6 months, so you cannot close it within 3 months.',True),
    (LOAN,'Paying 3% allows foreclosure within two months.',False),
    (LOAN,'Full foreclosure is not permitted within the first two months.',False),
])
def test_claims(query,answer,ok):
    hits = shortlist(query,rag.search(query))
    data = dict(answer=answer,ids=[hits[0]['chunk_id']])
    if ok:
        assert rag.validate(data,hits,query)[0]==answer
    else:
        with pytest.raises(ValueError):
            rag.validate(data,hits,query)


def test_denial_needs_policy():
    assert not supported_numbers('FinBase does not offer 25% FD interest.',FD,[dict(text='Rates vary.')])


@pytest.mark.parametrize('question',[VIDEO,'Can I complete video KYC on Sunday?',
    'Is video verification available at midnight?', 'Can I complete KYC at 10 PM?',
    'Are agents available on national holidays?', 'Can I complete video KYC at 10 AM on Monday?',
    'Is Saturday available for video verification?', 'What documents should I keep ready?',
    'Is a photocopy of my PAN card accepted?', 'Is GPS mandatory?',
    'Are weekend video KYC appointments available?'])
def test_video(question,monkeypatch):
    monkeypatch.delenv('GROQ_API_KEY',raising=False)
    reply = main.chat(main.Chat(question=question))
    assert reply['mode']=='retrieval'
    row = reply['sources'][0]
    assert row['preview_page']==2 and 'Video KYC Process' in row['section_title']
    assert 'Monday through Saturday from 9:00 AM to 8:00 PM IST' in reply['answer']


def test_dormancy():
    q = 'How do I reactivate a dormant account?'
    row = shortlist(q,rag.search(q))[0]
    assert 'Dormancy' in row['section_title']
    assert rag.respond(VIDEO,[row])[2]=='abstention'


def test_parts(monkeypatch):
    monkeypatch.setattr(rag.httpx,'post',lambda *a,**kw:pytest.fail('unexpected call'))
    reply = main.chat(main.Chat(question=' '.join([FD,LOAN,UPI,VIDEO])))
    assert reply['part_sources']==[r['chunk_id'] for r in reply['sources']]
    assert [r['section_number'] for r in reply['sources']][:2]==['1','6.2']
    assert len(reply['sources'])==4 and 'Operating Hours' in reply['answer']
    reply = main.chat(main.Chat(question=VIDEO+' Who won the cricket match? '+VIDEO))
    assert len(reply['sources'])==1 and reply['part_sources'][1] is None
    assert main.chat(main.Chat(question=VIDEO*5))['mode']=='clarification'


@pytest.mark.parametrize('value,seconds',[('2',2),('0.35',.35),('bad',60)])
def test_retry(value,seconds):
    assert rag.retry_delay(value)==seconds


def test_shared_limit(monkeypatch):
    now = [100]
    monkeypatch.setenv('GROQ_API_KEY','test')
    monkeypatch.setattr(rag.time,'monotonic',lambda:now[0])
    calls = []
    def post(*args,**kwargs):
        calls.append(1)
        return httpx.Response(429,headers={'Retry-After':'15.5'})
    monkeypatch.setattr(rag.httpx,'post',post)
    hits = rag.search(FD)
    def ask(_):
        audit = {}
        assert rag.respond(FD,hits,audit=audit)[2]=='retrieval'
        return audit
    assert ask(0)['error']=='rate_limit'
    now[0]+=5
    with ThreadPoolExecutor(6) as pool:
        assert all(x==dict(error='cooldown_active',retry_after=10.5) for x in pool.map(ask,range(12)))
    assert len(calls)==1
    now[0]+=11
    assert ask(0)['error']=='rate_limit' and len(calls)==2


@pytest.mark.parametrize('content,category',[
    ('{','invalid_json'),('{}','invalid_schema'),('','empty_generation'),
    ('{"answer":"yes","ids":[]}','invalid_citation'),
    ('timeout','provider_timeout'),('network','network_error'),('server','provider_error'),
    ('claim','unsupported_numerical_claim')])
def test_diagnostics(monkeypatch,content,category):
    monkeypatch.setenv('GROQ_API_KEY','test')
    monkeypatch.setattr(rag.time,'sleep',lambda _:None)
    hits = rag.search(FD)
    def post(url,**kwargs):
        if content=='timeout':
            raise httpx.ReadTimeout('private')
        if content=='network':
            raise httpx.ConnectError('private')
        if content=='server':
            return httpx.Response(503,request=httpx.Request('POST',url))
        value = json.dumps(dict(answer='Offers 25%',ids=[hits[0]['chunk_id']])) if content=='claim' else content
        return httpx.Response(200,request=httpx.Request('POST',url),json={'choices':[{'message':{'content':value}}]})
    monkeypatch.setattr(rag.httpx,'post',post)
    log = {}
    answer,refs,mode = rag.respond(FD,hits,audit=log)
    assert mode=='retrieval' and refs and 'private' not in answer
    assert log==dict(error=category,attempts=2)


def test_question_boundaries():
    assert main.split_questions(FD+' Is that correct?')==[FD+' Is that correct?']
    assert main.split_questions('UPI fees; FD rates')==['UPI fees','FD rates']
    assert main.split_questions('What are FD rates and can I foreclose my loan?')==[]


def test_cooldown_api(monkeypatch,caplog):
    monkeypatch.setenv('GROQ_API_KEY','private-provider-token')
    monkeypatch.setattr(rag.httpx,'post',lambda *a,**kw:httpx.Response(429,headers={'retry-after':'12.5'}))
    with caplog.at_level('INFO',logger='uvicorn.error'):
        result = main.chat(main.Chat(question=VIDEO))
    assert 0<result['retry_after']<=12.5 and result['mode']=='retrieval'
    entry = json.loads(caplog.records[-1].message)
    assert entry['request_id'] and entry['failure']=='rate_limit'
    assert entry['cooldown_seconds']==result['retry_after']
    assert VIDEO not in caplog.text and 'private-provider-token' not in caplog.text
