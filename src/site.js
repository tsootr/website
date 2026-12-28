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

// Google Analytics: only on the real site, and only after the visitor agrees
if(/^(www\.)?tsootr\.org$/.test(location.hostname)){
  const ID='G-Y5XH4LW3KN',KEY='analytics';
  const get=()=>{try{return localStorage.getItem(KEY)}catch{return null}},set=v=>{try{localStorage.setItem(KEY,v)}catch{}};
  let loaded=false;
  const load=()=>{
    if(loaded)return;loaded=true;
    window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};
    gtag('js',new Date());gtag('config',ID);
    const s=document.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id='+ID;document.head.append(s);
  };
  const forget=()=>{
    window['ga-disable-'+ID]=true;
    for(const c of document.cookie.split('; ')){const n=c.split('=')[0];if(/^_ga/.test(n))for(const d of['','; domain='+location.hostname,'; domain=.tsootr.org'])document.cookie=n+'=; max-age=0; path=/'+d}
  };
  const box=document.createElement('section');box.className='ask';box.hidden=true;box.setAttribute('aria-label','Cookies');
  box.innerHTML='<svg viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><path fill="#3a9bc8" d="M0 0H100V100H0Z"/><path fill="#f4813e" d="M50 14A36 36 0 1 0 86 50A13 13 0 0 1 70 34A15 15 0 0 1 50 14Z"/><g fill="#171310"><circle cx="38" cy="37" r="5"/><circle cx="56" cy="50" r="6"/><circle cx="33" cy="58" r="5.5"/><circle cx="52" cy="72" r="5"/><circle cx="71" cy="62" r="4"/></g><g fill="#f3d559"><circle cx="77" cy="20" r="5"/><circle cx="89" cy="32" r="3"/></g></svg><p>May we use Google Analytics cookies to see which pages are read? The site works the same without them. <a>Privacy</a></p><div class="act"><button class="btn" data-v="no">Decline</button><button class="btn" data-v="yes">Accept</button></div>';
  box.querySelector('a').href=document.querySelector('.pv').href;
  document.querySelector('.skip').after(box);
  const again=document.createElement('button');again.className='ck';again.textContent='Cookies';
  document.querySelector('footer').append(again);
  again.addEventListener('click',()=>{box.hidden=false;box.querySelector('button').focus()});
  box.addEventListener('click',e=>{
    const v=e.target.dataset.v;if(!v)return;
    set(v);box.hidden=true;
    if(v==='yes')load();else{forget();if(loaded)location.reload()}
  });
  const v=get();if(v==='yes')load();else if(v!=='no')box.hidden=false;
}
