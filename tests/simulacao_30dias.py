"""Simulação de 30 dias de operação real (5 caminhões/dia, ~6 dias da carga até a descarga) no ERP de verdade.
Roda o protótipo num Chrome sem tela, dia a dia (relógio do navegador fixado em cada dia), executando as mesmas
funções do sistema (checagens de carga, baixas, apuração, DRE...) e comparando os resultados com um cálculo
independente feito aqui em Python. Uso: python3 tests/simulacao_30dias.py  (CHROME=/caminho/chrome se preciso)"""
import datetime as dt, functools, http.server, json, os, random, socketserver, sys, threading, time
from playwright.sync_api import sync_playwright

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
INICIO = dt.date(2027, 1, 4); DIAS = 30; ATE = 48           # simula até o dia 48 (últimos recebimentos)
CBS_FRETE = 11.2; CBS = 4.48
rnd = random.Random(2027)

# ------------------------------------------------------------------ plano (o que acontece em cada dia)
NEG = {'A': dict(nome='Farelo de algodão', pc=1.40, pv=1.58, frete=120.0, por_dia=3, icmsC=7, icmsV=7, cbsC=CBS, cbsV=CBS, fun=0, prazoR=7),
       'B': dict(nome='Milho em grão', pc=0.95, pv=1.12, frete=90.0, por_dia=2, icmsC=0, icmsV=0, cbsC=0, cbsV=CBS, fun=1.5, prazoR=0)}
cargas, cont = [], 0
for d in range(DIAS):
    for k, c in NEG.items():
        for _ in range(c['por_dia']):
            po = round(rnd.gauss(36800, 250)); trans = rnd.choice([5, 6, 6, 6, 7])
            pd = round(po * (1 - rnd.uniform(0.0005, 0.0025)))
            u = round(rnd.uniform(12.5, 15.5), 1) if k == 'B' else None
            oc = 350.0 if rnd.random() < 0.05 else 0.0
            cargas.append(dict(id=cont, neg=k, dia=d, entrega=d + trans, po=po, pd=pd, u=u, oc=oc, caminhao=cont % 60,
                               nfC=str(100000 + cont), nfV=str(500000 + cont), tkC='TC%05d' % cont, tkD='TD%05d' % cont)); cont += 1

def f2(x): return round(x + 1e-9, 2)
for g in cargas:
    c = NEG[g['neg']]
    g['kgC'] = g['po'] - (g['po'] * max(0, g['u'] - 14) / 100 if g['u'] else 0)
    g['kgV'] = g['pd']
    g['valC'] = f2(g['kgC'] * c['pc']); g['valV'] = f2(g['kgV'] * c['pv'])
    g['frBase'] = c['frete'] * g['po'] / 1000
    g['adF'] = f2(g['frBase'] * .8); g['salF'] = f2(g['frBase'] * .2 + g['oc'])
    g['recebe'] = g['entrega'] + c['prazoR']
    g['pagaSaldo'] = g['entrega'] + 5

# ------------------------------------------------------------------ oráculo (cálculo independente)
def oraculo():
    O = {}
    for k, c in NEG.items():
        L = [g for g in cargas if g['neg'] == k]
        rec = sum(g['kgV'] * c['pv'] for g in L); extraV = (0.5 / 60 if k == 'A' else 0)       # comissão R$0,50/saca só no farelo
        recX = sum(g['pd'] * extraV for g in L)
        comp = sum(g['kgC'] * c['pc'] for g in L); compX = sum(g['po'] * c['pc'] * c['fun'] / 100 for g in L)
        fr = sum(g['frBase'] + g['oc'] for g in L)
        t = {}
        for nome, rv, rc in (('icms', c['icmsV'], c['icmsC']), ('cbs', c['cbsV'], c['cbsC'])):
            deb = sum(g['kgV'] * c['pv'] * rv / 100 for g in L)
            cred = sum(g['kgC'] * c['pc'] * rc / 100 for g in L) + (fr * CBS_FRETE / 100 if nome == 'cbs' else 0)
            t[nome] = max(0, deb - cred)
        il = sum(t.values())
        O[k] = dict(kgEnt=sum(g['pd'] for g in L), quebra=sum(g['po'] - g['pd'] for g in L), rRec=rec - recX, rComp=comp + compX, rFr=fr, rImpL=il,
                    rRes=rec - recX - comp - compX - fr - il)
    # apuração mensal (documentos por mês da data de carregamento)
    meses = {}
    for g in cargas:
        c = NEG[g['neg']]; m = (INICIO + dt.timedelta(days=g['dia'])).strftime('%Y-%m'); x = meses.setdefault(m, dict(icms=[0, 0], cbs=[0, 0], fun=0))
        x['icms'][1] += g['kgV'] * c['pv'] * c['icmsV'] / 100; x['icms'][0] += g['kgC'] * c['pc'] * c['icmsC'] / 100
        x['cbs'][1] += g['kgV'] * c['pv'] * c['cbsV'] / 100; x['cbs'][0] += g['kgC'] * c['pc'] * c['cbsC'] / 100 + (g['frBase'] + g['oc']) * CBS_FRETE / 100
        x['fun'] += g['po'] * c['pc'] * c['fun'] / 100
    ap, sc = {}, dict(icms=0, cbs=0)
    for m in sorted(meses):
        ap[m] = {}
        for t in ('icms', 'cbs'):
            cred, deb = meses[m][t]; sd = sc[t] + cred - deb
            ap[m][t] = dict(deb=deb, cred=cred, ant=sc[t], rec=-sd if sd < 0 else 0, transp=sd if sd > 0 else 0); sc[t] = sd if sd > 0 else 0
        ap[m]['fun'] = meses[m]['fun']
    O['ap'] = ap
    O['pago'] = dict(forn=sum(g['valC'] for g in cargas), fretes=sum(g['adF'] + g['salF'] for g in cargas), recebido=sum(g['valV'] for g in cargas))
    return O

# ------------------------------------------------------------------ JavaScript executado DENTRO do sistema (mesmas funções da tela)
JS_SETUP = r"""(A)=>{
 const ids={}, mk=(o)=>o;
 const forn1={...P0(),nome:'Esmagadora Centro-Oeste Ltda',fantasia:'Esmagadora CO',tipo:'PJ',doc:'12.345.678/0001-90',forn:true,cidade:'Rondonópolis',uf:'MT'};
 const forn2={...P0(),nome:'Fazenda Santa Luzia',tipo:'PF',doc:'123.456.789-09',forn:true,cidade:'Sorriso',uf:'MT'};
 const cli1={...P0(),nome:'Nutriforte Rações Ltda',fantasia:'Nutriforte',tipo:'PJ',doc:'98.765.432/0001-10',cli:true,cidade:'Maringá',uf:'PR'};
 const cli2={...P0(),nome:'Confinamento Boa Vista Ltda',tipo:'PJ',doc:'11.222.333/0001-44',cli:true,cidade:'Rio Verde',uf:'GO'};
 const tr={...P0(),nome:'Transportes Rodobem Ltda',fantasia:'Rodobem',tipo:'PJ',doc:'55.666.777/0001-88',transp:true,cidade:'Rondonópolis',uf:'MT'};
 S.parceiros.push(forn1,forn2,cli1,cli2,tr); Object.assign(ids,{forn1:forn1.id,forn2:forn2.id,cli1:cli1.id,cli2:cli2.id,tr:tr.id});
 const loc=(p,nome,o,d,cid,uf)=>{const l={...L0(),nome,parc:p.id,orig:o,dest:d,cidade:cid,uf};S.locais.push(l);return l.id};
 ids.l1=loc(forn1,'Esmagadora CO – fábrica',true,false,'Rondonópolis','MT'); ids.l2=loc(forn2,'Fazenda Santa Luzia – sede',true,false,'Sorriso','MT');
 ids.l3=loc(cli1,'Nutriforte – fábrica',false,true,'Maringá','PR'); ids.l4=loc(cli2,'Confinamento Boa Vista',false,true,'Rio Verde','GO');
 const mo=[]; for(let i=0;i<60;i++){const m={...M0(),nome:'Motorista '+(i+1),transp:tr.id,cam:{...M0().cam,tipo:'Bitrem',cavalo:'SIM'+String(1000+i),c1:'SIC'+String(1000+i),c2:'SID'+String(1000+i),liq:37000,pbtc:57000}};mo.push(m.id);S.motoristas.push(m)}
 ids.mot=mo;
 const co={...C0(),nome:'Paulo Mendes Corretagens',tipo:'PJ'};S.corretores.push(co);ids.corr=co.id;
 const conta={id:uid(),nome:'Conta movimento',banco:'Sicoob',ag:'3001',conta:'1-1',filial:F0.id,saldoIni:3000000,dataIni:'2027-01-01',ativa:true};S.contas.push(conta);ids.conta=conta.id;
 const prod=n=>S.produtos.find(p=>p.nome.startsWith(n)); const pF=prod('Farelo'),pM=prod('Milho');
 const imp=(arr)=>arr.map(([nome,valor])=>({id:uid(),nome,modo:'%',valor}));
 const sug=(tipoOp,pr,pt)=>MT.sugerir({data:'2027-01-04',prod:pr,tipoOp,parteDoc:pt.doc}).linhas.map(l=>({id:uid(),...l}));
 ids.mt={};
 const mkC=(tipo,n,o)=>Object.assign(blankC(tipo,n),{status:'Em execução',ini:'2027-01-01',fim:'2027-03-31'},o);
 const ccA=mkC('compra',1,{prod:pF.id,parte:forn1.id,local:ids.l1,volKg:3500000,preco:A.A.pc,pag:{modo:PAG.compra[1],dias:0,base:'origem',cond:''},qualEd:true,qual:[]});
 ccA.impostos=[...sug('compra',pF,forn1),...imp([['ICMS',A.A.icmsC]])];
 const cvA=mkC('venda',1,{prod:pF.id,parte:cli1.id,local:ids.l3,volKg:3500000,preco:A.A.pv,pag:{modo:PAG.venda[2],dias:A.A.prazoR,base:'destino',cond:''},qualEd:true,qual:[],custos:[{id:uid(),nome:'Comissão do corretor',modo:'R$/sc',valor:0.5,corr:co.id}]});
 cvA.impostos=[...sug('venda',pF,cli1),...imp([['ICMS',A.A.icmsV]])];
 const ccB=mkC('compra',2,{prod:pM.id,parte:forn2.id,local:ids.l2,volKg:2300000,preco:A.B.pc,pag:{modo:PAG.compra[1],dias:0,base:'origem',cond:''},qualEd:true,qual:[{nome:'Umidade',pad:14,tipo:'max',desc:true,modo:'lin'}]});
 ccB.impostos=sug('compra',pM,forn2);
 const cvB=mkC('venda',2,{prod:pM.id,parte:cli2.id,local:ids.l4,volKg:2300000,preco:A.B.pv,pag:{modo:PAG.venda[1],dias:0,base:'destino',cond:''},qualEd:true,qual:[]});
 cvB.impostos=[...sug('venda',pM,cli2),...(A.B.icmsV?imp([['ICMS',A.B.icmsV]]):[])];
 ids.mtLinhas={ccA:ccA.impostos.map(x=>[x.nome,x.valor,x.regra||'']),cvA:cvA.impostos.map(x=>[x.nome,x.valor,x.regra||'']),ccB:ccB.impostos.map(x=>[x.nome,x.valor,x.regra||'']),cvB:cvB.impostos.map(x=>[x.nome,x.valor,x.regra||''])};
 S.contratos.push(ccA,cvA,ccB,cvB);Object.assign(ids,{ccA:ccA.id,cvA:cvA.id,ccB:ccB.id,cvB:cvB.id});
 const mkN=(n,cc,cv,pr,kg,frete,km)=>{const x=blankN(n);const ro={...R0(),nome:'Rota',modal:'Transportadora',transp:tr.id,origem:'Origem',destino:'Destino',km,kg,frete:{base:frete,impModo:'R$/t',imp:0,fixo:0},ad:80,dias:6,aloc:'venda',cap:37000};
   Object.assign(x,{status:'Em execução',prod:pr.id,compras:[{cid:cc.id,kg}],vendas:[{cid:cv.id,kg}],rotas:[ro]});return x};
 const nA=mkN(1,ccA,cvA,pF,3500000,A.A.frete,1150),nB=mkN(2,ccB,cvB,pM,2300000,A.B.frete,950);
 S.negocios.push(nA,nB);ids.nA=nA.id;ids.nB=nB.id;ids.rA=nA.rotas[0].id;ids.rB=nB.rotas[0].id;
 S.cfg.frCred=true;S.cfg.cbsAl=11.2;
 save();return ids}"""

JS_DIA = r"""(A)=>{
 const ids=A.ids, erros=[], rend=render; render=()=>{}; const tg=toast; toast=()=>{};
 const chk=(L,st,g,n)=>{g.status=st;const x=n.cargas.filter(c=>c.id!==g.id);n.cargas=[...x,g];const r=checaCarga(g,n);r.er.forEach(e=>erros.push(`carga ${L.id} ${st}: ${e}`));r.tk.forEach(t=>erros.push(`carga ${L.id} ${st}: ticket repetido ${t.num}`))};
 try{
 A.carregar.forEach(L=>{const n=structuredClone(by(S.negocios,ids['n'+L.neg])),c=A.cfg[L.neg];
   const g=blankG(n.cargas.reduce((m,x)=>Math.max(m,x.num),0)+1);
   Object.assign(g,{data:TODAY,compra:ids['cc'+L.neg],venda:ids['cv'+L.neg],rota:ids['r'+L.neg],modal:'Transportadora',transp:ids.tr,mot:ids.mot[L.caminhao],freteT:c.frete,ad:80});
   chk(L,'Indo carregar',g,n);chk(L,'Carregando',g,n);
   Object.assign(g,{pesoOrig:L.po,tkC:L.tkC,nfC:L.nfC,nfV:L.nfV,docs:[{id:uid(),cat:'Ticket de carregamento',nome:'ticket.jpg',fileId:'x'},{id:uid(),cat:'NF de compra',nome:'nf.pdf',fileId:'x'},{id:uid(),cat:'NF de venda',nome:'nfv.pdf',fileId:'x'}]});
   if(L.u!=null)g.clC={Umidade:L.u};
   if(L.oc)g.ocorr=[{id:uid(),nome:'Diária (atraso na descarga)',modo:'R$',valor:L.oc}];
   chk(L,'Em trânsito',g,n);commit(S.negocios,n,`Carga ${g.num} lançada`);
   const cc=by(S.contratos,ids['cc'+L.neg]);
   aplicaBaixa({kind:'ctr',tipo:'s',ref:cc.id,desc:`${cc.cod} · ${pn(cc.parte)}`},{data:TODAY,valor:L.valC,forma:'PIX',comp:null,conta:ids.conta});
   const n2=by(S.negocios,n.id),g2=n2.cargas.find(x=>x.id===g.id);
   aplicaBaixa({kind:'adF',tipo:'s',neg:n2.id,gid:g2.id,desc:`${n2.cod} · adiantamento frete carga ${g2.num}`},{data:TODAY,valor:L.adF,forma:'PIX',comp:null,conta:ids.conta});
   L._gid=g.id;A.map[L.id]={neg:n2.id,gid:g.id}});
 A.entregar.forEach(L=>{const m=A.map[L.id],n=structuredClone(by(S.negocios,m.neg)),g=n.cargas.find(x=>x.id===m.gid);
   chk(L,'Aguardando descarga',g,n);
   Object.assign(g,{pesoDest:L.pd,tkD:L.tkD,dataEnt:TODAY});g.docs=[...g.docs,{id:uid(),cat:'Ticket de descarga',nome:'td.jpg',fileId:'x'}];
   chk(L,'Entregue',g,n);commit(S.negocios,n,`Carga ${g.num} alterada`)});
 A.pagarSaldo.forEach(L=>{const m=A.map[L.id],n=by(S.negocios,m.neg),g=n.cargas.find(x=>x.id===m.gid);
   aplicaBaixa({kind:'salF',tipo:'s',neg:n.id,gid:g.id,desc:`${n.cod} · saldo frete carga ${g.num}`},{data:TODAY,valor:L.salF,forma:'PIX',comp:null,conta:ids.conta})});
 A.receber.forEach(L=>{const cv=by(S.contratos,ids['cv'+L.neg]);
   aplicaBaixa({kind:'ctr',tipo:'e',ref:cv.id,desc:`${cv.cod} · ${pn(cv.parte)}`},{data:TODAY,valor:L.valV,forma:'PIX',comp:null,conta:ids.conta})});
 }finally{render=rend;toast=tg}
 save();return {erros,map:A.map}}"""

JS_FIM = r"""(A)=>{
 const ids=A.ids,out={};
 out.neg={};['nA','nB'].forEach(k=>{const r=calcNeg(by(S.negocios,ids[k]));out.neg[k]={kgEnt:r.kgEnt,quebra:r.quebra,rRec:r.rRec,rComp:r.rComp,rFr:r.rFr,rImpL:r.rImpL,rRes:r.rRes,cnt:r.cnt}});
 out.ctr={};['ccA','cvA','ccB','cvB'].forEach(k=>{const m=cm(by(S.contratos,ids[k]));out.ctr[k]={done:m.done,tran:m.tran,rest:m.rest,vDone:m.vDone,pago:m.pago,saldoDone:m.saldoDone}});
 out.ap={};A.meses.forEach(m=>{const r=apurar(undefined,m);out.ap[m]={icms:r.icms,cbs:r.cbs,fun:r.fun.ret}});
 const rz=realizados(undefined);out.rz={e:rz.filter(x=>x.tipo==='e').reduce((a,x)=>a+x.v,0),s:rz.filter(x=>x.tipo==='s').reduce((a,x)=>a+x.v,0),n:rz.length};
 out.cargas=S.negocios.reduce((a,n)=>a+n.cargas.length,0);out.entregues=S.negocios.reduce((a,n)=>a+n.cargas.filter(g=>g.status==='Entregue').length,0);
 out.pend=(typeof pendencias==='function')?pendencias().length:null;
 out.tam=JSON.stringify(S).length;out.hist=S.log.length;
 // salvaguardas: tentativas que o sistema deve recusar
 const t={};
 const nA=by(S.negocios,ids.nA),dupNf=blankG(999);Object.assign(dupNf,{status:'Em trânsito',compra:ids.ccA,venda:ids.cvA,mot:ids.mot[0],pesoOrig:30000,tkC:'ZZ1',nfC:A.nfDup,docs:[{cat:'Ticket de carregamento'},{cat:'NF de compra'}],transp:ids.tr,modal:'Transportadora'});
 t.nfDuplicada=checaCarga(dupNf,nA).er.length>0;
 const noAr=(()=>{for(const n of S.negocios)for(const g of n.cargas)if(ABERTA(g))return g;return null})();
 if(noAr){const g2=blankG(998);Object.assign(g2,{status:'Indo carregar',compra:ids.ccA,venda:ids.cvA,mot:noAr.mot});t.placaEmUso=checaCarga(g2,nA).er.some(e=>/placa/i.test(e))}else t.placaEmUso='sem carga aberta';
 const ex=excesso({mot:ids.mot[0],pesoOrig:41000});t.excesso=ex&&ex.lvl;
 S.titulos.push({id:'t-teste',tipo:'p',desc:'Conta avulsa teste',valor:1000,venc:TODAY,filial:F0.id,cat:'Despesas'});
 aplicaBaixa({kind:'tit',tipo:'s',tid:'t-teste',desc:'Conta avulsa teste'},{data:TODAY,valor:1000,forma:'PIX',comp:null,conta:ids.conta});
 aplicaBaixa({kind:'tit',tipo:'s',tid:'t-teste',desc:'Conta avulsa teste'},{data:TODAY,valor:1000,forma:'PIX',comp:null,conta:ids.conta});
 t.baixaEmDuplicidade=S.titulos.filter(x=>x.id==='t-teste').length===1&&by(S.titulos,'t-teste').baixa.valor===1000&&realizados().filter(x=>x.tid==='t-teste').length===1;
 S.titulos=S.titulos.filter(x=>x.id!=='t-teste');
 out.guardas=t;return out}"""

# ------------------------------------------------------------------ execução
def espera(pg):
    for _ in range(100):
        if pg.evaluate('!!window.__ev'): return
        time.sleep(0.2)
    raise RuntimeError('app não iniciou')

def servidor():
    H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=RAIZ); H.log_message = lambda *a, **k: None
    s = socketserver.TCPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return s

def iso(d): return (INICIO + dt.timedelta(days=d)).isoformat()

def principal():
    s = servidor(); url = f'http://127.0.0.1:{s.server_address[1]}/sistema/prototipo-sem-firebase.html'
    pageerrors, tempos, falhas = [], {}, []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox']); ctx = b.new_context(viewport={'width': 1366, 'height': 900})
        pg = ctx.new_page(); pg.on('pageerror', lambda e: pageerrors.append(str(e)[:300]))
        def gancho(route):
            corpo = open(os.path.join(RAIZ, 'sistema', 'prototipo-sem-firebase.html'), encoding='utf-8').read().replace('window.__startApp=function(FB){', 'window.__startApp=function(FB){window.__ev=c=>eval(c);', 1)
            route.fulfill(status=200, content_type='text/html; charset=utf-8', body=corpo)
        pg.route('**/prototipo-sem-firebase.html', gancho)
        pg.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort())
        def abrir(dia):
            pg.clock.set_fixed_time(dt.datetime.combine(INICIO + dt.timedelta(days=dia), dt.time(9, 0)))
            pg.goto(url, wait_until='domcontentloaded'); espera(pg); pg.wait_for_timeout(300)
        def run(js, arg): return pg.evaluate('([c,a])=>window.__ev(c)(a)', [js, arg])
        # dia 0: começa do zero (apagar exemplos pela própria tela) e cadastra
        abrir(0); pg.evaluate("()=>{localStorage.clear()}"); pg.goto(url, wait_until='domcontentloaded'); espera(pg)
        pg.click('[data-v="painel"]'); pg.wait_for_timeout(700); pg.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Depois')?.click()"); pg.click('[data-a="limpar"]'); pg.click('#mYes'); pg.wait_for_timeout(300)
        ids = run(JS_SETUP, {k: {x: v for x, v in c.items()} for k, c in NEG.items()})
        print('contratos com linhas do motor tributário:', json.dumps(ids['mtLinhas'], ensure_ascii=False))
        mapa, erros = {}, []
        for dia in range(ATE + 1):
            abrir(dia)
            A = dict(ids=ids, cfg={k: {'frete': c['frete']} for k, c in NEG.items()}, map=mapa,
                     carregar=[g for g in cargas if g['dia'] == dia], entregar=[g for g in cargas if g['entrega'] == dia and str(g['id']) in mapa or g['entrega'] == dia],
                     pagarSaldo=[g for g in cargas if g['pagaSaldo'] == dia], receber=[g for g in cargas if g['recebe'] == dia])
            r = run(JS_DIA, A); mapa.update({str(k): v for k, v in r['map'].items()}); erros += [f'dia {dia}: {e}' for e in r['erros']]
            if dia in (0, 6, 15, 30, 40, 48):          # percorre todas as telas com o volume acumulado
                for v in pg.eval_on_selector_all('[data-v]', 'els=>[...new Set(els.map(e=>e.dataset.v))]'):
                    if v in ('claro', 'escuro', 'verde', 'mapa'): continue
                    t0 = time.time(); pg.evaluate("v=>document.querySelector('[data-v=\"'+v+'\"]')?.click()", v); pg.wait_for_timeout(60)
                    ms = (time.time() - t0) * 1000; tempos.setdefault(v, []).append(round(ms))
                    if len(pg.inner_text('body')) < 300: falhas.append(f'dia {dia}: tela {v} vazia')
        abrir(ATE)
        O = oraculo(); fim = run(JS_FIM, dict(ids=ids, meses=sorted(O['ap']), nfDup=cargas[0]['nfC']))
        b.close()
    s.shutdown()
    # ---------------------------------------------------------------- comparações
    def igual(nome, app, esp, tol=0.5):
        ok = abs(app - esp) <= tol
        if not ok: falhas.append(f'{nome}: sistema {app:,.2f} ≠ esperado {esp:,.2f}')
        return ok
    n = 0
    for k, nk in (('A', 'nA'), ('B', 'nB')):
        for c in ('kgEnt', 'quebra', 'rRec', 'rComp', 'rFr', 'rImpL', 'rRes'):
            igual(f'negócio {k} {c}', fim['neg'][nk][c], O[k][c], 1 if c in ('kgEnt', 'quebra') else 1.0); n += 1
    for m, v in O['ap'].items():
        for t in ('icms', 'cbs'):
            for c in ('deb', 'cred', 'ant', 'rec', 'transp'): igual(f'apuração {m} {t} {c}', fim['ap'][m][t][c], v[t][c]); n += 1
        igual(f'apuração {m} funrural', fim['ap'][m]['fun'], v['fun']); n += 1
    for k, nk in (('cvA', 'A'), ('cvB', 'B'), ('ccA', 'A'), ('ccB', 'B')):
        igual(f'contrato {k} saldo a receber/pagar', fim['ctr'][k]['saldoDone'], 0, 0.02 * len([g for g in cargas if g['neg'] == nk])); n += 1
    igual('total recebido', fim['rz']['e'], O['pago']['recebido'], 0.01 * len(cargas)); n += 1
    igual('total pago (fornecedores + fretes)', fim['rz']['s'], O['pago']['forn'] + O['pago']['fretes'], 0.01 * 3 * len(cargas)); n += 1
    if fim['cargas'] != len(cargas) or fim['entregues'] != len(cargas): falhas.append(f"cargas lançadas/entregues: {fim['cargas']}/{fim['entregues']} de {len(cargas)}")
    for k, v in fim['guardas'].items():
        if v not in (True, 'over', 'sem carga aberta'): falhas.append(f'salvaguarda {k}: {v}')
    falhas += erros[:40] + ([f'... e mais {len(erros)-40} erros de carga'] if len(erros) > 40 else []) + [f'erro JS: {e}' for e in pageerrors]
    # ---------------------------------------------------------------- relatório
    print(f"\nCargas simuladas: {len(cargas)} ({sum(g['po'] for g in cargas)/1000:,.0f} t) · dias {DIAS} · simulados até o dia {ATE}")
    for k in 'AB': print(f"Negócio {k} ({NEG[k]['nome']}): receita realizada R$ {O[k]['rRec']:,.2f} · resultado R$ {O[k]['rRes']:,.2f} (sistema R$ {fim['neg']['n'+k]['rRes']:,.2f})")
    print('Apuração:', {m: {t: round(v[t]['rec']) if v[t]['rec'] else -round(v[t]['transp']) for t in ('icms', 'cbs')} for m, v in O['ap'].items()}, '(positivo = a recolher; negativo = crédito levado)')
    print('Salvaguardas:', fim['guardas']); print(f"Tamanho do estado: {fim['tam']/1e6:.2f} MB · registros de histórico: {fim['hist']} · pendências abertas: {fim['pend']}")
    print('Tempo (ms) por tela nos dias 0/6/15/30/40/48:', {v: t for v, t in tempos.items()})
    print(f'Comparações numéricas: {n}'); 
    if falhas: print('\nFALHAS:'); [print(' -', f) for f in falhas]; return 1
    print('\nSIMULAÇÃO OK'); return 0

if __name__ == '__main__': sys.exit(principal())
