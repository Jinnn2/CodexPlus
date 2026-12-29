"""Build Windows x64 offline market. Inputs are exact archives pinned in offline-lock.json."""
import argparse,hashlib,json,shutil,zipfile,tempfile,os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LOCK=json.loads((ROOT/'tools/offline-lock.json').read_text('utf8'))
STEM='CodexPlus-Windows-x64-0.18.6-offline'
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def write(file,obj):file.write_bytes((json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode())
def index(plugin):
    write(plugin/'inventory.json',{p.relative_to(plugin).as_posix():sha(p) for p in sorted(plugin.rglob('*'))
        if p.is_file() and p.name!='inventory.json' and '__pycache__' not in p.parts and p.suffix!='.pyc'})
def add(z,name,body,method=zipfile.ZIP_DEFLATED):
    z.writestr(zipfile.ZipInfo(name),body,compress_type=method,compresslevel=5 if method==zipfile.ZIP_DEFLATED else None)
def runtime(inputs,out):
    with zipfile.ZipFile(out,'w') as target:
        for name,digest in LOCK.items():
            f=inputs/name if name.endswith('.zip') else inputs/'wheels'/name
            if sha(f)!=digest:raise ValueError('Invalid archive '+name)
            with zipfile.ZipFile(f) as src:
                for part in src.namelist():
                    if part.endswith('/') or part.endswith(('._pth','.pyc')):continue
                    if name.startswith('pywin32'):
                        if part in ('win32/win32api.pyd','win32/win32event.pyd','win32/win32job.pyd',
                                    'pywin32_system32/pywintypes314.dll'):
                            final=Path(part).name
                        elif '.dist-info/' in part:final=part
                        else:continue
                    else:final=part
                    if final in target.namelist():raise ValueError('duplicate '+final)
                    add(target,final,src.read(part))
        add(target,'python314._pth',b'python314.zip\r\n.\r\n')
        add(target,'versions.json',json.dumps(LOCK,indent=2).encode())

def bootstrap(hashval,mode):
    # All paths derive from the user profile or the distribution directory. No shell evaluation of path strings.
    packaged=mode=='mcp'
    start="$b=Join-Path $env:USERPROFILE '.codex/plugins/cache/codexplus-local/codex-plus/0.18.6'" if packaged else "$b=Join-Path $env:CP186_ROOT 'plugins/codex-plus'"
    dest="$dir=Join-Path $env:LOCALAPPDATA 'CodexPlus-Login'" if mode!='check' else "$dir=Join-Path $env:TEMP ('cp186-'+[guid]::NewGuid())"
    args=" -I -B -X utf8 setup185.py" if packaged else " -I -B -X utf8 tools/deploy.py"+(' --install' if mode=='install' else '')
    wd='$b' if packaged else '$env:CP186_ROOT'
    commands=["$ErrorActionPreference='Stop'",start,dest,
        "$z=Join-Path $b 'portable.zip'","$r=Join-Path $dir 'py-"+hashval[:16]+"'",
        "if(!(Test-Path -LiteralPath $r)){if((Get-FileHash -LiteralPath $z -Algorithm SHA256).Hash -ne '"+hashval+"'){throw 'Invalid portable runtime'}; [void][IO.Directory]::CreateDirectory($dir);$t=Join-Path $dir ([guid]::NewGuid().ToString());Add-Type -AssemblyName System.IO.Compression.FileSystem;[IO.Compression.ZipFile]::ExtractToDirectory($z,$t);try{[IO.Directory]::Move($t,$r)}catch{if(!(Test-Path -LiteralPath $r)){throw};[IO.Directory]::Delete($t,$true)}}",
        "$p=New-Object Diagnostics.ProcessStartInfo","$p.UseShellExecute=$false","$p.FileName=Join-Path $r 'python.exe'",
        "$p.WorkingDirectory="+wd,"$p.Arguments='"+args.strip()+"'","$c=[Diagnostics.Process]::Start($p)","$c.WaitForExit()"]
    if mode=='check':commands.append("[IO.Directory]::Delete($dir,$true)")
    commands.append("exit $c.ExitCode")
    return ';'.join(commands)

def build(inputs,out):
    plugin=ROOT/'plugins/codex-plus'
    index(plugin)
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        package=Path(tmp)/STEM
        dest=package/'plugins/codex-plus'
        shutil.copytree(plugin,dest,ignore=shutil.ignore_patterns('*.pyc','__pycache__'))
        shutil.copytree(ROOT/'.agents',package/'.agents')
        for name in ('README.md','DEPLOY.md','tools/deploy.py','tools/offline-lock.json'):
            (package/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/name,package/name)
        runtime(inputs,dest/'portable.zip')
        h=sha(dest/'portable.zip')
        for mode in ('check','install'):
            script='@echo off\r\nsetlocal\r\nset "CP186_ROOT=%~dp0"\r\npowershell.exe -NoProfile -NonInteractive -Command "'+bootstrap(h,mode)+'"\r\nset "rc=%errorlevel%"\r\nif not defined CP186_BATCH pause\r\nexit /b %rc%\r\n'
            (package/(mode.title()+'.cmd')).write_bytes(script.encode('ascii'))
        mcp=json.loads((dest/'mcp.json').read_text('utf8'))
        mcp['mcpServers']['codexplus_setup'].update(command='powershell.exe',args=['-NoProfile','-NonInteractive','-Command',bootstrap(h,'mcp')])
        write(dest/'mcp.json',mcp)
        index(dest)
        archive=out/(STEM+'.zip')
        with zipfile.ZipFile(archive,'w') as z:
            for p in sorted(package.rglob('*')):
                if p.is_file():add(z,p.relative_to(package.parent).as_posix(),p.read_bytes(),zipfile.ZIP_STORED if p.name=='portable.zip' else zipfile.ZIP_DEFLATED)
        archive.with_suffix('.zip.sha256').write_bytes((sha(archive)+'  '+archive.name+'\n').encode())
        print(archive,archive.stat().st_size,sha(archive))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('inputs',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    build(args.inputs,args.output)
