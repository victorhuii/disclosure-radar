"""Comparable reported returns, never inferred personal trading profits."""
import csv
import io
import re
from datetime import date
from radar.parsers import day,decimal,safe_url

FIELDS=['manager_id','vehicle','start_date','end_date','return_pct','metric','currency','fee_basis','source_url','source_note']
METRICS={'fund_nav_return','share_price_return'}

def validate(record,manager_ids):
    if set(record)!=set(FIELDS):raise ValueError('performance fields must exactly match the CSV contract')
    if record['manager_id'] not in manager_ids:raise ValueError('unknown manager_id')
    record={k:str(v).strip() for k,v in record.items()}
    start,end=day(record['start_date']),day(record['end_date'])
    if start>=end or end>date.today().isoformat():raise ValueError('performance needs a completed, ordered reporting period')
    if record['metric'] not in METRICS or record['fee_basis'] not in ('net','not_applicable','gross'):
        raise ValueError('invalid metric or fee basis')
    if (record['metric']=='share_price_return') != (record['fee_basis']=='not_applicable'):
        raise ValueError('share-price returns use not_applicable fees; fund NAV returns require net or gross')
    if not re.fullmatch(r'[A-Z]{3}',record['currency']):raise ValueError('currency must be an uppercase three-letter code')
    if not record['vehicle'] or len(record['vehicle'])>200 or not record['source_note'] or len(record['source_note'])>1000:
        raise ValueError('vehicle and source note required')
    record['return_pct']=float(decimal(record['return_pct'],-100,100000))
    safe_url(record['source_url'])
    return record

def read_csv(content,manager_ids):
    reader=csv.DictReader(io.StringIO(content))
    if reader.fieldnames!=FIELDS:raise ValueError('CSV header must be: '+','.join(FIELDS))
    records=[]
    for row in reader:
        if len(records)>=200:raise ValueError('maximum 200 performance records per import')
        records.append(validate(row,manager_ids))
    if not records:raise ValueError('CSV contains no performance records')
    keys=[(r['manager_id'],r['vehicle'],r['start_date'],r['end_date'],r['metric'],r['currency'],r['fee_basis']) for r in records]
    if len(set(keys))!=len(keys):raise ValueError('duplicate performance record')
    return records

def group_key(record):
    return '|'.join(record[key] for key in ('start_date','end_date','metric','currency','fee_basis'))

def groups(records):
    grouped={}
    for r in records:grouped.setdefault(group_key(r),[]).append(r)
    return [dict(id=key,start_date=values[0]['start_date'],end_date=values[0]['end_date'],metric=values[0]['metric'],
                 currency=values[0]['currency'],fee_basis=values[0]['fee_basis'],
                 records=[dict(r,rank=i+1) for i,r in enumerate(sorted(values,key=lambda r:r['return_pct'],reverse=True))])
            for key,values in sorted(grouped.items(),reverse=True)]
