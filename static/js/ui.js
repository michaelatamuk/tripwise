/* ── UI primitives: modal focus manager, keyboard card activation, toasts ── */
const _FOCUSABLE='a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
let _activeModal=null;
let _modalTrigger=null;
let _modalObserver=null;

function _modalFocusables(modal){
  return [...modal.querySelectorAll(_FOCUSABLE)].filter(el=>el.offsetParent!==null||el===document.activeElement);
}
function openModal(id){
  const modal=document.getElementById(id);
  if(!modal) return;
  if(_modalObserver){ _modalObserver.disconnect(); _modalObserver=null; }
  if(!_activeModal) _modalTrigger=document.activeElement;
  _activeModal=modal;
  modal.style.display='flex';
  modal.setAttribute('role','dialog');
  modal.setAttribute('aria-modal','true');
  // Move focus inside the dialog after content renders
  requestAnimationFrame(()=>{
    if(_activeModal!==modal) return;
    if(typeof translateDom==='function') translateDom(modal);
    const target=modal.querySelector('[data-autofocus]') || _modalFocusables(modal)[0] || modal;
    if(target && typeof target.focus==='function'){
      if(target===modal && !modal.hasAttribute('tabindex')) modal.setAttribute('tabindex','-1');
      target.focus({preventScroll:true});
    }
  });
  // Modals render async content (Today, Spend, Saved trips, ...) after opening:
  // re-localize whenever their DOM changes while the modal stays open.
  if(typeof MutationObserver!=='undefined' && typeof translateDom==='function'){
    let pending=false;
    _modalObserver=new MutationObserver(()=>{
      if(pending) return;
      pending=true;
      requestAnimationFrame(()=>{
        pending=false;
        if(_activeModal===modal) translateDom(modal);
      });
    });
    _modalObserver.observe(modal,{childList:true,subtree:true,characterData:true});
  }
}
function openAboutModal(){ openModal('aboutModal'); }
function closeAboutModal(){ closeModal('aboutModal'); }
function closeModal(id){
  const modal=document.getElementById(id);
  if(!modal) return;
  modal.style.display='none';
  if(_activeModal===modal){
    if(_modalObserver){ _modalObserver.disconnect(); _modalObserver=null; }
    _activeModal=null;
    const trigger=_modalTrigger;
    _modalTrigger=null;
    if(trigger && document.contains(trigger) && typeof trigger.focus==='function'){
      trigger.focus({preventScroll:true});
    }
  }
}
document.addEventListener('keydown',e=>{
  if(!_activeModal) return;
  if(e.key==='Escape'){
    e.preventDefault();
    closeModal(_activeModal.id);
    return;
  }
  if(e.key==='Tab'){
    const items=_modalFocusables(_activeModal);
    if(items.length===0){ e.preventDefault(); return; }
    const first=items[0], last=items[items.length-1];
    if(e.shiftKey && (document.activeElement===first || !_activeModal.contains(document.activeElement))){
      e.preventDefault(); last.focus();
    } else if(!e.shiftKey && (document.activeElement===last || !_activeModal.contains(document.activeElement))){
      e.preventDefault(); first.focus();
    }
  }
});

/* Keyboard activation for role="button" cards */
function cardKey(e){
  if(e.key==='Enter' || e.key===' '){
    if(e.target!==e.currentTarget) return; // let inner links/buttons handle themselves
    e.preventDefault();
    e.currentTarget.click();
  }
}

/* Small, accessible toast for transient feedback */
let _toastTimer=null;
function showToast(msg,kind='info'){
  let el=document.getElementById('twToast');
  if(!el){
    el=document.createElement('div');
    el.id='twToast';
    el.className='tw-toast';
    el.setAttribute('role','status');
    el.setAttribute('aria-live','polite');
    document.body.appendChild(el);
  }
  el.textContent=(typeof translateToast==="function")?translateToast(msg):msg;
  el.dataset.kind=kind;
  el.classList.add('show');
  if(_toastTimer) clearTimeout(_toastTimer);
  _toastTimer=setTimeout(()=>el.classList.remove('show'),2600);
}
