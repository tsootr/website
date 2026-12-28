{
const $=(s,r=document)=>[...r.querySelectorAll(s)];
async function copy(el,b){
  const old=b.textContent;
  try{await navigator.clipboard.writeText(el.innerText);b.textContent='Copied'}
  catch{const r=document.createRange();r.selectNodeContents(el);const s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent='Selected'}
  setTimeout(()=>b.textContent=old,1600);
}
$('[data-copy]').forEach(b=>b.addEventListener('click',()=>copy(document.getElementById(b.dataset.copy),b)));
$('.code').forEach(f=>{const b=document.createElement('button');b.className='cp';b.textContent='Copy';b.addEventListener('click',()=>copy(f.querySelector('code'),b));f.append(b)});

// the list of pages, on a small screen
const menu=document.querySelector('.menu');
menu?.addEventListener('click',()=>{const on=menu.getAttribute('aria-expanded')!=='true';menu.setAttribute('aria-expanded',on);menu.parentElement.classList.toggle('open',on)});
const here=document.querySelector('#side [aria-current]'),side=document.getElementById('side');
if(here&&side)side.scrollTop=here.offsetTop-side.clientHeight/3;

// "on this page" follows the reader
const toc=new Map($('.toc a').map(a=>[a.hash.slice(1),a]));
if(toc.size){
  const hs=[...toc.keys()].map(i=>document.getElementById(i)).filter(Boolean);let last;
  const mark=()=>{let cur=hs[0];for(const h of hs)if(h.getBoundingClientRect().top<140)cur=h;if(cur!==last){toc.get(last?.id)?.removeAttribute('aria-current');toc.get(cur.id).setAttribute('aria-current','true');last=cur}};
  addEventListener('scroll',mark,{passive:true});mark();
}

// find
const q=document.getElementById('q'),now=document.getElementById('now');
if(q){
  const rows=$('[data-f]'),count=document.getElementById('count');
  const run=()=>{
    const w=q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);let n=0;
    for(const r of rows){const t=r.textContent.toLowerCase(),on=w.every(x=>t.includes(x))&&(!now?.checked||'now' in r.dataset);r.hidden=!on;n+=on}
    for(const s of new Set(rows.map(r=>r.closest('section'))))s.hidden=!$('[data-f]:not([hidden])',s).length;
    count.textContent=!w.length&&!now?.checked?'':n?n+(n===1?' result':' results'):'Nothing matches. Try a shorter word.';
  };
  q.addEventListener('input',run);now?.addEventListener('change',run);run();
}
}
