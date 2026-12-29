"""Read-only startup stage probe for P11.6."""
PROBE="""()=> {
  const logo=document.querySelector('[aria-hidden=true].pointer-events-none.absolute.z-30.text-default');
  const rect=logo?.getBoundingClientRect();
  const splash=!!(rect && rect.width>=36 && rect.width<=44 && rect.height>=36 && rect.height<=44 &&
    Math.abs(rect.y+rect.height/2-innerHeight/2)<55 &&
    document.querySelector('#app-shell-fallback-drag-region') &&
    !document.body.innerText.trim() &&
    !document.querySelector('button,input,textarea,dialog[open],[contenteditable=true],[data-app-action-sidebar-scroll]'));
  return {splash,focus:document.hasFocus(),visible:document.visibilityState==='visible',
    reduced:matchMedia('(prefers-reduced-motion: reduce)').matches,
    dark:matchMedia('(prefers-color-scheme: dark)').matches,
    sidebar:!!document.querySelector('[data-app-action-sidebar-scroll]')};
}"""
