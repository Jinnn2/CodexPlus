function mountProjects(css){
  if(window.top!==window||window.__projects19)return;
  const host=document.createElement('div');
  host.id='project19';host.hidden=true;
  const root=host.attachShadow({mode:'open'});
  root.innerHTML='<style></style><header></header><div class="tabs"></div><main></main><dialog></dialog><div class="toast" role="status"></div>';
  const $=q=>root.querySelector(q), main=$('main'),dialog=$('dialog');
  $('style').textContent=css;
  document.body.append(host);
  const add=(p,tag,t='',cls='')=>{
    const el=document.createElement(tag);el.textContent=t;el.className=cls;p.append(el);return el;
  };
  const btn=(p,t,fn,cls='')=>{
    const b=add(p,'button',t,cls);b.onclick=e=>{if(e.isTrusted)fn(e)};return b;
  };
  const space=p=>add(p,'span','','space');
  const cut=(p,s)=>{const t=add(p,'span',s,'cut');t.title=s;return t};
  let timer;
  function toast(s){$('.toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('.toast').textContent='',4200)}
  const stateLabel={idle:'空闲',busy:'工作中',background:'后台',approval:'待审批',unconfirmed:'待核对',queued:'排队',unmanaged:'未接入'};
  const eventLabel={task:'派发任务',progress:'进度更新',blocker:'遇到阻碍',result:'提交成果',accept:'通过验收',rework:'要求返工'};
  const paths={
    folder:'M3 6a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M3 10h18',
    plan:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M17 7l-3 7-7 3 3-7z M10 10l4 4',
    work:'M14 12 5 21a1.6 1.6 0 0 1-2-2l9-9 M7 6l3-3q4-1 7 2l4 4-4 4-4-4-2 1z',
    review:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6',
    none:'M4 4h16v13H9l-5 4z', file:'M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4',
    check:'M4 12l5 5L20 6', archive:'M3 4h18v4H3z M5 8v12h14V8 M10 12h4',
    pulse:'M2 12h5l3-8 4 16 3-8h5', send:'M3 10l18-7-7 18-3-8z M11 13 21 3',
    arrow:'M4 12h16 M14 6l6 6-6 6',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2',
    expand:'M14 4h6v6 M20 4l-7 7 M10 20H4v-6 M4 20l7-7',
    pencil:'M4 16l12-12 4 4L8 20H4z M14 6l4 4',
    select:'M4 3l16 9-8 1-3 8z',hand:'M7 11V5a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v8a6 6 0 0 1-6 6h-2q-3 0-5-3l-4-6q1-3 5 0z',
    box:'M4 8V4h4 M16 4h4v4 M20 16v4h-4 M8 20H4v-4 M4 11v2 M20 11v2 M11 4h2 M11 20h2',
    layout:'M9 3h6v5H9z M3 16h6v5H3z M15 16h6v5h-6z M12 8v4 M6 16v-4h12v4',
    notice:'M12 3 2 20h20z M12 9v4 M12 16v.5'
  };
  function glyph(parent,key,cls=''){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('class','glyph '+cls);
    svg.setAttribute('aria-hidden','true');
    const path=document.createElementNS(svg.namespaceURI,'path');
    path.setAttribute('d',paths[key]||paths.none);svg.append(path);parent.prepend(svg);return svg;
  }
  let projects=[],off=new Set(),id=null,tab='概览',filter='全部',req=null,waiting=false,dirty=false;
  let raw,model,byId,view,signature,undo=[],redo=[],selection=new Set(),gesture=null,tool='选择';
  const key=k=>'codexplus.projects19.'+k;
  function read(k){
    try{return JSON.parse(localStorage.getItem(key(k)))||{}}catch{return {}}
  }
  const current=()=>projects.find(p=>p.id===id);
  const enabled=p=>read(p.id).enabled??p.team;
  function syncMode(){
    const next=new Set(projects.filter(p=>!enabled(p)).flatMap(p=>p.members));
    if(next.size===off.size&&[...next].every(i=>off.has(i)))return;
    off=next;
    window[Symbol.for('codexplus.p93')]?.scan?.();
  }
  function save(){
    try{localStorage.setItem(key(id),JSON.stringify(view))}
    catch{toast('布局未能保存，请检查本地存储空间')}
  }
  function position(){
    const side=document.querySelector('[data-app-action-sidebar-scroll]');
    if(!side||!id)return;
    const zoom=host.currentCSSZoom||1;
    host.style.left=Math.max(0,side.getBoundingClientRect().right/zoom)+'px';
    host.toggleAttribute('data-light',(side.closest('[data-theme]')?.dataset.theme||getComputedStyle(side).colorScheme)==='light');
  }
  const resize=new ResizeObserver(position);
  window.addEventListener('storage',e=>{
    if(!e.key?.startsWith('codexplus.projects19.'))return;
    syncMode();
    if(id&&e.key===key(id)&&!gesture&&!dialog.open&&!waiting){
      view={...view,...read(id)};undo=[];redo=[];
      if(!enabled(current()))tab='概览';
      render();
    }
  });
  const usageView={fold:new Set()};
  const hasUsage=typeof usage21==='function';
  const planner=typeof makePlanner20==='function'?makePlanner20({host,root,main,add,btn,glyph,dialog,toast,cut,request,open,workForm,
    data:()=>({id,tab,raw,model,byId,groups:view?.groups||[]}),refresh:()=>{dirty=true}}):null;
  let preferences22={};
  const board=typeof board22==='function'?board22({main,add,btn,open,request,render,toast,
    refresh:()=>{dirty=true},
    reset:()=>{view.xy={};view.groups=[];view.folded=[];view.z=1;view.x=view.y=0;save();render()},
    jump:(next,items,date)=>{
      if(next==='任务'){planner.reference(items)}
      if(date)Object.assign(usageView,{period:0,from:date,to:date});
      tab=next;dirty=true;render();
    }}):null;
  function close(){
    if(waiting)return toast('正在处理，请稍候');
    if(dialog.open)dialog.close();
    planner?.leave();resize.disconnect();id=null;host.hidden=true;main.replaceChildren();gesture=null;
  }
  function show(p){
    if(waiting)return;
    close();usageView.fold.clear();id=p.id;signature=null;model=null;tab='概览';filter='全部';
    raw=null;
    if(board){
      const pref=preferences22[id];
      board.reset(pref);
      tab=pref?.home||'概览';
      if(!enabled(p)&&['动态','团队','任务'].includes(tab))tab='概览';
    }
    undo=[];redo=[];selection.clear();tool='选择';
    view={xy:{},groups:[],folded:[],x:0,y:0,z:1,...read(id)};
    host.hidden=false;host.tabIndex=-1;host.focus({preventScroll:true});position();resize.observe(document.querySelector('[data-app-action-sidebar-scroll]'));
    header();add(main,'p','读取项目…','stats muted');dirty=true;
  }
  function intercept(e){
    if(!e.isTrusted||e.composedPath().includes(host)||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    const el=e.target;
    const r=el.closest('[data-app-action-sidebar-project-row]');
    if(!r){
      if(id&&el.closest('[data-app-action-sidebar-scroll]')&&e.type==='click'&&!el.closest('.p9-toggle'))close();
      return;
    }
    const child=el.closest('button,[role=button],input,[aria-haspopup=menu]');
    if(child&&child!==r&&r.contains(child)&&!child.textContent.trim())return;
    // Desktop also marks the entire project group. Only skip controls inside the row.
    const control=el.closest('svg,input,[contenteditable=true],[data-sidebar-preview-action],[data-sidebar-project-drop-zone],[data-sidebar-project-container-id]');
    if((control&&control!==r&&r.contains(control))||e.clientX<r.getBoundingClientRect().left+26)return;
    const k=r.getAttribute('data-app-action-sidebar-project-id');
    const matches=projects.filter(p=>p.aliases.includes(k)||p.aliases.some(a=>k==='project:'+a));
    if(matches.length!==1)return;
    e.preventDefault();e.stopImmediatePropagation();
    if(e.type==='click')show(matches[0]);
  }
  window.addEventListener('click',intercept,true);
  window.addEventListener('keydown',e=>{
    if(!id||dialog.open||document.querySelector('#p95-tools')?.shadowRoot?.querySelector('dialog[open]')||e.target.closest?.('input,textarea,[contenteditable=true]'))return;
    if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close()}
    if(tab==='团队'&&e.ctrlKey&&['z','y'].includes(e.key)){
      e.preventDefault();e.stopImmediatePropagation();history(e.key==='y'||e.shiftKey);
    }
  },true);
  function header(){
    const h=$('header'),tabs=$('.tabs'),p=current();
    h.replaceChildren();tabs.replaceChildren();
    const config=raw?.prefs22?.values;
    if(config?.icon)add(h,'strong',config.icon.slice(0,12));else glyph(h,'folder','projectIcon');
    if(config)host.style.setProperty('--accent',({'蓝色':'#78aeff','紫色':'#bc9cff','橙色':'#efa456','绿色':'#5db98b'})[config.accent]||'');
    add(h,'h1',config?.alias||p.name,'cut');
    const b=btn(h,'团队模式',toggleMode);
    function toggleMode(){
      if(waiting||!model)return;
      view.enabled=!enabled(p);save();syncMode();tab='概览';render();
    }
    b.setAttribute('role','switch');b.setAttribute('aria-checked',String(enabled(p)));
    add(b,'span','','switch'+(enabled(p)?' on':''));
    btn(h,'×',close,'exit').title='返回对话 · Esc';
    for(const t of ['概览','团队','任务','动态','用量','设置']){
      const b=btn(tabs,t,()=>{if(!model||waiting)return;tab=t;dirty=true;filter='全部';render()},t===tab?'current':'');
      if(t==='动态'&&raw?.prefs22?.values.badge&&raw.feed22.unread){
        add(b,'small',' '+raw.feed22.unread,'gold');b.setAttribute('aria-label','动态');
      }
      b.disabled=!enabled(p)&&['团队','任务','动态'].includes(t);
    }
  }
  function ask(label,fields,yes,fn){
    dialog.replaceChildren();add(dialog,'h2',label);
    const controls=fields.map(([name,value,options])=>{
      const l=add(dialog,'label',name);
      if(options===null)return null;
      const c=add(l,Array.isArray(options)?'select':options==='body'?'textarea':'input');
      if(Array.isArray(options))for(const [k,t] of options)c.add(new Option(t,k));
      if(options==='body'){c.rows=5;c.maxLength=12000}
      if(options==='datetime-local'){c.type=options;c.dataset.optional='true'}
      c.value=value;return c;
    });
    const f=add(dialog,'footer');
    btn(f,'取消',()=>dialog.close());
    btn(f,yes,()=>{
      if(controls.some(c=>c&&!c.reportValidity()))return;
      const values=controls.map(c=>c?.value.trim());
      const bad=controls.find(c=>c&&!c.dataset.optional&&!c.value.trim());
      if(bad){bad.focus();return}
      dialog.close();fn(...values);
    },'primary');
    dialog.showModal();
  }
  function request(op,target,extra={}){
    if(waiting)return toast('正在处理上一次操作');
    req={op,id:target,...extra};waiting=true;
  }
  function open(target){request('open',target)}
  function archive(n){
    ask('归档会话',[['将「'+n.title+'」移入原生归档，保留历史记录。',null,null]],'确认归档',()=>request('archive',n.id));
  }
  function message(n){
    const opts=model.nodes.filter(x=>x.id!==n.id&&raw.directory[x.id].managed).map(x=>[x.id,x.title+' · '+x.id.slice(-6)]);
    if(!opts.length||!raw.directory[n.id].managed)return toast('请先为收发双方启用会话协作');
    ask('发给「'+n.title+'」',[['发件会话','',[['','请选择发件会话'],...opts]],['消息正文','','body']],'发送',
      (sender,body)=>request('send',n.id,{sender,body}));
  }
  function stamp(date){
    const clock=date.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false});
    return date.toDateString()===new Date().toDateString()?clock:(date.getMonth()+1)+'/'+date.getDate()+' '+clock;
  }
  let counts={};
  function workForm(task){
    const choices=model.nodes.filter(n=>raw.directory[n.id].managed).map(n=>[n.id,n.title+' · '+n.id.slice(-6)]);
    if(!choices.length)return toast('请先为负责会话启用协作');
    const owner=task?.owner||'';
    const fields=[['负责会话',owner,task?choices.filter(c=>c[0]===owner):[['','请选择已接到用户任务的会话'],...choices]],
      ['任务名称',task?.title||''],['目标或进度（仅登记，不会自动发消息）',task?.note||'','body']];
    if(planner){
      const d=new Date((task?.due_at||0)*1000);
      const local=task?.due_at?new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16):'';
      fields.push(['截止时间（本地，可选）',local,'datetime-local'],['待用户决定的问题（可选）',task?.decision||'']);
    }
    if(task)fields.push(['状态',task.state,[['active','任务中'],['blocked','受阻']]]);
    ask(task?'编辑任务':'登记已有用户任务',fields,'保存',(target,title,note,...extra)=>{
      const state=extra.at(-1);
      const tracking=planner?{due_at:extra[0]?Math.floor(new Date(extra[0]).getTime()/1000):0,decision:extra[1]}:{};
      if(planner&&extra[0]===fields[3][1]&&task)delete tracking.due_at;
      request('work',target,{method:task?'task_update':'task_start',args:{title,...tracking,...(note?{note}:{}),...(task?{task_id:task.id,state}:{})}});
    });
    const note=dialog.querySelector('textarea');
    note.maxLength=1500;note.dataset.optional='true';
    dialog.querySelector('input').maxLength=120;
    if(planner){
      const question=dialog.querySelectorAll('input')[2];
      question.maxLength=500;question.dataset.optional='true';
    }
  }
  function workEntry(area,t,controls=false){
    const row=add(area,'article','','report'),head=add(row,'div','','row');
    const n=byId.get(t.owner);
    glyph(head,n?.role||'none','muted');
    if(n)btn(head,n.title,()=>open(n.id),'author cut');
    else add(head,'span',t.author+' · 已离开项目','cut muted');
    const done=t.state==='completed';
    add(head,'small',({active:'任务中',blocked:'受阻',completed:'已交付',cancelled:'已取消'})[t.state],
        done?'green':t.state==='blocked'?'gold':'muted');
    const tm=add(head,'time',stamp(new Date(t.updated*1000)));
    tm.title=new Date(t.updated*1000).toLocaleString();
    add(row,'h3',t.title);
    const text=done?t.report:t.note;
    if(text){
      if(text.length>240||text.split('\n').length>5){
        const details=add(row,'details');
        add(details,'summary',text.slice(0,94)+'…');
        add(details,'p',text);
      }else add(row,'p',text);
    }
    if(controls&&n&&['active','blocked'].includes(t.state)){
      const bar=add(row,'div','','row work-buttons');
      btn(bar,'编辑',()=>workForm(t));
      btn(bar,'取消登记',()=>ask('取消任务登记',[[t.title+'。不会停止会话、进程或已派出的子任务。',null,null]],'取消登记',()=>{
        request('work',t.owner,{method:'task_cancel',args:{task_id:t.id}});
      }));
    }
  }
  function overview(){
    const stats=add(main,'div','','stats');
    for(const [count,t,c] of [[model.nodes.length,'个会话',''],[model.working.length,'个工作中','blue'],[model.review.length,'个待验收','gold']]){
      const a=add(stats,'span');add(a,'b',count,c);a.append(t);
    }
    if(hasUsage){
      const cost=btn(stats,'今日等值 API 费用　'+today21(raw.usage21)+'  ›',()=>{tab='用量';usageView.period=1;dirty=true;render()},'cost21');
      cost.title='查看项目用量及参考价来源';
      if(raw.prefs22?.values.cost===false)cost.hidden=true;
    }else{
    const cost=add(stats,'span','今日等值 API 费用　—','muted');
    cost.title='估算暂不可用，尚未接入计价数据';
    }
    const grid=add(main,'div','','grid'),left=add(grid,'div'),right=add(grid,'aside');
    const section=(p,t,num,c)=>{
      const a=add(p,'section'),h=add(a,'h2',t);
      if(num!=null)add(h,'span',num,'count '+c);
      return a;
    };
    const item=(p,n,mark,action)=>{
      const line=add(p,'div','','row'),b=btn(line,'',()=>open(n.id),'item cut');
      glyph(b,action?'check':n.role,action?'green':'muted');cut(b,n.title);
      if(action){
        const archiveButton=btn(line,'',()=>action(n),'archive');
        archiveButton.title='归档';archiveButton.setAttribute('aria-label','归档');
        glyph(archiveButton,'archive');
      }else if(mark==='◌')add(b,'span',n.background?'后台 '+n.background:'工作中','running');
      else glyph(b,'arrow','muted');
    };
    const work=raw.userTasks||[];
    const reports=work.filter(t=>t.state==='completed');
    const ongoing=work.filter(t=>['active','blocked'].includes(t.state));
    if(tab==='概览'&&enabled(current())){
      const a=section(left,board?'今日概况':'今日摘要');
      a.className='summary';
      const today=new Date().toDateString();
      const delivered=reports.filter(t=>new Date(t.updated*1000).toDateString()===today).length;
      const attention=[...ongoing,...raw.tasks].filter(t=>t.attention?.length);
      const blocked=ongoing.filter(t=>t.state==='blocked').length;
      add(a,'p','今天已交付 '+delivered+' 项用户任务，另有 '+ongoing.length+' 项未完成'+(blocked?'，其中 '+blocked+' 项受阻':'')+'。');
      if(board){
        btn(a,'查看今日简报 →',()=>{board.reset(raw.prefs22.values);tab='动态';dirty=true;render()},'blue');
        board.usage(raw,a);
      }
      if(planner&&attention.length){
        const needs=section(left,'需要关注',attention.length,'gold');
        for(const t of attention.slice(0,5)){
          const line=btn(needs,'',()=>{
            planner.focusTask(t);tab='任务';render();
          },'item');
          add(line,'small',t.attention.join(' · '),'gold');
          cut(line,t.decision||t.title||t.brief);
          line.title=t.decision||t.note||t.result||t.brief||t.title;
        }
        if(attention.length>5)btn(needs,'查看全部 '+attention.length+' 项',()=>{planner.focusTask();tab='任务';render()});
      }
    }
    if(!enabled(current())){
      const a=section(left,'最近会话');
      for(const n of [...model.nodes].sort((a,b)=>raw.directory[b.id].updatedAt-raw.directory[a.id].updatedAt).slice(0,15))item(a,n,'↗');
      add(right,'p','团队模式已关闭。开启后可以查看团队架构和协作动态。','muted');return;
    }
    const full=tab==='任务';
    const a=section(left,full?'用户任务':tab==='概览'?'项目汇报':'项目动态');
    if(tab==='概览'){
      btn(a.querySelector('h2'),'登记任务',()=>workForm(null),'filters muted outline');
      if(!reports.length)add(a,'p','暂无项目汇报。负责会话完成用户任务后，交付结果会显示在这里。','empty');
      for(const t of reports)workEntry(a,t);
    }else if(full){
      btn(a.querySelector('h2'),'登记任务',()=>workForm(null),'filters muted outline');
      for(const t of [...ongoing,...work.filter(t=>!ongoing.includes(t))])workEntry(a,t,true);
      if(!work.length)add(a,'p','暂无用户任务','empty');
      add(a,'h2','会话派工');
      for(const t of raw.tasks){
        const b=btn(a,'',()=>open(t.worker),'event');
        add(b,'time',({assigned:'已派发',working:'执行中',rework:'返工',review:'待验收',blocked:'受阻',accepted:'已验收'})[t.state]);
        const d=add(b,'div','','story');add(d,'h3',byId.get(t.worker).title);add(d,'p',t.brief);if(t.result)add(d,'p',t.result);
      }
      if(!raw.tasks.length)add(a,'p','暂无派发任务','muted');
    }else{
      const filters=add(a.querySelector('h2'),'div','','row filters');
      for(const t of ['全部','交付','阻碍'])btn(filters,t,()=>{filter=t;render()},filter===t?'active':'');
      const events=raw.events.filter(e=>filter==='全部'||(filter==='交付'?e.kind==='result':e.kind==='blocker'));
      if(!events.length)add(a,'p','暂无匹配的协作记录','muted');
      for(const e of events.slice(0,tab==='概览'?12:150)){
        const b=btn(a,'',()=>open(e.source),'event');
        add(b,'time',stamp(new Date(e.created*1000)));
        const d=add(b,'div','','story'),head=add(d,'div','','row headline');
        const tone=({result:'blue',blocker:'gold',accept:'green',task:'lilac'})[e.kind]||'muted';
        b.dataset.kind=e.kind;
        glyph(head,({result:'file',task:'send',accept:'check',blocker:'notice'})[e.kind]||'pulse',tone);
        const who=add(head,'h3',byId.get(e.source).title,'cut');who.title=who.textContent;
        add(head,'small',eventLabel[e.kind],tone);
        const target=add(head,'small','→ '+byId.get(e.target).title,'cut target');target.title=target.textContent;
        const t=raw.tasks.find(t=>t.id===e.task);
        if(t&&e.kind==='task')add(d,'p',t.brief);
        if(t&&t.revision===e.revision&&e.kind==='result'&&t.state==='review')add(d,'p',t.result);
      }
    }
    for(const [name,list,c,icon] of [['待验收',model.review,'gold','→'],['正在工作',model.working,'blue','◌'],['可归档',model.archivable,'green','✓']]){
      const s=section(right,name,list.length,c);
      for(const n of list){
        if(n.worker){
          const t=raw.tasks.find(x=>x.id===n.id);
          const b=btn(s,'',()=>open(n.owner),'item');
          glyph(b,'file','muted');const who=byId.get(n.worker).title;cut(b,t.brief.startsWith(who)?t.brief:who+' · '+t.brief);glyph(b,'arrow','muted').classList.add('end');b.title=t.result;
        }else item(s,n,icon,name==='可归档'?archive:null);
      }
      if(!list.length)add(s,'small','暂无');
    }
  }
  function render(){
    if(tab!=='任务')planner?.leave();
    header();main.className=tab==='团队'?'team':'';main.replaceChildren();
    if(!model)return;
    if(planner&&tab==='任务'&&enabled(current())&&raw.prefs22?.values.assistant!==false)planner.render();
    else if(tab==='团队')team();
    else if(tab==='用量'&&hasUsage)usage21({main,add,btn,model,raw,view:usageView,render});
    else if(tab==='用量')add(main,'p','暂未接入可靠的项目用量与 API 计价数据。','stats muted');
    else if(board&&tab==='动态')board.feed(raw,model,byId);
    else if(board&&tab==='设置')board.settings(raw,model);
    else if(tab==='设置'){
      add(main,'p','团队模式按项目保存。关闭将隐藏团队视图和侧栏角色，保留原有会话、汇报关系和画布。','stats');
      add(main,'p','使用右上角的团队模式开关切换。','stats muted');
    }else overview();
  }
  let stage,world,hidden,edges=[],historyAction=null;
  function edit(fn){
    const before=structuredClone(view);
    fn();undo.push({before,after:structuredClone(view)});if(undo.length>50)undo.shift();
    redo=[];save();paint();
  }
  function history(forward){
    if(waiting||gesture)return;
    const from=forward?redo:undo,to=forward?undo:redo,last=from.at(-1);
    if(!last)return;
    if(last.batch){
      historyAction={forward,last};
      if(forward)request('move',last.id,{old:last.old,parent:last.parent});
      else request('undo',last.id,{batch:last.batch});
      return;
    }
    from.pop();to.push(last);
    Object.assign(view,structuredClone(forward?last.after:last.before),{enabled:view.enabled});
    save();paint();
  }
  function move(child,parent){
    const old=byId.get(child)?.parentId;
    if(child===parent||old===parent||!old&&raw.directory[child].parentThreadId)return toast('请选择不同且有效的上级');
    for(let p=parent;p;p=byId.get(p)?.parentId)if(p===child)return toast('不能形成循环汇报关系');
    ask('修改直属汇报对象',[[byId.get(child).title+' → '+byId.get(parent).title+'。将同步调整侧栏会话树。',null,null]],'改挂',()=>{
      historyAction={last:{id:child,parent,old}};
      request('move',child,{parent,old});
    });
  }
  function team(){
    const tools=add(main,'div','','tools');
    const modes=add(tools,'div','','row modes');
    for(const [name,icon] of [['选择','select'],['平移','hand'],['框选','box']]){
      const b=btn(modes,'',()=>{tool=name;render()},tool===name?'active':'');
      b.setAttribute('aria-label',name);b.title=name;glyph(b,icon);
    }
    btn(tools,'＋ 会话',()=>{
      const n=byId.get([...selection][0]);
      if(!n||selection.size!==1)return toast('先选中一个父会话');
      const api=window.__p95;
      if(api?.openChild19){close();api.openChild19(n.id)}else toast('会话工具尚未加载')
    });
    btn(tools,'＋ 分组',()=>group());
    space(tools);
    const auto=btn(tools,'自动布局',()=>edit(()=>{view.xy={};hidden=settle(model.nodes,view);
      for(const g of view.groups){
        const b=bounds(g.ids);
        if(b)Object.assign(g,{x:b.x-18,y:b.y-30,w:b.w+36,h:b.h+48});
      }
      fit()}));
    glyph(auto,'layout');
    btn(tools,'↶',()=>history(false)).title='撤销';
    btn(tools,'↷',()=>history(true)).title='重做';
    stage=add(main,'div','','canvas');world=add(stage,'div','','world');
    const zoom=add(stage,'div','','float row');
    btn(zoom,'−',()=>scale(.85));btn(zoom,'100%',()=>{view.z=1;save();paint()}).id='scale';
    btn(zoom,'＋',()=>scale(1/.85));btn(zoom,'适应',()=>{fit();save();paint()});
    stage.onwheel=e=>{e.preventDefault();scale(e.deltaY>0?.9:1/.9,e) };
    stage.onpointerdown=start;
    stage.onpointermove=drag;
    stage.onpointerup=finish;
    stage.onpointercancel=()=>{if(gesture){view=gesture.before;gesture.box?.remove();gesture=null;paint()}};
    if(!Object.keys(view.xy).length){hidden=settle(model.nodes,view);fit();save()}
    paint();
  }
  function transform(){
    stage.dataset.detail=view.z<.6?'small':view.z>1.3?'large':'regular';
    world.style.transform='translate('+view.x+'px,'+view.y+'px) scale('+view.z+')';
    $('#scale').textContent=Math.round(view.z*100)+'%';
  }
  function point(e){
    const b=stage.getBoundingClientRect(),z=stage.currentCSSZoom||1;
    return e?{x:(e.clientX-b.left)/z,y:(e.clientY-b.top)/z}:{x:stage.clientWidth/2,y:stage.clientHeight/2};
  }
  function local(p){return {x:(p.x-view.x)/view.z,y:(p.y-view.y)/view.z}}
  function scale(f,e){
    const p=point(e),l=local(p);view.z=Math.max(.15,Math.min(2,view.z*f));
    view.x=p.x-l.x*view.z;view.y=p.y-l.y*view.z;save();transform();
  }
  function bounds(ids){
    const points=ids.map(i=>view.xy[i]).filter(Boolean);
    if(!points.length)return;
    const x=Math.min(...points.map(p=>p.x)),y=Math.min(...points.map(p=>p.y));
    return {x,y,w:Math.max(...points.map(p=>p.x))+212-x,h:Math.max(...points.map(p=>p.y))+48-y};
  }
  function fit(){
    const b=bounds(model.nodes.filter(n=>!hidden?.has(n.id)).map(n=>n.id));if(!b)return;
    view.z=Math.max(.15,Math.min(1.25,(stage.clientWidth-80)/b.w,(stage.clientHeight-110)/b.h));
    view.x=stage.clientWidth/2-(b.x+b.w/2)*view.z;view.y=stage.clientHeight/2-(b.y+b.h/2)*view.z-8;
  }
  function group(g){
    const ids=[...selection],b=bounds(ids);
    if(!g&&!b)return toast('选中或框选会话后再创建分组');
    const colors=[['#8494ac','灰蓝'],['#ae95d9','柔紫'],['#c49369','杏橙'],['#71af9b','青绿']];
    ask(g?'编辑分组':'新建语义分组',[['名称',g?.label||'新分组'],['颜色',g?.color||colors[0][0],colors]],'保存',(label,color)=>edit(()=>{
      if(g)Object.assign(g,{label,color});
      else view.groups.push({label,color,x:b.x-18,y:b.y-30,w:b.w+36,h:b.h+48,ids});
    }));
  }
  function positionAt(el,p){el.style.left=p.x+'px';el.style.top=p.y+'px'}
  function line(svg,d,color){
    const path=document.createElementNS(svg.namespaceURI,'path');
    path.setAttribute('d',d);path.setAttribute('fill','none');path.setAttribute('stroke',color);
    path.setAttribute('stroke-width',color==='var(--accent)'?'1.6':'1');svg.append(path);
  }
  function paint(){
    if(!id||tab!=='团队'||!stage?.isConnected)return;
    const previous=Object.keys(view.xy).length;
    hidden=settle(model.nodes,view);
    if(previous!==Object.keys(view.xy).length&&!gesture)save();
    stage.querySelector('.actions')?.remove();
    world.replaceChildren();transform();
    const active=new Set();
    for(const id of selection)for(let p=id;p;p=byId.get(p)?.parentId)active.add(p);
    view.groups.forEach((g,i)=>{
      if(g.closed)g.ids.forEach(k=>hidden.add(k));
      const f=add(world,'div','','frame');positionAt(f,g);f.style.color=g.color;
      f.style.width=(g.closed?212:g.w)+'px';f.style.height=(g.closed?24:g.h)+'px';
      const r=add(f,'div','','row');r.dataset.group=i;
      btn(r,g.closed?'▸':'▾',()=>edit(()=>g.closed=!g.closed));
      add(r,'span',g.label);
      btn(r,'…',()=>group(g)).title='编辑名称与颜色';
      btn(r,'×',()=>edit(()=>view.groups.splice(i,1))).title='移除虚框，保留会话';
      if(!g.closed)add(f,'span','','size').dataset.size=i;
    });
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('width','1');svg.setAttribute('height','1');world.append(svg);
    const kids=new Map();
    for(const n of model.nodes)if(n.parentId){
      if(!kids.has(n.parentId))kids.set(n.parentId,[]);
      kids.get(n.parentId).push(n.id);
    }
    const routes=[];
    const spines=new Map();
    for(const [parent,children] of kids){
      const leaves=children.filter(i=>!kids.has(i)&&!hidden.has(i));
      if(leaves.length>3){
        const xs=leaves.map(i=>view.xy[i].x).sort((a,b)=>a-b);
        spines.set(parent,(xs[0]+xs.at(-1)+212)/2);
      }
    }
    for(const n of model.nodes){
      const k=n.id,p=view.xy[k];if(hidden.has(k))continue;
      const parent=view.xy[n.parentId];
      if(parent&&!hidden.has(n.parentId)){
        const x=parent.x+106,y=parent.y+48,cx=p.x+106,cy=p.y;
        const spine=spines.get(n.parentId);
        const fish=spine!==undefined&&!kids.has(k)&&Math.abs(cx-spine)>=106;
        const d=fish?'M'+x+' '+y+' V'+(y+25)+' H'+spine+' V'+(cy+24)+' H'+(cx<spine?p.x+212:p.x):
          'M'+x+' '+y+' V'+(y+25)+' H'+cx+' V'+cy;
        routes.push([d,active.has(k)]);
      }
      const el=add(world,'div','','node'+(selection.has(k)?' sel':''));el.dataset.id=k;positionAt(el,p);
      el.ondblclick=()=>open(k);
      add(el,'span','','port').title='拖到上级会话以调整汇报关系';
      if(kids.has(k))btn(el,view.folded.includes(k)?'▸':'▾',()=>edit(()=>{
        view.folded=view.folded.includes(k)?view.folded.filter(i=>i!==k):[...view.folded,k];
      }));
      el.dataset.role=n.role;
      glyph(el,n.role,'symbol');
      const title=cut(el,n.title);
      const status=n.suspended?'已完成':stateLabel[n.status]||'';
      const badge=add(el,'small',status,'state');
      badge.dataset.state=n.suspended?'done':n.status;
      if(kids.has(k))title.title=n.title+' · '+kids.get(k).length+' 个直属会话';
      const owned=raw.userTasks?.filter(t=>t.owner===k&&['active','blocked'].includes(t.state))||[];
      const task=raw.tasks.find(t=>t.worker===k&&t.state!=='accepted');
      if(owned.length){
        badge.textContent=owned.some(t=>t.state==='blocked')?'受阻':'任务中'+(owned.length>1?' '+owned.length:'');
        badge.dataset.state=owned.some(t=>t.state==='blocked')?'approval':'busy';
      }
      el.title=n.title+' · '+status+' · '+k.slice(-6);
      for(const t of owned)el.title+='\n'+t.title;
      if(task)el.title+='\n'+task.brief+'\n'+task.result;
      if(task)add(el,'small',task.brief,'detail cut');
      if(selection.size===1&&selection.has(k)){
        const strip=add(toolsForSelection(),'strong',n.title,'cut');strip.style.maxWidth='155px';
        btn(strip.parentNode,'发消息',()=>message(n));btn(strip.parentNode,'归档',()=>archive(n));
        btn(strip.parentNode,'进入会话',()=>open(k));
      }
    }
    for(const [d,on] of routes.sort((a,b)=>a[1]-b[1]))line(svg,d,on?'var(--accent)':'var(--wire)');
    if(gesture?.kind==='link'){
      const p=view.xy[gesture.id],q=gesture.to;
      line(svg,'M'+(p.x+106)+' '+p.y+' L'+q.x+' '+q.y,'var(--accent)');
    }
    if(!model.nodes.length)add(world,'p','暂无会话','muted');
    function toolsForSelection(){
      return add(stage,'div','','row actions');
    }
  }
  let lastClick={};
  function start(e){
    if(e.target.closest('button,.float,.actions')||waiting||e.button>1)return;
    const node=e.target.closest('.node'),g=e.target.closest('[data-group],[data-size]');
    const k=node?.dataset.id,pt=point(e),at=local(pt);
    let kind=e.button===1||tool==='平移'?'pan':g?g.dataset.size!=null?'size':'group':e.target.closest('.port')?'link':k?'node':tool==='框选'||e.shiftKey?'box':'pan';
    if(kind==='node'){
      if(!e.ctrlKey&&!e.shiftKey&&lastClick.id===k&&e.timeStamp-lastClick.at<340){
        lastClick={};return open(k);
      }
      lastClick=e.ctrlKey||e.shiftKey?{}:{id:k,at:e.timeStamp};
      if(e.ctrlKey||e.shiftKey){if(selection.has(k))selection.delete(k);else selection.add(k)}
      else if(!selection.has(k))selection=new Set([k]);
    }else if(kind==='pan'||kind==='box')selection.clear();
    gesture={kind,pt,at,to:at,group:g?.dataset.group??g?.dataset.size,id:k,before:structuredClone(view)};
    if(kind==='box')gesture.box=add(stage,'div','','pick');
    stage.setPointerCapture(e.pointerId);paint();
  }
  function drag(e){
    if(!gesture)return;
    const {kind,pt,group,before,box}=gesture,q=point(e);
    const dx=(q.x-pt.x)/view.z,dy=(q.y-pt.y)/view.z;
    if(Math.abs(dx)+Math.abs(dy)>3)lastClick={};
    if(kind==='pan'){
      view.x=before.x+q.x-pt.x;view.y=before.y+q.y-pt.y;transform();return;
    }
    if(kind==='box'){
      positionAt(box,{x:Math.min(q.x,pt.x),y:Math.min(q.y,pt.y)});
      box.style.width=Math.abs(q.x-pt.x)+'px';box.style.height=Math.abs(q.y-pt.y)+'px';
      const b=box.getBoundingClientRect();selection.clear();
      for(const el of world.querySelectorAll('.node')){
        const r=el.getBoundingClientRect();
        if(r.right>b.left&&r.left<b.right&&r.bottom>b.top&&r.top<b.bottom)selection.add(el.dataset.id);
      }
    }else if(kind==='link')gesture.to=local(q);
    else if(kind==='size'){
      view.groups[group].w=Math.max(180,before.groups[group].w+dx);
      view.groups[group].h=Math.max(60,before.groups[group].h+dy);
    }else{
      const shift=(p,b)=>{p.x=b.x+dx;p.y=b.y+dy};
      if(kind==='group')shift(view.groups[group],before.groups[group]);
      for(const i of kind==='group'?view.groups[group].ids:selection)if(view.xy[i])shift(view.xy[i],before.xy[i]);
    }
    paint();
  }
  function finish(e){
    if(!gesture)return;
    const {kind,before,box,id:k}=gesture;gesture=null;box?.remove();
    if(kind==='link'){
      const dest=root.elementFromPoint(e.clientX,e.clientY)?.closest('.node')?.dataset.id;
      if(dest&&dest!==k)move(k,dest);
    }else if(kind==='pan')save();
    else if(kind==='box')tool='选择';
    else if(JSON.stringify(before)!==JSON.stringify(view)){
      if(kind==='node'||kind==='size')for(const g of view.groups)if(!g.closed)
        g.ids=model.nodes.filter(n=>{
          const p=view.xy[n.id];return p&&p.x+106>=g.x&&p.x+106<=g.x+g.w&&p.y+24>=g.y&&p.y+24<=g.y+g.h;
        }).map(n=>n.id);
      const after=view;view=before;edit(()=>{view=after});
    }
    if(kind==='box')render();else paint();
  }
  window.__projects19={
    expandMail:k=>board?.expandMail.has(k),
    noHover:k=>board?.noHover.has(k),
    disabled:k=>off.has(k),
    activeCount:k=>off.has(k)?0:counts[k]||0,
    disabledProjects:ps=>ps.filter(p=>!enabled(p)).map(p=>p.id),
    poll(){const request=req;req=null;const change=dirty;dirty=false;return {id,tab,day22:board?.day(),visit22:board?.visitId(tab),req:request,dirty:change,refs:planner?.refs()}},
    sync(d){
      if(board){preferences22=d.prefs22;board.sync(d)}
      planner?.hide(d.hidden20||[],!!board);
      const controls=document.querySelector('#p95-tools')?.shadowRoot;
      const version=controls?.querySelector('#open');
      if(version&&!controls.querySelector('#home19')){
        const home=btn(controls.querySelector('#bar'),'项目主页',()=>{
          if(waiting||!projects.length)return;
          const d=add(controls,'dialog');
          add(d,'h3','选择项目');
          for(const p of projects){
            const duplicate=projects.some(other=>other!==p&&p.name===other.name);
            const choice=btn(d,p.name+(duplicate?' · '+p.id.slice(-6):'')+'　'+p.members.length+' 个会话',()=>{d.close();show(p)});
            choice.style.cssText='display:block;width:100%;margin:6px 0;text-align:left';
          }
          btn(d,'取消',()=>d.close());
          d.onclose=()=>d.remove();d.showModal();
        });
        home.id='home19';
      }
      if(version?.textContent.startsWith('P17'))version.textContent=(board?'P22.6':hasUsage?'P21.3':planner?'P20':'P19')+'　＋ 新建会话';
      counts=d.counts||{};projects=d.projects;syncMode();
      if(d.reply){
        waiting=false;
        if(planner)planner.reply(d.reply);
        if(historyAction){
          const {last,forward}=historyAction;historyAction=null;
          if(!d.reply.error){
            if(forward===false){undo.pop();redo.push(last)}
            else{if(forward)redo.pop();else redo=[];last.batch=d.reply.batch_id;undo.push(last)}
          }
        }
        if(d.reply.error||d.reply.note)toast(d.reply.error||d.reply.note);
        else if(!d.reply.batch_id){close();return}
      }
      if(!id)return;
      if(!current()){close();return}
      if(!d.data||d.data.projectId!==id||gesture||dialog.open)return;
      if(board){
        if(enabled(current()))board.notify(d.data);
        if(tab==='设置'&&!d.reply&&raw?.prefs22&&signature&&JSON.stringify(raw.prefs22)===JSON.stringify(d.data.prefs22)&&root.activeElement?.matches('input,textarea,select')){
          return;
        }
      }
      const sig=JSON.stringify(d.data);
      if(sig===signature)return;
      signature=sig;raw=d.data;model=projectSnapshot(raw);byId=new Map(model.nodes.map(n=>[n.id,n]));
      selection=new Set([...selection].filter(i=>byId.has(i)));
      const y=main.scrollTop;render();main.scrollTop=y;
    }
  };
}

