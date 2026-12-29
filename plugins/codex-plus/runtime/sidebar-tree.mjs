// Call once per host and list. Never modify the native rows or their titles.
export function projectTree(rows, {collapsed = new Set(), reveal = null} = {}) {
  const nodes = new Map();
  for (const row of rows) {
    if (!row.id || nodes.has(row.id)) throw new Error('Expected unique IDs within one list');
    nodes.set(row.id, {row, children: [], parent: null});
  }
  for (const node of nodes.values()) {
    const r = node.row;
    const id = r.attachedToThreadId ?? r.parentThreadId ?? r.forkedFromId;
    node.parent = nodes.get(id) ?? null;
  }
  // Break one edge in any cyclic component. Missing ancestors become local roots.
  const done = new Set();
  for (const node of nodes.values()) {
    if (done.has(node)) continue;
    const path = new Set();
    let cursor = node;
    while (cursor && !done.has(cursor)) {
      if (path.has(cursor)) { cursor.parent = null; break; }
      path.add(cursor);
      cursor = cursor.parent;
    }
    for (const entry of path) done.add(entry);
  }
  const roots = [], opened = new Set();
  for (const node of nodes.values()) (node.parent?.children ?? roots).push(node);
  // Pass reveal only for explicit navigation. A later collapse can hide the selected row.
  for (let p = nodes.get(reveal)?.parent; p; p = p.parent) opened.add(p.row.id);
  const visible = [], stack = roots.reverse().map(node => [node, 0]);
  while (stack.length) {
    const [node, depth] = stack.pop();
    const {row, children, parent} = node;
    const expanded = children.length ? opened.has(row.id) || !collapsed.has(row.id) : undefined;
    visible.push({row, depth, expanded, parentId: parent?.row.id ?? null});
    if (expanded) for (let i = children.length - 1; i >= 0; i--) stack.push([children[i], depth + 1]);
  }
  return visible;
}

// Keep focus and activation separate. Only the host opens a conversation.
export function navigate(visible, id, key) {
  const i = visible.findIndex(v => v.row.id === id);
  if (i < 0) return null;
  const {expanded, parentId} = visible[i];
  if (key === 'ArrowLeft') return expanded ? {collapse:id} : {focus:parentId ?? id};
  if (key === 'ArrowRight' && expanded === false) return {expand:id};
  if (key === 'ArrowDown' || (key === 'ArrowRight' && expanded)) return {focus:visible[i+1]?.row.id ?? id};
  if (key === 'ArrowUp') return {focus:visible[i-1]?.row.id ?? id};
  return null;
}
