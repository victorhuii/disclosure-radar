"""Small transactional SQLite store; source snapshots remain separate."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import threading
from radar.parsers import fingerprint,compare
from radar.performance import validate,group_key
from radar.providers import now

ROOT=Path(__file__).resolve().parents[1]

class Store:
    def __init__(self,path,seed=True):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.lock=threading.RLock()
        with self.db() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS managers(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, manager_id TEXT NOT NULL, period_end TEXT NOT NULL, provider TEXT NOT NULL, retrieved_at TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS transactions(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS performance(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS statuses(manager_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS watchlist(key TEXT PRIMARY KEY, payload TEXT NOT NULL);
            ''')
            for manager in json.loads((ROOT/'data/managers.json').read_text()):
                db.execute('INSERT OR IGNORE INTO managers VALUES(?,?)',(manager['id'],json.dumps(manager)))
        self.performance(json.loads((ROOT/'data/performance.json').read_text()),replace=False)
        seed_file=ROOT/'data/reference-excerpts.json'
        if seed and seed_file.exists():
            with self.db() as db:count=db.execute('SELECT count(*) FROM snapshots').fetchone()[0]
            if count==0:
                for snapshot in json.loads(seed_file.read_text()):self.ingest(snapshot)

    @contextmanager
    def db(self):
        with self.lock:
            connection=sqlite3.connect(self.path,timeout=10)
            try:
                yield connection;connection.commit()
            except Exception:connection.rollback();raise
            finally:connection.close()

    def managers(self):
        with self.db() as db:return [json.loads(row[0]) for row in db.execute('SELECT payload FROM managers ORDER BY id')]

    def add_manager(self,manager):
        with self.db() as db:
            if db.execute('SELECT count(*) FROM managers').fetchone()[0]>=15:raise ValueError('maximum 15 tracked filers')
            db.execute('INSERT INTO managers VALUES(?,?)',(manager['id'],json.dumps(manager)))

    def ingest(self,snapshot):
        snapshot=dict(snapshot);snapshot.setdefault('retrieved_at',now())
        identity=fingerprint({k:snapshot[k] for k in ('manager_id','provider','period_end','holdings','coverage','accession')})
        with self.db() as db:
            db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET retrieved_at=excluded.retrieved_at,payload=excluded.payload',
                       (identity,snapshot['manager_id'],snapshot['period_end'],snapshot['provider'],snapshot['retrieved_at'],json.dumps(snapshot)))
        return identity

    def add_transactions(self,records):
        with self.db() as db:
            for record in records:db.execute('INSERT OR IGNORE INTO transactions VALUES(?,?)',(record['id'],json.dumps(record)))

    def status(self,manager_id,record):
        with self.db() as db:db.execute('INSERT OR REPLACE INTO statuses VALUES(?,?)',(manager_id,json.dumps(record)))

    def performance(self,records,replace=True):
        ids={m['id'] for m in self.managers()}
        checked=[validate(record,ids) for record in records]
        with self.db() as db:
            for r in checked:
                key=fingerprint([r['manager_id'],r['vehicle'],group_key(r)])
                clause='INSERT OR REPLACE' if replace else 'INSERT OR IGNORE'
                db.execute(clause+' INTO performance VALUES(?,?)',(key,json.dumps(r)))

    def watch(self,record):
        if not isinstance(record,dict) or not isinstance(record.get('key'),str) or not 1<=len(record['key'])<=150:
            raise ValueError('watch key required')
        if record.get('kind') not in ('manager','stock'):raise ValueError('watch kind must be manager or stock')
        if not isinstance(record.get('label'),str) or not 1<=len(record['label'])<=300:raise ValueError('watch label required')
        with self.db() as db:
            if record.get('remove'):db.execute('DELETE FROM watchlist WHERE key=?',(record['key'],))
            else:
                if db.execute('SELECT count(*) FROM watchlist').fetchone()[0]>=100:raise ValueError('watchlist limit is 100')
                db.execute('INSERT OR REPLACE INTO watchlist VALUES(?,?)',(record['key'],json.dumps(record)))

    def state(self):
        with self.db() as db:
            snapshots=[json.loads(r[0]) for r in db.execute('SELECT payload FROM snapshots ORDER BY period_end DESC,retrieved_at DESC')]
            performance=[json.loads(r[0]) for r in db.execute('SELECT payload FROM performance')]
            transactions=[json.loads(r[0]) for r in db.execute('SELECT payload FROM transactions')]
            statuses={mid:json.loads(raw) for mid,raw in db.execute('SELECT manager_id,payload FROM statuses')}
            watches=[json.loads(r[0]) for r in db.execute('SELECT payload FROM watchlist')]
        selected={};changes=[]
        for manager in self.managers():
            items=[s for s in snapshots if s['manager_id']==manager['id']]
            if items:
                # Prefer complete official data within a period, never over a newer period.
                items.sort(key=lambda s:(s['period_end'],s['coverage']=='full',s['provider']=='sec',s['retrieved_at']),reverse=True)
                selected[manager['id']]=items[0]
                latest=items[0]
                previous=next((s for s in items[1:] if s['period_end']<latest['period_end'] and s['coverage']=='full'),None)
                changes.extend(compare(previous,latest))
        return dict(managers=self.managers(),snapshots=selected,changes=changes,transactions=sorted(transactions,key=lambda r:r['filing_date'],reverse=True),
                    performance=performance,statuses=statuses,watchlist=watches,generated_at=now())
