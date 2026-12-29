// Overgang van de startpagina naar een dashboard: een gordijn met een dak schuift omhoog
// over de pagina en schuift op het dashboard verder omhoog weg.
(function(){
 var SLEUTEL='overgang',ZACHT='cubic-bezier(.76,0,.24,1)';
 var rustig=matchMedia('(prefers-reduced-motion:reduce)').matches;
 function gordijn(){
  var donker=document.documentElement.getAttribute('data-theme')==='dark';
  var d=document.createElement('div'),dak='14vh';
  d.id='gordijn';d.setAttribute('aria-hidden','true');
  d.style.cssText='position:fixed;left:0;right:0;top:0;height:calc(100vh + '+dak+' + '+dak+');z-index:1000;display:flex;align-items:flex-start;justify-content:center;'
   +'background:'+(donker?'#1a2440':'#1C4F3C')+';color:'+(donker?'#edf2fb':'#FFEADB')+';-webkit-clip-path:polygon(0 '+dak+',50% 0,100% '+dak+',100% 100%,0 100%);clip-path:polygon(0 '+dak+',50% 0,100% '+dak+',100% 100%,0 100%);will-change:transform';
  d.innerHTML='<span style="margin-top:calc(50vh + '+dak+' - 24px);font:200 clamp(30px,8vw,46px)/1 \'Source Serif Pro\',Georgia,serif">het<b style="font-weight:600">koershuis.</b></span>';
  return d;
 }
 var OP='translateY(-14vh)';   // het hele scherm bedekt
 var aankomst=null;
 try{aankomst=sessionStorage.getItem(SLEUTEL);sessionStorage.removeItem(SLEUTEL)}catch(e){}
 var startpagina=!/(olie|bitcoin)\.html$/.test(location.pathname);

 if(!startpagina){
  if(!aankomst||rustig||Date.now()-aankomst>5000)return;
  var g=gordijn();g.style.transform=OP;document.documentElement.appendChild(g);
  var weg=false,open=function(){
   if(weg)return;weg=true;
   setTimeout(function(){
    if(!g.animate){g.remove();return}
    g.firstChild.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-30px)'}],{duration:380,easing:'ease-in',fill:'forwards'});
    g.animate([{transform:OP},{transform:'translateY(calc(-100% - 2px))'}],{duration:750,delay:120,easing:ZACHT,fill:'forwards'}).onfinish=function(){g.remove()};
   },220);
  };
  document.addEventListener('DOMContentLoaded',open);
  setTimeout(open,2500);
  return;
 }

 var bezig=false;
 document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest('a[href="olie.html"],a[href="bitcoin.html"]');
  if(!a||rustig||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!document.body.animate)return;
  e.preventDefault();
  if(bezig)return;bezig=true;
  var g=gordijn();document.body.appendChild(g);
  g.firstChild.animate([{opacity:0,transform:'translateY(40px)'},{opacity:1,transform:'none'}],{duration:450,delay:280,easing:'ease-out',fill:'both'});
  g.animate([{transform:'translateY(100vh)'},{transform:OP}],{duration:650,easing:ZACHT,fill:'forwards'});
  setTimeout(function(){
   try{sessionStorage.setItem(SLEUTEL,Date.now())}catch(x){}
   location.href=a.href;
  },820);
 });
 // terug met de knop van de browser: gordijn weghalen
 addEventListener('pageshow',function(){bezig=false;var g=document.getElementById('gordijn');if(g)g.remove()});
})();
