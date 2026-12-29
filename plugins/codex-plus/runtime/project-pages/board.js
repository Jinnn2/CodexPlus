function board22({main,add,btn,open,request,refresh,render,jump,reset,toast}){
  let visit='',previousTab='';
  let day='',scope='local',group='常规',filter='重要',target='',lastId='',lastSeen=0;
  const picked=new Map(),style=document.createElement('style');
  document.head.append(style);
  const fields={
    '常规':{alias:'项目显示名',icon:'项目图标（字符）',accent:'强调色',home:'默认打开页面',description:'项目说明'},
    '团队与会话':{foldMail:'默认折叠协作消息',density:'缩进密度',highlight:'悬停高亮路径',icons:'角色图标',colors:'层级配色',lines:'树连接线',status:'右侧状态标记',plannerVisible:'侧栏显示规划助手'},
    '规划助手':{assistant:'启用规划助手',brief:'今日简报',delay:'重要变化合并秒数',progress:'普通进度等待分钟数',stale:'久未更新提醒小时数',mode:'派发偏好',role:'规划助手补充说明'},
    '动态与通知':{merge:'合并同类动态',badge:'重要动态未读数',chat:'默认显示普通通信',notifications:'桌面通知（重要动态）',alertDone:'交付通知',alertFail:'后台异常通知',alertDecision:'待决策通知',quiet:'免打扰时段，如 22:00-08:00'},
    '用量与费用':{cost:'概览与动态显示费用',currency:'显示货币',exchange:'美元兑人民币参考汇率',pricing:'参考价格来源',rates:'自定义美元单价（每百万 Token）',budget:'每日预算提醒（0 关闭）',monthly:'每月预算提醒（0 关闭）',includePlanner:'计入规划助手用量'},
    '数据管理':{}
  };
  const noHover=new Set(),expandMail=new Set();
  function sync(d){
    noHover.clear();expandMail.clear();
    const css=[];
    for(const p of d.projects){
      const pref=d.prefs22[p.id];
      if(!pref)continue;
      if(!pref.foldMail)for(const id of p.members)expandMail.add(id);
      if(!pref.highlight)for(const id of p.members)noHover.add(id);
      const row=':is('+p.members.map(i=>'[data-app-action-sidebar-thread-id$="'+CSS.escape(i)+'"]').join(',')+')';
      if(!p.members.length)continue;
      if(!pref.icons)css.push(row+' [data-p17-role]::before{display:none!important}');
      if(!pref.status)css.push(row+' [data-p17-status]::after{display:none!important}');
      if(!pref.colors)css.push(row+' [data-p17-leaf]{background-image:none!important}'+row+' [data-p17-role=plan] [data-thread-title]::after{display:none!important}');
      const item='[role=listitem]:has('+row+')';
      css.push(item+'[data-p9-row]{--p17-step:'+({'紧凑':12,'标准':16,'宽松':20})[pref.density]+'px!important}');
      if(!pref.lines)css.push(item+'[data-p9-child]::before,'+item+'[data-p9-child]::after{display:none!important}');
    }
    const text=css.join('\n');if(style.textContent!==text)style.textContent=text;
  }
  function notify(raw){
    const f=raw.feed22,p=raw.prefs22.values;
    const muted={completed:!p.alertDone,result:!p.alertDone,decision:!p.alertDecision,fail:!p.alertFail};
    const count=Object.entries(f.kinds||{}).reduce((n,[k,v])=>n+(muted[k]?0:v),0);
    const audience=raw.projectId+JSON.stringify(muted)+p.notifications;
    if(lastId!==audience){lastId=audience;lastSeen=count;return}
    const rise=count-lastSeen;lastSeen=count;
    if(!p.notifications||rise<=0||typeof Notification==='undefined'||Notification.permission!=='granted')return;
    const [a,b]=p.quiet.split('-'),t=new Date().toTimeString().slice(0,5);
    if(a&&(a<b?t>=a&&t<b:t>=a||t<b))return;
    try{new Notification('Codex+ 项目动态',{body:'有 '+rise+' 条新的重要动态',tag:'project22-'+raw.projectId})}catch{}
  }
  function usage(raw,parent){
    const u=raw.usage21,v=raw.prefs22.values;
    if(!v.cost||!u?.rows)return;
    for(const [name,key,len] of [['今日','budget',10],['本月','monthly',7]]){
      const sum=sum21(u.rows.filter(r=>r.day.slice(0,len)===u.today.slice(0,len)));
      if(v[key]&&sum.cost>=v[key])add(parent,'p',name+'等值费用已达到预算提醒值 '+v[key]+' '+v.currency,'gold');
    }
  }
  function feed(raw,model,byId){
    const f=raw.feed22,p=raw.prefs22.values,now=f.date===f.today;
    const box=add(main,'div','','board22');
    const top=add(box,'div','','line22');
    add(top,'h2',now?'今日简报':'历史简报');
    const dates=add(top,'select');dates.setAttribute('aria-label','动态日期');
    for(const date of new Set([f.today,...f.days]))dates.add(new Option(date,date));
    dates.value=f.date;
    dates.onchange=()=>{day=dates.value;filter='重要';picked.clear();refresh()};
    if(now&&p.assistant){
      const b=btn(top,f.state|| (f.brief?'更新简报':'生成简报'),()=>request('brief22',null),'primary');
      b.disabled=['生成中','等待规划助手空闲'].includes(f.state);
    }
    const card=add(box,'div','','daily22');
    const ids=new Set(f.events.flatMap(e=>[e.src,e.dst]).filter(Boolean));
    const meta=add(card,'div','','line22 muted');
    add(meta,'span',ids.size+' 个会话参与　·　'+f.events.filter(e=>e.kind==='completed').length+' 项正式交付　·　'+f.events.filter(e=>e.important).length+' 条重要动态');
    if(p.cost&&raw.usage21?.rows){
      const sum=sum21(raw.usage21.rows.filter(r=>r.day===f.date));
      btn(meta,'等值费用 '+cost21(sum,p.currency)+' ›',()=>jump('用量',[],f.date),'blue');
    }
    if(f.brief){
      add(card,'p',f.brief.body,'briefText22');
      const foot=add(card,'div','','line22');
      add(foot,'small','更新于 '+new Date(f.brief.updated*1000).toLocaleTimeString(),'muted');
      if(p.assistant)btn(foot,'继续讨论 →',()=>jump('任务',[{id:'brief-'+f.date,title:f.date+' 简报',note:f.brief.body}]));
    }else add(card,'p',now?'当天进展将在这里汇总。生成简报会使用规划助手的模型额度。':'这一天没有生成简报。','muted');
    usage(raw,card);
    const bar=add(box,'div','','line22 feedTabs22');
    for(const k of ['重要','全部','任务','通信','团队','异常','未读'])btn(bar,k,()=>{filter=k;render()},filter===k?'active':'');
    const who=add(bar,'select');who.setAttribute('aria-label','筛选会话或分支');
    who.add(new Option('全部会话',''));
    for(const n of model.nodes){
      who.add(new Option(n.title,n.id));
      if(model.nodes.some(c=>c.parentId===n.id))who.add(new Option(n.title+' · 整个分支','+'+n.id));
    }
    who.value=target;who.onchange=()=>{target=who.value;render()};
    const matches=i=>{
      if(!target||i===target)return true;
      if(!target.startsWith('+'))return false;
      for(let n=byId.get(i);n;n=byId.get(n.parentId))if('+'+n.id===target)return true;
      return false;
    };
    const team=['join','move','rename','leave','suspend','resume'];
    const accepted=e=>({'重要':e.important,'全部':true,'未读':e.seq>f.seen&&e.important,'团队':team.includes(e.kind),
      '通信':e.kind==='chat','异常':['fail','decision','blocker','blocked','deadline','stale','rework'].includes(e.kind),
      '任务':!team.includes(e.kind)&&e.kind!=='chat'})[filter];
    const rows=f.events.filter(e=>accepted(e)&&(matches(e.src)||matches(e.dst)));
    const actions=add(box,'div','','line22');
    if(f.since!=null)add(actions,'small','自上次查看，本日新增 '+f.events.filter(e=>e.seq>f.since).length+' 条','blue');
    add(actions,'small',f.unread+' 条重要动态未读（所有日期）','muted');
    btn(actions,'全部标为已读',()=>request('read22',null,{seq:f.latest})).disabled=!f.unread;
    const cite=btn(actions,'引用到规划 · '+picked.size,()=>jump('任务',[...picked.values()]),'blue');
    cite.hidden=!p.assistant;cite.disabled=!picked.size;
    const groups=new Map();
    for(const e of rows){
      const k=p.merge?[e.kind,e.task||e.src,Math.floor(e.ts/1800)].join(':'):e.seq;
      if(!groups.has(k))groups.set(k,[]);
      groups.get(k).push(e);
    }
    const name=i=>byId.get(i)?.title||(i?'历史会话':'项目规划');
    function event(parent,e){
      const line=add(parent,'div','','entry22');
      const check=add(line,'input');check.type='checkbox';check.disabled=!p.assistant;check.checked=picked.has(e.seq);
      check.setAttribute('aria-label','引用 '+e.label);
      const time=new Date(e.ts*1000).toTimeString().slice(0,5);
      add(line,'time',time,e.seq>f.seen&&e.important?'blue':'muted');
      const body=add(line,'div','','story22'),head=add(body,'div','','line22');
      add(head,'strong',e.label,['fail','blocked','decision','blocker','deadline'].includes(e.kind)?'gold':'');
      for(const i of [e.src,e.dst].filter(Boolean)){
        if(i===e.dst)add(head,'span','→','muted');
        if(byId.has(i))btn(head,name(i),()=>open(i),'blue');else add(head,'small',name(i));
      }
      if(e.title)add(body,'p',e.title,'muted');
      const task=raw.userTasks.find(t=>t.id===e.task)||raw.tasks.find(t=>t.id===e.task);
      if(task){
        const link=add(body,'details');
        add(link,'summary','查看关联任务');
        add(link,'p',task.title||task.brief);
        add(link,'p',task.report||task.result||task.note||'暂无进展');
        if(p.assistant)btn(link,'引用任务',()=>jump('任务',[task]),'blue');
      }
      check.onchange=()=>{
        if(check.checked)picked.set(e.seq,{id:'event-'+e.seq,title:f.date+' '+time+' '+e.label,note:[name(e.src),e.dst&&name(e.dst),e.title].filter(Boolean).join(' · ')});
        else picked.delete(e.seq);
        cite.hidden=!p.assistant;cite.disabled=!picked.size;cite.textContent='引用到规划 · '+picked.size;
      };
    }
    for(const group of groups.values()){
      if(group.length===1)event(box,group[0]);
      else{
        const d=add(box,'details','','group22');
        add(d,'summary',group[0].label+' · '+name(group[0].src)+' · '+group.length+' 条');
        for(const e of group)event(d,e);
      }
    }
    if(!rows.length)add(box,'p','没有符合条件的动态。','empty');
  }
  function download(filename,text,type){
    const a=document.createElement('a'),url=URL.createObjectURL(new Blob([text],{type}));
    a.download=filename;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  function settings(raw,model){
    const box=add(main,'div','','board22 settings22'),nav=add(box,'div','','nav22'),right=add(box,'div','','options22');
    const cfg=raw.prefs22,local=scope==='local',values=local?cfg.values:{...cfg.defaults,...cfg.globalValues};
    const own=local?cfg.local:cfg.globalValues;
    for(const k of Object.keys(fields))btn(nav,k,()=>{group=k;render()},k===group?'active':'');
    const head=add(right,'div','','line22');
    add(head,'h2',group);
    for(const [key,label] of [['local','当前项目'],['global','全局默认']])btn(head,label,()=>{scope=key;render()},scope===key?'active':'');
    const push=patch=>request('prefs22',null,{scope,patch});
    if(group==='数据管理'){
      const f=raw.feed22;
      btn(right,'重建项目用量索引',()=>request('rebuild22',null));
      btn(right,'导出 '+f.date+' 协作记录',()=>download('events-'+f.date+'.json',JSON.stringify(f.events,null,2),'application/json'));
      btn(right,'导出项目用量 CSV',()=>{
        const rows=raw.usage21?.rows;if(!rows)return toast('用量暂不可用');
        const quote=x=>'"'+String(x??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
        const keys=['day','id','model','input','cached','output','calls','cost','currency','source'];
        download('usage.csv','\ufeff'+[keys.join(','),...rows.map(r=>keys.map(k=>quote(k==='currency'?raw.usage21.currency:r[k])).join(','))].join('\n'),'text/csv');
      });
      btn(right,'导出团队架构 SVG',()=>{
        const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
        svg.setAttribute('width','1000');svg.setAttribute('height',String(50+model.nodes.length*34));
        model.nodes.forEach((n,i)=>{
          const text=document.createElementNS(svg.namespaceURI,'text');
          text.setAttribute('x',String(n.depth*30+20));text.setAttribute('y',String(i*34+30));
          text.textContent=(n.parentId?'└  ':'')+n.title;svg.append(text);
        });
        download('team.svg',new XMLSerializer().serializeToString(svg),'image/svg+xml');
      });
      btn(right,'重置当前画布布局',()=>{if(confirm('清除当前项目的手动坐标与分组？会话关系保留。'))reset()});
      btn(right,'恢复此范围默认偏好',()=>{if(confirm('恢复'+(local?'项目继承':'全局默认值')+'？'))push(Object.fromEntries(Object.keys(own).map(k=>[k,null])))});
      return;
    }
    add(right,'p',local?'未覆盖的项目设置会跟随全局默认值。':'变更将应用于所有未单独覆盖该项的项目。','muted');
    for(const [key,label] of Object.entries(fields[group])){
      if(!local&&['description','alias','icon'].includes(key))continue;
      const row=add(right,'div','','setting22');
      const caption=add(row,'div');add(caption,'strong',label);
      add(caption,'small',key in own?'已设置':local?'继承全局':'默认','muted');
      const v=values[key],options=cfg.options[key],bool=typeof v==='boolean';
      const input=add(row,options?'select':['description','role','rates'].includes(key)?'textarea':'input');
      input.setAttribute('aria-label',label);
      if(options)for(const o of options)input.add(new Option(o,o));
      if(bool){input.type='checkbox';input.checked=v}
      else{
        if(typeof v==='number'){input.type='number';input.step='any';[input.min,input.max]=cfg.ranges[key]}
        input.value=v;
        if(key==='rates')input.placeholder='每行：模型名 输入 缓存 输出';
      }
      const commit=()=>{
        if(!input.reportValidity())return;
        const value=bool?input.checked:typeof v==='number'?input.valueAsNumber:input.value;
        if(value===true&&key==='notifications'&&(typeof Notification==='undefined'||Notification.permission!=='granted')){
          toast('当前窗口尚未授予桌面通知权限');input.checked=false;return;
        }
        if(typeof v==='number'&&!Number.isFinite(value))return;
        push({[key]:value});
      };
      if(bool||options)input.onchange=commit;else btn(row,'保存',commit,'blue');
      if(key in own)btn(row,local?'恢复继承':'还原',()=>push({[key]:null}),'muted');
    }
    if(group==='常规'&&local)add(right,'p','工作目录 · '+raw.roots22.join('，'),'muted');
    if(group==='规划助手'){
      const guide={'审核优先':'对外消息默认先生成审核草稿。明确要求直接发送或自主协调时可例外。','自主协调':'已授权的任务可直接联系其他会话，用户要求审核时先起草。','仅提供建议':'提供分析与分工建议，仅在你要求时起草，不主动发送。'};
      add(right,'p',guide[values.mode]+' 规划助手默认将具体工作交给执行会话。设置从下一轮起通过提示词生效，工具权限保持不变。自动简报会使用模型额度。','muted');
    }
    if(group==='动态与通知')add(right,'p','桌面通知仅在当前项目页面打开且系统已授权时可用。免打扰按本地时间计算。','muted');
  }
  function visitId(tab){
    if(tab==='动态'&&previousTab!==tab)visit=String(Date.now())+Math.random();
    previousTab=tab;
    return visit;
  }
  return {visitId,expandMail,noHover,feed,settings,sync,usage,notify,day:()=>day,reset(p){previousTab='';day='';picked.clear();target='';scope='local';filter=p?.chat?'全部':'重要'}};
}
