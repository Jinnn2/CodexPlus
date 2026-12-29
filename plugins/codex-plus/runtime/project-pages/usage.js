function empty21(){
  return {input:0,cached:0,output:0,calls:0,priced:0,cost:0};
}
function merge21(a,r){
  for(const k of ['input','cached','output','calls'])a[k]+=r[k];
  a.cost+=r.cost??0;
  a.priced+=r.priced??(r.cost==null?0:r.calls);
}
function sum21(rows){
  const sum=empty21();
  for(const row of rows)merge21(sum,row);
  return sum;
}
function cost21(a,currency='USD'){
  const symbol=currency==='CNY'?'¥':'$';
  if(!a.priced&&a.calls)return '未计价';
  const value=a.cost>0&&a.cost<.01?'< '+symbol+'0.01':symbol+a.cost.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  return value+(a.priced<a.calls?' *':'');
}
function today21(data){
  if(!data||data.loading)return '统计中…';
  if(data.error||data.threads>0&&data.missing===data.threads)return '暂不可用';
  const day=sum21(data.rows.filter(r=>r.day===data.today));
  return (data.missing||data.issues?'部分 · ':'')+cost21(day,data.currency);
}
function breakdown21(nodes,data,from,to){
  const all=new Map(),models=new Map(),days=new Map(),total=empty21();
  for(const n of nodes)all.set(n.id,{...n,own:empty21(),branch:empty21(),children:[]});
  if(data.planner&&!all.has(data.planner))all.set(data.planner,{id:data.planner,title:'项目规划助手',own:empty21(),branch:empty21(),children:[]});
  for(const row of data.rows){
    if(row.day<from||row.day>to||!all.has(row.id))continue;
    if(!models.has(row.model))models.set(row.model,{...empty21(),source:row.source});
    if(!days.has(row.day))days.set(row.day,empty21());
    for(const sum of [total,days.get(row.day),models.get(row.model),all.get(row.id).own])merge21(sum,row);
  }
  const roots=[];
  for(const n of all.values()){
    const parent=all.get(n.parentId);
    (parent?parent.children:roots).push(n);
    const visited=new Set();
    for(let p=n;p&&!visited.has(p.id);p=all.get(p.parentId)){
      visited.add(p.id);merge21(p.branch,n.own);
    }
  }
  return {total,models,days,roots,all,active:[...all.values()].filter(n=>n.own.calls).length};
}
function usage21({main,add,btn,model,raw,view,render}){
  const data=raw.usage21;
  const box=add(main,'div','','usage21');
  if(!data||data.loading||data.error||(data.threads&&data.threads===data.missing)){
    add(box,'p',data?.loading?'正在本机索引用量，首次读取可能需要一些时间。':'暂时无法读取用量，稍后自动重试。','muted');return;
  }
  const money=a=>cost21(a,data.currency);
  const day=(iso,offset)=>new Date(Date.parse(iso+'T00:00:00Z')+offset*86400000).toISOString().slice(0,10);
  const period=view.period??7;
  const from=period?day(data.today,1-period):view.from,to=period?data.today:view.to;
  const top=add(box,'div','','uHead');
  add(top,'h2','项目用量');
  const tabs=add(top,'div','','modes');
  for(const [n,label] of [[1,'今日'],[7,'近 7 天'],[30,'近 30 天'],[0,'自定义']]){
    btn(tabs,label,()=>{if(!n){view.from=from;view.to=to}view.period=n;render()},n===period?'active':'');
  }
  if(!period){
    const dates=add(box,'div','','uDates');
    for(const [k,name] of [['from','起始日期'],['to','结束日期']]){
      const el=add(dates,'input');el.type='date';el.value=view[k];el.max=data.today;
      el.setAttribute('aria-label',name);
      el.onchange=()=>{
        const a=k==='from'?el.value:from,b=k==='to'?el.value:to;
        if(!a||!b||a>b||b>data.today||Date.parse(b)-Date.parse(a)>365*86400000){
          el.value=view[k];el.setCustomValidity('请选择不超过 366 天的有效日期范围');el.reportValidity();return;
        }
        view[k]=el.value;render();
      };
      el.oninput=()=>el.setCustomValidity('');
    }
  }
  const {total,models,days,roots,all,active}=breakdown21(model.nodes,data,from,to);
  const fmt=v=>v.toLocaleString('zh-CN');
  const metric=add(box,'div','','uMetrics');
  for(const [name,v] of [['等值 API 费用 · '+(data.currency||'USD'),money(total)],['总 Token',fmt(total.input+total.output)],['缓存命中率',total.input?(100*total.cached/total.input).toFixed(1)+'%':'—'],['活跃会话',active]]){
    const m=add(metric,'div');add(m,'small',name);add(m,'strong',v);
  }
  add(box,'p','未缓存输入 '+fmt(total.input-total.cached)+'　·　缓存读取 '+fmt(total.cached)+'　·　输出 '+fmt(total.output),'muted');
  const pane=add(box,'section','','uChart');
  const tools=add(pane,'div','','uHead');add(tools,'h2','每日趋势');
  const mode=add(tools,'div','','modes');
  for(const label of ['费用','Token'])btn(mode,label,()=>{view.tokens=label==='Token';render()},Boolean(view.tokens)===(label==='Token')?'active':'');
  const detail=add(pane,'p','','uDetail');
  const graph=add(pane,'div','','uGraph');
  const points=[];
  for(let date=from;date<=to;date=day(date,1)){
    const r=days.get(date)||empty21();
    points.push([date,r,view.tokens?r.input+r.output:r.cost]);
  }
  const peak=Math.max(...points.map(x=>x[2]),.000001);
  for(const [date,r,v] of points){
    const text=date+'　'+money(r)+'　·　'+fmt(r.input+r.output)+' Token';
    const bar=add(graph,'button');bar.title=text;bar.setAttribute('aria-label',text);
    bar.onmouseenter=bar.onfocus=bar.onclick=()=>{detail.textContent=text};
    if(date===to)bar.onfocus();
    add(bar,'span','',r.priced<r.calls?'partial':'').style.height=Math.max(.9,100*v/peak)+'%';
  }
  const axis=add(pane,'div','','uHead');add(axis,'small',from);if(from!==to)add(axis,'small',to);
  const tree=add(box,'section');
  const treeHead=add(tree,'div','','uHead');
  add(treeHead,'h2',view.rank?'会话费用排行':'会话树费用');
  const pick=add(treeHead,'div','','modes');
  for(const label of ['分支汇总','自身排行'])btn(pick,label,()=>{view.rank=label==='自身排行';render()},Boolean(view.rank)===(label==='自身排行')?'active':'');
  add(tree,'p',view.rank?'按会话自身已计价金额排序。':'分支包含当前会话与全部下级。项目总额仅累加各会话自身用量。','muted');
  const table=add(tree,'div','','uTable');
  const line=(p,...values)=>{
    const el=add(p,'div','','uLine');
    for(const v of values)add(el,'span',v);
    return el;
  };
  line(table,'会话','自身 Token','自身费用',view.rank?'调用记录':'分支费用');
  function draw(nodes,depth){
    for(const n of nodes.sort((a,b)=>b.branch.cost-a.branch.cost||b.branch.input-a.branch.input)){
      const row=line(table,'',fmt(n.own.input+n.own.output),money(n.own),money(n.branch));
      const cell=row.firstChild;cell.style.paddingLeft=Math.min(depth,10)*15+'px';
      const folded=view.fold.has(n.id);
      if(n.children.length){
        const toggle=btn(cell,folded?'›':'⌄',()=>{folded?view.fold.delete(n.id):view.fold.add(n.id);render()});
        toggle.setAttribute('aria-label',(folded?'展开':'折叠')+n.title);toggle.setAttribute('aria-expanded',String(!folded));
      }else add(cell,'i');
      const text=add(cell,'span',n.title,'cut');text.title=n.title;
      if(!folded)draw(n.children,depth+1);
    }
  }
  if(view.rank){
    const ranked=[...all.values()].filter(n=>n.own.calls).sort((a,b)=>b.own.cost-a.own.cost||b.own.input-a.own.input);
    ranked.forEach((n,i)=>{
      const row=line(table,'',fmt(n.own.input+n.own.output),money(n.own),fmt(n.own.calls));
      add(row.firstChild,'small',String(i+1));
      add(row.firstChild,'span',n.title,'cut').title=n.title;
    });
  }else draw(roots,0);
  const modelsPane=add(box,'section');add(modelsPane,'h2','模型用量');
  const rates=add(modelsPane,'div','','uTable');
  line(rates,'模型','Token','等值费用','参考价来源');
  for(const [name,r] of [...models].sort((a,b)=>b[1].cost-a[1].cost))line(rates,name,fmt(r.input+r.output),money(r),r.source||'—');
  if(!total.calls)add(modelsPane,'p','该时段没有可核对的用量记录。','muted');
  const foot=add(box,'div','','uNote');
  add(foot,'p','按当前项目成员和本地参考价估算，非实际账单。包含已关联的规划助手，不含归档、独立 exec 与原生子智能体。');
  add(foot,'p','已计价 '+fmt(total.priced)+' / '+fmt(total.calls)+' 条。'+(total.calls>total.priced?' * 仅合计可计价部分。':'')+' 统计及价格读取于 '+new Date(data.checked*1000).toLocaleString());
  add(foot,'p','全部历史 · 未读取 '+data.missing+' 个会话 · 跳过 '+data.repeats+' 条重复记录 · '+data.issues+' 处未核对'+(data.missing||data.issues?'，统计可能不完整。':'。'));
}
