// One continuous stem per expanded parent. Use projected order, not DOM order:
// native rows can be sorted by recency, and CSS order inserts whole subtrees.
function connectTree17(list){
  let visible=[],tracked=new Set(),frame=0;
  function measure(){
    frame=0;
    // DOMRect is zoomed, CSS custom properties are in local CSS pixels.
    const arrows=new Map(), last=new Map(), rows=[];
    for(const {row,parentId} of visible){
      const n=row.item,box=n.getBoundingClientRect();
      if(!box.height)continue;
      const zoom=n.currentCSSZoom||1;
      const arrow=n.querySelector(':scope > .p9-toggle')?.getBoundingClientRect();
      if(arrow)arrows.set(row.id,arrow.top+arrow.height/2+9*zoom);
      if(parentId)last.set(parentId,row.id);
      const trigger=row.element.querySelector('[data-thread-title-trigger]');
      const offset=trigger?.getBoundingClientRect().left;
      const start=parseFloat(getComputedStyle(n).paddingInlineStart);
      const old=parseFloat(n.style.getPropertyValue('--p17-trim'))||0;
      const gap=(offset-box.left)/zoom-start+old;
      // Shrink only the unused project gutter, leaving the toggle hit area intact.
      const trim=Number.isFinite(gap)?Math.min(64,Math.max(0,Math.round(gap-4))):0;
      rows.push({n,box,zoom,parentId,id:row.id,trim});
    }
    for(const {n,box,zoom,parentId,id,trim} of rows){
      const start=arrows.get(parentId);
      n.toggleAttribute('data-p17-last',start!==undefined&&last.get(parentId)===id);
      if(start!==undefined)n.style.setProperty('--p17-stem',Math.max(0,(box.top-start)/zoom)+'px');
      else n.style.removeProperty('--p17-stem');
      n.style.setProperty('--p17-trim',trim+'px');
    }
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(measure)}
  const resize=new ResizeObserver(schedule);
  resize.observe(list);
  const viewport=list.ownerDocument.defaultView;
  viewport.addEventListener('resize',schedule);
  const theme=new MutationObserver(schedule);
  for(let el=list;el;el=el.parentElement)theme.observe(el,{attributes:true,attributeFilter:['style','class']});
  function update(order){
    visible=order;
    const next=new Set(order.map(v=>v.row.item));
    for(const n of tracked)if(!next.has(n)){
      resize.unobserve(n);
      n.removeAttribute('data-p17-last');
      n.style.removeProperty('--p17-trim');
      n.style.removeProperty('--p17-stem');
    }
    for(const n of next)if(!tracked.has(n))resize.observe(n);
    tracked=next;
    schedule();
  }
  return {update,dispose(){
    update([]);theme.disconnect();viewport.removeEventListener("resize",schedule);resize.disconnect();cancelAnimationFrame(frame);
  }};
}

// Visual metadata only. Keep React-owned text, native indicators and hit targets intact.
function installRoles17(data,api,root){
  const labels={auto:'自动',plan:'规划',work:'执行',review:'审查',none:'不标注'};
  const parents=new Map(data.edges), branches=new Set(parents.values());
  const titles=new Map(data.tree.filter(r=>!r.archived).map(r=>[r.id,r.title]));
  const levels=new Map(projectTree(data.nodes.map(([id])=>({id,parentThreadId:parents.get(id)})))
    .map(v=>[v.row.id,Math.min(4,v.depth+1)]));
  let overrides=data.roles17;
  function roleOf(id){
    return overrides[id]??(branches.has(id)?'plan':'work');
  }
  const style=document.createElement('style');
  const icons={
    plan:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M17 7l-3 7-7 3 3-7z M10 10l4 4',
    work:'M14 12 5 21a1.6 1.6 0 0 1-2-2l9-9 M7 6l3-3q4-1 7 2l4 4-4 4-4-4-2 1z',
    review:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6'
  };
  style.textContent=`
    /* The project row already reserves a native gutter. Use one gutter for both
       the native title and tree controls, including lists mounted after setup. */
    [role=listitem][data-p9-row]{
      --p17-step:12px;
      --p17-indent:calc(var(--p9-depth)*var(--p17-step));
      --p17-branch:calc(var(--p17-indent) - var(--p17-step) + 11px);
      --padding-row-cell-x:4px;
      padding-inline-start:var(--p17-indent)}
    [role=listitem][data-p9-child]{padding-inline-start:calc(var(--p17-indent) + 14px)}
    [role=listitem][data-p9-row]:has(> .p9-toggle){padding-inline-start:calc(var(--p17-indent) + 22px)}
    [role=listitem][data-p9-row] > .p9-toggle{inset-inline-start:var(--p17-indent);z-index:2}
    [data-p9-row] > :is([data-app-action-sidebar-thread-row],:has([data-app-action-sidebar-thread-row])){
      margin-inline-start:calc(-1 * var(--p17-trim,0px))!important}
    [data-p9-row] :not([data-app-action-sidebar-thread-row]):has([data-app-action-sidebar-thread-row]){
      padding-inline-start:0!important}
    [role=listitem][data-p9-child]::before{inset-inline-start:var(--p17-branch);width:7px;
      top:auto;bottom:50%;height:7px;border-color:#65666e}
    [data-app-action-sidebar-scroll] [role=listitem] [data-app-action-sidebar-thread-row][data-app-action-sidebar-thread-kind=local][data-app-action-sidebar-thread-host-id=local]:not([data-app-action-sidebar-thread-pinned=true]){
      --padding-row-cell-x:4px;padding-inline-start:4px!important}
    [data-p17-level="1"]{--p17:light-dark(#3865b4,#729fff)}
    [data-p17-level="2"]{--p17:light-dark(#8059af,#b19ade)}
    [data-p17-level="3"]{--p17:light-dark(#b66023,#e7a16b)}
    [data-p17-level="4"]{--p17:light-dark(#b04f43,#d98779)}
    [data-thread-title-trigger]:is([data-p17-role],[data-p17-status]){
      display:flex;align-items:center;flex-wrap:nowrap;min-width:0;gap:6px;white-space:nowrap}
    :is([data-p17-role],[data-p17-status]) [data-thread-title]{
      flex:1 1 0%;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    [data-p17-role]::before{content:"";pointer-events:none;flex:none;width:15px;height:15px;
      background:currentColor;opacity:.73;mask:center / contain no-repeat var(--p17-icon)}
    [data-p17-role=plan] [data-thread-title]{
      position:relative;padding-block:3px;box-sizing:border-box}
    [data-p17-role=plan] [data-thread-title]::after{
      content:"";position:absolute;inset-inline-start:0;bottom:0;pointer-events:none;
      width:min(100%,var(--p17-ink,0px));height:1.5px;background:var(--p17);border-radius:2px}
    [data-p17-leaf]{background:linear-gradient(var(--p17),var(--p17)) left center / 2px 15px no-repeat;
      padding-inline-start:8px}
    [data-p17-status]::after{content:attr(data-p17-status);flex:0 0 auto;order:99;pointer-events:none;
      margin-inline-start:auto;font:11px/16px system-ui;color:light-dark(#195d93,#75c4ef)}
    [data-p17-tone=attention]::after{color:light-dark(#945100,#edaf66)}
    [data-p17-tone=done]::after{color:light-dark(#17734d,#83cfac)}
    [data-p9-child]:is([data-p17-last],[data-p17-path])::after{
      content:"";position:absolute;pointer-events:none;inset-inline-start:var(--p17-branch);
      top:calc(0px - var(--p17-stem,0px));bottom:calc(50% + 6px);width:1px;background:#65666e}
    [data-p17-path][data-p9-child]::after{background:var(--path-color);z-index:1}
    [data-p17-path] [data-p17-role]::before{opacity:1}
    [data-p17-path] [data-p17-level]{--p17:color-mix(in srgb,var(--path-color) 75%,currentColor)}
    [data-p17-path][data-p9-child]::before{border-color:var(--path-color);box-shadow:-1px 1px 3px color-mix(in srgb,var(--path-color) 18%,transparent)}
    [data-p17-path] > .p9-toggle{color:var(--path-color)}
    [data-p17-path] [data-p17-role=plan] [data-thread-title]::after{height:2px}
    [data-p17-path] [data-p17-leaf]{background-size:3px 16px}
  `;
  for(const [key,path] of Object.entries(icons)){
    const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="'+path+'" stroke="black" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.65" fill="none"/></svg>';
    style.textContent+='[data-p17-role='+key+']{--p17-icon:url("data:image/svg+xml,'+encodeURIComponent(svg)+'")}';
  }
  document.head.append(style);
  const attrs=['role','level','leaf','status','tone'];
  function mark(t,k,v){
    const name='data-p17-'+k;
    if(t.getAttribute(name)!==v){
      if(v===null)t.removeAttribute(name);else t.setAttribute(name,v);
    }
  }
  // The native scrolling title clips text-decoration. Measure the actual text,
  // independent of its HTML wrappers, then paint inside the outer title box.
  const plans=new Set();
  function ink(t){
    const range=document.createRange();
    const walker=document.createTreeWalker(t,NodeFilter.SHOW_TEXT);
    let left=Infinity,right=-Infinity;
    for(let node=walker.nextNode();node;node=walker.nextNode()){
      range.selectNodeContents(node);
      for(const r of range.getClientRects())if(r.width){
        left=Math.min(left,r.left);right=Math.max(right,r.right);
      }
    }
    const width=Math.max(0,right-left)/(t.currentCSSZoom||1);
    t.style.setProperty('--p17-ink',Math.ceil(width)+'px');
  }
  const sizes=new ResizeObserver(entries=>{
    for(const {target} of entries)if(plans.has(target))ink(target);
  });
  const words=new MutationObserver(entries=>{
    for(const t of new Set(entries.map(e=>e.target.parentElement?.closest('[data-thread-title]')||
      e.target.closest?.('[data-thread-title]'))))if(plans.has(t))ink(t);
  });
  function prune(){
    let changed=false;
    for(const t of plans)if(!t.isConnected||!t.closest('[data-p17-role=plan]')){
      t.style.removeProperty('--p17-ink');plans.delete(t);sizes.unobserve(t);changed=true;
    }
    if(changed){
      words.disconnect();
      for(const t of plans)words.observe(t,{subtree:true,childList:true,characterData:true});
    }
  }
  function render(row,title,s){
    if(!title)return;
    const id=identify(row,true);
    const role=levels.has(id)&&!window.__projects19?.disabled(id)?roleOf(id):'none';
    const show=role!=='none'&&!title.querySelector('input,textarea,[contenteditable=true]');
    mark(title,'role',show?role:null);
    mark(title,'level',show?String(levels.get(id)):null);
    mark(title,'leaf',show&&role!=='plan'&&!branches.has(id)?'':null);
    const text=show&&role==='plan'&&title.querySelector('[data-thread-title]');
    if(text&&!plans.has(text)){
      plans.add(text);sizes.observe(text);words.observe(text,{subtree:true,childList:true,characterData:true});
    }
    const alert=({approval:'待审批',unconfirmed:'待核对'})[s?.status];
    const tokens=[];
    const active=window.__projects19?.activeCount?.(id);
    if(active)tokens.push(active===1?'任务中':'任务中 '+active);
    if(s?.suspended)tokens.push('✓');
    if(alert)tokens.push(alert);
    if(s?.background||s?.status==='background')tokens.push(s.background>1?'后台 '+s.background:'后台');
    if(s?.status==='queued'||s?.queued)tokens.push('排队');
    mark(title,'status',tokens.join(' · ')||null);
    mark(title,'tone',alert?'attention':s?.suspended?'done':null);
  }
  const path=new Set();
  function clear(){
    for(const n of path){delete n.dataset.p17Path;n.style.removeProperty('--path-color')}
    path.clear();
  }
  function highlight(el){
    const item=el?.closest?.('[data-p9-row]');
    clear();
    if(!item)return;
    const list=item.parentElement;
    let id=item.dataset.p9Row;
    while(id&&levels.has(id)){
      const n=list.querySelector(':scope > [data-p9-row="'+id+'"]');
      if(!n||path.has(n))break;
      const trigger=n.querySelector('[data-p17-level]');
      const color=trigger?getComputedStyle(trigger).getPropertyValue('--p17'):'#729fff';
      n.style.setProperty('--path-color',color);
      n.dataset.p17Path='';path.add(n);
      id=parents.get(id);
    }
  }
  function over(e){
    const key=e.target.closest?.('[data-p9-row]')?.querySelector('[data-app-action-sidebar-thread-id]')?.dataset.appActionSidebarThreadId;
    if(key&&window.__projects19?.noHover?.(key.replace(/^local:/,''))){clear();return}
    if(e.target.closest?.('[data-p9-row]')!==e.relatedTarget?.closest?.('[data-p9-row]'))highlight(e.target);
  }
  function out(e){
    if(path.size&&!e.relatedTarget?.closest?.('[data-p9-row]'))clear();
  }
  document.addEventListener('pointerover',over,true);
  document.addEventListener('pointerout',out,true);
  function picker(){
    const s=document.createElement('select');
    for(const [k,label] of Object.entries(labels))s.add(new Option(label,k));
    return s;
  }
  const create=document.createElement('label'),select=picker();
  select.id='role17';create.append('会话角色',select);
  root.querySelector('#title').parentElement.after(create);
  root.querySelector('#open').textContent='P17　＋ 新建会话';
  const dialog=document.createElement('dialog');
  dialog.id='roles17';root.append(dialog);
  function open(id){
    if(!titles.has(id)||api.request||dialog.open)return;
    dialog.innerHTML='<h3>设置会话角色</h3><p></p><label>角色</label><p>自动标注有子会话的节点为规划，叶节点为执行，独立会话按一级执行叶节点显示。仅影响显示。</p><details><summary>同时设置同级会话</summary><div style="max-height:28vh;overflow:auto"></div></details><footer style="margin-top:16px"><button>取消</button><button>保存</button></footer>';
    dialog.querySelector('p').textContent=titles.get(id)+' · '+id.slice(-8);
    const choice=picker();choice.value=overrides[id]||'auto';
    dialog.querySelector('label').append(choice);
    const peers=dialog.querySelector('details div');
    if(parents.has(id))for(const [i,parent] of parents){
      if(i===id||parent!==parents.get(id))continue;
      const label=document.createElement('label'),box=document.createElement('input');
      label.style.cssText='display:flex;align-items:center;gap:8px;padding:5px';
      box.type='checkbox';box.value=i;box.style.cssText='width:auto;margin:0';
      label.append(box,titles.get(i)+' · '+i.slice(-8));peers.append(label);
    }
    dialog.querySelector('details').hidden=!peers.childElementCount;
    const [cancel,save]=dialog.querySelectorAll('button');
    cancel.onclick=()=>dialog.close();
    save.onclick=e=>{
      if(!e.isTrusted||api.request)return;
      api.request={role17:choice.value,ids:[id,...Array.from(peers.querySelectorAll(':checked'),b=>b.value)]};
      dialog.close();
    };
    dialog.showModal();
  }
  api.roles17={open,saved(r){overrides=r;api.notice('已保存会话角色')}};
  return {render,prune,dispose(){
    sizes.disconnect();words.disconnect();
    for(const t of plans)t.style.removeProperty('--p17-ink');plans.clear();
    clear();document.removeEventListener('pointerover',over,true);
    document.removeEventListener('pointerout',out,true);
    for(const t of document.querySelectorAll('[data-p17-role],[data-p17-status]'))
      for(const k of attrs)mark(t,k,null);
    style.remove();create.remove();dialog.remove();delete api.roles17;
  }};
}
