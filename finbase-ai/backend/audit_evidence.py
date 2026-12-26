"""Measure candidate selection independently of generation; no provider calls."""
from evaluate import BASE, OUT, retrieve
from evidence import shortlist
from scoring import rank, citation_match, avg
import json


def locator(r):
    return dict(chunk_id=r['chunk_id'],filename=r['filename'],section=r['section_number'],
                start=r['page_number'],end=r['page_end'],heading=r['section_title'])


def run():
    report,jobs = retrieve(json.loads((BASE/'dataset.json').read_text(encoding='utf8')))
    rows = []
    for case,q,hits in jobs:
        targets = case['targets']
        if not targets:
            continue
        selected = shortlist(q,hits)
        rows.append(dict(id=case['id'],question=case['question'],targets=targets,
                         retrieved=list(map(locator,hits)),selected=list(map(locator,selected)),
                         exact=citation_match(targets,selected),
                         coverage=all(rank(t,selected) for t in targets)))
    summary = dict(exact=avg(r['exact'] for r in rows),coverage=avg(r['coverage'] for r in rows))
    print(summary)
    OUT.mkdir(exist_ok=True)
    (OUT/'evidence-selection.json').write_text(json.dumps(dict(
        description='Pre-generation candidate locations only. No model calls or answer scores.',
        retrieval=report['metrics'],summary=summary,rows=rows),indent=2))


if __name__=='__main__':
    run()
