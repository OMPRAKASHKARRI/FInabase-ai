import hashlib, json, os, re, sys
from pathlib import Path
from functools import lru_cache
import torch
import faiss
import pymupdf
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT/'.env')
DATA = ROOT/'data'
MODEL = 'sentence-transformers/all-MiniLM-L6-v2'
CATEGORIES = ['Deposits & wealth','Payments & UPI','Credit cards','Savings accounts','Personal loans','KYC & security']
torch.set_num_threads(2)


def words(text):
    return re.findall(r'\w+', text.lower())


def clean(line):
    return re.sub(r'\bI(?=\d)', '₹', line.strip()).replace('**','')


def sections(pdf):
    blocks = []
    for page in pdf:
        for line in page.get_text().splitlines():
            line = clean(line)
            match = re.fullmatch(r'(?:Section ([\w.-]+):|(\d+\.\d+)|(Q\d+):) (.+)', line)
            if match:
                a,b,q,title = match.groups()
                blocks.append((a or b or '23', (q+' ' if q else '')+title, []))
            elif blocks and line:
                blocks[-1][2].append((page.number+1,line))
    return blocks


def extract(file, category, model):
    with pymupdf.open(file) as pdf:
        title = ' '.join(pdf[0].get_text().split('Document Code')[0].split())
        info = dict(filename=file.name, document_id=file.stem, document_title=title,
                    category=category, pages=len(pdf))
        rows = []
        seen = set()
        for num, heading, lines in sections(pdf):
            if not lines:
                continue
            prefix = category+' '+heading+'\n'
            parts = []
            width = 4 if (file.stem,num)==('sample_1','1') else 3 if (file.stem,num)==('sample_4','2') else 0
            for page,line in lines:
                parts.append((page,line))
            # Keep short tables in row order, with column names above the values.
            if width:
                start = next((i for i,(_,x) in enumerate(parts) if x in ('Tenure Bucket','Daily Balance Slab')),None)
                if start is not None:
                    end = start + width*(6 if width==4 else 4)
                    parts[start:end] = [(parts[i][0],' | '.join(x for _,x in parts[i:i+width]))
                                        for i in range(start,end,width)]
            text = '\n'.join(x for _,x in parts)
            if num=='23':
                key = re.sub(r'\s*\([^()]*\d+\)$','',heading[5:])
                if key in seen:
                    continue
                seen.add(key)
            offsets = model.tokenizer(text,return_offsets_mapping=True,add_special_tokens=False,
                                      verbose=False)['offset_mapping']
            size = model.max_seq_length-len(model.tokenizer(prefix).input_ids)-4
            if size<32:
                raise ValueError(heading)
            for i in range(0,len(offsets),size-24):
                lo,hi = offsets[i][0],offsets[min(i+size,len(offsets))-1][1]
                body = text[lo:hi]
                if body in seen:
                    continue
                seen.add(body)
                assert len(model.tokenizer(prefix+body).input_ids)<=model.max_seq_length
                rows.append(dict(**info,section_number=num,section_title=heading,text=body,
                    page_number=parts[text[:lo].count('\n')][0],page_end=parts[text[:hi].count('\n')][0],
                    chunk_id=hashlib.sha256((file.name+num+body).encode()).hexdigest()[:16]))
                if i+size>=len(offsets):
                    break
        return dict(**info,chunks=len(rows),indexed=True),rows


def passage(r):
    return r['category']+' '+r['section_title']+'\n'+r['text']


@lru_cache
def encoder():
    try:
        return SentenceTransformer(MODEL,local_files_only=True)
    except OSError:
        return SentenceTransformer(MODEL)


def build(force=False):
    model = encoder()
    files = [DATA/'documents'/f'sample_{i}.pdf' for i in range(1,7)]
    digest = hashlib.sha256(Path(__file__).read_bytes()+b''.join(f.read_bytes() for f in files)).hexdigest()
    folder = DATA/'indexes'/digest
    folder.mkdir(parents=True,exist_ok=True)
    meta,vec = folder/'metadata.json',folder/'vectors.faiss'
    try:
        if force:
            raise ValueError
        docs,rows = json.loads(meta.read_text())
        index = faiss.read_index(str(vec))
        if index.ntotal!=len(rows):
            raise ValueError
    except (OSError,RuntimeError,ValueError):
        docs,rows = [],[]
        for f,c in zip(files,CATEGORIES):
            doc,chunks = extract(f,c,model)
            docs.append(doc)
            rows.extend(chunks)
        vectors = model.encode(list(map(passage,rows)),normalize_embeddings=True)
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        faiss.write_index(index,str(vec))
        meta.write_text(json.dumps([docs,rows]))
    return docs,rows,index,BM25Okapi([words(passage(r)) for r in rows])


if __name__=='__main__':
    print(build('--force' in sys.argv)[2].ntotal)

