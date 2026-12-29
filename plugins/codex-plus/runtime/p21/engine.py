"""P21: per-thread local-day usage, no transcript or paths in the cache."""
import contextlib
import datetime as dt
import hashlib
import json
import os
import sqlite3
import threading
import time
from collections import Counter
from pathlib import Path

from probe import read_db, session_file, prices, estimate

MAX_LINE = 2**20
TAIL = 4096


def totals(event):
    if event.get('type') != 'event_msg': return None
    p=event.get('payload') or {}
    if p.get('type')!='token_count':return None
    info=p.get('info') or {}
    n=(info.get('total_token_usage') or {}).get('total_tokens')
    if type(n) is int and n>=0:return n,info.get('last_token_usage') or {}


def inherited(meta, paths):
    base=meta.get('history_base') or {}
    parent=paths.get(base.get('thread_id'))
    end=base.get('end_byte_offset')
    if not parent or type(end)!=int or not 0<end<=parent.stat().st_size:return None
    with parent.open('rb') as f:
        f.seek(max(0,end-4*MAX_LINE))
        for line in reversed(f.read(end-f.tell()).splitlines()):
            if b'"token_count"' not in line[:256]:continue
            try:pair=totals(json.loads(line))
            except (ValueError,AttributeError):continue
            if pair:return pair[0]
    return None


def stamp(f,pos):
    f.seek(max(0,pos-TAIL))
    return hashlib.sha256(f.read(min(TAIL,pos))).hexdigest()


def consume(s,e,paths,tid):
    kind=e.get('type')
    p=e.get('payload') or {}
    if kind=='session_meta':
        if p.get('id')!=tid:raise PermissionError('session mismatch')
        if not s['checked']:
            s['checked']=True
            if p.get('history_base') or p.get('forked_from_id'):
                s['prev']=inherited(p,paths)
                s['base']=(p.get('history_base') or {}).get('end_ordinal_exclusive')
                if s['prev'] is None:s['unverifiedBase']=True
                if not p.get('history_base'):s['fork']=p.get('timestamp') or e.get('timestamp')
        return
    if not s['checked']:return
    if type(s.get('base')) is int and type(e.get('ordinal')) is int and e['ordinal']<s['base']:return
    if s.get('fork') and e.get('timestamp','')<s['fork']:return
    if kind=='turn_context':
        s['model']=(p.get('model') or '').strip().lower()[:120]
        return
    pair=totals(e)
    if not pair:return
    n,last=pair
    prev=s['prev']
    s['prev']=n
    if prev==n:
        s['repeats']+=1
        return
    if prev is None or n<prev or n-prev!=last.get('total_tokens'):
        s['issues']+=1
        return
    i,c,o=(last.get(k) for k in ('input_tokens','cached_input_tokens','output_tokens'))
    if not all(type(x) is int and x>=0 for x in (i,c,o)) or c>i or i+o!=n-prev:
        s['issues']+=1
        return
    moment=dt.datetime.fromisoformat(e['timestamp'].replace('Z','+00:00'))
    day=moment.astimezone().date().isoformat()
    model=s['model'] if not last.get('cache_write_input_tokens') else ''
    bucket=s['days'].setdefault(day,{}).setdefault(model,[0,0,0,0])
    for j,value in enumerate((i,c,o,1)):bucket[j]+=value


def read_events(f,end,s,paths,tid,stop):
    while f.tell()<end:
        if stop and stop.is_set():raise InterruptedError()
        line=f.readline(MAX_LINE)
        if not line:break
        prefix=line[:256]
        relevant=any(tag in prefix for tag in (b'"token_count"',b'"turn_context"',b'"session_meta"'))
        oversized=not line.endswith(b'\n')
        while line and not line.endswith(b'\n') and f.tell()<end:
            line=f.readline(MAX_LINE)
        if not line.endswith(b'\n') or f.tell()>end:break
        s['pos']=f.tell()
        if not relevant:continue
        if oversized:
            if b'"turn_context"' in prefix:s['model']=''
            s['issues']+=1
            continue
        try:consume(s,json.loads(line),paths,tid)
        except (AttributeError,TypeError,ValueError,KeyError,OverflowError):
            s['issues']+=1
            if b'"turn_context"' in prefix:s['model']=''


def prior_segment(f,tid,root,paths,s,stop):
    # A resumed thread can point to a new rollout with its own ID as history base.
    # Only the previous segment up to the recorded byte boundary belongs to it.
    meta=json.loads(f.readline(MAX_LINE)).get('payload',{})
    base=meta.get('history_base') or {}
    if base.get('thread_id')!=tid:return
    end=base.get('end_byte_offset')
    candidates=[p for p in root.rglob('rollout-*.jsonl') if p.stem.endswith('-'+tid)
                and p!=paths[tid] and p.resolve().is_relative_to(root.resolve())]
    if len(candidates)==1 and type(end) is int and 0<end<=candidates[0].stat().st_size:
        with candidates[0].open('rb') as old:
            read_events(old,end,s,paths,tid,stop)
        if s['pos']!=end:s['issues']+=1
        s['pos']=0
        s['base']=base.get('end_ordinal_exclusive')
    else:
        s.update(checked=True,prev=None,issues=1)


def scan(db,tid,paths,stop=None,root=None):
    path=paths[tid]
    with path.open('rb') as f:
        st=os.fstat(f.fileno())
        key=str((st.st_dev,st.st_ino,time.tzname,time.timezone))
        hit=db.execute('select data from usage21 where id=?',(tid,)).fetchone()
        s=json.loads(hit[0]) if hit else None
        if (not s or s['key']!=key or s['pos']>st.st_size
            or s['tail']!=stamp(f,s['pos']) or s['head']!=stamp(f,min(TAIL,s['pos']))
            or (st.st_size==s['pos'] and s['mtime']!=st.st_mtime_ns)):
            s=dict(pos=0,key=key,days={},model='',prev=0,checked=False,issues=0,repeats=0)
        elif st.st_size==s['pos']:return s
        if not s['checked']:
            prior_segment(f,tid,root or path.parent,paths,s,stop)
        f.seek(s['pos'])
        read_events(f,st.st_size,s,paths,tid,stop)
        if not s['checked']:raise ValueError('missing session header')
        s.update(tail=stamp(f,s['pos']),head=stamp(f,min(TAIL,s['pos'])),mtime=st.st_mtime_ns)
        with db:db.execute('insert or replace into usage21 values(?,?)',(tid,json.dumps(s)))
        return s


def calculate(home,cache,ids,rates,stop=None):
    ids=set(ids)
    paths={}
    with read_db(home/'state_5.sqlite') as db:
        for tid,raw in db.execute("select id,rollout_path from threads where source in ('cli','vscode')"):
            if not raw:continue
            try:path=session_file(raw,home/'sessions')
            except (OSError,ValueError,RuntimeError):continue
            if path:paths[tid]=path
    rows=[]
    counts=Counter()
    with contextlib.closing(sqlite3.connect(cache)) as db:
        db.execute('create table if not exists usage21(id text primary key,data text not null)')
        for tid in sorted(ids):
            if stop and stop.is_set():raise InterruptedError()
            try:s=scan(db,tid,paths,stop,home/'sessions')
            except InterruptedError:raise
            except (OSError,KeyError,ValueError):
                counts['missing']+=1
                continue
            counts['issues']+=s['issues']
            counts['repeats']+=s['repeats']
            for day,models in s['days'].items():
                for model,(i,c,o,n) in models.items():
                    rate=rates.get(model)
                    usd=estimate(dict(input_tokens=i,cached_input_tokens=c,output_tokens=o),rate)
                    rows.append(dict(day=day,id=tid,model=model or '模型未确认',input=i,cached=c,output=o,
                        calls=n,cost=None if usd is None else float(usd),source=rate[0] if rate else None))
    return dict(rows=rows,threads=len(ids),missing=counts['missing'],issues=counts['issues'],
                repeats=counts['repeats'],today=dt.date.today().isoformat())


class Usage:
    def __init__(self,home,root):
        self.home,self.cache=home,root/'usage21.sqlite'
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.results={}
        self.pending={}
        self.reindex=set()
        self.running=False

    def rebuild(self,pid):
        with self.lock:
            self.reindex.add(pid)
            self.results.pop(pid,None)

    def request(self,pid,ids,planner):
        key=(pid,frozenset(ids),planner)
        with self.lock:
            hit=self.results.get(pid)
            if hit and hit[0]!=key:hit=None
            if not hit or time.monotonic()-hit[1]>=30:
                self.pending[pid]=key
                if not self.running:
                    self.running=True
                    threading.Thread(target=self.run,daemon=True).start()
            return hit[2] if hit else dict(loading=True)

    def run(self):
        while True:
            with self.lock:
                if not self.pending or self.stop.is_set():
                    self.running=False
                    return
                pid,ids,planner=key=self.pending.pop(next(iter(self.pending)))
                rebuild=pid in self.reindex
                self.reindex.discard(pid)
            try:
                if rebuild and self.cache.exists():
                    with contextlib.closing(sqlite3.connect(self.cache)) as db,db:
                        if db.execute("select 1 from sqlite_master where name='usage21'").fetchone():
                            db.executemany('delete from usage21 where id=?',[(i,) for i in [*ids,planner] if i])
                try:rates=prices()
                except (SyntaxError,ValueError,OSError,TypeError,AttributeError):rates={}
                data=calculate(self.home,self.cache,ids|({planner} if planner else set()),rates,self.stop)
                data['planner']=planner
                data['checked']=int(time.time())
            except InterruptedError:return
            except Exception as exc:
                print('用量索引暂不可用',type(exc).__name__,flush=True)
                data=dict(error=True)
            with self.lock:
                if pid in self.reindex:continue
                self.results[pid]=(key,time.monotonic(),data)
                if self.pending.get(pid)==key:self.pending.pop(pid)
