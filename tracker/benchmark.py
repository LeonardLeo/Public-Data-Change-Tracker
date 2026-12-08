"""Seeded-fault experiment on held-out economy groups; not real error labels."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from importlib.metadata import version
from decimal import Decimal
from .core import connect, compare
from .intelligence import FEATURES, feature_row

def metrics(labels,scores,k):
    import numpy as np
    from sklearn.metrics import average_precision_score, roc_auc_score
    y=np.asarray(labels); s=np.asarray(scores)
    if len(y)!=len(s) or not np.isfinite(s).all() or not 0<y.sum()<len(y):
        raise ValueError('Invalid evaluation arrays')
    # Stable positional tie-break; test positions are shuffled before ranking.
    top=np.argsort(-s,kind='stable')[:k]
    return {'average_precision':float(average_precision_score(y,s)),
            'roc_auc':float(roc_auc_score(y,s)),
            'precision_at_k':float(y[top].mean()),
            'recall_at_k':float(y[top].sum()/y.sum())}

def inject(row,scale,sign,mode):
    """Perturb the later value; leave the original row untouched."""
    out=dict(row); old=Decimal(row['old']); new=Decimal(row['new'])
    magnitude=max(abs(new-old),scale)
    if mode=='spike': out['new']=str(new+sign*10*magnitude)
    elif mode=='decimal_shift': out['new']=str(new*10 if new else old+sign*10*magnitude)
    else: raise ValueError('Unknown fault type')
    return out

def run(result,seed=42):
    import numpy as np
    import pandas as pd
    from sklearn.model_selection import GroupShuffleSplit
    from sklearn.ensemble import IsolationForest
    from buildml import Session
    groups=defaultdict(list)
    for row in result['changes']:
        if row['status']=='revised': groups[row['indicator']].append(row)
    year=int(result['releases'][1]['id'][:4]); outcomes=[]
    for code,rows in sorted(groups.items()):
        keys=np.array([r['economy'] for r in rows])
        if len(rows)<100 or len(set(keys))<10: continue
        train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed).split(rows,groups=keys))
        assert not set(keys[train]) & set(keys[test])
        if len(test)<20: continue
        rng=np.random.default_rng(seed)
        test=rng.permutation(test)
        train_rows=[rows[int(i)] for i in train]
        test_rows=[dict(rows[int(i)]) for i in test]
        magnitudes=sorted(abs(Decimal(r['new'])-Decimal(r['old'])) for r in train_rows)
        scale=max(magnitudes[len(magnitudes)//2],Decimal('1e-12'))
        labels=np.zeros(len(test),dtype=int); faults=defaultdict(int)
        for j,pos in enumerate(rng.choice(len(test),size=max(1,len(test)//10),replace=False)):
            mode='spike' if j%2==0 else 'decimal_shift'
            candidate=inject(test_rows[pos],scale,int(rng.choice([-1,1])),mode)
            if Decimal(candidate['new'])==Decimal(test_rows[pos]['new']):
                mode='spike';candidate=inject(test_rows[pos],scale,1,mode)
            if Decimal(candidate['new'])==Decimal(test_rows[pos]['new']): raise ValueError('Fault not introduced')
            test_rows[pos]=candidate;labels[pos]=1;faults[mode]+=1
        frame=pd.DataFrame([feature_row(r,year) for r in train_rows+test_rows],columns=FEATURES)
        n=len(train)
        session=Session.ingest(frame).set_roles({c:'feature' for c in FEATURES})
        session.inject_split(train_indices=list(range(n)),test_indices=list(range(n,len(frame))))
        session.anomaly.fit(method='isolation_forest',mode='unsupervised',contamination=.05,random_state=seed)
        scores=session.anomaly.score(partition='test')
        conventional=IsolationForest(contamination=.05,random_state=seed,n_estimators=100).fit(frame.iloc[:n])
        direct=-conventional.score_samples(frame.iloc[n:])
        baseline=np.abs(frame.iloc[n:]['signed_symmetric_change'].to_numpy())
        k=int(labels.sum())
        outcomes.append({'indicator':code,'training_rows':n,'test_rows':len(test),'seeded_faults':k,
                         'fault_types':dict(faults),'review_budget':k,
                         'buildml':metrics(labels,scores.scores,k),
                         'sklearn':metrics(labels,direct,k),
                         'magnitude':metrics(labels,baseline,k)})
    if not outcomes: raise ValueError('No eligible indicators')
    methods=['buildml','sklearn','magnitude']
    macro={m:{k:sum(r[m][k] for r in outcomes)/len(outcomes) for k in outcomes[0][m]} for m in methods}
    return {'seed':seed,'buildml_version':version('buildml'),'releases':[r['id'] for r in result['releases']],
            'snapshot_sha256':[r['sha256'] for r in result['releases']],
            'per_indicator':outcomes,'macro_average':macro,
            'limitations':'Controls are unmodified real revisions, not verified error-free records. Positives are artificial spikes or decimal shifts, not confirmed WDI errors. One release pair; no temporal generalisation. Direct sklearn is an implementation comparator using the same model family, not an independent algorithm.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--output',default='artifacts/benchmark.json');a=p.parse_args()
    with connect(a.db) as db: result=run(compare(db,a.before,a.after))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({'macro_average':result['macro_average'],'indicators':len(result['per_indicator']),
                      'test_rows':sum(x['test_rows'] for x in result['per_indicator']),
                      'seeded_faults':sum(x['seeded_faults'] for x in result['per_indicator'])},indent=2))
if __name__=='__main__': main()
