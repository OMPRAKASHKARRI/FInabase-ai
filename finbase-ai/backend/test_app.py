from fastapi.testclient import TestClient
import pytest
import rag
from main import app
from indexer import build,clean,encoder,passage
from evaluate import rank

client = TestClient(app)


def test_index():
    docs,rows,index,_ = rag.store()
    assert len(docs)==6 and sum(d['pages'] for d in docs)==152
    assert index.d==384 and index.ntotal==len(rows)==len(set(r['chunk_id'] for r in rows))
    assert build()[2].ntotal==index.ntotal
    assert clean(' I1,000 ')=='₹1,000'
    assert 'Senior Citizen Rate' in rows[0]['text']
    assert all(len(encoder().tokenizer(passage(r)).input_ids)<=encoder().max_seq_length for r in rows)


@pytest.mark.parametrize('method',['dense','bm25','hybrid'])
def test_retrieve(method):
    hits = rag.search('personal loan foreclosure charges',method)
    assert rank(dict(document_id='sample_5',section_number='6.2',page=3),hits)


@pytest.mark.parametrize('q',['','   ','a'*801])
def test_invalid(q):
    assert client.post('/api/chat',json={'question':q}).status_code==422


def test_api(monkeypatch):
    monkeypatch.delenv('GROQ_API_KEY',raising=False)
    for path in ['health','stats','documents','documents/sample_1','evaluation/results']:
        assert client.get('/api/'+path).status_code==200
    assert client.get('/api/documents/sample_7').status_code==404
    assert client.get('/api/documents/sample_1?pdf=true').content.startswith(b'%PDF')
    prior = 'Personal loan foreclosure charges'
    for month in (18,30,3):
        a = client.post('/api/chat',json=dict(question=f'What about after {month} months?',history=[prior])).json()
        assert a['mode']=='retrieval' and a['sources'][0]['section_number']=='6.2'
    b = client.post('/api/chat',json=dict(question='Who won the cricket match?')).json()
    assert b['session_id']!=a['session_id'] and b['answer']==rag.FALLBACK
    assert rag.resolve('UPI limit?',[prior])=='UPI limit?'


@pytest.mark.parametrize('failure',['timeout','error','malformed','429'])
def test_provider(monkeypatch,failure):
    monkeypatch.setenv('GROQ_API_KEY','test')
    def fake(*args,**kwargs):
        if failure=='timeout':
            raise rag.httpx.TimeoutException('timeout')
        if failure=='error':
            raise rag.httpx.ConnectError('offline')
        return rag.httpx.Response(429 if failure=='429' else 200,request=rag.httpx.Request('POST',args[0]),json={})
    monkeypatch.setattr(rag.httpx,'post',fake)
    hits = rag.search('personal loan foreclosure')
    assert rag.respond('loan',hits)[2]=='retrieval'
    with pytest.raises(KeyError):
        rag.validate(dict(answer='abc',ids=['missing']),hits)
    with pytest.raises(ValueError):
        rag.validate(dict(answer='98765%',ids=[hits[0]['chunk_id']]),hits)
