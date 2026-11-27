from copy import deepcopy
import json
import tempfile
import unittest
import urllib.error
from radar.parsers import parse_13f,parse_form4,compare
from radar.performance import groups,validate,read_csv,FIELDS
from radar.providers import Client,Sources,SourceError,parse_reference
from radar.store import Store
from fixtures import table,form4,reference_html

def snapshot(period='2024-09-30',content=None):
    return parse_13f(content or table(),'berkshire',period,'2024-11-14','https://www.sec.gov/Archives/example.xml')

class ParserTests(unittest.TestCase):
    def test_modern_values_and_historical_thousands(self):
        modern=snapshot()
        self.assertEqual(modern['total_value_usd'],'150')
        self.assertAlmostEqual(sum(h['weight_pct'] for h in modern['holdings']),100)
        old=parse_13f(table(),'berkshire','2022-09-30','2022-11-14','https://www.sec.gov/Archives/example.xml')
        self.assertEqual(old['total_value_usd'],'150000')

    def test_duplicate_aggregation_and_option_exclusion(self):
        rows=[('037833100','Example A','COM',10,100,'SH',''),('037833100','Example A','COM',5,50,'SH',''),
              ('023135106','Option','COM',100,1000,'SH','CALL'),('000000001','Bond','NOTE',1000,100,'PRN','')]
        result=snapshot(content=table(rows))
        self.assertEqual(len(result['holdings']),1)
        self.assertEqual(result['holdings'][0]['quantity'],'15')
        self.assertEqual(result['holdings'][0]['value_usd'],'150')

    def test_malformed_or_ambiguous_data_fails(self):
        for content in ['invalid','<!DOCTYPE x><informationTable/>',table().replace('<value>100','<value>NaN')]:
            with self.assertRaises(ValueError):snapshot(content=content)
        with self.assertRaises(ValueError):parse_13f(table(),'x','2024-09-29','2024-11-14','https://example.com/x')
        with self.assertRaises(ValueError):parse_13f(table(),'x','2024-09-30','2024-11-14','https://example.com/x',amended=True)

    def test_comparisons_require_adjacent_full_periods(self):
        before=snapshot('2024-06-30')
        after=snapshot(content=table([('037833100','Example A','COM',20,200,'SH',''),('594918104','Example C','COM',2,20,'SH','')]))
        changes=compare(before,after)
        self.assertEqual({c['kind'] for c in changes},{'increased_shares','newly_disclosed','no_longer_disclosed'})
        self.assertEqual(next(c['percent_change'] for c in changes if c['kind']=='increased_shares'),100)
        self.assertEqual(compare({**before,'coverage':'partial'},after),[])
        self.assertEqual(compare(before,{**after,'period_end':'2024-12-31'}),[])
        self.assertEqual(compare(after,after),[])

    def test_form4_only_actual_purchase_sale_codes(self):
        result=parse_form4(form4(),'2024-05-03','https://www.sec.gov/Archives/owner.xml','a')
        self.assertEqual([r['kind'] for r in result],['purchase','sale'])
        self.assertEqual(result[0]['reported_value'],'125.00')
        self.assertEqual(result[0]['owners'][0]['cik'],'4567')
        self.assertEqual(result[0]['footnotes'],['F1'])
        with self.assertRaises(ValueError):parse_form4(form4().replace('<documentType>4','<documentType>4/A'),'2024-05-03','https://example.com/x')
        with self.assertRaises(ValueError):parse_form4(form4(),'2024-04-30','https://example.com/x')

class ProviderTests(unittest.TestCase):
    def test_reference_is_small_partial_and_never_quote_data(self):
        result=parse_reference(reference_html(),{'id':'test','reference_code':'TEST'})
        self.assertEqual(len(result['holdings']),5)
        self.assertEqual(result['coverage'],'partial')
        self.assertIsNone(result['filing_date'])
        self.assertEqual([h['ticker'] for h in result['holdings']],['S0','S1','S2','S3','S6'])
        self.assertNotIn('999999',json.dumps(result))
        self.assertEqual(result['reported_positions'],7)
        with self.assertRaises(ValueError):parse_reference('layout changed',{'id':'test','reference_code':'TEST'})

    def test_sec_403_opens_circuit_breaker(self):
        calls=[]
        def denied(url):
            calls.append(url);raise urllib.error.HTTPError(url,403,'Forbidden',{},None)
        client=Client(transport=denied,interval=0)
        for _ in range(2):
            with self.assertRaises(SourceError):client.get('https://data.sec.gov/submissions/CIK0000000001.json')
        self.assertEqual(len(calls),1)
        with self.assertRaises(SourceError):client.get('http://localhost/private')

    def test_sec_discovery_and_information_table(self):
        data={'cik':'1067983','filings':{'recent':{'form':['13F-HR'],'accessionNumber':['0001067983-24-000001'],
              'filingDate':['2024-11-14'],'reportDate':['2024-09-30'],'primaryDocument':['primary_doc.xml']}}}
        def transport(url):
            if 'submissions' in url:return json.dumps(data).encode()
            if url.endswith('index.json'):return b'{"directory":{"item":[{"name":"primary_doc.xml"},{"name":"table.xml"}]}}'
            if url.endswith('primary_doc.xml'):return b'<edgarSubmission/>'
            return table().encode()
        sources=Sources(Client(transport=transport,interval=0))
        snapshots,transactions,notes=sources.sec({'id':'berkshire','cik':'1067983'})
        self.assertEqual(len(snapshots),1);self.assertFalse(transactions)
        self.assertEqual(snapshots[0]['total_value_usd'],'150')
        data['filings']['recent']['form'].append('13F-HR/A')
        for key in ['accessionNumber','filingDate','reportDate','primaryDocument']:
            data['filings']['recent'][key].append(data['filings']['recent'][key][0])
        with self.assertRaises(SourceError):sources.sec({'id':'berkshire','cik':'1067983'})

class RankingStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name+'/radar.db',seed=False)
    def tearDown(self):self.tmp.cleanup()

    def test_performance_groups_never_mix_metrics_periods_or_fees(self):
        records=self.store.state()['performance'];result=groups(records)
        net2024=next(g for g in result if g['end_date']=='2024-12-31' and g['metric']=='fund_nav_return')
        self.assertEqual([r['manager_id'] for r in net2024['records']],['thirdpoint','pershing','greenlight'])
        self.assertNotIn('berkshire',[r['manager_id'] for r in net2024['records']])
        net2025=next(g for g in result if g['end_date']=='2025-12-31' and g['metric']=='fund_nav_return')
        self.assertEqual(len(net2025['records']),2)
        with self.assertRaises(ValueError):validate({**records[0],'return_pct':float('nan')},{m['id'] for m in self.store.managers()})

    def test_snapshot_dedup_retrieval_and_error_retention(self):
        before=snapshot('2024-06-30');after=snapshot()
        self.store.ingest(before);self.store.ingest(after);self.store.ingest(after)
        self.store.status('berkshire',{'error':'SEC HTTP 403'})
        with self.store.db() as db:
            count=db.execute('SELECT count(*) FROM snapshots WHERE provider="sec"').fetchone()[0]
        self.assertEqual(count,2)
        state=self.store.state()
        self.assertEqual(state['snapshots']['berkshire']['coverage'],'full')
        self.assertEqual(state['statuses']['berkshire']['error'],'SEC HTTP 403')

    def test_watchlist_and_transaction_idempotence(self):
        record=dict(key='manager:berkshire',label='Berkshire',kind='manager')
        self.store.watch(record);self.store.watch(record)
        self.assertEqual(len(self.store.state()['watchlist']),1)
        txns=parse_form4(form4(),'2024-05-03','https://example.com/filing.xml')
        self.store.add_transactions(txns);self.store.add_transactions(txns)
        self.assertEqual(len(self.store.state()['transactions']),2)
        self.store.watch({**record,'remove':True})
        self.assertEqual(self.store.state()['watchlist'],[])

    def test_performance_csv_is_all_or_nothing(self):
        with self.assertRaises(ValueError):read_csv('wrong,header\nx,y',{'berkshire'})
        data=','.join(FIELDS)+'\n'+'berkshire,Example,2025-01-01,2025-12-31,NaN,fund_nav_return,USD,net,https://example.com,fixture\n'
        with self.assertRaises(ValueError):read_csv(data,{'berkshire'})

if __name__=='__main__':unittest.main()
