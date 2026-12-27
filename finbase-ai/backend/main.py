import re, os, json, logging, time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from uuid import UUID, uuid4
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field, StringConstraints, ConfigDict, field_validator
from typing import Annotated
from indexer import ROOT, DATA
from rag import store, resolve, search, respond, metadata
from evidence import preview_page, shortlist
from context import products
import rag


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


class PriorTurn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: Question
    chunk_ids: list[Annotated[str,StringConstraints(pattern='^[0-9a-f]{16}$')]] = Field(min_length=1,max_length=5)

    @field_validator('chunk_ids')
    @classmethod
    def known(cls,ids):
        if len(set(ids))!=len(ids) or any(i not in metadata() for i in ids):
            raise ValueError('Invalid history references')
        return ids


class Chat(BaseModel):
    question: Question
    session_id: UUID = Field(default_factory=uuid4)
    history: list[Question | PriorTurn] = Field(default_factory=list,max_length=4)


class Source(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    filename: str
    section_number: str
    section_title: str
    page_number: int
    page_end: int
    preview_page: int
    excerpt: str
    relevance_score: float


class Reply(BaseModel):
    answer: str
    sources: list[Source]
    session_id: UUID
    response_time_ms: int
    grounded: bool
    mode: str
    retry_after: float | None = None
    part_sources: list[str | None] = Field(default_factory=list)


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


SINGLE = 'Please ask one question at a time so I can match each answer to the right policy.'


def split_questions(text):
    # Keep a premise with a short confirmation question, but split product switches.
    text = re.sub(r'(?<!\?)[ \t]*\r?\n[ \t]*(?=is (?:that|this|it) (?:true|correct)\??$)',' ',text,flags=re.I)
    parts = []
    for group in re.split(r'(?<=\?)\s*|[;\n]+',text):
        sentences = re.split(r'(?<=\.)\s+(?=[A-Z])',group.strip())
        pending = ''
        for item in sentences:
            if not item:
                continue
            if pending and products(item) and products(pending) and products(item).isdisjoint(products(pending)):
                parts.append(pending)
                pending = ''
            pending = (pending+' '+item).strip()
        if pending:
            parts.append(pending)
    if len(parts)>4 or any(re.search(r'\b(?:and|also|plus)\s+(?:can|how|what|when|is|are|does|do|will)\b',p,re.I)
                           and len(products(p))>1 for p in parts):
        return []
    if len(parts)>1 and any(re.fullmatch(r'(?:is (?:that|this|it) (?:true|correct)|really)\??',p,re.I)
                            for p in parts):
        return []
    return parts


def excerpts(parts):
    sources = {}
    mapping = []
    lines = []
    for i,part in enumerate(parts,1):
        q = resolve(part,[])
        candidates = shortlist(q,search(q)) if q else []
        row = candidates[0] if candidates else None
        key = row['chunk_id'] if row else None
        mapping.append(key)
        if not row:
            text = rag.FALLBACK
        elif key in sources:
            text = f'See the excerpt for question {mapping.index(key)+1}.'
        else:
            sources[key] = dict(row,preview_page=preview_page(row,row['text'],part))
            text = row['text']
        lines.append(f'Question {i}\n{text}')
    if sum(map(len,lines))>12000:
        return SINGLE,[],'clarification',[]
    return '\n\n'.join(lines),list(sources.values()),'retrieval' if sources else 'abstention',mapping


@app.post('/api/chat',response_model=Reply)
def chat(body:Chat):
    start = time.perf_counter()
    audit = {}
    parts = split_questions(body.question)
    mapping = []
    if len(parts)==1:
        q = resolve(body.question,body.history)
        hits = search(q)
        middle = time.perf_counter()
        answer,sources,mode = respond(q,hits,current_question=body.question,audit=audit)
    else:
        answer,sources,mode,mapping = excerpts(parts) if parts else (SINGLE,[],'clarification',[])
        if None in mapping:
            audit['error']='insufficient_evidence'
        middle = time.perf_counter()
    end = time.perf_counter()
    remaining = rag.cooldown.remaining() if audit.get('retry_after') else None
    if not mapping:
        sources = [dict(r,preview_page=preview_page(r,answer,body.question)) for r in sources]
    logging.getLogger('uvicorn.error').info(json.dumps(dict(
        request_id=str(uuid4()),cooldown_seconds=remaining,
        retrieval_ms=round(1000*(middle-start)),generation_ms=round(1000*(end-middle)),
        retrieval_mode='hybrid',selected_ids=[r['chunk_id'] for r in sources],
        retry_count=max(0,audit.get('attempts',0)-1),failure=audit.get('error'),response_mode=mode)))
    return dict(answer=answer,sources=sources,retry_after=remaining,part_sources=mapping,session_id=body.session_id,mode=mode,
                grounded=bool(sources),response_time_ms=round((time.perf_counter()-start)*1000))
