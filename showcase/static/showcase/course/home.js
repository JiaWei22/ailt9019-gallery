(()=>{const header=document.querySelector('.site-header'),toggle=document.querySelector('.menu-toggle'),nav=document.querySelector('.nav-links');const close=()=>{header.classList.remove('menu-open');toggle.setAttribute('aria-expanded','false');toggle.textContent='Menu ☰';};toggle.addEventListener('click',()=>{const open=header.classList.toggle('menu-open');toggle.setAttribute('aria-expanded',String(open));toggle.textContent=open?'Close ×':'Menu ☰';});nav.addEventListener('click',e=>{if(e.target.closest('a'))close();});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&header.classList.contains('menu-open')){close();toggle.focus();}});const update=()=>header.classList.toggle('scrolled',window.scrollY>40);window.addEventListener('scroll',update,{passive:true});update();window.matchMedia('(min-width:761px)').addEventListener('change',e=>{if(e.matches)close();});})();
(()=>{
 const groups={home:['home'],course:['course','submission'],schedule:['schedule'],help:['faq','contact']};
 const aliases={faq:'help',contact:'help',submission:'course'};
 const titles={home:'Home',course:'Course',schedule:'Schedule',help:'Help & contact'};
 const sections=[...document.querySelectorAll('main section')],banner=document.querySelector('#view-banner'),title=document.querySelector('#view-title');
 function route(moveFocus=false){
  const hash=location.hash.slice(1),view=aliases[hash]||(groups[hash]?hash:'home');
  document.body.dataset.view=view;
  sections.forEach(section=>{const visible=groups[view].includes(section.id);section.hidden=!visible;section.classList.toggle('view-enter',visible&&view!=='home');});
  banner.hidden=view==='home';title.textContent=titles[view];document.querySelector('#view-crumb').textContent=titles[view];
  document.querySelectorAll('.nav-links a[href^="#"]').forEach(a=>{if(a.hash==='#'+view)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  document.title=(view==='home'?'AILT9019 · Artificial Intelligence Literacy II':titles[view]+' · AILT9019');
  document.dispatchEvent(new Event('courseviewchange'));
  window.scrollTo({top:0,behavior:'instant'});
  if(moveFocus){const target=view==='home'?document.querySelector('main'):title;target.focus({preventScroll:true});}
 }
 document.addEventListener('click',e=>{
  const a=e.target.closest('a[href^="#"]');if(!a||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0)return;
  const key=a.hash.slice(1);if(!groups[key]&&!aliases[key])return;
  e.preventDefault();const dest=aliases[key]||key;
  if(location.hash!=='#'+dest)history.pushState(null,'','#'+dest);
  route(true);
 });
 window.addEventListener('popstate',()=>route(true));window.addEventListener('hashchange',()=>route(true));route();
})();
