"""Run independent conversational development scenarios through the actual chat endpoint."""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import main
from indexer import ROOT
from facts import numbers
from scoring import avg

BASE = ROOT.parent/'evaluation'
CASES = json.loads((BASE/'conversations.json').read_text(encoding='utf8'))


@contextmanager
def browser_history():
    # Keep the contract under test by executing the same ES module React imports.
    script = """
import {historyFor} from './src/history.js'
import {createInterface} from 'node:readline'
for await (const line of createInterface({input:process.stdin})) {
  console.log(JSON.stringify(historyFor(JSON.parse(line))))
}
"""
    env = {k:v for k,v in os.environ.items() if k in ('PATH','SYSTEMROOT','TEMP','TMP')}
    with subprocess.Popen(['node','--input-type=module','-e',script],cwd=ROOT.parent/'frontend',
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env,
                          encoding='utf8',text=True) as node:
        def history(turns):
            node.stdin.write(json.dumps(turns)+'\n')
            node.stdin.flush()
            return json.loads(node.stdout.readline())
        try:
            yield history
        finally:
            node.stdin.close()


def matches(expected,answer):
    actual = numbers(answer)
    for token in expected.split(';'):
        if token.isdigit():
            if not re.search(rf'(?<![\d.,]){token}(?!\d)',answer):
                return False
        elif numbers(token):
            if not numbers(token)<=actual:
                return False
        elif not re.search(token,answer,re.I):
            return False
    return True


def location(r):
    return r['document_id'].split('_')[-1]+'/'+r['section_number']


def exercise(live=False):
    if live and not os.getenv('GROQ_API_KEY'):
        raise RuntimeError('A configured provider is required for live evaluation')
    chats = defaultdict(list)
    ids = defaultdict(uuid4)
    rows = []
    trace = {}
    search = main.search
    def tracked(q):
        hits = search(q)
        trace.update(query=q,retrieved=[location(x) for x in hits])
        return hits
    respond = main.respond
    pause_until = 0
    last = BASE/'results/generation.json'
    deadline = json.loads(last.read_text(encoding='utf8')).get('retry_after_epoch',0) if live and last.exists() else 0
    blocked = deadline>time.time()
    if blocked:
        print('Groq cooldown active. No remote requests until the provider permits a retry.',flush=True)

    def monitored(*args,**kwargs):
        nonlocal blocked, pause_until
        audit = kwargs['audit']
        if blocked:
            # Continue real API retrieval and payload checks without sending
            # further requests to a provider that denied this batch.
            with patch.dict(os.environ,{'GROQ_API_KEY':''}):
                result = respond(*args,**kwargs)
            audit['error'] = 'skipped' if args[1] else None
        else:
            if live and args[1]:
                time.sleep(max(0,pause_until-time.monotonic()))
            result = respond(*args,**kwargs)
            if audit.get('attempts'):
                pause_until = time.monotonic()+max(7,float(os.getenv('EVAL_INTERVAL_SECONDS','10')))
            delay = audit.get('retry_after',0)
            if audit.get('error') in {'rate_limit','cooldown_active'}:
                pause_until = max(pause_until,time.monotonic()+delay+1)
                blocked = delay>65
            if audit.get('permanent') or audit.get('error') in {'http_400','http_401','http_403','http_404','network','network_error'}:
                blocked = True
        trace.update(attempts=audit.get('attempts',0),failure=audit.get('error'),
                     retry_after=audit.get('retry_after'))
        return result

    started = time.monotonic()
    with (browser_history() as history, patch.object(main,'search',tracked), patch.object(main,'respond',monitored),
          patch.dict(os.environ,{} if live else {'GROQ_API_KEY':''})):
        clients = {s: TestClient(main.app,client=(f'client-{s}',50000)) for s in {c['session'] for c in CASES}}
        for case in CASES:
            sid = case['session']
            turns = chats[sid]
            payload = dict(question=case['question'],history=history(turns),session_id=str(ids[sid]))
            res = clients[sid].post('/api/chat',json=payload)
            res.raise_for_status()
            data = res.json()
            assert data['session_id']==payload['session_id']
            turns.append(dict(question=case['question'],mode=data['mode'],
                              sources=[{'chunk_id':r['chunk_id']} for r in data['sources']]))
            target = case['source']
            cited = [location(r) for r in data['sources']]
            ok = target in trace['retrieved'] if target else not trace['retrieved']
            grounded = target in cited if target else data['mode']=='abstention' and not cited
            correct = None
            if live and target:
                correct = data['mode']=='rag' and matches(case['expected'],data['answer'])
            if live and os.getenv('GROQ_API_KEY') in data['answer']:
                raise SystemExit('Credential detected, refusing to store answer')
            rows.append(dict(**case,**trace,cited=cited,mode=data['mode'],retrieval_ok=ok,
                             source_ok=grounded,correct=correct,ms=data['response_time_ms'],
                             answer=data['answer'] if data['mode']=='rag' else ''))
            if live or not (grounded and ok):
                print(case['id'],data['mode'],trace['failure'],trace['retry_after'],cited,correct,flush=True)
        for client in clients.values():
            client.close()
    positive = [r for r in rows if r['source']]
    report = dict(mode='live' if live else 'retrieval',seconds=round(time.monotonic()-started,2),
                  response_modes=dict(Counter(r['mode'] for r in rows)),
                  requests=sum(r['attempts'] for r in rows),
                  skipped=sum(r['failure']=='skipped' for r in rows),
                  failures=dict(Counter(r['failure'] for r in rows if r['failure'])),
                  metrics=dict(retrieval=avg(r['retrieval_ok'] for r in positive),
                               source=avg(r['source_ok'] for r in positive),
                               correct=avg(r['correct'] for r in positive),
                               follow_correct=avg(r['correct'] for r in rows if r['kind']=='follow'),
                               **{k:avg(r['source_ok'] for r in rows if r['kind']==k)
                                  for k in ('follow','switch','isolation','unsupported')}),rows=rows)
    return report


if __name__=='__main__':
    result = exercise('--generate' in sys.argv)
    print(result['metrics'])
    (BASE/'results'/('conversation-'+result['mode']+'.json')).write_text(json.dumps(result,indent=2))
