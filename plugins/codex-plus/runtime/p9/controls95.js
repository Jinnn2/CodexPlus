// Isolated app document. All parent IDs are checked again by the local store.
function mount95(nodes,model,managed=null,nativeUI=false,p11=false,p12=false) {
  const resumeLabel=nativeUI?'启用会话协作':'继续此会话';
  if(window!==window.top || location.protocol!=='app:')return;
  const old=window.__p95;
  if(old)old.dispose();
  const host=document.createElement('div');
  host.id='p95-tools';
  const root=host.attachShadow({mode:'open'});
  root.innerHTML=`<style>
    :host{color-scheme:inherit;font:14px system-ui}
    :host([data-scheme=dark]){color-scheme:dark}
    :host([data-scheme=light]){color-scheme:light}
    :host{--panel:light-dark(#fff,#242424);--ink:light-dark(#202020,#f2f2f2);
      --field:light-dark(#fafafa,#303030);--ring:light-dark(#155bbd,#82b5ff)}
    button,input,textarea,select{font:inherit;color:inherit;box-sizing:border-box;-webkit-app-region:no-drag}
    button{cursor:pointer;border-radius:9px;padding:7px 13px;border:1px solid #8885;background:var(--panel);color:var(--ink)}
    button:hover{border-color:#4994de}
    #bar{position:fixed;z-index:10000;top:6px;left:50%;transform:translateX(-50%);display:flex;gap:6px}
    #bar button{font-size:12px;padding:4px 12px;white-space:nowrap}
    #resume{background:#175cc2;color:white}
    #notice:not(:empty){position:fixed;top:40px;left:50%;transform:translateX(-50%);z-index:10001;
      background:var(--panel);color:var(--ink);max-width:min(440px,80vw);border:1px solid #8885;border-radius:10px;
      box-shadow:0 5px 16px #0002;font-size:13px;padding:10px 14px}
    dialog{border:1px solid #8885;border-radius:18px;padding:22px;width:min(410px,80vw);color:var(--ink);background:var(--panel);box-shadow:0 12px 48px #0003}
    dialog::backdrop{background:#1116}
    h3{margin:0 0 12px}p{font-size:12px;opacity:.72}
    input,select,textarea{display:block;background:var(--field);color:var(--ink);width:100%;border:1px solid #8886;border-radius:9px;padding:9px;margin:6px 0 14px}
    input,textarea{cursor:text;caret-color:var(--ink);user-select:text;-webkit-user-select:text}
    input:focus,textarea:focus,select:focus{outline:2px solid var(--ring);outline-offset:1px}
    select,option{background-color:var(--field);color:var(--ink)}
    textarea{resize:vertical}footer{display:flex;gap:8px;justify-content:end}
    #send{background:#175cc2;color:white}button:disabled{opacity:.55;cursor:wait}
    </style><div id="bar"><button id="open">P9.5　＋ 新建会话</button>
    <button id="resume" hidden title="沿用原会话及历史，不发送消息">继续此会话</button></div>
    <div id="notice" role="status"></div><dialog>
    <form><h3>新建独立会话</h3><p id="info"></p>
    <label>父会话<select id="parent"><option value="">无 · 作为根会话</option></select></label>
    <label>会话名称<input id="title" autofocus required maxlength="70" autocomplete="off"/></label>
    <label>第一条消息<textarea id="prompt" required rows="4" maxlength="24000"></textarea></label>
    <p id="status" role="status"></p>
    <footer><button id="message" type="button" hidden>改为发消息</button><button id="cancel" type="button">取消</button><button id="send">创建并发送</button></footer>
    </form></dialog>`;
  const $=s=>root.querySelector(s), dialog=$('dialog');
  const systemDark=matchMedia('(prefers-color-scheme: dark)');
  function syncTheme(){
    const app=document.querySelector('[data-app-action-sidebar-scroll]')||document.body;
    const css=getComputedStyle(app);
    const scheme=[app.closest('[data-theme]')?.dataset.theme,css.getPropertyValue('--theme-variant').trim(),
      css.colorScheme].find(v=>v==='dark'||v==='light');
    host.dataset.scheme=scheme||(systemDark.matches?'dark':'light');
  }
  const themeObserver=new MutationObserver(syncTheme);
  themeObserver.observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['data-theme']});
  systemDark.addEventListener('change',syncTheme);
  syncTheme();
  if(managed){
    $('#open').textContent=(p12?'P12':p11?'P11':nativeUI?'P10':'P9.9')+'　＋ 新建会话';
    $('#resume').textContent=resumeLabel;
    $('#info').textContent='原生模型 · 继承父目录，独立上下文。点击侧栏旧会话可自动接入。';
    $('#parent').options[0].text=p12?'无 · P12 独立工作目录':p11?'无 · P11 独立工作目录':nativeUI?'无 · P10 独立工作目录':'无 · P9.9 独立工作目录';
  }else $('#info').textContent=model+' · 仅文本，子会话不继承父会话的内容';
  for(const [id,title] of nodes)$('#parent').add(new Option(title,id));
  const current=()=>{
    const ids=new Set([...document.querySelectorAll('[data-above-composer-conversation-id]')]
      .filter(n=>n.getClientRects().length||n.parentElement?.getClientRects().length)
      .map(n=>n.dataset.aboveComposerConversationId).filter(Boolean));
    return ids.size===1?[...ids][0]:null;
  };
  let sender=null,timer,hideNotice;
  function notice(text){
    clearTimeout(hideNotice);
    $('#notice').textContent=text;
    hideNotice=setTimeout(()=>$('#notice').textContent='',8500);
  }
  if(managed){
    const eligible=new Set(nodes.map(([id])=>id).filter(id=>!managed.includes(id)));
    const resume=$('#resume');
    const update=()=>{
      const id=current();
      resume.hidden=!eligible.has(id);
      resume.dataset.thread=id||'';
    };
    timer=setInterval(update,350);
    resume.onclick=e=>{
      const id=current();
      if(!e.isTrusted||state.request||!eligible.has(id)||id!==resume.dataset.thread)return;
      resume.disabled=true;resume.textContent=nativeUI?'正在登记…':'正在恢复…';
      state.request={resume:id};
    };
    update();
  }
  const info=$('#info').textContent;
  function mode(send){
    const source=current(), target=$('#parent').value;
    const allowed=managed?.includes(target)&&managed.includes(source)&&source!==target;
    sender=send&&allowed?source:null;
    $('#message').hidden=!allowed;
    $('#message').textContent=sender?'改为新建':'改为发消息';
    $('h3').textContent=sender?'发送会话消息':'新建独立会话';
    $('#title').parentNode.hidden=!!sender;
    if($('#role17'))$('#role17').parentNode.hidden=!!sender;
    $('#title').required=!sender;
    $('#parent').parentNode.firstChild.nodeValue=sender?'收件会话':'父会话';
    $('#prompt').parentNode.firstChild.nodeValue=sender?'消息正文':'第一条消息';
    $('#parent').disabled=!!sender;
    $('#send').textContent=sender?'立即发送':'创建并发送';
    $('#info').textContent=sender?'发件会话 · '+nodes.find(r=>r[0]===sender)[1]:info;
  }
  $('#parent').onchange=()=>mode(false);
  $('#message').onclick=()=>{mode(!sender);$(sender?'#prompt':'#title').focus()};
  const open=id=>{
    $('#send').disabled=false;
    $('#cancel').textContent='取消';
    if(managed){
      $('#prompt').value='';
      $('#title').value='';
      if($('#role17'))$('#role17').value='auto';
    }
    $('#parent').value=id||'';
    if(managed)mode(false);
    $('#status').textContent='';
    syncTheme();
    if(!dialog.open)dialog.showModal();
    $('#title').focus({preventScroll:true});
    requestAnimationFrame(()=>{
      if(dialog.open&&(!root.activeElement||root.activeElement===dialog))$('#title').focus({preventScroll:true});
    });
  };
  $('#open').onclick=()=>open();
  $('#cancel').onclick=()=>dialog.close();
  function right(e){
    const row=e.target.closest('[data-app-action-sidebar-thread-row]');
    if(!row || e.shiftKey)return;
    const id=identify(row);
    if(nodes.some(item=>item[0]===id)){
      e.preventDefault();e.stopImmediatePropagation();open(id);
    }
  }
  const detachMenu=p11?installMenu11(nodes,managed,current,(id,send)=>{
    if(dialog.open||state.request)return;
    open(id);
    if(send){mode(true);$('#prompt').focus()}
  }):null;
  if(!p11)window.addEventListener('contextmenu',right,true);
  const state=window.__p95={request:null,current,notice,resumeError(text){
    $('#resume').disabled=false;$('#resume').textContent=resumeLabel;notice(text);
  },sent(suspended){
    $('#prompt').value='';
    $('#status').textContent=suspended?'目标已挂起，恢复后投递。':'已提交，目标忙碌时直接送入当前轮次。';
    $('#cancel').disabled=false;
    $('#cancel').textContent='关闭';
  },dispose(){
    themeObserver.disconnect();systemDark.removeEventListener('change',syncTheme);
    clearInterval(timer);clearTimeout(hideNotice);
    state.moves169?.dispose?.();detachMenu?.();window.removeEventListener('contextmenu',right,true);host.remove();
    window[Symbol.for('codexplus.p93')]?.dispose();
  },failure(){
    $('#status').textContent='未确认完成。请先检查侧栏记录，避免重复提交。';
    $('#cancel').disabled=false;
  }};
  dialog.oncancel=e=>{if($('#cancel').disabled)e.preventDefault()};
  $('form').onsubmit=e=>{
    e.preventDefault();
    if($('#send').disabled||(!sender&&!$('#title').value.trim())||!$('#prompt').value.trim())return;
    if(sender&&current()!==sender){$('#status').textContent='发件会话已改变，请重新选择';return}
    $('#send').disabled=$('#cancel').disabled=true;
    if(sender){
      state.request={sender,target:$('#parent').value,text:$('#prompt').value};
      $('#status').textContent='正在投递…';return;
    }
    $('#status').textContent=managed?'正在创建原生会话…':'等待模型回复…';
    state.request=[$('#parent').value||null,$('#title').value.trim(),$('#prompt').value];
    if($('#role17'))state.request.push($('#role17').value);
  };
  state.openChild19=open;
  document.body.append(host);
}
