#!/usr/bin/env python3
"""Gera a DEMONSTRAÇÃO: roda a simulação de operação (tests/simulacao_30dias.py) até o dia 33 e monta um HTML único
(dist/pronutre-demo.html) com o sistema + o estado resultante já carregado e a data fixada em 06/02/2027.
Uso: python3 tools/gerar-demo.py"""
import sys, os, json, re, datetime as dt
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, os.path.join(RAIZ, 'tests'))
import simulacao_30dias as SM
from playwright.sync_api import sync_playwright
DIA_DEMO = 33
def estado():
    s = SM.servidor(); url = f'http://127.0.0.1:{s.server_address[1]}/sistema/prototipo-sem-firebase.html'
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=SM.CHROME, args=['--no-sandbox']); pg = b.new_page(viewport={'width': 1366, 'height': 900})
        pg.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort())
        pg.route('**/prototipo-sem-firebase.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=open(os.path.join(RAIZ, 'sistema', 'prototipo-sem-firebase.html'), encoding='utf-8').read().replace('window.__startApp=function(FB){', 'window.__startApp=function(FB){window.__ev=c=>eval(c);', 1)))
        def abrir(d):
            pg.clock.set_fixed_time(dt.datetime.combine(SM.INICIO + dt.timedelta(days=d), dt.time(9, 0))); pg.goto(url, wait_until='domcontentloaded'); SM.espera(pg); pg.wait_for_timeout(250)
        run = lambda js, a: pg.evaluate('([c,a])=>window.__ev(c)(a)', [js, a])
        abrir(0); pg.evaluate('()=>localStorage.clear()'); pg.goto(url, wait_until='domcontentloaded'); SM.espera(pg)
        pg.evaluate("document.querySelector('[data-v=painel]').click()"); pg.click('[data-a="limpar"]'); pg.click('#mYes'); pg.wait_for_timeout(300)
        ids = run(SM.JS_SETUP, {k: dict(c) for k, c in SM.NEG.items()}); mapa = {}
        for d in range(DIA_DEMO + 1):
            abrir(d); A = dict(ids=ids, cfg={k: {'frete': c['frete']} for k, c in SM.NEG.items()}, map=mapa,
                carregar=[g for g in SM.cargas if g['dia'] == d], entregar=[g for g in SM.cargas if g['entrega'] == d], pagarSaldo=[g for g in SM.cargas if g['pagaSaldo'] == d], receber=[g for g in SM.cargas if g['recebe'] == d])
            r = run(SM.JS_DIA, A); mapa.update({str(k): v for k, v in r['map'].items()})
            if r['erros']: print('avisos dia', d, r['erros'][:2])
        v = pg.evaluate("()=>localStorage.getItem('pronutre-erp-v5')"); b.close()
    s.shutdown(); return v
def montar(st):
    o = json.loads(st); alvo = o.get('S', o)
    for u in alvo.get('usuarios', []): u['sigAdiada'] = True      # não abrir o pedido de assinatura na demonstração
    st = json.dumps(o, ensure_ascii=False, separators=(',', ':'))
    h = open(os.path.join(RAIZ, 'sistema', 'prototipo-sem-firebase.html'), encoding='utf-8').read()
    def inl(m):
        f = os.path.normpath(os.path.join(RAIZ, 'sistema', m.group(1).split('?')[0])); return '<script>' + open(f, encoding='utf-8').read().replace('</script>', '<\\/script>') + '</script>'
    h = re.sub(r'<script src="(\.\./public/[^"]+)"></script>', inl, h)
    css = open(os.path.join(RAIZ, 'public', 'tema', 'pronutre-tema.css'), encoding='utf-8').read()
    h = re.sub(r'<link rel="stylesheet" href="\.\./public/tema/pronutre-tema.css[^"]*">', lambda m: '<style>' + css + '</style>', h)
    h = re.sub(r'<link rel="manifest"[^>]*>|<link rel="apple-touch-icon"[^>]*>', '', h)
    base = dt.datetime.combine(SM.INICIO + dt.timedelta(days=DIA_DEMO), dt.time(9, 0))
    pre = ('<script>(function(){var T0=%d,R0=Date.now(),RD=Date;function F(){var a=arguments;if(!a.length)return new RD(T0+(RD.now()-R0));return new(Function.prototype.bind.apply(RD,[null].concat([].slice.call(a))))}F.prototype=RD.prototype;F.now=function(){return T0+(RD.now()-R0)};F.parse=RD.parse;F.UTC=RD.UTC;window.Date=F;'
           'var K="pronutre-erp-v5",V="demo-2026-12-10";var ST=%s;try{if(localStorage.getItem("pronutre-demo")!==V){localStorage.setItem(K,ST);localStorage.setItem("pronutre-demo",V)}}catch(e){var m={};m[K]=ST;var S={getItem:function(k){return k in m?m[k]:null},setItem:function(k,v){m[k]=String(v)},removeItem:function(k){delete m[k]},clear:function(){m={}},key:function(i){return Object.keys(m)[i]||null},get length(){return Object.keys(m).length}};try{Object.defineProperty(window,"localStorage",{value:S,configurable:true})}catch(e2){}}'
           'document.addEventListener("DOMContentLoaded",function(){var b=document.createElement("div");b.style.cssText="position:fixed;left:0;right:0;bottom:0;z-index:99999;background:#1f3d2b;color:#f4efe2;font:12px/1.3 sans-serif;padding:5px 10px;text-align:center;opacity:.93;pointer-events:none";b.textContent="DEMONSTRAÇÃO · 33 dias de operação simulada (150 cargas, 5 caminhões/dia, farelo e milho) · data fixada em 06/02/2027 · dados fictícios";document.body.appendChild(b)})})();</script>') % (int(base.timestamp() * 1000) - 3 * 3600 * 1000 + 3 * 3600 * 1000, json.dumps(st))
    import base64
    for n in ('logo-creme', 'logo-verde', 'selo-creme', 'selo-verde'):
        uri = 'data:image/png;base64,' + base64.b64encode(open(os.path.join(RAIZ, 'public', 'tema', n + '.png'), 'rb').read()).decode()
        h = re.sub(r"[\w./-]*tema/" + n + r"\.png", lambda m: uri, h)
    h = re.sub(r'<title>.*?</title>', '<title>Pronutre ERP · demonstração com 33 dias de operação simulada</title><meta name="claude:search" content="Demonstração do ERP de gestão de uma trading de commodities agrícolas (farelo e milho), já carregada com 33 dias de operação simulada: 150 cargas, contratos, fretes, impostos de CBS e ICMS, DRE e fluxo de caixa. Navega-se pelo menu lateral (painel, negócios, cargas, financeiro, impostos). Visual verde escuro e creme, parecido com um ERP corporativo. Todos os dados são fictícios.">', h, 1, flags=re.S)
    h = h.replace('<head>', '<head>' + pre, 1)
    os.makedirs(os.path.join(RAIZ, 'dist'), exist_ok=True); out = os.path.join(RAIZ, 'dist', 'pronutre-demo.html'); open(out, 'w', encoding='utf-8').write(h); return out
if __name__ == '__main__':
    st = estado(); print('estado:', len(st) // 1024, 'KB'); o = montar(st); print(o, os.path.getsize(o) // 1024, 'KB')
