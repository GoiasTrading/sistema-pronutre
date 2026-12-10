#!/usr/bin/env python3
"""Gera public/rtc-base.js a partir do banco oficial da calculadora da Receita (ReceitaFederal/calculadora-rtc-regime-regular).
Uso:
  git clone https://github.com/ReceitaFederal/calculadora-rtc-regime-regular
  python3 tools/gerar-base-rtc.py calculadora-rtc-regime-regular     # monta o SQLite a partir dos scripts flyway e extrai o recorte do agro
Recorte: capítulos 07, 10, 11, 12, 14, 15 e 23 da NCM (grãos, oleaginosas, óleos, farelos, tortas, linter). Só registros vigentes."""
import sqlite3, glob, json, os, sys, datetime, tempfile
raiz = sys.argv[1] if len(sys.argv) > 1 else 'calculadora-rtc-regime-regular'
db_path = os.path.join(tempfile.mkdtemp(), 'rtc.db')
db = sqlite3.connect(db_path); db.isolation_level = None; db.execute('PRAGMA foreign_keys=OFF')
for f in [f'{raiz}/flyway/sql/criacao/B0001__sistema_tributario_completo.sql'] + sorted(glob.glob(f'{raiz}/flyway/sql/manutencao/V*.sql')) + [f'{raiz}/flyway/sql/criacao/afterMigrate.sql']:
    db.executescript(open(f, encoding='utf-8').read()); db.execute('PRAGMA foreign_keys=OFF')
db.row_factory = sqlite3.Row
ver = db.execute('select VRBD_VERSAO_BASE_DADO v, substr(VRBD_DATA,1,10) d, VRBD_DESCRICAO t from VERSAO_BASE_DADO order by VRBD_ID desc limit 1').fetchone()
rows = db.execute("""select n.NCMA_ID id, n.NCMA_NCM_CD ncm, c.CLTR_CD cls, c.CLTR_DESCRICAO d, c.CLTR_SITR_ID sit, c.CLTR_IN_CREDITO_PRESUMIDO_FORNECEDOR cpf, c.CLTR_IN_CREDITO_PRESUMIDO_ADQUIRENTE cpa,
  n.NCMA_ANXO_ID anx, (select p.PERE_VALOR from PERCENTUAL_REDUCAO p where p.PERE_CLTR_ID=c.CLTR_ID and p.PERE_TBTO_ID=2 and p.PERE_FIM_VIGENCIA is null order by p.PERE_INICIO_VIGENCIA desc limit 1) red,
  (select group_concat(f.FDLG_TEXTO_CURTO,' | ') from FUNDAMENTACAO_LEGAL f join FUNDAMENTACAO_CLASSIFICACAO fc on fc.FDCL_FDLG_ID=f.FDLG_ID where fc.FDCL_CLTR_ID=c.CLTR_ID) fund
  from NCM_APLICAVEL n join CLASSIFICACAO_TRIBUTARIA c on c.CLTR_ID=n.NCMA_CLTR_ID
  where n.NCMA_FIM_VIGENCIA is null and c.CLTR_FIM_VIGENCIA is null and substr(n.NCMA_NCM_CD,1,2) in ('07','10','11','12','14','15','23') order by n.NCMA_NCM_CD, c.CLTR_CD""").fetchall()
itens = []
for r in rows:
    exc = [x[0] for x in db.execute('select ENCM_NCM_CD from EXCECAO_NCM_APLICAVEL where ENCM_NCMA_ID=? and ENCM_FIM_VIGENCIA is null', (r['id'],))]
    a = db.execute('select ANXO_NUMERO n, ANXO_NUMERO_ITEM i, substr(ANXO_TEXTO_ITEM,1,140) t from ANEXO where ANXO_ID=?', (r['anx'],)).fetchone()
    itens.append(dict(ncm=r['ncm'], cls=r['cls'], desc=r['d'], red=r['red'], difer=r['sit'] == 11, cp=bool(r['cpf'] or r['cpa']), fund=r['fund'], anexo=(f"Anexo {a['n']} item {a['i']}: {a['t']}" if a else None), exc=exc or None))
vistos, dedup = set(), []
for i in itens:
    k = (i['ncm'], i['cls'], i['anexo'], tuple(i['exc'] or []))
    if k not in vistos: vistos.add(k); dedup.append(i)
aliq = {r['s']: r['v'] for r in db.execute("select t.TBTO_SIGLA s, a.ALRE_VALOR v from ALIQUOTA_REFERENCIA a join TRIBUTO t on t.TBTO_ID=a.ALRE_TBTO_ID where a.ALRE_FIM_VIGENCIA>='2026-12-31'")}
base = dict(versao=ver['v'], dataBase=ver['d'], descricao=ver['t'], gerado=datetime.date.today().isoformat(), fonte='github.com/ReceitaFederal/calculadora-rtc-regime-regular (flyway/sql)',
            aliquotasReferencia2026=aliq, nota='O banco oficial NÃO traz a alíquota cheia de CBS de 2027 (depende de resolução do Senado): usar premissa validada pelo contador.', itens=dedup)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'public', 'rtc-base.js')
open(out, 'w', encoding='utf-8').write('/* Gerado por tools/gerar-base-rtc.py — NÃO editar à mão. Base oficial RTC (Receita Federal), recorte agro. */\n(typeof self!=="undefined"?self:this).RTC_BASE=' + json.dumps(base, ensure_ascii=False, separators=(',', ':')) + ';\n')
print('base', ver['v'], ver['d'], '·', len(dedup), 'itens ·', os.path.getsize(out) // 1024, 'KB ·', out)
