import {leafLayout} from './model.mjs';

// Bottom-up subtree widths, then place branch columns and one band of leaves.
export function arrange(nodes,folded=[]){
  const children=new Map(nodes.map(n=>[n.id,[]])), roots=[], hidden=new Set(), fold=new Set(folded);
  const info=new Map(), pos={}, W=212, gap=36;
  for(const n of nodes){
    if(n.parentId&&(hidden.has(n.parentId)||fold.has(n.parentId))){hidden.add(n.id);continue}
    (children.get(n.parentId)||roots).push(n.id);
  }
  for(const {id} of [...nodes].reverse()){
    if(hidden.has(id))continue;
    const kids=children.get(id), branches=kids.filter(k=>children.get(k).length);
    const leaves=leafLayout(kids.filter(k=>!children.get(k).length));
    const band=leaves.length?Math.max(...leaves.map(c=>Math.abs(c.x+c.width/2)))*2+W:0;
    const width=branches.reduce((v,k)=>v+info.get(k).width+gap,band?band+gap:0)-gap;
    info.set(id,{width:Math.max(W,width),branches,band,leaves});
  }
  const todo=[];
  let x=30,y=42,bottom=0;
  for(const k of roots){
    const {width}=info.get(k);
    if(x>30&&x+width>1300){y=bottom+70;x=30}
    todo.push([k,x,y]);x+=width+gap;
    while(todo.length){
      const [id,left,top]=todo.pop(), {width,branches,band,leaves}=info.get(id);
      pos[id]={x:left+(width-W)/2,y:top};bottom=Math.max(bottom,top+48);
      let col=left;
      for(const b of branches){
        todo.push([b,col,top+108]);col+=info.get(b).width+gap;
      }
      for(const c of leaves){
        pos[c.id]={x:col+band/2+c.x,y:top+108+c.y};
        bottom=Math.max(bottom,top+156+c.y);
      }
    }
  }
  return {pos,hidden};
}

export function settle(nodes,view){
  const {pos,hidden}=arrange(nodes,view.folded);
  const placed=Object.entries(view.xy).filter(([k])=>pos[k]).map(([,p])=>p);
  for(const [id,p] of Object.entries(pos)){
    if(view.xy[id])continue;
    while(placed.some(q=>Math.abs(q.x-p.x)<220&&Math.abs(q.y-p.y)<56))p.y+=64;
    view.xy[id]=p;placed.push(p);
  }
  return hidden;
}
