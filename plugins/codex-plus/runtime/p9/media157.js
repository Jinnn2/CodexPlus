// UI-only. Native image controls are never replaced. Reload requires two trusted clicks.
function mediaRetry157(api, states) {
  const entries = new Map();
  const failed = '[data-markdown-text-style="assistant-message"] [data-markdown-image-grid] button[disabled][aria-busy="false"][data-markdown-copy="exclude"]';
  function render() {
    for (const [node, label] of entries) {
      if (!node.isConnected || !node.matches(failed) || label.previousElementSibling !== node) {
        label.remove();
        entries.delete(node);
      }
    }
    for (const node of document.querySelectorAll(failed)) {
      if (entries.has(node) || node.querySelector('img') || !node.querySelector('svg')) continue;
      const label = document.createElement('span');
      label.dataset.p157Retry = '';
      label.dataset.markdownCopy = 'exclude';
      label.style.cssText = 'display:inline-flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:12px;color:inherit';
      const text = document.createElement('span');
      text.textContent = '图片不可用，请检查文件路径或权限';
      const button = document.createElement('button');
      button.type = 'button';
      button.style.cssText = 'text-decoration:underline;cursor:pointer;color:inherit';
      button.textContent = '重试';
      label.append(text, button);
      let until = 0, thread = null;
      function reset() {
        until = 0;
        button.textContent = '重试';
      }
      button.onclick = e => {
        e.preventDefault();
        e.stopPropagation();
        if (!e.isTrusted || !node.matches(failed) || !node.isConnected) return;
        const current = api.current();
        const editing = document.querySelector('[role=dialog], [data-message-image][aria-expanded=true]') ||
          document.querySelector('#p95-tools')?.shadowRoot?.querySelector('dialog[open]') ||
          [...document.querySelectorAll('[contenteditable=true],textarea')].some(n =>
            (n.value || n.textContent || '').trim() || n.querySelector('img,video,[contenteditable=false]'));
        const state = states()[current];
        if (!current || editing || api.request || !state || state.status !== 'idle' || state.suspended ||
            Object.values(states()).some(s => ['busy','approval','queued'].includes(s.status))) {
          text.textContent = '请先保存草稿、关闭对话框并等待会话空闲';
          reset();
          return;
        }
        if (Date.now() < until && thread === current) {
          window.location.reload();
          return;
        }
        until = Date.now() + 6000;
        thread = current;
        text.textContent = '将刷新当前窗口，请确认没有未保存的内容';
        button.textContent = '确认刷新窗口';
        setTimeout(() => {
          if (Date.now() >= until && label.isConnected && until) {
            reset();
            text.textContent = '图片不可用，请检查文件路径或权限';
          }
        }, 6100);
      };
      node.after(label);
      entries.set(node, label);
    }
  }
  return {render, stop() { for (const label of entries.values()) label.remove(); entries.clear(); }};
}
