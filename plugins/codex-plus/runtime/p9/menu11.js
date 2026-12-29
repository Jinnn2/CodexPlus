// Let Desktop build and dispatch its own menu. Extend only a trusted local row.
function installMenu11(nodes,managed,current,open) {
  const original=window.showNativeContextMenu;
  const ids=new Set(nodes.map(r=>r[0]));
  let target=null,alive=true;
  const child='codexplus11-child',message='codexplus11-message',move='codexplus169-move';
  const role='codexplus17-role';
  const movable=id=>!!window.__p95?.moves169&&managed.includes(id);
  let observer,timer;
  const stop=()=>{observer?.disconnect();clearTimeout(timer)};
  function extend(hit,existing){
    if(!alive||target!==hit||!hit.row.isConnected||identify(hit.row)!==hit.id)return;
    const menu=[...document.querySelectorAll('[role=menu]')].find(m=>
      !existing.has(m)&&m.getClientRects().length&&m.querySelector('[role=menuitem]'));
    if(!menu)return;
    stop();target=null;
    const sample=menu.querySelector('[role=menuitem]');
    const holder=sample.parentElement;
    const source=current();
    const group=document.createElement('div');
    group.dataset.p11Actions='';
    group.style.cssText='border-top:1px solid color-mix(in srgb,currentColor 14%,transparent);margin-top:4px;padding-top:4px';
    function add(label,send){
      const b=document.createElement('button');
      b.type='button';b.setAttribute('role','menuitem');b.textContent=label;
      b.style.cssText='font:inherit;color:inherit;display:flex;align-items:center;cursor:pointer;width:100%;padding:6px 10px;border-radius:5px;white-space:nowrap;text-align:left;background:transparent';
      b.onmouseenter=b.onfocus=()=>b.style.background='color-mix(in srgb,currentColor 10%,transparent)';
      b.onmouseleave=b.onblur=()=>b.style.background='transparent';
      b.onpointerdown=e=>e.stopPropagation();
      b.onclick=e=>{
        e.stopPropagation();
        if(!e.isTrusted||!alive||send&&source!==current())return;
        menu.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}));
        setTimeout(()=>{
          if(!alive)return;
          if(send===role)window.__p95.roles17.open(hit.id);
          else if(send===move)window.__p95.moves169.open(hit.id);
          else open(hit.id,send);
        },40);
      };
      group.append(b);
    }
    add('创建子会话',false);
    if(managed.includes(hit.id)&&managed.includes(source)&&source!==hit.id)add('发送会话消息',true);
    if(movable(hit.id))add('移动会话…',move);
    if(window.__p95?.roles17)add('设置会话角色…',role);
    holder.append(group);
  }
  function remember(e){
    stop();
    target=null;
    if(!e.isTrusted||e.shiftKey)return;
    const row=e.target.closest?.('[data-app-action-sidebar-thread-row]');
    const id=row&&identify(row);
    if(!ids.has(id))return;
    if(e.altKey){e.preventDefault();e.stopImmediatePropagation();open(id,false);return}
    const hit=target={id,row,at:performance.now()};
    const existing=new Set(document.querySelectorAll('[role=menu]'));
    observer=new MutationObserver(()=>extend(hit,existing));
    observer.observe(document.body,{childList:true,subtree:true});
    timer=setTimeout(stop,900);
  }
  async function menu(items,...rest){
    const hit=target;target=null;
    if(!hit||performance.now()-hit.at>800||!hit.row.isConnected||identify(hit.row)!==hit.id||
        !Array.isArray(items)||!items.length)return original.call(this,items,...rest);
    const source=current();
    const canSend=managed.includes(hit.id)&&managed.includes(source)&&source!==hit.id;
    const extra=[{type:'separator'},{id:child,label:'创建子会话'}];
    if(canSend)extra.push({id:message,label:'发送会话消息'});
    if(movable(hit.id))extra.push({id:move,label:'移动会话…'});
    if(window.__p95?.roles17)extra.push({id:role,label:'设置会话角色…'});
    const result=await original.call(this,[...items,...extra],...rest);
    if(result?.id===role&&alive&&window.__p95?.roles17){window.__p95.roles17.open(hit.id);return {}}
    if(result?.id===move&&alive&&movable(hit.id)){window.__p95.moves169.open(hit.id);return {}}
    if(result?.id!==child&&result?.id!==message)return result;
    if(alive&&(result.id===child||canSend&&current()===source))open(hit.id,result.id===message);
    return {};
  }
  window.addEventListener('contextmenu',remember,true);
  if(typeof original==='function')window.showNativeContextMenu=menu;
  return ()=>{
    alive=false;stop();
    document.querySelectorAll('[data-p11-actions]').forEach(el=>el.remove());
    window.removeEventListener('contextmenu',remember,true);
    if(window.showNativeContextMenu===menu)window.showNativeContextMenu=original;
  };
}
