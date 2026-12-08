"""Descriptive clustering of economy-indicator revision profiles with BuildML."""
import argparse
from collections import defaultdict
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
import json
from statistics import median
from .core import compare
from .history import readonly
from .intelligence import feature_row

FEATURES=('log_revision_count','median_abs_change','positive_fraction','median_age','older_fraction','large_fraction')

def profiles(result):
    import math
    groups=defaultdict(list)
    year=int(result['releases'][1]['id'][:4])
    for row in result['changes']:
        f=feature_row(row,year)
        if f is not None: groups[(row['economy'],row['indicator'])].append(f)
    rows=[]
    for (economy,indicator),items in sorted(groups.items()):
        n=len(items)
        signed=[f['signed_symmetric_change'] for f in items]
        ages=[f['observation_age'] for f in items]
        rows.append(dict(economy=economy,indicator=indicator,revision_count=n,
                         log_revision_count=math.log1p(n),median_abs_change=median(map(abs,signed)),
                         positive_fraction=sum(v>0 for v in signed)/n,median_age=median(ages),
                         older_fraction=sum(v>=10 for v in ages)/n,
                         large_fraction=sum(abs(v)>=.1 for v in signed)/n))
    return rows

def fit_session(frame,n,seed,k=4):
    from buildml import Session
    s=Session.ingest(frame.copy()).set_roles({c:'feature' for c in FEATURES})
    s.inject_split(train_indices=list(range(n)),test_indices=list(range(n,len(frame))))
    s.scale(method='standard')
    s.unsupervised.fit(method='kmeans',n_clusters=k,random_state=seed,n_init=10)
    return s

def run(result,seed=42):
    import numpy as np
    import pandas as pd
    from sklearn.model_selection import GroupShuffleSplit
    from sklearn.metrics import adjusted_rand_score
    rows=profiles(result)
    frame=pd.DataFrame(rows);economies=frame['economy'].to_numpy()
    if len(frame)<40 or len(set(economies))<10:raise ValueError('Insufficient series profiles')
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=seed).split(frame,groups=economies))
    assert not set(economies[train]) & set(economies[test])
    order=np.concatenate([train,test]);ordered=frame.iloc[order].reset_index(drop=True)
    features=ordered.loc[:,list(FEATURES)];n=len(train)
    session=fit_session(features,n,seed)
    assigned=session.unsupervised.assign(partition='all')
    held=session.unsupervised.assign(partition='test')
    assert list(assigned.labels[n:])==list(held.labels)
    evaluation=session.unsupervised.evaluate(partition='test',sample_size=2000,random_state=seed)
    # Assess reproducibility of held-out membership, allowing arbitrary label permutations.
    stability=[]
    for alternate_seed in (7,19,73):
        alt=fit_session(features,n,alternate_seed).unsupervised.assign(partition='test')
        stability.append(float(adjusted_rand_score(held.labels,alt.labels)))
    members=[]
    for pos,label in enumerate(assigned.labels):
        r=rows[int(order[pos])]
        members.append(dict(r,cluster=int(label),partition='train' if pos<n else 'test'))
    clusters=[]
    for label in sorted(set(assigned.labels)):
        group=[r for r in members if r['cluster']==label]
        clusters.append({'cluster':int(label),'profiles':len(group),'holdout_profiles':sum(r['partition']=='test' for r in group),
                         'median_revision_count':median(r['revision_count'] for r in group),
                         'median_abs_change':median(r['median_abs_change'] for r in group),
                         'median_positive_fraction':median(r['positive_fraction'] for r in group),
                         'median_age':median(r['median_age'] for r in group),
                         'indicators':{code:sum(r['indicator']==code for r in group) for code in sorted({r['indicator'] for r in group})}})
    # EDA summary is computed from original unscaled features and includes holdout distributions.
    eda={c:{'min':float(features[c].min()),'median':float(features[c].median()),'max':float(features[c].max()),
            'train_median':float(features.iloc[:n][c].median()),'test_median':float(features.iloc[n:][c].median())} for c in FEATURES}
    finite_metrics={k:float(v) for k,v in evaluation.metrics.items() if np.isfinite(v)}
    return {'method':'BuildML KMeans','buildml_version':version('buildml'),'seed':seed,'k':4,
            'releases':[r['id'] for r in result['releases']],'snapshot_sha256':[r['sha256'] for r in result['releases']],
            'train_profiles':n,'test_profiles':len(test),'train_economies':len(set(economies[train])),
            'test_economies':len(set(economies[test])),'features':list(FEATURES),'eda':eda,
            'holdout_metrics':finite_metrics,'holdout_seed_stability_ari':stability,'clusters':clusters,'members':members,
            'limitations':'Exploratory clusters describe series with numeric revisions, not all series or error classes. k=4 was fixed before fitting. Labels are arbitrary, and clusters are not causal or independently validated categories. Regional aggregates may overlap constituent economies. Median absolute change uses the symmetric relative-change measure.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--output',default='artifacts/patterns.json');a=p.parse_args()
    with closing(readonly(a.db)) as db:r=run(compare(db,a.before,a.after))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,allow_nan=False))
    print(json.dumps({k:r[k] for k in ('train_profiles','test_profiles','holdout_metrics','holdout_seed_stability_ari','clusters')},indent=2))
if __name__=='__main__':main()
