"""Invented observations; never represent these as World Bank values."""
import csv
from pathlib import Path
from random import Random
from tracker.core import connect,ingest,report

base=Path(__file__).resolve().parent; rng=Random(12)
indicators=['DEMO.HEALTH','DEMO.WATER','DEMO.INCOME','DEMO.EDUCATION']
rows=[]
for economy in ['XAA','XBB','XCC','XDD','XEE','XFF','XGG','XHH']:
    for indicator in indicators:
        for year in range(2017,2025):
            rows.append([economy,indicator,year,round(rng.uniform(10,90),2)])
new=[]
for n,row in enumerate(rows):
    a=row.copy()
    if n%17==0: continue
    if n%13==0: a[3]=''
    elif n%5==0: a[3]=round(a[3]+rng.uniform(-5,8),2)
    new.append(a)
rows[3][3]=''; new.append(['XAA','DEMO.HEALTH',2025,72.5])
for name,data in [('before',rows),('after',new)]:
    with (base/f'{name}.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['economy','indicator','year','value']);w.writerows(data)
db=connect(':memory:')
ingest(db,base/'before.csv','2025-01-01','Generated fixture, January','fixture')
ingest(db,base/'after.csv','2025-12-01','Generated fixture, December','fixture')
print(report(db,'2025-01-01','2025-12-01',base/'index.html')['counts'])
