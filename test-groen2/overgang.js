// Overgang tussen de startpagina en een dashboard (heen en terug): een gordijn met een dak
// schuift omhoog over de pagina en schuift op de volgende pagina verder omhoog weg.
// In de app op het beginscherm van een iPhone vervaagt iOS de bovenrand: de kop moet daar lager.
// Alleen voor test-desktop.html: in dat tabblad de computerversie tonen, ook op een telefoon.
try{if(sessionStorage.getItem('desktoptest'))document.querySelector('meta[name=viewport]').content='width=1280'}catch(e){}
// Menu op de computer (startpagina en dashboards): er is een lijntje (dashboards 1,5px, startpagina 1px). Op de dashboards staat het onder
// het actieve dashboard, veegt het bij hover naar dat woord en daarna weer terug. De startpagina heeft geen
// actief item: daar verschijnt het alleen bij hover.
addEventListener('DOMContentLoaded',function(){
 var m=document.querySelector('.bovenmenu');if(!m)return;
 var balk=!!m.closest('#s1'),actief=m.querySelector('a[aria-current="page"]'),g=document.createElement('i'),v=document.createElement('style'),stil=matchMedia('(prefers-reduced-motion:reduce)').matches;
 v.textContent='.bovenmenu{position:relative}.bovenmenu.glijdt a[aria-current="page"]{border-bottom-color:transparent}'
  +'#glij{position:absolute;left:0;top:0;height:'+(balk?'1px':'1.5px')+';width:0;background:'+(balk?'#FFEADB':'var(--text)')+';opacity:0;pointer-events:none;transition:'
  +(stil?'none':'transform .4s cubic-bezier(.22,1,.36,1),width .4s cubic-bezier(.22,1,.36,1),opacity .25s')+'}';
 // vooraan in de head: de regels van de pagina zelf (zoals de plek van het menu) gaan voor
 document.head.insertBefore(v,document.head.firstChild);
 g.id='glij';g.setAttribute('aria-hidden','true');m.appendChild(g);m.classList.add('glijdt');
 function zet(a,meteen){
  if(meteen&&!stil)g.style.transition='none';
  g.style.top=(balk?42:a.offsetTop+a.offsetHeight-1)+'px';g.style.width=a.offsetWidth+'px';g.style.transform='translateX('+a.offsetLeft+'px)';
  if(meteen&&!stil){void g.offsetWidth;g.style.transition=''}
  g.style.opacity=a.offsetWidth?'1':'0'}
 // zonder lijntje eerst op zijn plek zetten en dan pas tonen, zodat het niet van links komt aanschuiven
 function naar(a){if(g.style.opacity!=='1'){if(!stil)g.style.transition='opacity .25s';zet(a,false);if(!stil){void g.offsetWidth;g.style.transition=''}}else zet(a,false)}
 function rust(){if(actief)zet(actief,false);else g.style.opacity='0'}
 function opnieuw(){if(actief)zet(actief,true);else g.style.opacity='0'}
 [].forEach.call(m.querySelectorAll('a'),function(a){a.addEventListener('mouseenter',function(){naar(a)});a.addEventListener('focus',function(){if(a.matches(':focus-visible'))naar(a)})});
 m.addEventListener('mouseleave',rust);m.addEventListener('focusout',rust);
 addEventListener('pageshow',opnieuw);addEventListener('resize',opnieuw);
 if(document.fonts)document.fonts.ready.then(opnieuw);
 opnieuw();
});
if(navigator.standalone)document.documentElement.classList.add('ios-app');
(function(){
 var SLEUTEL='overgang',ZACHT='cubic-bezier(.76,0,.24,1)';
 var rustig=matchMedia('(prefers-reduced-motion:reduce)').matches;
 var startpagina=!/(olie|goud|bitcoin)(\.html)?$/.test(location.pathname);

 // Alle maten in pixels van het zichtbare beeld: 100vh is op telefoons hoger dan wat je ziet,
 // waardoor de naam niet in het midden stond.
 function gordijn(){
  // de kleur volgt het thema dat op de dashboards gekozen is, ook van en naar de (altijd lichte) startpagina
  var thema=null;try{thema=localStorage.getItem('thema')}catch(e){thema=document.documentElement.getAttribute('data-theme')}
  var donker=thema==='dark',kleur=donker?'#1a2440':'#235D47';
  var H=window.innerHeight,dak=Math.round(H*.14),hoog=H+2*dak+240;
  var d=document.createElement('div');
  d.id='gordijn';d.setAttribute('aria-hidden','true');
  var vorm='polygon(0 '+dak+'px,50% 0,100% '+dak+'px,100% 100%,0 100%)';
  d.style.cssText='position:absolute;left:0;right:0;top:'+(window.pageYOffset||0)+'px;height:'+hoog+'px;z-index:1000;'
   +'background:'+kleur+';color:'+(donker?'#edf2fb':'#FFEADB')+';-webkit-clip-path:'+vorm+';clip-path:'+vorm+';will-change:transform';
  d.innerHTML='<div style="position:absolute;left:0;right:0;top:'+(dak+H/2)+'px;height:0;display:flex;align-items:center;justify-content:center">'
   +'<span style="font:200 clamp(30px,8vw,46px)/1 \'Source Serif Pro\',Georgia,serif;white-space:nowrap">het<b style="font-weight:600">koershuis.</b></span></div>';
  d.kleur=kleur;
  d.onder='translateY('+H+'px)';
  d.bedekt='translateY('+(-dak)+'px)';
  d.weg='translateY('+(-hoog-2)+'px)';
  return d;
 }
 function naam(d){return d.firstChild.firstChild}

 // De balken van de browser (boven en onder) krijgen de achtergrondkleur van de pagina, niet die van het
 // gordijn. Die kleurt daarom mee: groen zodra het gordijn het beeld bedekt, en pas weer gewoon als het
 // helemaal weg is (een keer wisselen, anders knipperen de balken). Een laag achter de inhoud houdt de
 // pagina zelf intussen in haar eigen kleur. Als <style>, zodat het ook geldt voordat de pagina er is.
 var kleurMeta=null,kleurStijl=null;
 function balken(d){
  if(d&&!kleurStijl){
   kleurStijl=document.createElement('style');
   kleurStijl.textContent='html,body{background:'+d.kleur+' !important}body{position:relative;z-index:0}body::before{content:"";position:fixed;left:0;right:0;top:0;bottom:0;z-index:-1;background:var(--bg)}';
   kleurMeta=document.createElement('meta');kleurMeta.name='theme-color';kleurMeta.content=d.kleur;
   (document.head||document.documentElement).appendChild(kleurStijl);
   (document.head||document.documentElement).appendChild(kleurMeta);
  }
  if(!d&&kleurStijl){kleurStijl.remove();kleurMeta.remove();kleurStijl=kleurMeta=null}
 }

 // naGordijn(f): voert f uit zodra het gordijn helemaal weg is (zonder overgang meteen).
 // De dashboards beginnen daarmee pas dan met opbouwen en tellen.
 var voorbij=true,wachtenden=[];
 window.naGordijn=function(f){if(voorbij)f();else wachtenden.push(f)};
 function vrij(){if(voorbij)return;voorbij=true;wachtenden.splice(0).forEach(function(f){f()})}

 // Desktop: van dashboard naar dashboard veegt alleen het dashboard; de kop (naam, menu, Vernieuwen) blijft staan.
 // Later in de rij (olie, goud, bitcoin) komt het nieuwe van rechts, eerder in de rij van links. Niet op mobiel.
 // Dit gebruikt de paginaovergang van de browser; kent die dat niet, dan verschijnt de pagina gewoon.
 var DASH=/\/(olie|goud|bitcoin)(\.html)?$/,RIJ=['olie','goud','bitcoin'];
 var hier=(location.pathname.match(DASH)||[])[1],daar;
 if(hier){
  var B='::view-transition-',Z='cubic-bezier(.76,0,.24,1) both',v=document.createElement('style');
  v.textContent='@media (min-width:900px) and (prefers-reduced-motion:no-preference){'
   +'@view-transition{navigation:auto}'
   +'main{view-transition-name:dashboard}main>header{view-transition-name:kop}'
   +B+'group(*){animation:none}'+B+'old(*){display:none}'+B+'new(*){animation:none;mix-blend-mode:normal}'
   +B+'old(dashboard){display:block;mix-blend-mode:normal;animation:veeg-uit .52s '+Z+'}'
   +B+'new(dashboard){animation:veeg-in .52s '+Z+'}'
   +'html[data-veeg="terug"]'+B+'old(dashboard){animation-name:veeg-uit-terug}html[data-veeg="terug"]'+B+'new(dashboard){animation-name:veeg-in-terug}}'
   +'@keyframes veeg-uit{to{transform:translateX(-100vw)}}@keyframes veeg-in{from{transform:translateX(100vw)}}'
   +'@keyframes veeg-uit-terug{to{transform:translateX(100vw)}}@keyframes veeg-in-terug{from{transform:translateX(-100vw)}}';
  document.head.appendChild(v);
  // naar een andere pagina (startpagina, verversen): niet vegen
  addEventListener('pageswap',function(e){try{var h=(new URL(e.activation.entry.url).pathname.match(DASH)||[])[1];
   if(e.viewTransition&&(!h||h===hier))e.viewTransition.skipTransition()}catch(x){}});
  // ook bij de terug-knop (pagina uit het geheugen) de richting opnieuw bepalen
  addEventListener('pagereveal',function(){try{var h=(new URL(navigation.activation.from.url).pathname.match(DASH)||[])[1];
   if(h&&h!==hier)document.documentElement.setAttribute('data-veeg',RIJ.indexOf(hier)>RIJ.indexOf(h)?'vooruit':'terug')}catch(e){}});
  try{var van='';try{van=navigation.activation.from.url}catch(e){van=document.referrer}
   daar=(new URL(van).pathname.match(DASH)||[])[1]}catch(e){}
  if(daar&&daar!==hier&&!rustig&&'onpagereveal' in window&&matchMedia('(min-width:900px)').matches){
   window.veeg=true;voorbij=false;setTimeout(vrij,4000);
   document.documentElement.setAttribute('data-veeg',RIJ.indexOf(hier)>RIJ.indexOf(daar)?'vooruit':'terug');
   addEventListener('pagereveal',function(e){if(e.viewTransition)e.viewTransition.finished.then(vrij,vrij);else vrij()});
  }
 }

 // Aankomst: kwamen we hier met de overgang, dan schuift het gordijn verder weg.
 var aankomst=null;
 try{aankomst=sessionStorage.getItem(SLEUTEL);sessionStorage.removeItem(SLEUTEL)}catch(e){}
 if(aankomst&&!rustig&&Date.now()-aankomst<5000){
  var g=gordijn();g.style.top='0px';g.style.transform=g.bedekt;document.documentElement.appendChild(g);balken(g);
  voorbij=false;setTimeout(vrij,4000); // vangnet
  var open=false,openen=function(){
   if(open)return;open=true;
   setTimeout(function(){
    if(!g.animate){g.remove();balken(null);vrij();return}
    // Safari doet zelf even over de kleurwissel van de balken: daarom al terug terwijl het gordijn nog
    // onderweg is, zodat ze tegelijk met het gordijn klaar zijn.
    setTimeout(function(){balken(null)},480);
    naam(g).animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-30px)'}],{duration:380,easing:'ease-in',fill:'forwards'});
    g.animate([{transform:g.bedekt},{transform:g.weg}],{duration:750,delay:120,easing:ZACHT,fill:'forwards'}).onfinish=function(){g.remove();vrij()};
   },220);
  };
  // de startpagina wacht op de tekeningen, de dashboards op de opbouw van de pagina
  if(startpagina){addEventListener('load',openen);setTimeout(openen,700)}
  else{document.addEventListener('DOMContentLoaded',openen);setTimeout(openen,2500)}
 }

 // Vertrek: van de startpagina naar een dashboard, en van een dashboard naar de startpagina.
 var doelen=startpagina?'a[href="olie.html"],a[href="goud.html"],a[href="bitcoin.html"]':'a[href="index.html"]';
 var bezig=false;
 document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest(doelen);
  if(!a||rustig||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!document.body.animate)return;
  e.preventDefault();
  if(bezig)return;bezig=true;
  var g=gordijn();document.body.appendChild(g);
  naam(g).animate([{opacity:0,transform:'translateY(40px)'},{opacity:1,transform:'none'}],{duration:450,delay:280,easing:'ease-out',fill:'both'});
  g.animate([{transform:g.onder},{transform:g.bedekt}],{duration:650,easing:ZACHT,fill:'forwards'});
  setTimeout(function(){balken(g)},380); // ook hier voorlopen op de trage kleurwissel
  setTimeout(function(){
   try{sessionStorage.setItem(SLEUTEL,Date.now())}catch(x){}
   location.href=a.href;
  },820);
 });
 // terug met de knop van de browser: gordijn weghalen
 addEventListener('pageshow',function(e){if(!e.persisted)return;bezig=false;balken(null);var g=document.getElementById('gordijn');if(g)g.remove()});
})();
