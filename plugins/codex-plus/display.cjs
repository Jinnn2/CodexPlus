'use strict';
// Limit the initial window display option to our own Desktop child.
const cp=require('node:child_process'), path=require('node:path');
const spawn=cp.spawn;
cp.spawn=function(exe,args,options) {
  if(path.basename(exe).toLowerCase()==='chatgpt.exe'){
    const e=options.env, p=path.join(e.APPDATA,'Codex','web','Codex');
    if(e.CODEX_ELECTRON_USER_DATA_PATH!==p ||
       e.CODEX_HOME!==path.join(e.LOCALAPPDATA,'CodexPlus-P98','desktop11','codex') ||
       !args.includes('--user-data-dir='+p) || !args.includes('--remote-debugging-pipe'))
      throw Error('Unexpected profile');
    options={...options,windowsHide:true};
  }
  return Reflect.apply(spawn,this,[exe,args,options]);
};
process.argv[1]=path.join(path.dirname(process.execPath),'package','cli.js');
require(process.argv[1]);
