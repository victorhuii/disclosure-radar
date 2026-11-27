"""Strict SEC XML parsers. No trade-price or profit inference from holdings."""
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

def safe_url(value):
    if not isinstance(value,str) or len(value)>2000:
        raise ValueError('source URL required')
    parsed=urlsplit(value)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('source must be an HTTPS URL without embedded credentials')
    return value

def day(value):
    try:return date.fromisoformat(value).isoformat()
    except (ValueError,TypeError):raise ValueError('date must be YYYY-MM-DD') from None

def decimal(value,minimum=0,maximum=10**18):
    try:result=Decimal(str(value).replace(',','').replace('$','').strip())
    except (InvalidOperation,ValueError):raise ValueError('invalid numeric value') from None
    if not result.is_finite() or result<minimum or result>maximum:
        raise ValueError('numeric value outside permitted range')
    return result

def amount(value):
    return format(decimal(value),'f')

def local(tag):return tag.rsplit('}',1)[-1]

def xml(text):
    if not isinstance(text,str) or len(text.encode())>8_000_000:
        raise ValueError('XML must be text no larger than 8 MB')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('DTD and entity declarations are not accepted')
    try:return ET.fromstring(text)
    except ET.ParseError:raise ValueError('malformed XML') from None

def children(node,name):
    return [e for e in node.iter() if local(e.tag)==name]

def text(node,name,default=''):
    elements=children(node,name)
    return ''.join(elements[0].itertext()).strip() if elements else default

def quarter(value):
    d=date.fromisoformat(day(value))
    if (d.month,d.day) not in ((3,31),(6,30),(9,30),(12,31)):
        raise ValueError('13F period must be a calendar-quarter end')
    return d.year*4+(d.month//3)-1

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def parse_13f(content,manager_id,period_end,filing_date,source_url,accession='',coverage='full',amended=False):
    quarter(period_end);day(filing_date);safe_url(source_url)
    if filing_date<period_end:raise ValueError('filing date cannot precede the reporting period')
    if coverage not in ('full','partial'):raise ValueError('coverage must be full or partial')
    if amended:raise ValueError('amendments require manual reconciliation; no automatic comparison')
    root=xml(content)
    if local(root.tag)!='informationTable':raise ValueError('expected the SEC 13F informationTable XML document')
    grouped={}
    for row in children(root,'infoTable'):
        cusip=text(row,'cusip').upper()
        issuer=text(row,'nameOfIssuer')
        share_type=text(row,'sshPrnamtType').upper()
        option=text(row,'putCall').upper()
        class_name=text(row,'titleOfClass')
        if not re.fullmatch(r'[A-Z0-9]{9}',cusip) or not issuer or not class_name:
            raise ValueError('13F row needs issuer, share class and a nine-character CUSIP')
        if option not in ('','PUT','CALL') or share_type not in ('SH','PRN'):
            raise ValueError('unsupported 13F security type')
        quantity=decimal(text(row,'sshPrnamt'))
        value=decimal(text(row,'value'))
        if filing_date<'2023-01-03':value*=1000
        # Deliberately exclude options and principal-amount instruments from stock comparisons.
        if option or share_type!='SH':continue
        key=cusip+'|'+class_name.upper()
        if key not in grouped:
            grouped[key]=dict(key=key,cusip=cusip,ticker=None,issuer=issuer[:300],share_class=class_name[:100],quantity='0',value_usd='0',reported_activity=None)
        current=grouped[key]
        current['quantity']=amount(Decimal(current['quantity'])+quantity)
        current['value_usd']=amount(Decimal(current['value_usd'])+value)
    if not grouped:raise ValueError('no comparable non-option share positions found')
    total=sum(Decimal(h['value_usd']) for h in grouped.values())
    holdings=sorted(grouped.values(),key=lambda h:Decimal(h['value_usd']),reverse=True)
    for h in holdings:h['weight_pct']=float(Decimal(h['value_usd'])/total*100) if total else 0.
    return dict(manager_id=manager_id,provider='sec',coverage=coverage,period_end=period_end,filing_date=filing_date,
                source_url=source_url,accession=accession,holdings=holdings,total_value_usd=amount(total),
                reported_positions=len(holdings),weight_basis='Comparable reported SH positions, excluding options and PRN instruments',
                note='Share-count changes can reflect splits, transfers and other corporate actions; execution dates and cost basis are unknown.')

def compare(previous,current):
    if not previous or previous['coverage']!='full' or current['coverage']!='full':
        return []
    if previous['manager_id']!=current['manager_id'] or quarter(current['period_end'])-quarter(previous['period_end'])!=1:
        return []
    before={h['key']:h for h in previous['holdings']};after={h['key']:h for h in current['holdings']}
    changes=[]
    for key in sorted(before.keys()|after.keys()):
        old,new=before.get(key),after.get(key)
        q0=Decimal(old['quantity']) if old else Decimal(0)
        q1=Decimal(new['quantity']) if new else Decimal(0)
        if q0==q1:continue
        kind='newly_disclosed' if not old else 'no_longer_disclosed' if not new else 'increased_shares' if q1>q0 else 'reduced_shares'
        changes.append(dict(manager_id=current['manager_id'],key=key,issuer=(new or old)['issuer'],
                            ticker=(new or old).get('ticker'),kind=kind,previous_quantity=str(q0),quantity=str(q1),
                            quantity_change=str(q1-q0),percent_change=float((q1-q0)/q0*100) if q0 else None,
                            period_end=current['period_end'],filing_date=current['filing_date'],source_url=current['source_url'],
                            note='Disclosed share-count change, not a confirmed trade or execution timestamp.'))
    return changes

def parse_form4(content,filing_date,source_url,accession=''):
    day(filing_date);safe_url(source_url);root=xml(content)
    if local(root.tag)!='ownershipDocument':raise ValueError('expected Form 4 ownershipDocument XML')
    if text(root,'documentType')!='4':raise ValueError('only original Form 4 documents are supported')
    owners=[]
    for owner in children(root,'reportingOwner'):
        cik=text(owner,'rptOwnerCik').lstrip('0') or '0'
        if not cik.isdigit():raise ValueError('invalid reporting-owner CIK')
        owners.append(dict(name=text(owner,'rptOwnerName'),cik=cik))
    if not owners:raise ValueError('Form 4 needs a reporting owner')
    result=[]
    for index,row in enumerate(children(root,'nonDerivativeTransaction')):
        coding=children(row,'transactionCoding')
        code=text(coding[0],'transactionCode') if coding else ''
        if code not in ('P','S'):continue
        transaction_date=day(text(row,'transactionDate'))
        if transaction_date>filing_date:raise ValueError('transaction date cannot follow filing date')
        quantity=amount(text(row,'transactionShares'))
        price_value=text(row,'transactionPricePerShare')
        price=amount(price_value) if price_value else None
        disposition=text(row,'transactionAcquiredDisposedCode')
        if disposition!=('A' if code=='P' else 'D'):raise ValueError('transaction code/disposition mismatch')
        result.append(dict(id=fingerprint([source_url,accession,index]),owners=owners,issuer=text(root,'issuerName'),
                           issuer_cik=text(root,'issuerCik').lstrip('0'),ticker=text(root,'issuerTradingSymbol'),
                           security=text(row,'securityTitle'),kind='purchase' if code=='P' else 'sale',
                           transaction_date=transaction_date,filing_date=filing_date,quantity=quantity,
                           reported_price=price,reported_value=str(Decimal(quantity)*Decimal(price)) if price is not None else None,
                           source_url=source_url,accession=accession,footnotes=[e.attrib.get('id','') for e in children(row,'footnoteId')],
                           note='Reported non-derivative P/S transaction; unit price may be a weighted average. No profit inferred.'))
    return result
