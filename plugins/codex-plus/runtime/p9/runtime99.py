"""Desktop discovery, transport constants and process isolation for P9.9."""
import os,subprocess,json,secrets,functools
from pathlib import Path
import win32api,win32job,win32event
READ_ONLY = set("""initialize initialized account/gatewayOAuth/read account/read config/read
configRequirements/read experimentalFeature/list getAuthStatus model/list collaborationMode/list
permissionProfile/list plugin/installed plugin/list project/list remoteControl/status/read thread/list
thread/queue/list thread/read thread/resume thread/turns/list thread/loaded/list thread/unsubscribe
windowsSandbox/readiness""".split())

def clean_env():
    # Authentication is resolved exclusively by the installed CLI.
    return {k:v for k,v in os.environ.items() if (not k.upper().startswith(('CODEX','OPENAI_')) or k=='CODEX_HOME')}


import compat186
VERSION = None
LEVEL = None
SCOPED = {'thread/read','thread/resume','thread/queue/list','thread/unsubscribe','thread/turns/list'}


@functools.lru_cache(maxsize=1)
def discover():
    command = ('Get-AppxPackage OpenAI.Codex | Select-Object Version,InstallLocation | ConvertTo-Json -Compress')
    global VERSION,LEVEL
    try:
        pkg=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
                       timeout=12,creationflags=subprocess.CREATE_NO_WINDOW))
        app=Path(pkg['InstallLocation'])/'app'
        VERSION=pkg['Version']
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:
        raise compat186.Incompatible('Unable to identify OpenAI.Codex in the current Windows account') from e
    try:LEVEL=compat186.check(app,VERSION)
    except Exception as e:raise compat186.Incompatible(f'Desktop {VERSION} blocked: {e}') from e
    return app

def own_job():
    job = win32job.CreateJobObject(None, 'P99-'+secrets.token_hex(16))
    cls = win32job.JobObjectExtendedLimitInformation
    info = win32job.QueryInformationJobObject(job, cls)
    info['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, cls, info)
    win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
    return job


def check(label='P9.9'):
    from sidebar_lab import read_parts
    app=discover()
    read_parts(app/'resources/webview.asar')
    import tkinter,protocol99
    print(label,'preflight OK',VERSION,'Tk',tkinter.TkVersion,'MCP tools',len(protocol99.TOOLS))


