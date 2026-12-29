// Called in the preview's main document only. A reload creates a new document.
function install(edges, historyIds, interactiveIds) {
  if (window !== window.top || location.protocol !== 'app:') return;
  const key = Symbol.for('codexplus.p93');
  if (window[key]) return;
  const parents = new Map(edges);
  const allowed = new Set(interactiveIds || historyIds || edges.flat());
  const blocked = ['click','auxclick','contextmenu','dragstart','keydown'];
  function guard(event) {
    if (event.target.closest?.('[data-app-action-sidebar-thread-row]')) {
      event.stopImmediatePropagation();
      event.preventDefault();
    }
  }
  if (historyIds) for (const type of blocked) window.addEventListener(type,guard,true);
  const storage = interactiveIds ? 'p95.collapse' : 'p93.collapse.' + edges[0][1];
  let collapsed = new Set();
  try {
    collapsed = new Set(JSON.parse(sessionStorage.getItem(storage) || '[]').filter(id => allowed.has(id)));
  } catch {}
  const bindings = new Map();
  const selector = '[data-app-action-sidebar-thread-row]';
  let pending = 0;
  function scan() {
    pending = 0;
    const found = new Set();
    for (const row of document.querySelectorAll('[data-app-action-sidebar-scroll] '+selector)) {
      if (!allowed.has(identify(row)) || window.__projects19?.disabled(identify(row))) continue;
      const list = row.closest('[role=listitem]')?.parentElement;
      if (list && [...list.querySelectorAll(selector)].every(r => allowed.has(identify(r)))) found.add(list);
    }
    for (const [list, binding] of bindings) {
      if (!found.has(list)) {
        binding.dispose();
        bindings.delete(list);
      }
    }
    for (const list of found) {
      if (bindings.has(list)) continue;
      bindings.set(list, enhance(list, parents, {collapsed,allowFooter:!!interactiveIds, onChange(ids) {
        try { sessionStorage.setItem(storage, JSON.stringify(ids)); } catch {}
      }}));
    }
  }
  const observer = new MutationObserver(() => {
    if (!pending) pending = requestAnimationFrame(scan);
  });
  observer.observe(document, {childList:true, subtree:true, attributes:true, attributeFilter:[
    'data-app-action-sidebar-thread-id','data-app-action-sidebar-thread-kind',
    'data-app-action-sidebar-thread-host-id','data-app-action-sidebar-thread-pinned',
    'data-app-action-sidebar-scroll','data-sidebar-archive-thread-id','role'
  ]});
  window[key] = {scan,dispose() {
    if (historyIds) for (const type of blocked) window.removeEventListener(type,guard,true);
    observer.disconnect();
    cancelAnimationFrame(pending);
    for (const binding of bindings.values()) binding.dispose();
    bindings.clear();
    delete window[key];
  }};
  scan();
}
