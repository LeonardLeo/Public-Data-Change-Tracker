"""Compare archived WDI Series and Country metadata without inferring causes."""
import argparse
import json
import re
from pathlib import Path
from openpyxl import load_workbook
from .core import connect
from .wdi import digest
from .annotations import SPECS,read_notes,compare_notes

def normalize(value):
    return re.sub(r'\s+', ' ', str(value or '').strip()).casefold()

def text(value):
    return None if value is None else str(value).strip()

def read_table(wb, name, codes, aliases):
    matches=[s for s in wb.sheetnames if normalize(s)==name]
    if len(matches)!=1:
        return {'available':False,'reason':'Missing or ambiguous worksheet','rows':{},'fields':[]}
    sheet=wb[matches[0]]
    rows=sheet.iter_rows(values_only=True)
    for idx,row in enumerate(rows,1):
        if idx>20: break
        labels=[normalize(v) for v in row]
        keycols=[i for i,l in enumerate(labels) if l in aliases]
        if len(keycols)!=1: continue
        key=keycols[0]; fields={i:l for i,l in enumerate(labels) if l and i!=key}
        if len(set(fields.values()))!=len(fields):
            raise ValueError(f'Duplicate metadata headers in {sheet.title}')
        records={}
        for rownum,values in enumerate(rows,idx+1):
            def at(i): return values[i] if i<len(values) else None
            code=text(at(key))
            if code not in codes: continue
            if code in records: raise ValueError(f'Duplicate metadata key {code} in {sheet.title}')
            records[code]={'row':rownum,'values':{label:text(at(i)) for i,label in fields.items()}}
        return {'available':True,'sheet':sheet.title,'rows':records,'fields':sorted(fields.values())}
    return {'available':False,'reason':'Recognized key header not found','rows':{},'fields':[]}

def compare_tables(a,b):
    if not a['available'] or not b['available']:
        return {'comparable':False,'earlier':a.get('reason'),'later':b.get('reason'),'changes':[]}
    changes=[]
    for code in sorted(a['rows'].keys()|b['rows'].keys()):
        old=a['rows'].get(code); new=b['rows'].get(code)
        if old is None or new is None:
            changes.append({'code':code,'kind':'record added' if old is None else 'record removed',
                            'old_row':old['row'] if old else None,'new_row':new['row'] if new else None})
            continue
        for field in sorted(old['values'].keys()|new['values'].keys()):
            x,y=old['values'].get(field),new['values'].get(field)
            if field not in old['values']: kind='field added'
            elif field not in new['values']: kind='field removed'
            elif normalize(x)!=normalize(y): kind='text changed'
            else: continue
            changes.append({'code':code,'field':field,'kind':kind,'old':x,'new':y,
                            'old_row':old['row'],'new_row':new['row']})
    return {'comparable':True,'earlier_sheet':a['sheet'],'later_sheet':b['sheet'],
            'earlier_records':len(a['rows']),'later_records':len(b['rows']),
            'earlier_fields':a['fields'],'later_fields':b['fields'],'changes':changes}

def classify_country(table):
    """Archived region assignment; blank region does not prove aggregate status."""
    if not table['available']:return {}
    output={}
    for code,row in table['rows'].items():
        fields=row['values'];region=fields.get('region');income=fields.get('income group')
        scope='aggregate' if normalize(region) in ('aggregate','aggregates') else 'region assigned' if region else 'unclassified'
        output[code]={'scope':scope,'region':region,'income_group':income,'source_row':row['row']}
    return output

def audit(db,before,after,earlier_path,later_path):
    if before>=after: raise ValueError('Release order is invalid')
    tables=[]
    for day,path in [(before,earlier_path),(after,later_path)]:
        row=db.execute('SELECT manifest FROM wdi_manifest WHERE release_id=?',(day,)).fetchone()
        if not row: raise ValueError(f'Missing WDI manifest for {day}')
        manifest=json.loads(row[0])
        if digest(path)!=manifest['workbook_sha256']: raise ValueError(f'Workbook fingerprint mismatch for {day}')
        economies={r[0] for r in db.execute('SELECT DISTINCT economy FROM wdi_series WHERE release_id=?',(day,))}
        indicators=set(manifest['scope']['indicators'])
        wb=load_workbook(path,read_only=True,data_only=True)
        try:
            tables.append({'release':day,'sha256':manifest['workbook_sha256'],
                'series':read_table(wb,'series',indicators,{'series code','indicator code','code'}),
                'country':read_table(wb,'country',economies,{'country code','economy code','code'}),
                'annotations':{name:read_notes(wb,name,economies,indicators,manifest['scope']['start'],manifest['scope']['end']) for name in SPECS}})
        finally: wb.close()
    a,b=tables
    return {'releases':[before,after],'workbook_sha256':[a['sha256'],b['sha256']],
            'series':compare_tables(a['series'],b['series']),
            'country':compare_tables(a['country'],b['country']),
            'annotations':{name:compare_notes(a['annotations'][name],b['annotations'][name]) for name in SPECS},
            'country_classification':{'earlier':classify_country(a['country']),'later':classify_country(b['country'])},
            'limitations':'Text differences are not proof of methodology changes. Supplemental annotations are compared only when recognized composite keys exist; unparsed years are reported. Whitespace and case-only differences are ignored.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('earlier_workbook');p.add_argument('later_workbook');p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--output',default='artifacts/metadata.json')
    a=p.parse_args()
    with connect(a.db) as db: result=audit(db,a.before,a.after,a.earlier_workbook,a.later_workbook)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:{'comparable':result[k]['comparable'],'changes':len(result[k]['changes']),'earlier_records':result[k].get('earlier_records'),'later_records':result[k].get('later_records')} for k in ('series','country')},indent=2))
    print(json.dumps({k:{x:v for x,v in item.items() if x!='changes'}|{'changes':len(item['changes'])} for k,item in result['annotations'].items()},indent=2))
if __name__=='__main__': main()
