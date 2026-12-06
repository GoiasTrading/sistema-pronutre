/* Pronutre · tema unificado — carregar no <head> (síncrono). Guarda a escolha em localStorage (vale para ERP, Mapa e Inteligência: mesma origem). */
(function(){
  var R=document.documentElement,p=location.pathname;
  var app=/\/mapa\//.test(p)?'mapa':/\/inteligencia\//.test(p)?'intel':'erp';
  function g(k){try{return localStorage.getItem(k)}catch(e){return null}}
  function s(k,v){try{localStorage.setItem(k,v)}catch(e){}}
  R.dataset.app=app;
  function apply(){
    var t=g('pn-tema')==='escuro'?'escuro':'claro',c=g('pn-cab')==='claro'?'claro':'verde';
    R.dataset.tema=t;R.dataset.cab=c;R.dataset.theme=t==='escuro'?'dark':'light';R.style.colorScheme=t==='escuro'?'dark':'light';
    try{document.dispatchEvent(new CustomEvent('pn-tema',{detail:{tema:t,cab:c}}))}catch(e){}
  }
  apply();
  window.PNTema={get:function(){return{tema:R.dataset.tema,cab:R.dataset.cab}},set:function(k,v){s('pn-'+k,v);apply();sync()},
    css:function(n){return getComputedStyle(R).getPropertyValue(n).trim()}};
  window.addEventListener('storage',function(e){if(e.key==='pn-tema'||e.key==='pn-cab'){apply();sync()}});

  var pop,btn;
  function sync(){if(!pop)return;var t=R.dataset.tema,c=R.dataset.cab;
    pop.querySelectorAll('[data-k]').forEach(function(b){b.setAttribute('aria-pressed',String(R.dataset[b.dataset.k]===b.dataset.v))})}
  function mount(){
    var h=document.querySelector('header.top');if(!h||h.querySelector('.pn-apbtn'))return;
    var host=h.querySelector('.wrap')||h;
    if(app!=='erp'&&!h.querySelector('.pn-back')){
      var a=document.createElement('a');a.className='pn-back';a.href='/#painel';a.title='Voltar ao ERP';a.setAttribute('aria-label','Voltar ao ERP');
      a.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg><span>ERP</span>';
      var bg=h.querySelector('.burger');bg?bg.after(a):h.insertBefore(a,h.firstChild);
    }
    btn=document.createElement('button');btn.type='button';btn.className='pn-apbtn';btn.setAttribute('aria-haspopup','true');btn.setAttribute('aria-expanded','false');
    btn.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3v18" /><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg><span>Aparência</span>';
    var anchor=app==='mapa'?h.querySelector('.clock'):app==='erp'?h.querySelector('#sigBtn'):null;
    anchor?anchor.before(btn):host.appendChild(btn);
    pop=document.createElement('div');pop.className='pn-ap';pop.setAttribute('role','dialog');pop.setAttribute('aria-label','Aparência');
    pop.innerHTML='<h4>Modo</h4><div class="seg"><button type="button" data-k="tema" data-v="claro">Claro</button><button type="button" data-k="tema" data-v="escuro">Escuro</button></div><h4>Cabeçalho</h4><div class="seg"><button type="button" data-k="cab" data-v="verde">Verde</button><button type="button" data-k="cab" data-v="claro">Claro</button></div>';
    document.body.appendChild(pop);sync();
    btn.onclick=function(e){e.stopPropagation();var on=!pop.classList.contains('on');
      if(on){var r=h.getBoundingClientRect();pop.style.top=Math.round(r.bottom+6)+'px'}
      pop.classList.toggle('on',on);btn.setAttribute('aria-expanded',String(on))};
    pop.onclick=function(e){var b=e.target.closest('[data-k]');if(b)window.PNTema.set(b.dataset.k,b.dataset.v);e.stopPropagation()};
    document.addEventListener('click',function(){pop.classList.remove('on');btn.setAttribute('aria-expanded','false')});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'){pop.classList.remove('on');btn.setAttribute('aria-expanded','false')}});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
