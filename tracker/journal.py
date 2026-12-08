"""Append-only local analyst decisions, separate from imported observations."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

STATES=('unreviewed','investigate','explained','no action')

def record_key(releases, row):
    """Bind the decision to both exact snapshots and the observation identity."""
    identity={'snapshots':[(r['id'],r['sha256']) for r in releases],
              'economy':row['economy'],'indicator':row['indicator'],'year':row['year']}
    return hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Conflict(ValueError):
    pass

class Journal:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connection()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS decisions (event_id INTEGER PRIMARY KEY, record_key TEXT NOT NULL, state TEXT NOT NULL, note TEXT NOT NULL, created_at TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS decision_record ON decisions(record_key,event_id DESC)')

    def connection(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        return db

    @staticmethod
    def _events(db,key):
        return [dict(r) for r in db.execute('SELECT event_id,state,note,created_at FROM decisions WHERE record_key=? ORDER BY event_id DESC LIMIT 20',(key,))]

    def get(self,key):
        with closing(self.connection()) as db:
            events=self._events(db,key)
        return {'current':events[0] if events else {'event_id':0,'state':'unreviewed','note':'','created_at':None},
                'history':events}

    def append(self,key,state,note,expected):
        if state not in STATES or not isinstance(note,str) or len(note)>1000 or type(expected) is not int or expected<0:
            raise ValueError('Invalid decision')
        note=note.strip()
        if state in ('investigate','explained') and not note:raise ValueError('A note is required for this decision')
        with closing(self.connection()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            latest=db.execute('SELECT event_id FROM decisions WHERE record_key=? ORDER BY event_id DESC LIMIT 1',(key,)).fetchone()
            if (latest[0] if latest else 0)!=expected:raise Conflict('Decision changed; reload the record')
            db.execute('INSERT INTO decisions(record_key,state,note,created_at) VALUES(?,?,?,?)',
                       (key,state,note,datetime.now(timezone.utc).isoformat(timespec='seconds')))
            events=self._events(db,key)
        return {'current':events[0],'history':events}
