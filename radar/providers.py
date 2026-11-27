"""Public-source connectors, with explicit access failures and small excerpts."""
from datetime import datetime,timezone
from html.parser import HTMLParser
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from radar.parsers import amount,decimal,fingerprint,parse_13f,parse_form4,quarter,xml,local

USER_AGENT='DisclosureRadar/0.1 (project: https://github.com/victorhuii/disclosure-radar; contact via GitHub issues)'

def now():return datetime.now(timezone.utc).isoformat()

class SourceError(RuntimeError):pass
class AmendmentError(SourceError):pass

class Client:
    def __init__(self,transport=None,interval=1.0):
        self.transport=transport or self._transport
        self.interval=interval
        self.last=0.
        self.sec_blocked_until=0.
        self.lock=threading.Lock()

    def _transport(self,url):
        req=urllib.request.Request(url,headers={'User-Agent':os.environ.get('SEC_USER_AGENT',USER_AGENT),'Accept':'application/json, application/xml, text/html'})
        with urllib.request.urlopen(req,timeout=12) as response:
            data=response.read(8_000_001)
            if len(data)>8_000_000:raise SourceError('source response exceeds 8 MB')
            return data

    def get(self,url):
        if not url.startswith(('https://data.sec.gov/','https://www.sec.gov/Archives/','https://www.dataroma.com/m/holdings.php?m=')):
            raise SourceError('source URL is outside the connector allowlist')
        is_sec='.sec.gov/' in url
        with self.lock:
            if is_sec and time.monotonic()<self.sec_blocked_until:
                raise SourceError('SEC access blocked; one-hour retry cooldown is active')
            pause=self.interval-(time.monotonic()-self.last)
            if pause>0:time.sleep(pause)
            self.last=time.monotonic()
            try:return self.transport(url)
            except urllib.error.HTTPError as exc:
                if is_sec and exc.code in (403,429):
                    self.sec_blocked_until=time.monotonic()+3600
                exc.close()
                raise SourceError(f'source returned HTTP {exc.code}; cached data is retained') from None
            except (urllib.error.URLError,TimeoutError,OSError) as exc:
                raise SourceError('source unavailable: '+type(exc).__name__) from None

class ReferenceHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.metadata=[];self.in_meta=False;self.grid=False;self.body=False;self.cell=None;self.row=[];self.rows=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='p' and attrs.get('id')=='p2':self.in_meta=True
        if tag=='table' and attrs.get('id')=='grid':self.grid=True
        if self.grid and tag=='tbody':self.body=True
        if self.body and tag=='tr':self.row=[]
        if self.body and tag=='td':self.cell=[]
    def handle_data(self,value):
        if self.in_meta:self.metadata.append(value)
        if self.cell is not None:self.cell.append(value)
    def handle_endtag(self,tag):
        if tag=='p':self.in_meta=False
        if self.body and tag=='td' and self.cell is not None:
            self.row.append(''.join(self.cell).strip());self.cell=None
        if self.body and tag=='tr' and self.row:self.rows.append(self.row);self.row=[]
        if tag=='tbody':self.body=False
        if tag=='table':self.grid=False

def parse_reference(content,manager):
    parser=ReferenceHTML();parser.feed(content)
    meta=' '.join(parser.metadata)
    date_match=re.search(r'Portfolio date:\s*(\d{1,2}\s+[A-Za-z]{3}\s+\d{4})',meta)
    count_match=re.search(r'No\. of stocks:\s*(\d+)',meta)
    if not date_match or not count_match:raise ValueError('reference page period/count format changed')
    period=datetime.strptime(date_match.group(1),'%d %b %Y').date().isoformat();quarter(period)
    candidates=[]
    for cells in parser.rows:
        if len(cells)<7:raise ValueError('reference table layout changed')
        symbol=re.fullmatch(r'([A-Za-z0-9.^-]{1,20})\s*-\s*(.+)',cells[1])
        if not symbol:raise ValueError('reference stock identity format changed')
        weight=float(decimal(cells[2],0,100))
        activity=' '.join(cells[3].split())
        candidates.append(dict(key='symbol:'+symbol.group(1),cusip=None,ticker=symbol.group(1),
                               issuer=symbol.group(2)[:300],share_class=None,quantity=amount(cells[4]),
                               value_usd=amount(cells[6]),weight_pct=weight,reported_activity=activity or None))
    if not candidates:raise ValueError('no holdings on reference page')
    # Small attributed reference portion only; never publish/cache the entire table or quote columns.
    chosen=candidates[:3]
    for h in candidates[3:]:
        if h['reported_activity'] and (h['reported_activity']=='Buy' or h['reported_activity'].startswith('Add ')):
            chosen.append(h)
            if len(chosen)==5:break
    if len(chosen)<5:
        for h in candidates[3:]:
            if h not in chosen:chosen.append(h)
            if len(chosen)==5:break
    url='https://www.dataroma.com/m/holdings.php?m='+manager['reference_code']
    return dict(manager_id=manager['id'],provider='dataroma_reference',coverage='partial',period_end=period,
                filing_date=None,source_url=url,accession=None,holdings=chosen,total_value_usd=None,
                reported_positions=int(count_match.group(1)),weight_basis='Provider-reported stock-portfolio weights; excerpt is not renormalized',
                source_sha256=hashlib.sha256(content.encode()).hexdigest(),retrieved_at=now(),
                note='Small attributed secondary-source excerpt. Activity labels come from the provider, not verified execution records. Exact filing and trade dates unavailable.')

class Sources:
    def __init__(self,client=None):self.client=client or Client()

    def reference(self,manager):
        code=manager.get('reference_code')
        if not code or not re.fullmatch(r'[A-Za-z0-9]{1,10}',code):
            raise SourceError('no secondary reference page configured')
        return parse_reference(self.client.get('https://www.dataroma.com/m/holdings.php?m='+code).decode(),manager)

    def filings(self,manager):
        cik=manager['cik']
        if not re.fullmatch(r'[0-9]{1,10}',cik):raise ValueError('invalid CIK')
        data=json.loads(self.client.get(f'https://data.sec.gov/submissions/CIK{int(cik):010d}.json'))
        if str(data.get('cik','')).lstrip('0')!=str(int(cik)):raise SourceError('SEC response CIK mismatch')
        recent=data.get('filings',{}).get('recent',{})
        result=[]
        for i,form in enumerate(recent.get('form',[])):
            if form not in ('13F-HR','13F-HR/A','4','4/A'):continue
            try:
                result.append(dict(form=form,accession=recent['accessionNumber'][i],filing_date=recent['filingDate'][i],
                                   period_end=recent.get('reportDate',['']*len(recent['form']))[i],
                                   primary=recent['primaryDocument'][i]))
            except (KeyError,IndexError):raise SourceError('SEC submissions arrays are inconsistent') from None
        return result

    def documents(self,manager,filing):
        accession=filing['accession']
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',accession):raise ValueError('invalid accession')
        base=f"https://www.sec.gov/Archives/edgar/data/{int(manager['cik'])}/{accession.replace('-','')}/"
        index=json.loads(self.client.get(base+'index.json'))
        files=[item['name'] for item in index.get('directory',{}).get('item',[]) if re.fullmatch(r'[A-Za-z0-9_.-]{1,200}\.xml',item.get('name',''))]
        if not files:raise SourceError('no raw XML document found in SEC filing index')
        for name in files[:8]:
            url=base+name
            yield url,self.client.get(url).decode()

    def sec(self,manager):
        filings=self.filings(manager)
        amendments={f['period_end'] for f in filings if f['form']=='13F-HR/A'}
        originals=[];periods=set()
        for f in sorted(filings,key=lambda f:(f['period_end'],f['filing_date']),reverse=True):
            if f['form']=='13F-HR' and f['period_end'] and f['period_end'] not in periods:
                periods.add(f['period_end']);originals.append(f)
        snapshots=[]
        for f in originals[:2]:
            if f['period_end'] in amendments:
                raise AmendmentError('13F amendment detected; automatic period comparison is withheld pending review')
            found=False
            for url,content in self.documents(manager,f):
                if local(xml(content).tag)=='informationTable':
                    item=parse_13f(content,manager['id'],f['period_end'],f['filing_date'],url,f['accession'])
                    item.update(retrieved_at=now(),source_sha256=hashlib.sha256(content.encode()).hexdigest())
                    snapshots.append(item);found=True;break
            if not found:raise SourceError('SEC filing information table unavailable')
        transactions=[]
        # Amendments can revise prior transaction data; withhold automatic ingestion if present.
        recent4=[f for f in filings if f['form'] in ('4','4/A')][:3]
        if any(f['form']=='4/A' for f in recent4):
            return snapshots,[],['Recent Form 4 amendment requires manual review; insider feed withheld.']
        for f in recent4:
            for url,content in self.documents(manager,f):
                if local(xml(content).tag)=='ownershipDocument':
                    rows=parse_form4(content,f['filing_date'],url,f['accession'])
                    transactions.extend(r for r in rows if any(o['cik']==str(int(manager['cik'])) for o in r['owners']))
                    break
        return snapshots,transactions,[]
