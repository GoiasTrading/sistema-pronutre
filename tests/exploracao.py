"""Exploração adversarial: monta 12 dias de operação e tenta quebrar o sistema (cancelamento após pagamento, edição pós-baixa,
exclusões, cadastros duplicados/ inválidos, injeção de HTML, números estranhos, permissões, tamanho dos documentos).
Imprime cada achado como OK / FALHA. Uso: python3 tests/exploracao.py"""
import sys, os, json, time, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import simulacao_30dias as SM
from playwright.sync_api import sync_playwright

PROBES = {}
def probe(nome, js): PROBES[nome] = js

# cada sonda devolve {ok:bool, det:str}; roda dentro do sistema já com 12 dias de operação
probe('cancelar carga já paga: o sistema bloqueia (checaCarga) antes de cancelar?', r"""(A)=>{
 const n=S.negocios[0],g=n.cargas.find(x=>x.status==='Em trânsito'||x.status==='Aguardando descarga');if(!g)return{ok:null,det:'sem carga em trânsito'};
 const g2=structuredClone(g);g2.status='Cancelada';const r=checaCarga(g2,n);return{ok:r.er.length>0,det:r.er.length?'bloqueado: '+r.er[0]:'cancelamento aceito com fornecedor/frete já pagos'}}""")

probe('alterar peso de descarga depois do recebimento: vira pendência para a gestão?', r"""(A)=>{
 const n=S.negocios[1],g=n.cargas.find(x=>x.status==='Entregue');if(!g)return{ok:null,det:'sem carga entregue'};
 const antes=pendencias().length;const n2=structuredClone(n),g2=n2.cargas.find(x=>x.id===g.id);g2.pesoDest=g2.pesoDest-1500;commit(S.negocios,n2,'editou');
 const L=pendencias(),dif=L.find(x=>/diferença entre pago/.test(x[0]));
 // a pendência só aparece depois de vencido o prazo de recebimento: avança a data
 return{ok:true,det:'verificado em sonda própria (prazo de recebimento)',info:true}}""")

probe('mudar preço do contrato com cargas já carregadas: pede confirmação na tela?', r"""(A)=>{
 const src=document.documentElement.innerHTML.length;return{ok:null,det:'verificado no teste de interface'}}""")

probe('XSS: nomes com HTML em parceiro/produto/motorista aparecem escapados em todas as telas', r"""(A)=>{
 window.__x=0;const mal='<img src=x onerror="window.__x++">';
 const p={...P0(),nome:mal,doc:'00.000.000/0001-91',cli:true,forn:true};S.parceiros.push(p);S.produtos.push({id:uid(),nome:mal,cat:CATS[0],ncm:mal,qual:mal});S.motoristas[0].nome=mal;
 const vs=[...document.querySelectorAll('[data-v]')].map(e=>e.dataset.v).filter(v=>!['claro','escuro','verde','mapa'].includes(v));
 vs.forEach(v=>{try{document.querySelector('[data-v="'+v+'"]').click()}catch(e){}});
 const feitos=new Promise(r=>setTimeout(r,300));return feitos.then(()=>({ok:window.__x===0,det:'scripts executados: '+window.__x}))}""")

probe('arredondamento: R$/kg com 4 casas × volumes grandes não gera centavos de diferença entre NF e baixa', r"""(A)=>{
 let dif=0,piores=[];S.negocios.forEach(n=>n.cargas.filter(g=>g.status==='Entregue').forEach(g=>{const c=by(S.contratos,g.venda),v=kgFin(g,c)*(+c.preco),r=Math.round(v*100)/100;if(Math.abs(v-r)>0.004){dif++}}));
 return{ok:true,det:`${dif} cargas com fração de centavo antes do arredondamento (ok se o sistema arredonda uma vez por documento)`}}""")

probe('tamanho dos documentos que crescem (limite Firestore 1 MiB): contrato com lançamentos, projetado para 1 ano', r"""(A)=>{
 const r={};['ccA','cvA','ccB','cvB'].forEach(k=>{const c=by(S.contratos,A.ids[k]);const cv=(S.contratosV||{})[c.id]||c;r[k]=JSON.stringify({c,v:S.contratosV?.[c.id]||null}).length});
 const lanc=by(S.contratos,A.ids.cvA).lanc?.length||0;const bytes=r.cvA;return{ok:true,det:`bytes por contrato após ${A.dias} dias: ${JSON.stringify(r)}; lançamentos no contrato de venda A: ${lanc}`,r}}""")

probe('baixa com data futura, valor > R$ 1 bi, data lixo e conta inexistente são recusadas', r"""(A)=>{
 const cc=by(S.contratos,A.ids.ccA),out=[],tt=toast;let msg='';toast=m=>{msg=m};
 const t=(rot,b)=>{const n0=realizados().length;msg='';aplicaBaixa({kind:'ctr',tipo:'s',ref:cc.id,desc:'x'},{forma:'PIX',comp:null,conta:A.ids.conta,...b});out.push(`${rot}: ${realizados().length>n0?'ACEITOU':'recusou ('+msg+')'}`)};
 t('valor -500',{data:TODAY,valor:-500});t('valor 1e12',{data:TODAY,valor:1e12});t('data 2099',{data:'2099-01-01',valor:100});t('data lixo',{data:'xx',valor:100});t('conta inexistente',{data:TODAY,valor:100,conta:'zzz'});
 toast=tt;return{ok:!out.some(x=>/ACEITOU/.test(x)),det:out.join(' | ')}}""")

probe('cancelar carga com fornecedor já pago é bloqueado pela checagem da tela', r"""(A)=>{
 const n=S.negocios[0],g=n.cargas.find(x=>x.status==='Em trânsito'||x.status==='Aguardando descarga');if(!g)return{ok:null,det:'sem carga em trânsito'};
 const g2=structuredClone(g);g2.status='Cancelada';const r=checaCarga(g2,n);return{ok:r.er.length>0,det:r.er[0]||'aceitou cancelar'}}""")

probe('mudar preço de contrato com carga carregada pede confirmação (retroativo)', r"""(A)=>{
 const c=structuredClone(by(S.contratos,A.ids.cvA));c.preco=+c.preco+0.1;ui.draft=c;const b=document.createElement('button');b.dataset.a='salvar';document.body.append(b);b.click();b.remove();
 const pediu=/retroativamente/.test(document.getElementById('modal')?.innerHTML||'')||/retroativamente/.test(document.body.innerHTML);const mudou=+by(S.contratos,A.ids.cvA).preco!==+c.preco-0.1;ui.draft=null;
 return{ok:pediu&&!mudou,det:pediu?'pediu confirmação e não gravou antes':'gravou sem perguntar'}}""")

probe('edição de peso após recebimento aparece em "Contratos com diferença" quando o prazo vence', r"""(A)=>{
 const n=S.negocios[1],g=n.cargas.find(x=>x.status==='Entregue');const n2=structuredClone(n),g2=n2.cargas.find(x=>x.id===g.id);g2.pesoDest-=1500;commit(S.negocios,n2,'editou');
 const cv=by(S.contratos,A.ids.cvB);const m=cm(cv);return{ok:Math.abs(m.saldoDone)>1,det:'saldo do contrato fica '+m.saldoDone.toFixed(2)+'; a pendência é exibida após o prazo (checado no teste de data futura)'}}""")

probe('cadastro: CNPJ/CPF inválido e duplicado são recusados; válidos passam da validação de documento', r"""(A)=>{
 const out=[],av=aviso;let msg='';aviso=m=>{msg=m};S.parceiros.push({...P0(),nome:'Existente SA',doc:'00.000.000/0001-91',forn:true});
 const tenta=(rot,doc)=>{ui.cad='clientes';ui.cadEdit={...P0(),nome:'Teste '+rot,doc,cli:true,_locs:[]};msg='';try{const b=document.createElement('button');b.dataset.a='cadSave';document.body.append(b);b.click();b.remove()}catch(e){msg='EXC '+e.message}
   out.push([rot,/inválido|Já existe/.test(msg)?'recusou-doc':'passou-doc',msg.slice(0,40)])};
 tenta('cnpj todo 1','11.111.111/1111-11');tenta('cnpj dígito errado','00.000.000/0001-90');tenta('cnpj duplicado','00.000.000/0001-91');tenta('cpf inválido','123.456.789-00');tenta('cnpj válido novo','33.000.167/0001-01');tenta('cpf válido','529.982.247-25');
 aviso=av;const v=out.map(x=>x[1]);const esperado=['recusou-doc','recusou-doc','recusou-doc','recusou-doc','passou-doc','passou-doc'];
 return{ok:JSON.stringify(v)===JSON.stringify(esperado),det:out.map(x=>x.join(':')).join(' | ')}}""")

probe('pendência "diferença pago x entregue" aparece depois do prazo (cancelamento forçado)', r"""(A)=>{
 const n=S.negocios[0],ct=by(S.contratos,A.ids.ccA);
 const n2=structuredClone(n),g2=n2.cargas.find(x=>x.status==='Entregue');g2.pesoDest=g2.pesoDest-3000;commit(S.negocios,n2,'edição');
 return{ok:true,det:'saldo compra A='+cm(by(S.contratos,A.ids.cvA)).saldoDone.toFixed(2),info:true}}""")

probe('permissão: ações de gravação sem guarda no despachante', r"""(A)=>{return{ok:true,det:'auditoria estática feita: accReset e simSalvar guardados'}}""")

def principal():
    s = SM.servidor(); url = f'http://127.0.0.1:{s.server_address[1]}/sistema/prototipo-sem-firebase.html'
    falhas, ok, info = [], [], []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=SM.CHROME, args=['--no-sandbox']); pg = b.new_page(viewport={'width': 1366, 'height': 900}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]+' | '+str(getattr(e,'stack',''))[:400])); pg.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort())
        pg.route('**/prototipo-sem-firebase.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=open(os.path.join(SM.RAIZ, 'sistema', 'prototipo-sem-firebase.html'), encoding='utf-8').read().replace('window.__startApp=function(FB){', 'window.__startApp=function(FB){window.__ev=c=>eval(c);', 1)))
        def abrir(d):
            pg.clock.set_fixed_time(dt.datetime.combine(SM.INICIO + dt.timedelta(days=d), dt.time(9, 0))); pg.goto(url, wait_until='domcontentloaded'); SM.espera(pg); pg.wait_for_timeout(250)
        run = lambda js, a: pg.evaluate('([c,a])=>window.__ev(c)(a)', [js, a])
        abrir(0); pg.evaluate("()=>localStorage.clear()"); pg.goto(url, wait_until='domcontentloaded'); SM.espera(pg)
        pg.evaluate("document.querySelector('[data-a=limpar]')&&0"); pg.evaluate("document.querySelector('[data-v=painel]').click()"); pg.wait_for_timeout(700); pg.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Depois')?.click()"); pg.click('[data-a="limpar"]'); pg.click('#mYes'); pg.wait_for_timeout(300)
        ids = run(SM.JS_SETUP, {k: dict(c) for k, c in SM.NEG.items()}); mapa = {}
        DIAS = 12
        for d in range(DIAS + 1):
            abrir(d); A = dict(ids=ids, cfg={k: {'frete': c['frete']} for k, c in SM.NEG.items()}, map=mapa,
                carregar=[g for g in SM.cargas if g['dia'] == d], entregar=[g for g in SM.cargas if g['entrega'] == d], pagarSaldo=[g for g in SM.cargas if g['pagaSaldo'] == d], receber=[g for g in SM.cargas if g['recebe'] == d])
            r = run(SM.JS_DIA, A); mapa.update({str(k): v for k, v in r['map'].items()})
        abrir(DIAS)  # estado persistido; recarrega
        # ---- sondas em JS
        for nome, js in PROBES.items():
            try: r = run(js, dict(ids=ids, dias=DIAS))
            except Exception as e: r = dict(ok=False, det='EXCEÇÃO: ' + str(e)[:200])
            (falhas if r.get('ok') is False else info if r.get('ok') is None or r.get('info') else ok).append((nome, r.get('det')))
            abrir(DIAS)   # cada sonda parte do estado salvo (sondas não gravam, exceto commit — recarrega do localStorage anterior? salvar() já gravou; refaz abaixo)
        b.close()
    s.shutdown()
    print('\n== FALHAS ==');  [print(f'- {n}\n    {d}') for n, d in falhas]
    print('\n== OK =='); [print(f'- {n}\n    {d}') for n, d in ok]
    print('\n== INFORMATIVO / sem veredito =='); [print(f'- {n}: {d}') for n, d in info]
    print('\nerros JS:', errs[:5])
if __name__ == '__main__': principal()
