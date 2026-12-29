"""Per-turn background execution policy. Never treat job input as a permission source."""
import contextlib,json,os,shlex,sqlite3
from pathlib import Path,PurePosixPath
import store98,runner99,runtime99


def configured(alias,home=None):
    if not runner99.ALIAS.fullmatch(alias):return False
    # Only literal Host entries. Do not run ssh -G, Match exec, or wildcard expansion.
    home=home or Path.home()
    for file in (home/'.ssh/config',Path(os.environ.get('PROGRAMDATA','C:/ProgramData'))/'ssh/ssh_config'):
        try:
            for line in file.read_text('utf-8-sig').splitlines():
                parts=shlex.split(line.replace('=', ' ',1),comments=True)
                if parts and parts[0].lower()=='host' and alias.lower() in [p.lower() for p in parts[1:]]:
                    return True
        except (OSError,ValueError):continue
    return False


def within(path,root):
    """Compare resolved Windows paths, allowing different spellings of the same drive."""
    path=Path(path).resolve(strict=True)
    root=Path(root).resolve(strict=True)
    prefix='\\\\?\\'
    def key(p):
        text=str(p)
        tail=text.removeprefix(prefix)
        if len(tail)>=3 and tail[0].isascii() and tail[0].isalpha() and tail[1:3]==':\\':
            return Path(tail)
        return p
    try:
        relative=key(path).relative_to(key(root))
    except ValueError:return False
    if '..' in relative.parts:return False
    # Never open a rewritten spelling. Confirm the original ancestor's filesystem identity.
    ancestor=path
    for _ in relative.parts:ancestor=ancestor.parent
    return ancestor.samefile(root)


def authority(owner,turn):
    if not turn:return
    with contextlib.closing(sqlite3.connect((store98.HOME/'state_5.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        row=db.execute('select cwd,approval_mode,sandbox_policy,rollout_path from threads where id=? and archived=0',(owner,)).fetchone()
    if not row:return
    root,approval,policy,rollout=row
    path=Path(rollout).resolve(strict=True)
    if not within(path,store98.HOME/'sessions'):return
    with path.open('rb') as f:
        f.seek(max(0,f.seek(0,2)-4*1024*1024))
        last=None
        for line in f:
            if b'"turn_context"' not in line[:100]:continue
            event=json.loads(line)
            if event.get('type')=='turn_context':last=event['payload']
    if not last or last.get('turn_id')!=turn or last.get('approval_policy')!=approval:return
    if store98.path_key(root)!=store98.path_key(last['cwd']):return
    profile=last.get('permission_profile')
    if not isinstance(profile,dict) or profile!=json.loads(policy):return
    return Path(store98.path_key(root)),approval,profile,last['sandbox_policy']['type']


def resolve(record):
    """Return the exact launch argv or None. No fallback to a broader profile."""
    args=record['args']
    try:
        facts=authority(record['owner'],record.get('turn'))
        if not facts:return
        root,approval,profile,scope=facts
        full=profile=={'type':'disabled'} and scope=='danger-full-access'
        explicit=record.get('explicit') is True
        if not explicit and approval!='never':return
        argv=args['argv']
        if args['host']!='local':
            if not (full and PurePosixPath(args['cwd']).is_absolute() and configured(args['host'])):return
            return argv
        cwd=Path(args['cwd'])
        exe=Path(argv[0])
        if not cwd.is_absolute() or len(cwd.drive)!=2 or not cwd.is_dir():return
        if not exe.is_absolute() or len(exe.drive)!=2 or exe.suffix.lower()!='.exe' or not exe.is_file():return
        if full:return argv
        if (profile.get('type')!='managed' or profile.get('network')!='restricted'
            or profile.get('file_system',{}).get('type')!='restricted'
            or scope not in ('read-only','workspace-write')
            or not within(cwd,root)):return
        # Preserve exclusions and the exact native permission profile, including custom read roots.
        state={'permissionProfile':profile,'sandboxCwd':root.as_uri()}
        return [str(runtime99.discover()/'resources/codex.exe'),'sandbox','--sandbox-state-json',
                json.dumps(state,ensure_ascii=False),'--',*argv]
    except (ValueError,OSError,AttributeError,TypeError,IndexError,KeyError,sqlite3.Error,SystemExit):
        return None
