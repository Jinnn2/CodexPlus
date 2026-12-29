// Attach only to a single list of mounted local threads. No Host SDK, React internals or rewritten links.
import {projectTree,navigate} from '../sidebar-tree.mjs';

const prefix='data-app-action-sidebar-thread-';
const attr=k=>prefix+k;
const pattern=/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
export function identify(row,includePinned=false){
  if(row.getAttribute(attr('host-id'))!=='local'||row.getAttribute(attr('kind'))!=='local')return null;
  const key=row.getAttribute(attr('id'))||'';
  const id=key.replace(/^local:/,'');
  const direct=row.getAttribute('data-sidebar-archive-thread-id');
  if(!pattern.test(id)||(direct!==null&&direct!==id))return null;
  if(includePinned!==true&&row.getAttribute(attr('pinned'))==='true')return null;
  return id;
}
export function enhance(list,edges,{collapsed=new Set(),onChange=()=>{},allowFooter=false}={}){
  const doc=list.ownerDocument;
  const css=doc.createElement('style');
  css.textContent=`
  [data-p9-row]{order:var(--p9-order);position:relative;padding-inline-start:calc(22px + var(--p9-depth)*21px)}
  [data-p9-hidden]{display:none!important}
  [data-p9-row]>.p9-toggle{position:absolute;inset-inline-start:calc(var(--p9-depth)*21px);top:50%;transform:translateY(-50%);border:0;background:none;border-radius:6px;color:inherit;cursor:pointer;padding:0;width:22px;height:24px;display:grid;place-items:center}
  [data-p9-row]>.p9-toggle:hover{background:color-mix(in srgb,currentColor 10%,transparent)}
  .p9-toggle:before{content:'';display:block;width:6px;height:6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(-45deg)}
  .p9-toggle[aria-expanded=true]:before{transform:rotate(45deg)}
  [data-p9-child]:before{content:'';position:absolute;inset-inline-start:calc(var(--p9-depth)*21px - 10px);top:-2px;height:51%;width:9px;border-inline-start:1px solid #8888;border-bottom:1px solid #8888;border-bottom-left-radius:6px;pointer-events:none}
  `;
  doc.head.append(css);
  let active=new Map(),order=[],detached=false;
  const lines=typeof connectTree17==='function'?connectTree17(list):null;
  function clean(item){
    const button=item.querySelector(':scope > .p9-toggle');
    if(button)button.remove();
    for(const name of ['row','hidden','child'])item.removeAttribute('data-p9-'+name);
    for(const name of ['--p9-order','--p9-depth'])item.style.removeProperty(name);
    if(item.getAttribute('style')==='')item.removeAttribute('style');
  }
  function refresh(){
    if(detached)return;
    obs.disconnect();
    try{
      const found=new Map(),layout=doc.defaultView.getComputedStyle(list);
      let valid=layout.display==='flex'&&layout.flexDirection==='column';
      for(const item of list.children){
        const rows=item.querySelectorAll('['+attr('row')+']');
        if(allowFooter && !rows.length && item===list.lastElementChild &&
            item.getAttribute('role')==='listitem' && !item.style.order)continue;
        const id=rows.length===1&&identify(rows[0]);
        if(!id||found.has(id)||item.getAttribute('role')!=='listitem'||item.style.order||
          ['absolute','fixed'].includes(doc.defaultView.getComputedStyle(item).position)){
          valid=false;break;
        }
        found.set(id,{id,item,element:rows[0],parentThreadId:edges.get(id)});
      }
      if(!valid||![...found.values()].some(r=>found.has(r.parentThreadId)))found.clear();
      for(const r of active.values())if(found.get(r.id)?.item!==r.item)clean(r.item);
      active=found;order=projectTree([...found.values()],{collapsed});
      const indexes=new Map(order.map((v,i)=>[v.row.id,{...v,i}]));
      for(const [id,{item,element}] of active){
        const v=indexes.get(id);
        item.setAttribute('data-p9-row',id);
        item.toggleAttribute('data-p9-hidden',!v);
        item.toggleAttribute('data-p9-child',!!v?.parentId);
        item.style.setProperty('--p9-order',String((v?.i??0)-(allowFooter?active.size:0)));
        item.style.setProperty('--p9-depth',String(v?.depth??0));
        let button=item.querySelector(':scope > .p9-toggle');
        if(v?.expanded===undefined){button?.remove();continue}
        if(!button){
          button=doc.createElement('button');button.type='button';button.className='p9-toggle';
          button.onclick=e=>{e.preventDefault();e.stopPropagation();toggle(id,!collapsed.has(id))};
          item.prepend(button);
        }
        button.setAttribute('aria-expanded',String(v.expanded));
        button.setAttribute('aria-label',(v.expanded?'收起 ':'展开 ')+(element.querySelector('[data-thread-title]')?.textContent||id));
      }
    }finally{lines?.update(order);obs.observe(list,{subtree:true,childList:true,characterData:true,attributes:true,
      attributeFilter:[attr('id'),attr('kind'),attr('host-id'),attr('pinned'),'data-sidebar-archive-thread-id']})}
  }
  function toggle(id,hide){
    if(hide)collapsed.add(id);else collapsed.delete(id);
    refresh();onChange([...collapsed]);
  }
  function keys(e){
    if(e.altKey||e.metaKey||e.ctrlKey||e.shiftKey||e.target.closest('input,textarea,[contenteditable=true]'))return;
    const id=e.target.closest('[data-p9-row]')?.dataset.p9Row;
    if(!id)return;
    const act=navigate(order,id,e.key);if(!act)return;
    e.preventDefault();e.stopPropagation();
    if(act.collapse)toggle(id,true);
    if(act.expand)toggle(id,false);
    if(act.focus)active.get(act.focus)?.element.focus();
  }
  const obs=new MutationObserver(refresh);
  list.addEventListener('keydown',keys,true);refresh();
  return {refresh,dispose(){
    detached=true;obs.disconnect();lines?.dispose();list.removeEventListener('keydown',keys,true);
    for(const {item} of active.values())clean(item);
    active.clear();css.remove();
  }};
}
