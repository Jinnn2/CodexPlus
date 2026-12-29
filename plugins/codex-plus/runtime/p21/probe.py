"""P21.0 read-only feasibility probe. Sampled data must never feed the project totals."""
import ast
import collections
import contextlib
import json
import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path

HOME = Path.home()
TRACKER = Path(__file__).resolve().parents[3] / 'CHN-IV/tools/antigravity-token-tracker/parser.py'
LIMIT = 2 * 1024 * 1024


def read_db(path):
    return contextlib.closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True))


def prices(tracker=TRACKER, switch=HOME/'.cc-switch/cc-switch.db'):
    table = {}
    def add(model, values, source):
        if not isinstance(model,str) or model.strip().lower() in ('','default'):return
        try:
            rates = tuple(Decimal(str(v)) for v in values)
        except InvalidOperation:
            return
        if all(v.is_finite() and v>=0 for v in rates) and any(rates):
            table[model.strip().lower()] = (source,rates)
    if tracker.is_file():
        # Read literals only. Never import a third-party tracker or run its startup code.
        for node in ast.parse(tracker.read_text('utf-8-sig')).body:
            if isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None)=='OFFICIAL_VERIFIED_PRICING':
                for model,row in ast.literal_eval(node.value).items():
                    add(model,[row.get(k) for k in ('input','cached','output')],'Tracker')
    if switch.is_file():
        try:
            with read_db(switch) as db:
                for model,*values in db.execute('select model_id,input_cost_per_million,cache_read_cost_per_million,output_cost_per_million from model_pricing'):
                    add(model,values,'CC-Switch')
        except sqlite3.Error:
            pass
    return table


def estimate(usage,rate):
    if not rate or usage.get('cache_write_input_tokens'):return None
    i,c,o = (usage.get(k) for k in ('input_tokens','cached_input_tokens','output_tokens'))
    if not all(type(n) is int and n>=0 for n in (i,c,o)) or c>i:return None
    a,b,d = rate[1]
    return ((i-c)*a+c*b+o*d)/1_000_000


def session_file(raw,root):
    path = Path(raw.removeprefix('\\\\?\\')).resolve()
    if path.is_relative_to(root.resolve()) and path.name.startswith('rollout-') and path.suffix=='.jsonl' and path.is_file():
        return path


def sample(lines,table):
    counters=collections.Counter()
    previous=model=None
    for line in lines:
        if not any(tag in line[:220] for tag in (b'"turn_context"',b'"token_count"')):continue
        try:event=json.loads(line)
        except ValueError:continue
        p=event.get('payload') or {}
        if event.get('type')=='turn_context':
            model=(p.get('model') or '').lower()
            continue
        if event.get('type')!='event_msg' or p.get('type')!='token_count':continue
        info=p.get('info') or {}
        last=info.get('last_token_usage') or {}
        total=(info.get('total_token_usage') or {}).get('total_tokens')
        if type(total) is not int or not last:
            counters['missing']+=1
            continue
        delta=total-previous if previous is not None else None
        previous=total
        if delta is None:
            counters['baseline']+=1
        elif delta==0:
            counters['repeat']+=1
        elif delta<0 or delta!=last.get('total_tokens'):
            counters['unreconciled']+=1
        else:
            counters['matched']+=1
            rate=table.get(model)
            if not model:counters['no_turn_context']+=1
            elif estimate(last,rate) is None:counters['unpriced']+=1
            else:counters[rate[0]]+=1
    return counters


def main():
    root=HOME/'.codex'
    table=prices()
    counts=collections.Counter()
    seen=set()
    with read_db(root/'state_5.sqlite') as db:
        for raw,model in db.execute("select rollout_path,model from threads where archived=0 and source in ('cli','vscode')"):
            counts['threads']+=1
            if (model or '').lower() in table:counts['current_model_priced']+=1
            path=session_file(raw,root/'sessions')
            if not path or path in seen:continue
            seen.add(path)
            with path.open('rb') as f:
                offset=max(0,path.stat().st_size-LIMIT)
                f.seek(offset)
                if offset:f.readline()
                counts.update(sample(f,table))
    print(dict(files=len(seen),**counts))


if __name__=='__main__':main()
