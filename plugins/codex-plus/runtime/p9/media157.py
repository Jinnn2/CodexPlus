"""Project-local Markdown media for the Desktop view only."""
import re, os
from pathlib import Path
from urllib.parse import quote,unquote

MEDIA={'.png','.jpg','.jpeg','.gif','.webp','.bmp','.avif','.mp4','.webm','.mov','.wav','.mp3','.m4a','.ogg'}
LINK=re.compile(r'''(?<![!\\])(!?\[(?:\\.|[^\]\\\n]){0,600}\]\([ \t]*)(<[^<>\n]+>|(?:[^()\s"']|\([^()\n]*\)| (?=[^\s"']))+)(?=(?:[ \t]+(?:"[^"\n]*"|\'[^\'\n]*\'))?[ \t]*\))''')
FENCE=re.compile(r'^(?: {0,3}> ?)* {0,3}(\x60{3,}|~{3,})')
TICKS=re.compile(r'\x60+')


def destination(root,raw):
    if len(raw)>1600 or any(c in raw for c in '?#:'):return
    path=unquote(raw.removeprefix('<').removesuffix('>'),errors='strict').replace('\\','/')
    if any(c in path for c in ':?#%*|"<>') or any(ord(c)<32 for c in path):return
    parts=path.split('/')
    if any(not p or (p!='.' and p.endswith((' ','.'))) for p in parts):return
    if Path(path).suffix.lower() not in MEDIA:return
    target=root
    for part in parts:
        if part=='.':continue
        if os.path.isreserved(part):return
        target=target/part
        if target.is_symlink() or target.is_junction() or not target.exists():return
    if not target.is_file() or target.resolve(strict=True)!=target:return
    return quote(target.as_posix(),safe='/:._-~')


def rewrite(text,cwd):
    if not cwd or '](' not in text or len(text)>300000:return text
    path=str(cwd).removeprefix('\\\\?\\')
    if not re.match(r'^[a-zA-Z]:[\\/]',path):return text
    root=Path(path)
    if not root.is_dir() or root.resolve()!=root:return text
    def replace(m):
        try:resolved=destination(root,m[2])
        except (OSError,ValueError,RuntimeError):return m[0]
        return m[1]+resolved if resolved else m[0]
    result=[]
    fence=ticks=''
    for line in text.splitlines(keepends=True):
        mark=FENCE.match(line)
        if fence or mark:
            if not fence:fence=mark[1]
            elif mark and mark[1].startswith(fence) and not line[mark.end():].strip():fence=''
            ticks=''
            result.append(line)
            continue
        if line.startswith(('    ','\t')) or len(line)>16000:
            result.append(line)
            continue
        pos=0
        for token in TICKS.finditer(line):
            if not ticks:
                result.append(LINK.sub(replace,line[pos:token.start()]))
                ticks=token[0]
                pos=token.start()
            elif token[0]==ticks:
                result.append(line[pos:token.end()])
                pos=token.end()
                ticks=''
        result.append(line[pos:] if ticks else LINK.sub(replace,line[pos:]))
    return ''.join(result)


class Preview:
    def __init__(self):
        self.roots={}

    def render(self,event,method,tid):
        key='result' if 'result' in event else 'params'
        data=event.get(key)
        if not isinstance(data,dict):return event
        def remember(thread):
            if isinstance(thread,dict) and thread.get('id') and thread.get('cwd'):
                self.roots[thread['id']]=thread['cwd']
        if method=='thread/list':
            for thread in data.get('data',[]):remember(thread)
            return event
        if method in ('thread/start','thread/read','thread/resume','thread/fork','thread/started'):
            thread=data.get('thread') or {}
            remember(thread)
            tid=thread.get('id') or tid
        elif method not in ('thread/items/list','thread/turns/list','item/completed','turn/completed'):return event
        cwd=self.roots.get(tid)
        if not cwd:return event
        def visit(value):
            if isinstance(value,list):return [visit(v) for v in value]
            if not isinstance(value,dict):return value
            if value.get('type')=='agentMessage' and isinstance(value.get('text'),str):
                return dict(value,text=rewrite(value['text'],cwd))
            return {k:visit(v) if k in ('thread','turns','turn','data','items','item') else v for k,v in value.items()}
        return dict(event,**{key:visit(data)})
