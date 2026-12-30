// Overgang tussen de startpagina en een dashboard (heen en terug): een gordijn met een dak
// schuift omhoog over de pagina en schuift op de volgende pagina verder omhoog weg.
// In de app op het beginscherm van een iPhone vervaagt iOS de bovenrand: de kop moet daar lager.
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
  var donker=thema==='dark',kleur=donker?'#1a2440':'#1C4F3C';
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
