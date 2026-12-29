function installMoves169(data){
  const api=window.__p95, root=document.querySelector('#p95-tools').shadowRoot;
  const nodes=new Map(data.moveNodes.map(r=>[r.id,r]));
  const create=(parent,tag,text='')=>{
    const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;
  };
  const dialog=create(root,'dialog');dialog.id='move169';
  create(root,'style',`
    #move169{width:min(640px,86vw);max-height:80vh;overflow:auto}
    #move169 .rows{max-height:38vh;overflow:auto}
    #move169 label{display:flex;align-items:center;gap:8px;padding:6px;cursor:pointer}
    #move169 label:hover{background:#8882}
    #move169 input[type=checkbox]{width:16px;height:16px;margin:0;flex-shrink:0}
    #move169 .apply{background:#1968ce;color:white}
    #move169 .item{padding:7px;border-bottom:1px solid #8883;overflow-wrap:anywhere}
    #move169 button{margin:6px 4px 0 0}
  `);
  const label=id=>id?((nodes.get(id)?.title||'未知会话')+' · '+id.slice(-8)):'顶层';
  const button=(parent,title,fn)=>{
    const b=create(parent,'button',title);b.type='button';
    b.onclick=e=>{if(e.isTrusted&&!api.request)fn()};return b;
  };
  const show=title=>{
    dialog.replaceChildren();create(dialog,'h3',title);
    if(!dialog.open)dialog.showModal();
  };
  const submit=req=>{api.request={move169:req};dialog.close()};
  const cancel=()=>button(dialog,'取消',()=>dialog.close());
  const history=()=>{
    show('移动记录');
    const rows=create(dialog,'div');rows.className='rows';
    for(const b of data.moves){
      const line=create(rows,'div');line.className='item';
      const legacy=b.state!=='applied';
      create(line,'span',(b.kind==='undo'?'撤销 · ':'')+label(b.actor)+' · '+Object.keys(b.plan.before).length+' 个会话 · '+b.id.slice(-6)+' ');
      create(line,'span',' → '+label(b.plan.target)+' ');
      button(line,legacy?(b.kind==='undo'?'执行旧撤销':'执行旧清单'):'撤销此批',
        ()=>submit({op:legacy?'legacy':'undo',id:b.id,actor:b.actor}));
    }
    if(!data.moves.length)create(rows,'p','暂无可用批次');
    cancel();
  };
  api.moves169={open(id){
    const hit=nodes.get(id);if(!hit)return;
    show('批量移动会话');
    create(dialog,'p',hit.cwd+' · 只选子树根，后代自动跟随。');
    const list=[...nodes.values()].filter(n=>n.key===hit.key);
    const dest=create(dialog,'select');dest.setAttribute('aria-label','目标父会话');
    dest.add(new Option('选择目标父会话',''));
    for(const n of list)dest.add(new Option(label(n.id),n.id));
    const query=create(dialog,'input');query.placeholder='按名称或 ID 筛选';
    const rows=create(dialog,'div');rows.className='rows';
    const selected=new Set([id]);
    const render=()=>{
      rows.replaceChildren();
      for(const n of list){
        if(!label(n.id).toLowerCase().includes(query.value.toLowerCase())&&!n.id.includes(query.value))continue;
        const el=create(rows,'label'), box=create(el,'input');box.type='checkbox';box.value=n.id;
        box.disabled=n.id===dest.value;box.checked=selected.has(n.id);
        box.onchange=()=>{box.checked?selected.add(n.id):selected.delete(n.id);count()};
        create(el,'span',label(n.id)+'　← '+label(n.parent));
      }
      count();
    };
    cancel();button(dialog,'移动记录',history);
    const next=button(dialog,'移动',()=>submit({op:'move',actor:id,children:[...selected],parent:dest.value,
      expected:Object.fromEntries([...selected].map(i=>[i,nodes.get(i).parent]))}));
    next.className='apply';
    function count(){next.textContent='立即移动 · '+selected.size;next.disabled=!dest.value||!selected.size}
    query.oninput=render;dest.onchange=()=>{selected.delete(dest.value);render()};render();
  }};
  if(data.moves.some(b=>b.state!=='applied'))button(root.querySelector('#bar'),'旧移动清单',history);
}
