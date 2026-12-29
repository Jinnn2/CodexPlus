import {projectTree} from '../sidebar-tree.mjs';

// Membership comes from the host's resolved project IDs, never from names or
// the set of currently visible DOM rows. Return only the fields used by the UI.
export function projectSnapshot({projectId, members, directory, tasks=[], roles={}}) {
  if (!projectId || !Array.isArray(members)) throw new Error('Project scope required');
  const ids = new Set(members.filter(id => Object.hasOwn(directory,id) && !directory[id].archived));
  const rows = Array.from(ids, id => {
    const r=directory[id];
    return {id, title:r.title, parentThreadId:ids.has(r.parentThreadId)?r.parentThreadId:null};
  });
  const tree=projectTree(rows);
  const nodes=tree.map(({row,parentId,depth,expanded})=>{
    const s=directory[row.id];
    const role=roles[row.id];
    return {id:row.id,title:row.title,parentId,depth,
      role:role && role!=='auto'?role:expanded===undefined?'work':'plan',
      status:s.status??'unknown',background:s.background??0,suspended:!!s.suspended};
  });
  const review=[], pending=new Set();
  for(const t of tasks){
    if(t.state==='accepted')continue;
    for(const id of [t.owner,t.worker])if(ids.has(id))pending.add(id);
    if(t.state==='review'&&ids.has(t.owner)&&ids.has(t.worker)){
      review.push({id:t.id,owner:t.owner,worker:t.worker,revision:t.revision,updated:t.updated});
    }
  }
  const working=nodes.filter(n=>n.status==='busy'||n.status==='background'||n.background>0);
  const archivable=nodes.filter(n=>{
    const s=directory[n.id];
    return !s.pendingExternal && !tree.some(v=>v.parentId===n.id) && n.suspended && n.status==='idle' && s.background===0 && s.queued===false && !pending.has(n.id);
  });
  return {projectId,nodes,working,review,archivable};
}

// Local coordinates for one group of direct leaves. This is only called by
// initial layout or explicit re-layout. It never edits reporting relationships.
export function leafLayout(ids,{width=212,height=48,gap=16,spine=48}={}){
  const step=width+gap;
  return ids.map((id,i)=>{
    const paired=ids.length>3;
    const x=paired ? (i%2?spine/2:-spine/2-width) : (i-(ids.length-1)/2)*step-width/2;
    const y=(paired?Math.floor(i/2):0)*(height+gap);
    return {id,x,y,width,height};
  });
}
