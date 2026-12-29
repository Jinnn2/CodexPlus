function makePlanner20({host,root,main,add,btn,glyph,dialog,toast,cut,request,open,workForm,data,refresh}){
  let active=null,previous=null,opening=false,list='用户任务',full=false,width=0,timer=null,clickTimer;
  let folded='',focusId=null;
  function focusTask(t){
    list='需要关注';focusId=t?.id;
    if(t)selected.set(t.id,t);
  }
  const expanded=new Set();
  const selected=new Map(),hidden=new Set(),reviews=new Map();
  const style=document.createElement('style');document.head.append(style);
  const selector=i=>'[data-app-action-sidebar-thread-id$="'+CSS.escape(i)+'"]';
  const visible=n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden';
  function current(){
    const markers=[...document.querySelectorAll('[data-above-composer-conversation-id]')];
    return markers.filter(n=>visible(n)||n.parentElement&&visible(n.parentElement)).at(-1)?.dataset.aboveComposerConversationId||
      document.querySelector('[data-app-action-sidebar-thread-active=true]')?.dataset.appActionSidebarThreadId?.replace(/^local:/,'');
  }
  function place(){
    if(!active)return;
    const rect=host.getBoundingClientRect(),zoom=host.currentCSSZoom||1;
    const compact=rect.width/zoom<630;
    const left=full?0:compact?Math.round(rect.width/zoom*.38):Math.max(220,Math.min(width||rect.width/zoom*.325,rect.width/zoom-340));
    host.style.setProperty('--left20',left+'px');
    const top=(main.getBoundingClientRect().top-rect.top)/zoom+56;
    style.textContent=Array.from(hidden,i=>selector(i)+'{display:none!important}').join('')+
      'main:has(.ProseMirror){padding-inline-start:'+left+'px!important;padding-top:'+top+'px!important;box-sizing:border-box;min-width:0}';
  }
  function placeDrafts(){
    const state=data().raw?.planner20;
    const right=main.querySelector('.side20');
    if(!right||!active||!state)return;
    const native=[...document.querySelectorAll('main .thread-scroll-container')].find(visible);
    const editor=[...(native||document).querySelectorAll('.ProseMirror')].find(visible);
    if(!editor)return;
    const footer=editor.closest('[class*="ComposerLayoutRoot-"]')||editor;
    const rect=right.getBoundingClientRect(),z=host.currentCSSZoom||1;
    const composer=footer.getBoundingClientRect();
    const bottom=Math.max(0,(rect.bottom-composer.top)/z+3);
    const tags=right.querySelector('.tags20');
    tags.style.bottom=bottom+'px';
    tags.style.left=Math.max(12,(composer.left-rect.left)/z)+'px';
    tags.style.width=Math.min(rect.width/z-24,composer.width/z)+'px';
    const old=right.querySelector('.drafts20');
    if(!state.drafts.length){old?.remove();return}
    const panel=old||add(right,'div','','drafts20');
    panel.hidden=folded===state.drafts.map(d=>d.id).join(',');
    panel.style.bottom=(bottom+tags.offsetHeight)+'px';
    if(!old)for(const d of state.drafts)review(panel,d);
  }
  function hide(ids,replace=false){
    if(replace&&[...hidden].some(i=>!ids.includes(i))){
      hidden.clear();
      if(!ids.length){if(active)place();else style.textContent='';return}
    }
    if(ids.every(i=>hidden.has(i)))return;
    for(const i of ids)hidden.add(i);
    if(active)place();
    else style.textContent=Array.from(hidden,i=>selector(i)+'{display:none!important}').join('');
  }
  const resize=new ResizeObserver(place);resize.observe(host);
  function leave(){
    clearTimeout(clickTimer);clearInterval(timer);reviews.clear();
    host.removeAttribute('data-split');opening=false;selected.clear();full=false;
    if(active&&current()===active&&previous&&previous!==active)document.querySelector(selector(previous))?.click();
    active=null;previous=null;
    style.textContent=Array.from(hidden,i=>selector(i)+'{display:none!important}').join('');
  }
  function refs(){
    if(!data().raw)return [];
    return [...selected.values()].map(t=>({id:t.id,title:t.title||t.brief,detail:(t.report||t.decision||t.note||t.result||'').slice(0,1800),members:t.members}));
  }
  function review(panel,draft){
    const {raw,model,byId}=data();
    const path=n=>{
      const names=[];
      for(let r=n;r;r=byId.get(r.parentId))names.unshift(r.title);
      return names.join(' / ')+' · '+n.id.slice(-8);
    };
    const options=model.nodes.filter(n=>raw.directory[n.id].managed);
    const fingerprint=JSON.stringify(options.map(n=>[n.id,path(n)]));
    const existing=reviews.get(draft.id);
    if(existing?.fingerprint===fingerprint){panel.append(existing.card);return}
    const card=add(panel,'div','','audit20');
    reviews.set(draft.id,{card,fingerprint});
    const heading=add(card,'div','','row auditHead20');
    add(heading,'strong','派发草稿 · '+draft.rows.length);
    add(heading,'small','未发送','gold');
    const fields=draft.rows.map(r=>{
      const row=add(card,'div','','dispatch20');
      const box=add(row,'input');box.type='checkbox';
      const summary=add(row,'div','','preview20');
      const who=add(summary,'strong'),desc=add(summary,'small'),message=add(summary,'p');
      const form=add(row,'div','','edit20');form.hidden=true;
      const recipient=add(form,'select');recipient.setAttribute('aria-label','收件会话');
      recipient.add(new Option('选择收件会话',''));
      for(const n of options)recipient.add(new Option(path(n),n.id));
      recipient.value=r.target;
      const kind=add(form,'select');kind.setAttribute('aria-label','派发类型');
      kind.add(new Option('新建用户任务','task'));kind.add(new Option('仅发送跟进消息','note'));kind.value=r.kind;
      const title=add(form,'input');title.value=r.title;title.maxLength=120;title.placeholder='任务标题';
      const body=add(form,'textarea');body.value=r.body;body.rows=4;body.maxLength=12000;body.setAttribute('aria-label','消息正文');
      const edit=btn(row,'',()=>{
        form.hidden=!form.hidden;summary.hidden=!form.hidden;
        edit.replaceChildren();glyph(edit,form.hidden?'pencil':'check');
        edit.setAttribute('aria-label',form.hidden?'编辑草稿':'完成编辑');
        if(!form.hidden)box.checked=false;
        update();count();
      },'editButton20');
      edit.setAttribute('aria-label','编辑草稿');glyph(edit,'pencil');
      function update(){
        const n=byId.get(recipient.value);
        who.textContent=n?.title||'目标不可用，请编辑';
        who.title=n?path(n):'';
        box.setAttribute('aria-label','审核 '+who.textContent);
        const duplicate=n&&options.some(x=>x.title===n.title&&x.id!==n.id);
        desc.textContent=(duplicate?who.title+' · ':'')+(kind.value==='task'?'任务':'跟进')+' · '+title.value.trim();
        message.textContent=body.value.trim();
        box.disabled=!form.hidden||!n||!title.value.trim()||!body.value.trim();
      }
      for(const el of [recipient,kind,title,body])el.oninput=()=>{box.checked=false;update();count()};
      box.onchange=count;update();
      return ()=>box.checked&&!box.disabled?{target:recipient.value,kind:kind.value,title:title.value.trim(),body:body.value.trim()}:null;
    });
    const foot=add(card,'footer');
    const cancel=btn(foot,'取消',()=>request('review20',null,{draft:draft.id,rows:[]}));
    cancel.title='取消整批，不发送任何内容';
    const send=btn(foot,'确认发送 0 条',()=>{
      const rows=fields.map(f=>f()).filter(Boolean);
      if(rows.length)request('review20',null,{draft:draft.id,rows});
    },'primary');
    function count(){
      const n=fields.filter(f=>f()).length;
      send.disabled=!n||!!card.querySelector('.edit20:not([hidden])');
      send.textContent='确认发送 '+n+' 条';
      send.title='仅发送已勾选的消息，其余草稿将取消';
    }
    count();
  }
  function render(){
    const {raw,byId}=data();
    const state=raw.planner20||{drafts:[],sent:[]};
    for(const k of reviews.keys())if(!state.drafts.some(d=>d.id===k))reviews.delete(k);
    main.className='planner20';
    const left=add(main,'div','','rail20'),right=add(main,'div','','side20');
    left.hidden=full;
    const work=new Map(raw.userTasks.map(t=>[t.id,t]));
    for(const id of selected.keys())if(work.has(id))selected.set(id,work.get(id));
    const delivery={queued:'排队中',sending:'投递中',accepted:'已送达',blocked:'投递受阻',unknown:'投递待核对'};
    function disclosure(parent,key,label){
      const id=JSON.stringify([raw.projectId,key]);
      const section=add(parent,'details');
      section.open=expanded.has(id);
      add(section,'summary',label);
      section.ontoggle=()=>{
        if(section.isConnected)section.open?expanded.add(id):expanded.delete(id);
      };
      return section;
    }
    function workState(m){
      if(!m.taskState)return '跟进消息';
      if(m.taskState==='active')return m.state==='accepted'?'待交付':'已登记';
      return {blocked:'任务受阻',completed:'已交付',cancelled:'已取消'}[m.taskState]||'待核对';
    }
    const focused=list==='需要关注';
    const attention=[...raw.userTasks,...raw.tasks].filter(t=>t.attention?.length);
    const all=focused?attention:list==='用户任务'?raw.userTasks:raw.tasks;
    const rows=all.filter(t=>!['completed','cancelled','accepted'].includes(t.state));
    const header=add(left,'div','','row');add(add(header,'h2',focused?'需要关注':'进行中'),'span',rows.length,'count');
    btn(header,'＋',()=>workForm(null)).title='登记用户任务';
    const tabs=add(left,'div','','row filters');
    for(const name of ['用户任务','内部派工','需要关注'])btn(tabs,name==='需要关注'?'关注 '+attention.length:name,()=>{list=name;main.replaceChildren();render()},list===name?'active':'');
    function card(parent,t){
      const user=work.has(t.id);
      const n=byId.get(user?t.owner:t.worker);
      const row=add(parent,'article','','task20');
      row.classList.toggle('chosen',selected.has(t.id));
      const body=btn(row,'',e=>{
        clearTimeout(clickTimer);
        if(e.detail===2&&n){leave();open(n.id);return}
        if(!e.ctrlKey&&!e.shiftKey){for(const k of selected.keys())if(k!==t.id)selected.delete(k)}
        if(selected.has(t.id))selected.delete(t.id);else selected.set(t.id,t);
        for(const el of left.querySelectorAll('[data-task]'))el.classList.toggle('chosen',selected.has(el.dataset.task));
        chips();refresh();
      });
      row.dataset.task=t.id;
      const title=t.title||t.brief;
      const line=add(body,'div','','row taskLine20');
      const label=add(line,'div','','taskLabel20');
      cut(label,title);body.title=title;
      cut(label,n?.title||t.author||'历史会话');
      const pending=user&&state.pendingDelivery?.[t.id];
      const status=pending?(delivery[pending]||'待核对'):({blocked:'受阻',review:'待验收',completed:'已交付',accepted:'已验收',cancelled:'已取消',rework:'返工'})[t.state]||'进行中';
      add(line,'small',status,'taskState20 '+(t.state==='blocked'||['unknown','blocked'].includes(pending)?'gold':rows.includes(t)?'blue':'muted'));
      if(rows.includes(t)){
        const flags=(t.attention||[]).filter(f=>f!==status);
        if(flags.length)add(body,'small',flags.join(' · '),'flag204 gold');
        if(t.decision)add(body,'div',t.decision,'decision204');
        if(t.due_at)add(body,'small','截止 '+new Date(t.due_at*1000).toLocaleString(),'flag204 muted');
        if(flags.includes('久未更新'))add(body,'small','上次更新 '+new Date(t.updated*1000).toLocaleString(),'flag204 muted');
      }
      const note=t.report||t.note||t.result||'';
      const progress=note.match(/(?:已验收|已完成|进度)\s*[：:]?\s*(\d+)\s*\/\s*(\d+)/);
      if(!t.report&&t.state!=='blocked'&&progress&&+progress[2]>0&&+progress[1]<=+progress[2]){
        add(body,'small',progress[0],'progressLabel20');
        const track=add(body,'span','','track20');
        add(track,'span').style.width=(100*progress[1]/progress[2])+'%';
      }else if(note){add(body,'p',note,'muted');body.title+='\n'+note}
      if(user&&rows.includes(t)&&n){
        const menu=add(row,'details');add(menu,'summary','···');
        btn(menu,'编辑',()=>workForm(t));
        btn(menu,'取消登记',()=>{
          if(confirm('仅取消任务登记，不终止执行。确定取消？'))request('work',n.id,{method:'task_cancel',args:{task_id:t.id}});
        });
      }
    }
    rows.forEach(t=>card(left,t));
    if(focusId){
      left.querySelector('[data-task="'+CSS.escape(focusId)+'"]')?.scrollIntoView({block:'nearest'});
      focusId=null;
    }
    if(!rows.length)add(left,'p',focused?'暂无需要关注的事项':'暂无进行中的任务','empty');
    const past=disclosure(left,'past-'+list,(all.some(t=>t.state==='cancelled')?'已结束':'已交付')+(all.length===rows.length?'':'  '+(all.length-rows.length)));
    past.hidden=focused;
    for(const t of all)if(!rows.includes(t))card(past,t);
    if(state.sent.length){
      const log=disclosure(left,'sent','派发记录 · 最近 '+state.sent.length+' 条');
      for(const m of state.sent){
        const task=work.get(m.id),node=byId.get(m.target);
        const name=node?.title||task?.author||'历史会话';
        const row=disclosure(log,'sent-'+m.id,'');
        row.className='delivery20';
        const head=row.querySelector('summary');
        cut(head,task?.title||m.title);
        const who=add(head,'small',name,'cut muted');who.title=name+' · '+m.target;
        const line=add(head,'div','','row');
        add(line,'small',delivery[m.state]||'投递待核对',['unknown','blocked'].includes(m.state)?'gold':'muted');
        add(line,'small',workState(m),m.taskState==='completed'?'green':m.taskState==='blocked'?'gold':'blue');
        add(row,'time',new Date(m.created*1000).toLocaleString(),'muted');
        if(task?.title&&task.title!==m.title)add(row,'p','原派发标题 · '+m.title,'muted');
        if(task?.report||task?.note)add(row,'p',task.report||task.note);
        if(task)btn(row,'引用到规划',()=>{
          selected.set(task.id,task);
          for(const el of left.querySelectorAll('[data-task]'))el.classList.toggle('chosen',selected.has(el.dataset.task));
          chips();refresh();
        });
        if(node)btn(row,'进入会话',()=>{leave();open(node.id)});
      }
    }
    const bar=add(right,'div','','row bar20');
    glyph(bar,'plan');add(bar,'strong','项目规划');
    if(state.drafts.length){
      const ids=state.drafts.map(d=>d.id).join(',');
      const toggle=btn(bar,'',()=>{
        folded=folded===ids?'':ids;
        label();placeDrafts();
      });
      function label(){toggle.textContent=folded===ids?'查看草稿':'收起草稿'}
      label();
    }
    const tags=add(right,'div','','row tags20');
    function chips(){
      tags.replaceChildren();
      for(const t of selected.values())btn(tags,(t.title||t.brief).slice(0,14)+' ×',()=>{
        selected.delete(t.id);left.querySelector('[data-task="'+CSS.escape(t.id)+'"]')?.classList.remove('chosen');chips();refresh();
      },'blue cut');
    }
    chips();
    btn(bar,'@ 引用',()=>{
      dialog.replaceChildren();add(dialog,'h2','引用项目资料');
      const search=add(dialog,'input');search.placeholder='搜索会话、任务、汇报或分组';
      const results=add(dialog,'div','','ref-list20');
      const items=[...model.nodes.map(n=>['会话',n]),...raw.userTasks.map(t=>[t.report?'汇报':'任务',t]),
        ...raw.tasks.map(t=>['派工',t]),...data().groups.map((g,i)=>['分组',{id:'group-'+i,title:g.label,members:g.ids.filter(k=>byId.has(k))}])];
      function find(){
        results.replaceChildren();
        for(const [type,item] of items){
          const text=type+' · '+(item.title||item.brief)+' · '+item.id.slice(-6);
          if(!text.toLowerCase().includes(search.value.trim().toLowerCase()))continue;
          btn(results,text,()=>{selected.set(item.id,item);dialog.close();chips();refresh()},'item');
        }
      }
      search.oninput=find;find();btn(dialog,'取消',()=>dialog.close());dialog.showModal();
    });

    const expand=btn(bar,'',()=>{full=!full;left.hidden=full;place();main.replaceChildren();render()});
    expand.title=full?'显示任务':'展开';expand.setAttribute('aria-label',expand.title);glyph(expand,'expand');
    const grip=add(main,'div','','grip20');
    grip.onpointerdown=e=>grip.setPointerCapture(e.pointerId);
    grip.onpointermove=e=>{if(grip.hasPointerCapture(e.pointerId)){width=(e.clientX-host.getBoundingClientRect().left)/(host.currentCSSZoom||1);place()}};
    if(!active){
      const info=add(right,'div','','intro20');
      add(info,'h2','项目规划');add(info,'p','默认由执行会话承担任务，按当前派发模式协调。','muted');
      btn(info,'打开规划对话',start,'primary');
      if(!opening)start();
    }else place();
  }
  function start(){
    if(opening)return;
    previous=current();opening=true;request('planner',null);
  }
  function reply(r){
    if(r.error){opening=false;return}
    if(!r.planner)return;
    const tid=r.planner;hide([tid]);
    let attempt=0;
    clearInterval(timer);
    timer=setInterval(()=>{
      const {id,tab}=data();
      if(!id||tab!=='任务'){leave();return}
      const row=document.querySelector(selector(tid));
      if(current()===tid&&document.querySelector('main .ProseMirror')){
        if(!active){
          active=tid;opening=false;host.dataset.split='';place();
          main.querySelector('.intro20')?.remove();
        }
        placeDrafts();return;
      }
      if(active){leave();toast('已返回普通会话');return}
      if(row&&attempt%25===0)row.click();
      if(++attempt>80){clearInterval(timer);opening=false;toast('原生规划区未就绪，请点打开规划对话重试')}
    },150);
  }
  function reference(items){
    selected.clear();for(const t of items)selected.set(t.id,t);
    list=items.some(t=>t.worker)?'内部派工':'用户任务';
  }
  return {leave,refs,render,reply,hide,focusTask,reference};
}