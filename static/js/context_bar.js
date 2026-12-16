/* ── context bar (retired) ──────────────────────────────────────────
   Trip draft facts now live only in the right-hand Trip draft rail.
   The center context strip used to duplicate the header/nav and showed
   placeholder estimates before the user entered anything. */
function _ctxTravelers(n,T){
  const l=typeof getLocale==="function"?getLocale():"en";
  if(l==="ru"){
    const m10=n%10,m100=n%100;
    const w=(m10===1&&m100!==11)?"путешественник":(m10>=2&&m10<=4&&(m100<12||m100>14))?"путешественника":"путешественников";
    return `${n} ${w}`;
  }
  if(l==="he") return n===1?"נוסע אחד":`${n} נוסעים`;
  if(l==="zh") return `${n} 位旅行者`;
  return `${n} ${n===1?"traveler":"travelers"}`;
}
function renderContextBar(){
  const el=document.getElementById("contextBar");
  if(el){ el.style.display="none"; el.innerHTML=""; }
}
