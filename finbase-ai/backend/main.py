import os, json, logging, time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from uuid import UUID, uuid4
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from indexer import ROOT, DATA
from rag import store, resolve, search, respond


@asynccontextmanager
async def lifespan(app):
    store()
    yield


app = FastAPI(title='FinBase AI',lifespan=lifespan)
limits = defaultdict(deque)


@app.middleware('http')
async def guard(request: Request, call_next):
    if request.method=='POST':
        if int(request.headers.get('content-length') or 0)>16384:
            return JSONResponse({'detail':'Request too large'},413)
        if 'content-length' not in request.headers:
            return JSONResponse({'detail':'Length required'},411)
        now = time.monotonic()
        bucket = limits[request.client.host]
        while bucket and now-bucket[0]>60:
            bucket.popleft()
        if len(bucket)>=30:
            return JSONResponse({'detail':'Try again in one minute'},429)
        bucket.append(now)
    response = await call_next(request)
    logging.getLogger('uvicorn.error').info(json.dumps(dict(path=request.url.path,status=response.status_code)))
    return response


app.add_middleware(CORSMiddleware,allow_origins=os.getenv('CORS_ORIGINS','http://localhost:5173').split(','),
                   allow_methods=['GET','POST'],allow_headers=['Content-Type'])

Question = Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=800)]


class Chat(BaseModel):
    question: Question
    session_id: UUID = Field(default_factory=uuid4)
    history: list[Question] = Field(default_factory=list,max_length=4)


class Source(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    filename: str
    section_number: str
    section_title: str
    page_number: int
    page_end: int
    excerpt: str
    relevance_score: float


class Reply(BaseModel):
    answer: str
    sources: list[Source]
    session_id: UUID
    response_time_ms: int
    grounded: bool
    mode: str


@app.get('/api/health')
def health():
    return dict(model_ready=True,index_ready=store()[2].ntotal>0,generation_configured=bool(os.getenv('GROQ_API_KEY')))


@app.get('/api/stats')
def stats():
    docs,rows,index,_ = store()
    return dict(documents=len(docs),chunks=len(rows),dimensions=index.d,pages=sum(d['pages'] for d in docs))


@app.get('/api/documents')
def documents():
    return store()[0]


@app.get('/api/documents/{document_id}')
def document(document_id:str, pdf:bool=False):
    for d in documents():
        if document_id==d['document_id']:
            return FileResponse(DATA/'documents'/d['filename'],media_type='application/pdf') if pdf else d
    raise HTTPException(404,'Unknown document')


@app.get('/api/evaluation/results')
def evaluation():
    file = ROOT.parent/'evaluation/results/results.json'
    return json.loads(file.read_text()) if file.exists() else {}


@app.post('/api/chat',response_model=Reply)
def chat(body:Chat):
    start = time.perf_counter()
    q = resolve(body.question,body.history)
    answer,sources,mode = respond(q,search(q),current_question=body.question)
    return dict(answer=answer,sources=sources,session_id=body.session_id,mode=mode,
                grounded=bool(sources),response_time_ms=round((time.perf_counter()-start)*1000))
