"""Local/SSH foreground experiment wrapper. Probe operations never start a job."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

ID = re.compile(r'[a-f0-9]{32}')
ALIAS = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,126}')
# This worker receives its launch data on stdin, not via the shell or command line.
WORKER = r"""
import json,os,pathlib,subprocess,sys,time
d=pathlib.Path.cwd()
def mark(**data):
    data.update(updated=time.time(),started=start)
    tmp=d/'pending'
    tmp.write_text(json.dumps(data),encoding='utf8')
    tmp.replace(d/'state.json')
start=time.time()
try:
    cfg=json.loads(sys.stdin.buffer.read())
    with (d/'output.log').open('ab',buffering=0) as log:
        proc=subprocess.Popen(cfg['argv'],cwd=cfg['cwd'],stdin=subprocess.DEVNULL,
            stdout=log,stderr=subprocess.STDOUT,shell=False)
        while True:
            mark(state='running',pid=proc.pid)
            try:
                code=proc.wait(timeout=20)
                break
            except subprocess.TimeoutExpired:
                pass
        mark(state='finished',exitCode=code)
except Exception as error:
    mark(state='launch_failed',reason=type(error).__name__)
"""

def perform(req,base=None):
    jid=req['job']
    if not ID.fullmatch(jid):raise ValueError('无效任务编号')
    folder=(base or Path.home()/'.codex-experiments')/jid
    output=folder/'output.log'
    info=dict(job=jid,log=str(output))
    if req['op']=='start':
        folder.mkdir(mode=0o700,parents=True,exist_ok=False)
        try:
            with (folder/'worker.log').open('ab') as log:
                env={k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEXHOST_','CODEX_THREAD_','C1_'))}
                child=subprocess.Popen([sys.executable,'-I','-B','-c',WORKER],cwd=folder,env=env,
                    stdin=subprocess.PIPE,stdout=log,stderr=log,start_new_session=os.name!='nt',
                    creationflags=0x08000000 if os.name=='nt' else 0)
                child.stdin.write(json.dumps(dict(argv=req['argv'],cwd=req['cwd'])).encode())
                child.stdin.close()
        except OSError as exc:
            return dict(**info,state='launch_failed',reason=type(exc).__name__)
        return dict(**info,state='submitted')
    try:
        state=json.loads((folder/'state.json').read_text(encoding='utf8'))
    except FileNotFoundError:
        return dict(**info,state='pending')
    if state.get('state')=='running' and time.time()-state.get('updated',0)>180:
        state['state']='stale'
    if req['op']=='result' and output.exists():
        with output.open('rb') as log:
            log.seek(0,2)
            size=log.tell()
            log.seek(max(0,size-4096))
            state.update(bytes=size,tail=log.read().decode('utf8','replace'))
    return dict(info,**state)

# END_REMOTE
def exchange(req):
    host=req.get('host','local')
    if host=='local':
        return perform(req)
    if not ALIAS.fullmatch(host):raise ValueError('请使用已配置的 SSH 主机别名')
    # The script is literal Python and all variable data is encoded as one JSON argument.
    body=Path(__file__).read_text(encoding='utf8').split('# END_REMOTE')[0]
    body+='\nprint(json.dumps(perform(json.loads('+repr(json.dumps(req))+'))))\n'
    exe=str(Path(os.environ['SystemRoot'])/'System32/OpenSSH/ssh.exe') if os.name=='nt' else 'ssh'
    cmd=[exe,'-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
         '-o','ClearAllForwardings=yes','-o','ForwardAgent=no',host,'python3','-I','-B','-']
    proc=subprocess.run(cmd,input=body.encode('utf8'),capture_output=True,timeout=22)
    if proc.returncode:raise ConnectionError('SSH 暂不可用或远端 Python 未能执行')
    reply=json.loads(proc.stdout.strip().splitlines()[-1])
    if reply.get('job')!=req['job']:raise ValueError('响应编号不符')
    return reply

