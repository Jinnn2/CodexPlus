// P9.9. Only a trusted navigation to a visible local row requests a writer.
function mount99(data){
  window.__stop99?.();
  const api=window.__p95,root=document.querySelector('#p95-tools').shadowRoot;
  const get=s=>root.querySelector(s), bar=get('#bar');

  const live=new Set(data.nodes.map(r=>r[0])), managed=new Set(data.managed);
  const labels={busy:'忙碌',approval:'待审批',background:'后台',queued:'排队',unconfirmed:'待核对',idle:'空闲'};
  const statusText=s=>s?.suspended?'【已完成】'+(['approval','busy','background'].includes(s.status)?' · '+labels[s.status]:''):labels[s?.status];
  const buttons=new Map();
  const style=document.createElement('style');
  style.textContent=`
  [data-p99-state] [data-thread-title-trigger][data-p99-label]{
    display:flex;align-items:center;flex-wrap:nowrap;min-width:0;overflow:hidden}
  [data-p99-state] [data-thread-title-trigger][data-p99-label]::before{
    content:attr(data-p99-label);flex:0 0 auto;white-space:nowrap;line-height:16px;
    color:light-dark(#17659a,#72bbef);font-size:11px;pointer-events:none}
  [data-p99-state] [data-p99-label] [data-thread-title]{
    flex:1 1 0%;min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
  [data-p99-state=approval] [data-p99-label]::before{color:light-dark(#945100,#edaf66)}
  [data-p99-state=background] [data-p99-label]::before{color:light-dark(#087653,#50c99f)}
  [data-p99-state=completed] [data-p99-label]::before{color:light-dark(#17734d,#83cfac)}
  [data-p99-closed]{display:none!important}
  button.p99-note{display:block;background:transparent;border:0;color:inherit;opacity:.74;font:13px system-ui;
    text-align:start;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;cursor:pointer;padding:6px}
  button.p99-note:before{content:'›';margin-right:8px}
  button.p99-note[aria-expanded=true]:before{content:'⌄'}
  `;
  document.head.append(style);
  let attempt=null,states=data.states;
  const roles=data.roles17?installRoles17(data,api,root):null;
  function navigateTo(event){
    if(!event.isTrusted||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey)return;
    if(event.type==='keydown'&&event.key!=='Enter')return;
    const row=event.target.closest?.('[data-app-action-sidebar-thread-row]');
    if(!row||event.target.closest('button,input,textarea,[contenteditable=true]')?.parentNode?.closest('[data-app-action-sidebar-thread-row]'))return;
    const id=identify(row);
    attempt=live.has(id)&&!managed.has(id)?{id,until:Date.now()+12000}:null;
  }
  for(const type of ['click','keydown'])window.addEventListener(type,navigateTo,true);
  function note(r,anchor){
    const b=document.createElement('button');
    b.type='button';b.className='p99-note';
    function display(open){
      anchor.toggleAttribute('data-p99-closed',!open);
      b.setAttribute('aria-expanded',String(open));
    }
    b.onclick=()=>display(b.getAttribute('aria-expanded')!=='true');
    anchor.before(b);display(!!window.__projects19?.expandMail?.(r.thread));
    buttons.set(r.item||r.turn,{b,anchor});
  }
  const media=typeof mediaRetry157==="function"?mediaRetry157(api,()=>states):null;
  function render(){
    media?.render();
    const current=api.current();
    if(attempt&&Date.now()>attempt.until)attempt=null;
    if(attempt&&attempt.id===current&&!api.request&&!get('dialog').open){
      attempt=null;
      api.request={resume:current};
      get('#resume').disabled=true;
      get('#resume').textContent=data.nativeUI?'正在登记…':'正在恢复…';
    }
    const keep=new Set();
    for(const r of window.__mail98||[]){
      if(current!==r.thread||!pattern.test(r.turn))continue;
      const byItem=pattern.test(r.item||'');
      const group=document.querySelectorAll(byItem?'[data-history-message-id="'+r.item+'"]':'[data-turn-key="history-content:turn:'+r.turn+'"]');
      if(group.length!==1)continue;
      const bubbles=group[0].querySelectorAll('[data-user-message-bubble][data-user-message-has-prompt]');
      if(bubbles.length!==1)continue;
      const anchor=bubbles[0].closest('[data-history-message-id]');
      if(!anchor||anchor.querySelector('[data-message-image],[contenteditable=true],textarea'))continue;
      const key=anchor.closest('[data-turn-key]')?.dataset.turnKey;
      if(key!=='history-content:turn:'+r.turn && !(byItem&&key?.startsWith('history-content:tail:')))continue;
      const old=buttons.get(r.item||r.turn);
      if(old&&(old.anchor!==anchor||old.b.nextElementSibling!==anchor))continue;
      if(!old&&bubbles[0].getClientRects().length)note(r,anchor);
      const entry=buttons.get(r.item||r.turn);
      if(!entry)continue;
      const stage=({assigned:'已派发',working:'执行中',blocked:'受阻',review:'待验收',rework:'待返工',accepted:'已验收'})[r.taskState];
      const status=stage ? '任务 v'+r.taskVersion+' '+stage : ({accepted:'已回复',queued:'回复排队中',sending:'回复投递中',unknown:'回复待核对',blocked:'回复受阻'})[r.replyState];
      const label=r.automaticResume?'继续原任务':r.sourceTitle==='后台任务'?'后台任务已结束':'收到 '+r.sourceTitle+(r.isReply?' 会话的回复':' 会话的消息')+(status?' · '+status:'');
      if(entry.b.textContent!==label)entry.b.textContent=label;
      keep.add(r.item||r.turn);
    }
    for(const [key,{b,anchor}] of buttons)if(!keep.has(key)){
      anchor.removeAttribute('data-p99-closed');b.remove();buttons.delete(key);
    }
    for(const r of document.querySelectorAll('[data-app-action-sidebar-thread-row]')){
      const s=states[identify(r,data.p12)],title=r.querySelector('[data-thread-title-trigger]');
      if(roles){roles.render(r,title,s);continue}
      const text=s&&(s.suspended||s.status!=='idle')?statusText(s)+(s.background?' · '+s.background:''):'';
      if(text&&title){r.dataset.p99State=s.suspended?'completed':s.status;title.dataset.p99Label=text}
      else{delete r.dataset.p99State;if(title)delete title.dataset.p99Label}
    }
    roles?.prune();
  }
  const menu=document.createElement('dialog');
  const toggle=document.createElement('button');
  toggle.textContent='会话树';bar.append(toggle);root.append(menu);
  const add=(tag,text,parent=menu)=>{
    const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;
  };
  const titles=new Map(data.nodes);
  const hierarchy=projectTree(data.tree);
  toggle.onclick=()=>{
    menu.replaceChildren();add('h3','会话关系');
    const items=add('div','');
    items.style.cssText='max-height:48vh;overflow:auto;margin-bottom:14px';
    for(const {row,depth} of hierarchy){
      const line=add('div','',items);
      line.style.cssText='padding:5px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis';
      line.style.paddingLeft=depth*16+'px';
      const s=states[row.id];
      const prefix=row.archived?'已归档':s?statusText(s):'未接管';
      const badge=add('small',prefix+'　',line);
      badge.dataset.statusFor=row.id;
      badge.style.opacity='.72';
      line.append(document.createTextNode(row.title));line.title=titles.get(row.id)||row.title;
    }
    const current=api.current();
    if(live.has(current)){
      add('p','当前会话 · '+titles.get(current));
      const parent=add('select','');
      parent.add(new Option('选择要挂接到的父会话',''));
      for(const [id,title] of data.nodes)if(id!==current)parent.add(new Option(title,id));
      const change=(op,id)=>{
        if(api.current()!==current||!id||api.request)return;
        api.request={link:op,child:current,parent:id};menu.close();
      };
      add('button','挂接').onclick=()=>change('attach',parent.value);
      if(data.manual[current])add('button','解除挂接').onclick=()=>change('detach',data.manual[current]);
    }
    add('button','关闭').onclick=()=>menu.close();
    menu.showModal();
  };
  window.__update99=(s,mail)=>{
    states=s;window.__mail98=mail;
    if(menu.open)for(const n of menu.querySelectorAll('[data-status-for]')){
      const status=s[n.dataset.statusFor];if(status)n.textContent=statusText(status)+'　';
    }
  };
  const timer=setInterval(render,400);render();
  window.__stop99=()=>{
    roles?.dispose();media?.stop();
    clearInterval(timer);style.remove();toggle.remove();menu.remove();
    for(const type of ['click','keydown'])window.removeEventListener(type,navigateTo,true);
    for(const {b,anchor} of buttons.values()){b.remove();anchor.removeAttribute('data-p99-closed')}
    delete window.__update99;
  };
}
