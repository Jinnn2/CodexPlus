"""Project attention signals. All times are Unix seconds."""
import time

STALE=24*3600
BATCH=30
PROGRESS=600

def flags(t,now):
    if t['state'] in ('completed','cancelled','accepted'):return []
    labels=[]
    if t.get('decision'):labels.append('待决策')
    if t['state']=='blocked':labels.append('受阻')
    if t['state']=='review':labels.append('待验收')
    if t.get('due_at'):
        if t['due_at']<=now:labels.append('已逾期')
    elif not labels and t['updated']+STALE<=now:labels.append('久未更新')
    return labels

def events(t,now):
    labels=flags(t,now)
    updated=t['updated']
    if t['state']=='completed' or any(x in labels for x in ('待决策','受阻','待验收')):
        yield updated,BATCH
    elif t['state']=='working' or (t['state']=='active' and updated>t['created']):
        yield updated,PROGRESS
    if '已逾期' in labels:yield max(t['due_at'],updated),BATCH
    if '久未更新' in labels:yield updated+STALE,BATCH

def batches(db,enabled,now=None,*,with_range=False):
    """Merge changes since the last summary. New progress cannot starve urgent signals."""
    if now is None:now=time.time()
    for pid,watermark in db.execute('select project,watermark from planner20 order by watermark'):
        if pid not in enabled:continue
        tasks=db.execute("""select w.state,w.created,w.updated,d.due_at,d.decision
          from user_work19 w join work_scope19 s on s.owner=w.owner and s.project=w.project
          left join attention204 d on d.task=w.id
          where w.project=? and (w.state in ('active','blocked') or (w.state='completed' and w.updated>?))
          union all select t.state,t.updated,t.updated,null,null from task16 t
          join work_scope19 a on a.owner=t.owner join work_scope19 b on b.owner=t.worker
          where a.project=? and b.project=? and t.state!='accepted'""",(pid,watermark,pid,pid))
        changes=[(stamp,delay) for t in tasks for stamp,delay in events(dict(t),now)
                 if watermark<stamp<=now]
        if changes and any(now-stamp>=delay for stamp,delay in changes):
            end=max(stamp for stamp,_ in changes)
            yield (pid,watermark,end) if with_range else (pid,end)

def annotate(rows,now=None):
    if now is None:now=time.time()
    for t in rows:
        t['attention']=flags(t,now)
    return rows


def digest(data,start,end):
    # Keep an entry for each change even when the normal context lists are capped.
    changes=[]
    for t in data['userTasks']+data['tasks']:
        if not any(start<stamp<=end for stamp,_ in events(t,end)):continue
        changes.append(dict(id=t['id'],title=t.get('title') or t.get('brief','')[:120],
            owner=t.get('worker',t['owner']),state=t['state'],attention=flags(t,end),
            detail=(t.get('report') or t.get('decision') or t.get('result') or t.get('note') or '')[:400]))
    return changes
