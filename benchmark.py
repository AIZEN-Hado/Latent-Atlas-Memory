import json,tempfile
from pathlib import Path
from time import perf_counter
from memory import Memory

def run(path, observations):
    m=Memory(path)
    queries=[]
    for i in range(100):
        repo,topic=f"repo-{i%7}",f"topic-{i}"
        m.record(repo,topic,"v1","old","earlier-method")
        for j in range(observations):
            m.record(repo,topic,"v2",f"new-{j}","current-method")
        queries.append(((repo,topic,"v2"),("learned","current-method")))
        queries.append(((repo,topic,"v1"),("evidence","earlier-method")))
        queries.append(((repo,topic,"v3"),("unknown",None)))
    m.db.close()
    m=Memory(path)
    results={}
    for label,baseline in [('indexed_raw',True),('materialized_summary',False)]:
        start=perf_counter()
        observed=[m.recall(*q, baseline=baseline) for q,_ in queries for _ in range(10)]
        results[label]={'correct':sum(a==e for a,e in zip(observed,[e for _,e in queries for _ in range(10)])),
                        'seconds':round(perf_counter()-start,4)}
    assert all(v['correct']==3000 for v in results.values())
    m.db.close()
    return {'observations_per_active_topic':observations,'queries':3000,**results}

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps([run(Path(d)/f'{n}.sqlite',n) for n in [10,100,500]],indent=2))
