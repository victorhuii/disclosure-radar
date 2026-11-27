"""Loopback dashboard and background refresh; no trading or AI services."""
import argparse
import csv
from datetime import datetime,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import sqlite3
import threading
import time
from urllib.parse import urlsplit

from radar.parsers import parse_13f,parse_form4
from radar.performance import read_csv,FIELDS,groups
from radar.providers import Sources,SourceError,AmendmentError,now
from radar.store import Store,ROOT

class Application:
    def __init__(self,directory,sources=None,network=True,interval=900):
        self.store=Store(Path(directory)/'radar.db')
        self.sources=sources or Sources();self.network=network;self.interval=max(900,interval)
        self.lock=threading.RLock();self.stop=threading.Event();self.worker=None;self.poller=None
        self.last_started_monotonic=0.
        self.sync=dict(running=False,last_started=None,last_finished=None,error=None)
        self.reference_cache={}

    def start(self):
        if not self.network:return
        self.request_refresh()
        def loop():
            while not self.stop.wait(self.interval):
                try:self.request_refresh()
                except ValueError:pass
        self.poller=threading.Thread(target=loop,daemon=True);self.poller.start()

    def close(self):
        self.stop.set()
        if self.poller:self.poller.join(timeout=2)
        if self.worker:self.worker.join(timeout=2)

    def request_refresh(self):
        if not self.network:raise ValueError('network disabled; use manual imports or restart without --offline')
        with self.lock:
            if self.sync['running']:return dict(started=False,message='Refresh already running')
            if self.last_started_monotonic and time.monotonic()-self.last_started_monotonic<60:
                raise ValueError('refresh cooldown is 60 seconds; last-known data remains available')
            self.last_started_monotonic=time.monotonic()
            self.sync=dict(running=True,last_started=now(),last_finished=None,error=None)
            self.worker=threading.Thread(target=self._refresh,daemon=True);self.worker.start()
        return dict(started=True,message='Checking disclosures; data remains usable during refresh')

    def _refresh(self):
        try:
            for manager in self.store.managers():
                if self.stop.is_set():break
                status=dict(checked_at=now(),sec='not_checked',reference='not_checked',notes=[])
                previous=self.store.state()['statuses'].get(manager['id'],{})
                for flag in ('holdings_review_required','transactions_review_required'):
                    if previous.get(flag):status[flag]=True
                official=False
                try:
                    snapshots,transactions,notes=self.sources.sec(manager)
                    for item in snapshots:self.store.ingest(item)
                    self.store.add_transactions(transactions);status['notes'].extend(notes)
                    status['holdings_review_required']=False
                    status['transactions_review_required']=any('Form 4 amendment' in n for n in notes)
                    status['sec']='ok';official=bool(snapshots)
                except (SourceError,ValueError,KeyError,UnicodeError) as exc:
                    status['sec']='unavailable';status['notes'].append('SEC: '+str(exc))
                    if isinstance(exc,AmendmentError):status['holdings_review_required']=True
                if not official and manager.get('reference_code'):
                    try:
                        cached=self.reference_cache.get(manager['id'])
                        if cached and time.monotonic()-cached[0]<900:
                            item=cached[1];status['reference']='cached'
                        else:
                            item=self.sources.reference(manager)
                            self.reference_cache[manager['id']]=(time.monotonic(),item)
                            status['reference']='ok'
                        self.store.ingest(item)
                    except (SourceError,ValueError,KeyError,UnicodeError) as exc:
                        status['reference']='unavailable';status['notes'].append('Reference: '+str(exc))
                self.store.status(manager['id'],status)
        except Exception as exc:
            # Do not clear prior records if any provider or persistence operation fails.
            with self.lock:self.sync['error']='Refresh interrupted: '+type(exc).__name__
        finally:
            with self.lock:self.sync.update(running=False,last_finished=now())

    def state(self):
        state=self.store.state()
        review_ids={mid for mid,s in state['statuses'].items() if s.get('holdings_review_required')}
        for mid in review_ids:
            if mid in state['snapshots']:
                state['snapshots'][mid]['review_required']=True
        state['changes']=[c for c in state['changes'] if c['manager_id'] not in review_ids]
        blocked_ciks={m['cik'] for m in state['managers'] if state['statuses'].get(m['id'],{}).get('transactions_review_required')}
        state['transactions']=[r for r in state['transactions'] if not any(o['cik'] in blocked_ciks for o in r['owners'])]
        with self.lock:sync=dict(self.sync)
        state.update(performance_groups=groups(state['performance']),sync=sync,network_enabled=self.network,refresh_interval_seconds=self.interval,
                     limitations=['Public filings are delayed disclosures, not real-time trades.',
                                  'True personal profits, cost basis, short books and complete portfolios are not available.',
                                  'Ranks compare only the selected period, metric, currency and fee basis within the covered sample.',
                                  'A filer can aggregate multiple funds; published vehicle returns do not measure this entire 13F book.',
                                  'Partial reference excerpts cannot establish additions/exits or complete cross-manager consensus.'])
        return state

    def action(self,path,body):
        if path=='/api/refresh':return self.request_refresh()
        if path=='/api/watch':
            self.store.watch(body);return dict(ok=True)
        if path=='/api/managers':
            cik=body.get('cik','');name=body.get('name','')
            if not isinstance(cik,str) or not re.fullmatch(r'\d{1,10}',cik) or int(cik)==0:raise ValueError('CIK must be 1–10 digits')
            if not isinstance(name,str) or not 1<=len(name.strip())<=150:raise ValueError('filer name required')
            cik=str(int(cik))
            if cik in {m['cik'] for m in self.store.managers()}:raise ValueError('CIK is already tracked')
            self.store.add_manager(dict(id='cik-'+cik,cik=cik,name=name.strip(),person='User-added filing entity',reference_code=None,
                                        source_url='https://www.sec.gov/edgar/browse/?CIK='+cik,note='User-entered label; expertise and performance are unverified.'))
            return dict(ok=True)
        if path=='/api/import/xml':
            manager=next((m for m in self.store.managers() if m['id']==body.get('manager_id')),None)
            if not manager:raise ValueError('select a tracked filer')
            if body.get('form')=='13F':
                item=parse_13f(body.get('content'),manager['id'],body.get('period_end'),body.get('filing_date'),body.get('source_url'),
                               coverage=body.get('coverage','full'),amended=body.get('amended',False))
                item['provider']='manual_import';item['note']='User-imported XML and declared coverage; source identity is not independently verified. '+item['note']
                self.store.ingest(item)
                return dict(ok=True,message=f"Imported {len(item['holdings'])} comparable share positions")
            if body.get('form')=='4':
                rows=parse_form4(body.get('content'),body.get('filing_date'),body.get('source_url'))
                rows=[r for r in rows if any(o['cik']==manager['cik'] for o in r['owners'])]
                if not rows:raise ValueError('no P/S transactions matching the selected reporting-owner CIK')
                for row in rows:row['note']='User-imported XML; source not independently verified. '+row['note']
                self.store.add_transactions(rows)
                return dict(ok=True,message=f'Imported {len(rows)} reported purchase/sale transactions')
            raise ValueError('form must be 13F or 4')
        if path=='/api/import/performance':
            content=body.get('csv')
            if not isinstance(content,str):raise ValueError('csv text required')
            records=read_csv(content,{m['id'] for m in self.store.managers()})
            for record in records:record['source_note']='User-imported; verify cited source. '+record['source_note']
            self.store.performance(records)
            return dict(ok=True,message=f'Imported {len(records)} performance records')
        raise ValueError('unknown API route')

def handler_for(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def local(self):
            return self.headers.get('Host','') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def send(self,status,data,kind='application/json; charset=utf-8',download=None):
            payload=json.dumps(data,allow_nan=False).encode() if kind.startswith('application/json') else data.encode() if isinstance(data,str) else data
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            if download:self.send_header('Content-Disposition',f'attachment; filename="{download}"')
            self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            if not self.local():return self.send(403,dict(error='loopback host required'))
            path=urlsplit(self.path).path
            if path in ('/api/state','/api/export'):
                return self.send(200,app.state(),download='disclosure-radar.json' if path.endswith('export') else None)
            if path=='/api/performance-template.csv':
                out=io.StringIO();writer=csv.DictWriter(out,fieldnames=FIELDS);writer.writeheader()
                writer.writerows(app.store.state()['performance'])
                return self.send(200,out.getvalue(),'text/csv; charset=utf-8','reported-performance.csv')
            assets={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
            if path in assets:
                name,kind=assets[path];return self.send(200,(ROOT/'web'/name).read_bytes(),kind)
            return self.send(404,dict(error='not found'))
        def do_POST(self):
            if not self.local():return self.send(403,dict(error='loopback host required'))
            origin=self.headers.get('Origin')
            if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
                return self.send(403,dict(error='same-origin requests only'))
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send(415,dict(error='application/json required'))
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=10_000_000:return self.send(413,dict(error='body must be 1 byte to 10 MB'))
                body=json.loads(self.rfile.read(size))
                if not isinstance(body,dict):raise ValueError('request must be an object')
                return self.send(200,app.action(urlsplit(self.path).path,body))
            except (ValueError,TypeError,UnicodeError,sqlite3.IntegrityError) as exc:
                return self.send(400,dict(error=str(exc)))
            except OSError:return self.send(503,dict(error='local storage unavailable; existing data was not cleared'))
    return Handler

def main():
    parser=argparse.ArgumentParser(description='Disclosure Radar local research dashboard')
    parser.add_argument('--port',type=int,default=8767)
    parser.add_argument('--data',type=Path,default=Path('runtime'))
    parser.add_argument('--offline',action='store_true',help='disable all network refreshes')
    parser.add_argument('--interval',type=int,default=900,help='refresh interval in seconds, minimum 900')
    args=parser.parse_args()
    app=Application(args.data,network=not args.offline,interval=args.interval)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),handler_for(app))
    app.start()
    print(f'Disclosure Radar: http://127.0.0.1:{server.server_port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();app.close()

if __name__=='__main__':main()
