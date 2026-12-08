"""Recalculate revision features and held-out cluster metrics independently of BuildML."""
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median
from importlib.metadata import version
import json
import math
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score,silhouette_score,calinski_harabasz_score,davies_bouldin_score
from sklearn.preprocessing import StandardScaler

def close(a,b):
    return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-12)

def verify(data,patterns,ranking):
    fingerprints=[r['sha256'] for r in data['releases']]
    assert patterns['snapshot_sha256']==ranking['snapshot_sha256']==fingerprints
    year=int(data['releases'][1]['id'][:4])
    groups=defaultdict(list);records={}
    for r in data['changes']:
        if r['status']!='revised':continue
        old,new=Decimal(r['old']),Decimal(r['new']);delta=new-old;denom=abs(old)+abs(new)
        f={'signed_symmetric_change':float(2*delta/denom) if denom else 0.,
           'log_absolute_change':math.log1p(float(abs(delta))),
           'observation_age':float(year-r['year']),'zero_baseline':float(old==0)}
        groups[r['economy'],r['indicator']].append(f)
        records[r['economy'],r['indicator'],r['year']]=(r,f)
    members=patterns['members']
    assert len(records)==data['counts']['revised']
    assert set(groups)=={(r['economy'],r['indicator']) for r in members}
    assert len(groups)==len(members)
    for r in members:
        values=groups[r['economy'],r['indicator']];n=len(values)
        signed=[f['signed_symmetric_change'] for f in values];ages=[f['observation_age'] for f in values]
        expected={'revision_count':n,'log_revision_count':math.log1p(n),
                  'median_abs_change':median(map(abs,signed)),
                  'positive_fraction':sum(v>0 for v in signed)/n,'median_age':median(ages),
                  'older_fraction':sum(v>=10 for v in ages)/n,'large_fraction':sum(abs(v)>=.1 for v in signed)/n}
        for k,v in expected.items():assert close(v,r[k]),(r['economy'],r['indicator'],k)
    train=[r for r in members if r['partition']=='train'];test=[r for r in members if r['partition']=='test']
    assert len(train)==patterns['train_profiles'] and len(test)==patterns['test_profiles']
    assert len(train)+len(test)==len(members)
    assert not {r['economy'] for r in train}&{r['economy'] for r in test}
    columns=patterns['features']
    x=np.array([[r[c] for c in columns] for r in train]);y=np.array([[r[c] for c in columns] for r in test])
    scaler=StandardScaler().fit(x);x=scaler.transform(x);y=scaler.transform(y)
    labels=[r['cluster'] for r in test]
    metrics={'silhouette':silhouette_score(y,labels),'calinski_harabasz':calinski_harabasz_score(y,labels),
             'davies_bouldin':davies_bouldin_score(y,labels)}
    for k,v in metrics.items():assert close(v,patterns['holdout_metrics'][k]),k
    model=KMeans(n_clusters=patterns['k'],random_state=patterns['seed'],n_init=10).fit(x)
    ari=float(adjusted_rand_score(labels,model.predict(y)))
    assert close(ari,1.0),'Direct KMeans assignments differ'
    for r in ranking['review_queue']:
        original,f=records[r['economy'],r['indicator'],r['year']]
        assert r['old']==original['old'] and r['new']==original['new']
        assert all(close(f[k],v) for k,v in r['features'].items())
        assert math.isfinite(r['score']) and close(r['baseline'],abs(f['signed_symmetric_change']))
    for c in patterns['clusters']:
        rows=[r for r in members if r['cluster']==c['cluster']]
        assert len(rows)==c['profiles'] and sum(r['partition']=='test' for r in rows)==c['holdout_profiles']
        assert Counter(r['indicator'] for r in rows)==c['indicators']
    return {'revision_records':len(records),'cluster_profiles_reconciled':len(members),
            'profile_features_reconciled':len(members)*7,'train_profiles':len(train),'heldout_profiles':len(test),
            'heldout_economies_disjoint':True,'heldout_metrics':{k:float(v) for k,v in metrics.items()},
            'direct_kmeans_heldout_ari':ari,'ranked_observations_reconciled':len(ranking['review_queue']),
            'buildml_version':patterns['buildml_version'],'sklearn_version':version('scikit-learn'),
            'scope':'Independent feature reconstruction, training-only scaling, cluster metric recomputation and direct KMeans comparison. Does not measure actual error-detection accuracy.'}

def main():
    # The standalone report embeds the exact normalized comparison.
    html=Path('comparison.html').read_text()
    data=json.JSONDecoder().raw_decode(html.split('const data=',1)[1])[0]
    load=lambda name:json.loads(Path('artifacts',name+'.json').read_text())
    result=verify(data,load('patterns'),load('ranking'))
    Path('artifacts/buildml-reconciliation.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
