import csv
from http.server import ThreadingHTTPServer
import http.client
import io
import json
import tempfile
import threading
import unittest
from radar.server import Application,handler_for
from radar.providers import SourceError,AmendmentError,parse_reference
from radar.parsers import parse_13f
from fixtures import table,reference_html,form4

class FakeSources:
    def __init__(self,amended=False):self.references=0;self.amended=amended
    def sec(self,manager):
        if self.amended:raise AmendmentError('13F amendment detected')
        raise SourceError('SEC returned HTTP 403')
    def reference(self,manager):
        self.references+=1
        return parse_reference(reference_html(),manager)

class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.sources=FakeSources()
        self.app=Application(self.tmp.name,self.sources,network=False)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.app))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.app.close();self.tmp.cleanup()
    def request(self,method,path,body=None,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port)
        c.request(method,path,json.dumps(body) if body is not None else None,headers or {'Content-Type':'application/json'})
        r=c.getresponse();result=(r.status,r.read());c.close();return result

    def test_routes_and_source_linked_initial_state(self):
        for path in ['/','/app.js','/style.css','/api/state','/api/export','/api/performance-template.csv']:
            self.assertEqual(self.request('GET',path)[0],200,path)
        s=json.loads(self.request('GET','/api/state')[1])
        self.assertEqual(len(s['managers']),4)
        self.assertTrue(all(snap['coverage']=='partial' and len(snap['holdings'])<=5 for snap in s['snapshots'].values()))
        self.assertFalse(s['changes'])
        self.assertEqual(self.request('GET','/../../etc/passwd')[0],404)

    def test_manual_xml_and_owner_validation(self):
        self.request('POST','/api/managers',{'name':'Fixture filer','cik':'4567'})
        body=dict(manager_id='cik-4567',form='13F',content=table(),period_end='2024-06-30',filing_date='2024-08-14',source_url='https://example.com/fixture.xml')
        self.assertEqual(self.request('POST','/api/import/xml',body)[0],200)
        body.update(period_end='2024-09-30',filing_date='2024-11-14',content=table([('037833100','Example A','COM',20,200,'SH','')]))
        self.assertEqual(self.request('POST','/api/import/xml',body)[0],200)
        s=json.loads(self.request('GET','/api/state')[1])
        self.assertEqual(len([c for c in s['changes'] if c['manager_id']=='cik-4567']),2)
        f4=dict(manager_id='cik-4567',form='4',content=form4(),filing_date='2024-05-03',source_url='https://example.com/form4.xml')
        self.assertEqual(self.request('POST','/api/import/xml',f4)[0],200)
        self.assertEqual(self.request('POST','/api/import/xml',{**f4,'manager_id':'pershing'})[0],400)
        self.assertEqual(self.request('POST','/api/import/xml',{**body,'content':'<!DOCTYPE x>'})[0],400)

    def test_performance_import_and_watch_persistence(self):
        record=self.app.state()['performance'][0]
        record={**record,'return_pct':11.1,'source_note':'synthetic test import only'}
        out=io.StringIO();writer=csv.DictWriter(out,fieldnames=list(record));writer.writeheader();writer.writerow(record)
        status,_=self.request('POST','/api/import/performance',{'csv':out.getvalue()})
        self.assertEqual(status,200)
        self.assertTrue(any(r['return_pct']==11.1 and r['source_note'].startswith('User-imported') for r in self.app.state()['performance']))
        w=dict(key='manager:pershing',kind='manager',label='Pershing')
        self.assertEqual(self.request('POST','/api/watch',w)[0],200)
        reopened=Application(self.tmp.name,network=False)
        try:self.assertEqual(len(reopened.state()['watchlist']),1)
        finally:reopened.close()

    def test_refresh_fallback_cache_and_cooldown(self):
        self.app.network=True
        status,_=self.request('POST','/api/refresh',{})
        self.assertEqual(status,200)
        self.app.worker.join(timeout=5)
        state=self.app.state()
        self.assertFalse(state['sync']['running'])
        self.assertTrue(all(s['sec']=='unavailable' and s['reference']=='ok' for s in state['statuses'].values()))
        self.assertEqual(self.sources.references,4)
        self.assertEqual(self.request('POST','/api/refresh',{})[0],400)
        self.app.last_started_monotonic=0
        self.app.request_refresh();self.app.worker.join(timeout=5)
        self.assertEqual(self.sources.references,4)
        self.assertTrue(all(s['reference']=='cached' for s in self.app.state()['statuses'].values()))

    def test_known_amendment_suppresses_comparisons_and_marks_review(self):
        self.app.sources=FakeSources(amended=True)
        for period,quantity in [('2026-06-30',10),('2026-09-30',20)]:
            snap=parse_13f(table([('037833100','Example A','COM',quantity,200,'SH','')]),'pershing',period,'2026-11-14','https://example.com/fixture.xml')
            self.app.store.ingest(snap)
        self.assertTrue([c for c in self.app.state()['changes'] if c['manager_id']=='pershing'])
        self.app._refresh()
        state=self.app.state()
        self.assertTrue(state['snapshots']['pershing']['review_required'])
        self.assertFalse([c for c in state['changes'] if c['manager_id']=='pershing'])
        self.app.sources=FakeSources()
        self.app._refresh()
        self.assertTrue(self.app.state()['snapshots']['pershing']['review_required'])
        self.assertFalse([c for c in self.app.state()['changes'] if c['manager_id']=='pershing'])

    def test_origin_content_type_and_invalid_requests(self):
        self.assertEqual(self.request('POST','/api/refresh',{})[0],400)
        self.assertEqual(self.request('POST','/api/watch',[])[0],400)
        self.assertEqual(self.request('POST','/api/watch',{}, {'Content-Type':'text/plain'})[0],415)
        self.assertEqual(self.request('POST','/api/watch',{}, {'Content-Type':'application/json','Origin':'https://example.com'})[0],403)
        self.assertEqual(self.request('GET','/',headers={'Host':'example.com'})[0],403)
        self.assertEqual(self.request('POST','/api/managers',{'name':'Duplicate','cik':'1336528'})[0],400)

if __name__=='__main__':unittest.main()
