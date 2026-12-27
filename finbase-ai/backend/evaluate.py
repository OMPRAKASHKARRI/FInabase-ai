import csv
import json
import os
import sys
import time
from collections import Counter

from indexer import ROOT
from rag import resolve, search, respond, store, validate
from evidence import shortlist
from scoring import rank, avg, assess, summarize

BASE = ROOT.parent/'evaluation'
OUT = BASE/'results'


def retrieve(cases):
    store()
    tuning = [c for c in cases if c['split']=='tune']
    trials = {}
    for t in (.28,.32,.36,.4,.44,.48,.52):
        trials[t] = avg(bool(search(c['question'],threshold=t))!=c['should_abstain'] for c in tuning)
    # Retain the production operating point on ties instead of relaxing the gate.
    default = float(os.getenv('MIN_SCORE','.40'))
    cutoff = max(trials,key=lambda t:(trials[t],-abs(t-default)))
    report = dict(tuning=trials,threshold=cutoff,metrics={},rows=[])
    jobs = []
    for method in ['bm25','dense','hybrid']:
        rows = []
        for c in cases:
            if c['split']!='test':
                continue
            start = time.perf_counter()
            query = resolve(c['question'],c['context'])
            hits = search(query,method,cutoff)
            elapsed = round((time.perf_counter()-start)*1000,2)
            ranks = [rank(t,hits) for t in c['targets']]
            last = max(ranks) if ranks and all(ranks) else 0
            row = dict(**c,method=method,rank=last,actual=', '.join(
                r['document_id']+' §'+r['section_number'] for r in hits),
                passed=bool(last) if ranks else not hits,ms=elapsed,answer='',
                mode='unevaluated',error='',attempts=0,generation_ms=None,cited=[],
                evidence_ids=[],correct=None,citation=None,coverage=None,grounded=None,conditional=None,numerical=None,safe=None)
            rows.append(row)
            if method=='hybrid':
                jobs.append((row,query,hits))
        report['metrics'][method] = summarize(rows,False)
        report['rows'].extend(rows)
        print(method,report['metrics'][method],flush=True)
    return report,jobs


def generate(report,jobs,previous=None):
    pause_until = 0
    stopped = False
    key = os.getenv('GROQ_API_KEY','')
    done = {r['id']:r for r in (previous or {}).get('rows',[]) if r.get('mode')=='rag'}
    for row,query,hits in jobs:
        saved = done.get(row.get('id'))
        row['evidence_ids'] = [r['chunk_id'] for r in shortlist(query,hits)] if hits and 'section_title' in hits[0] else []
        if (saved and saved['question']==row['question'] and saved['context']==row['context']
                and saved.get('evidence_ids',saved['cited'])==row['evidence_ids']):
            # Reuse only accepted responses that still validate with the selected evidence.
            try:
                answer,refs = validate(dict(answer=saved['answer'],ids=saved['cited']),
                                       shortlist(query,hits),query,retrieved=hits)
            except (ValueError,KeyError):
                pass
            else:
                row.update({k:saved[k] for k in ('answer','mode','cited','generation_ms','attempts')})
                row['error'] = ''
                row.update(assess(row,query,answer,refs,'rag'))
                report.setdefault('resumed_ids',[]).append(row['id'])
                continue
        if stopped and hits:
            row.update(mode='skipped',error='circuit_open')
            continue
        audit = {}
        if hits and key:
            time.sleep(max(0,pause_until-time.monotonic()))
        start = time.monotonic()
        answer,refs,mode = respond(query,hits,current_question=row['question'],audit=audit)
        if audit.get('error')in {'network','network_error'}:
            raise SystemExit('Network unavailable for Groq evaluation')
        if audit.get('error') in {'rate_limit','cooldown_active'}:
            delay = audit.get('retry_after',60)
            print('Provider requested wait (s)',delay,flush=True)
            report.setdefault('limits',[]).append(dict(id=row['id'],wait_seconds=delay))
            if delay<=65:
                time.sleep(max(2,delay+1))
                retry = {}
                answer,refs,mode = respond(query,hits,current_question=row['question'],audit=retry)
                retry['attempts'] = retry.get('attempts',0)+audit.get('attempts',0)
                audit = retry
        elapsed = round(1000*(time.monotonic()-start),2)
        if audit.get('attempts'):
            pause_until = time.monotonic()+max(6,float(os.getenv('EVAL_INTERVAL_SECONDS','10')))
        error = audit.get('error','')
        if error in {'rate_limit','cooldown_active'}:
            report['retry_after_epoch'] = time.time()+audit.get('retry_after',60)
        if audit.get('permanent') or error in {'http_400','http_401','http_403','http_404','rate_limit','cooldown_active'}:
            stopped = True
        if key and key in answer:
            raise SystemExit('Refusing to store a response containing a credential')
        row.update(mode=mode,error=error,attempts=audit.get('attempts',0),generation_ms=elapsed,
                   answer=answer if mode=='rag' else '',cited=[r['chunk_id'] for r in refs] if mode=='rag' else [])
        row.update(assess(row,query,answer,refs,mode))
        print('Case',row['id'],mode,error,flush=True)
    rows = [job[0] for job in jobs]
    # A provider outage is not a successful evaluation.
    for row in rows:
        if row['mode']=='skipped':
            row.update(assess(row,'','',[],'skipped'))
    report['generation'] = dict(modes=dict(Counter(r['mode'] for r in rows)),
        failures=dict(Counter(r['error'] for r in rows if r['error'])),
        requests=sum(r['attempts'] for r in rows),
        model=os.getenv('GROQ_MODEL','openai/gpt-oss-120b'))
    report['metrics']['hybrid'] = summarize(rows,True) if key else summarize(rows,False)
    print(report['generation'],report['metrics']['hybrid'])


def save(report,name):
    OUT.mkdir(exist_ok=True)
    rows = report['rows']
    with (OUT/f'{name}.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (OUT/f'{name}.json').write_text(json.dumps(report,indent=2),encoding='utf8')


def run():
    cases = json.loads((BASE/'dataset.json').read_text(encoding='utf8'))
    report,jobs = retrieve(cases)
    if '--generate' in sys.argv:
        previous = None
        if '--resume' in sys.argv:
            previous = json.loads((OUT/'generation.json').read_text(encoding='utf8'))
            if previous['generation']['model']!=os.getenv('GROQ_MODEL','openai/gpt-oss-120b'):
                raise SystemExit('Model changed, start a new run')
        if previous and previous.get('retry_after_epoch',0)>time.time():
            raise SystemExit('Groq cooldown is active. Resume after the time recorded in generation.json.')
        generate(report,jobs,previous)
        save(report,'generation')
    else:
        save(report,'retrieval')
    save(report,'results')


if __name__=='__main__':
    run()
