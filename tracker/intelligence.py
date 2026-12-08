"""Exploratory revision ranking with BuildML, not a forecast or error classifier."""
import argparse
from collections import defaultdict
from decimal import Decimal
from importlib.metadata import version
import json
import math
from pathlib import Path
from .core import connect, compare

FEATURES=('signed_symmetric_change','log_absolute_change','observation_age','zero_baseline')
PIN='b187b4e51687695816dd6cfc4cb94460a8ecc229'

def feature_row(row,release_year):
    if row['status']!='revised': return None
    old,new=Decimal(row['old']),Decimal(row['new'])
    difference=new-old
    denom=abs(old)+abs(new)
    return {'signed_symmetric_change':float(2*difference/denom) if denom else 0.,
            'log_absolute_change':math.log1p(float(abs(difference))),
            'observation_age':float(release_year-row['year']),
            'zero_baseline':float(old==0)}

def rank(result,seed=42):
    import numpy as np
    import pandas as pd
    from buildml import Session
    from sklearn.model_selection import GroupShuffleSplit
    year=int(result['releases'][1]['id'][:4])
    groups=defaultdict(list)
    for row in result['changes']:
        f=feature_row(row,year)
        if f is not None: groups[row['indicator']].append((row,f))
    ranked=[]; summaries=[]; skipped=[]
    for indicator,items in sorted(groups.items()):
        economies=np.array([r['economy'] for r,_ in items])
        if len(items)<100 or len(set(economies))<10:
            skipped.append({'indicator':indicator,'rows':len(items),'reason':'Insufficient rows or distinct economies'});continue
        frame=pd.DataFrame([f for _,f in items],columns=FEATURES)
        train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed).split(frame,groups=economies))
        assert not set(economies[train]) & set(economies[test])
        # Reorder explicitly, then inject positional indices; score(all) preserves this order.
        order=np.concatenate([train,test]); ordered=frame.iloc[order].reset_index(drop=True)
        session=Session.ingest(ordered).set_roles({c:'feature' for c in FEATURES})
        session.inject_split(train_indices=list(range(len(train))),test_indices=list(range(len(train),len(order))))
        fit=session.anomaly.fit(method='isolation_forest',mode='unsupervised',contamination=.05,random_state=seed)
        scores=session.anomaly.score(partition='all')
        held=session.anomaly.score(partition='test')
        assert len(scores.scores)==len(order) and len(held.scores)==len(test)
        if not np.allclose(np.array(scores.scores)[len(train):],np.array(held.scores)): raise ValueError('Score alignment failure')
        if not np.isfinite(scores.scores).all(): raise ValueError('Nonfinite anomaly score')
        baseline=np.abs(ordered['signed_symmetric_change'].to_numpy())
        # Compare rankings on held-out economies only; overlap measures agreement, not accuracy.
        k=min(50,len(test))
        test_pos=range(len(train),len(order))
        model_top=set(sorted(test_pos,key=lambda i:(-scores.scores[i],i))[:k])
        baseline_top=set(sorted(test_pos,key=lambda i:(-baseline[i],i))[:k])
        summaries.append({'indicator':indicator,'train_rows':len(train),'holdout_rows':len(test),
                          'train_economies':len(set(economies[train])),'holdout_economies':len(set(economies[test])),
                          'holdout_alert_rate':held.alert_rate,'threshold':float(fit.threshold),
                          'top_k':k,'top_k_overlap':len(model_top & baseline_top)})
        for pos in sorted(test_pos,key=lambda i:(-scores.scores[i],i))[:k]:
            row,features=items[int(order[pos])]
            ranked.append({'economy':row['economy'],'indicator':indicator,'year':row['year'],
                           'old':row['old'],'new':row['new'],'score':scores.scores[pos],
                           'flag':bool(scores.flags[pos]),'baseline':float(baseline[pos]),'features':features})
    return {'method':'BuildML IsolationForest','buildml_version':version('buildml'),'seed':seed,
            'releases':[r['id'] for r in result['releases']],
            'snapshot_sha256':[r['sha256'] for r in result['releases']],
            'features':list(FEATURES),'per_indicator':summaries,'skipped':skipped,
            'review_queue':ranked,
            'interpretation':'Exploratory cross-sectional holdout within one release pair. Aggregates may overlap constituent economies. Scores are not error probabilities or comparable across indicators. No future-release validation or confirmed error labels; top-k overlap is agreement, not accuracy.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--output',default='artifacts/ranking.json')
    a=p.parse_args()
    with connect(a.db) as db: result=rank(compare(db,a.before,a.after))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('method','buildml_version','per_indicator','skipped')},indent=2))
    if not result['per_indicator']: raise ValueError('No eligible indicator models')
if __name__=='__main__': main()
