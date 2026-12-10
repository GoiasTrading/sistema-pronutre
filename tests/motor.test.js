const test = require('node:test'), assert = require('node:assert/strict');
const MT = require('../public/motor-tributario.js');
const perto = (a, b, t = 1e-9) => assert.ok(Math.abs(a - b) <= t, `${a} ≠ ${b}`);

test('CBS 2027: farelo/torta e grãos in natura com 60% de redução; feijão 100%; padrão cheia', () => {
  perto(MT.cbs('2027-01-05', 'insumo-agro').aliq, 11.2 * 0.4);
  perto(MT.cbs('2027-01-05', 'in-natura').aliq, 4.48);
  perto(MT.cbs('2027-01-05', 'cesta').aliq, 0);
  perto(MT.cbs('2027-01-05', 'padrao').aliq, 11.2);
});
test('2026 é só alíquota de teste: não gera tributo; sem regra antes de 2026', () => {
  assert.equal(MT.cbs('2026-06-01', 'padrao').aliq, 0);
  assert.equal(MT.cbs('2025-12-31', 'padrao').regra, null);
});
test('classe do produto por NCM (com ou sem pontos) e por categoria', () => {
  assert.equal(MT.classeDe({ ncm: '2306.10.00' }), 'insumo-agro');
  assert.equal(MT.classeDe({ ncm: '23061000' }), 'insumo-agro');
  assert.equal(MT.classeDe({ ncm: '1512.21.00' }), 'alimento-60');
  assert.equal(MT.classeDe({ ncm: '1201.10.00' }), 'insumo-agro');   // soja para semeadura (mais específico que 1201)
  assert.equal(MT.classeDe({ ncm: '1201.90.00' }), 'in-natura');
  assert.equal(MT.classeDe({ cat: 'Farelo' }), 'insumo-agro');
  assert.equal(MT.classeDe({ cat: 'Outro' }), 'padrao');
});
test('sugestão: venda de farelo em 2027 gera CBS 4,48% com regra, versão e fonte', () => {
  const s = MT.sugerir({ data: '2027-01-10', prod: { cat: 'Farelo', ncm: '2306.10.00' }, tipoOp: 'venda', parteDoc: '12345678000190', ufO: 'PR', ufD: 'SP' });
  assert.equal(s.linhas.length, 1); const l = s.linhas[0];
  assert.equal(l.nome, 'CBS'); perto(l.valor, 4.48); assert.equal(l.regra, 'CBS-2027'); assert.equal(l.mtv, MT.VERSAO); assert.ok(l.fonte.length > 20);
  assert.ok(s.avisos.some(a => a.includes('ICMS')));
});
test('sugestão: compra de produtor pessoa física não inventa crédito de CBS e sugere Funrural', () => {
  const s = MT.sugerir({ data: '2027-02-01', prod: { cat: 'Grão (saca 60 kg)' }, tipoOp: 'compra', parteDoc: '123.456.789-09' });
  assert.deepEqual(s.linhas.map(l => l.nome), ['Funrural + RAT + Senar']);
  assert.ok(s.avisos.some(a => a.includes('crédito presumido')));
});
test('ICMS interestadual de referência: 7% do Sul/Sudeste para o resto; 12% nos demais; interna = nulo', () => {
  assert.equal(MT.icmsInterestadual('PR', 'GO'), 7); assert.equal(MT.icmsInterestadual('PR', 'SP'), 12);
  assert.equal(MT.icmsInterestadual('GO', 'SP'), 12); assert.equal(MT.icmsInterestadual('PR', 'PR'), null);
});
test('regras ficam pendentes até validação registrada', () => {
  const p = MT.pendentes({}); assert.ok(p.length >= 6);
  const ok = Object.fromEntries(p.map(x => [x.id, { por: 'gestão', em: '2026-12-20' }]));
  assert.equal(MT.pendentes(ok).length, 0);
});

// ---- base oficial RTC (Receita Federal) ----
const fs2 = require('node:fs'), vm2 = require('node:vm');
const baseRtc = (() => { const c = { self: {} }; vm2.runInNewContext(fs2.readFileSync(__dirname + '/../public/rtc-base.js', 'utf8'), c); return c.self.RTC_BASE; })();
test('base RTC: classificação oficial dos produtos da Pronutre', () => {
  assert.ok(baseRtc.versao && baseRtc.itens.length > 50);
  const of = n => MT.oficial(n, baseRtc);
  assert.equal(of('2306.10.00').red, 60);       // torta/farelo de algodão: insumo agro (200038)
  assert.equal(of('2304.00.10').red, 60);       // farelo de soja
  assert.equal(of('1005.90.10').red, 60);       // milho
  assert.equal(of('1201.90.00').red, 60);       // soja
  assert.equal(of('1512.21.00').red, 60);       // óleo de algodão
  assert.equal(of('0713.33.19').red, 100);      // feijão: cesta básica
  assert.equal(of('0713.33.19').cls, '200003');
  assert.equal(of('1006.20.00').red, 100);      // arroz: exceção do capítulo 10 vira cesta
  assert.equal(of('8703.21.00'), null);         // fora do recorte
  assert.ok(of('2306.10.00').difer);            // diferimento sinalizado (515001)
});
test('base RTC: sugerir usa redução oficial e avisa diferimento', () => {
  globalThis.RTC_BASE = baseRtc;
  const r = MT.sugerir({ data: '2027-02-01', prod: { ncm: '2306.10.00', cat: 'Farelo' }, tipoOp: 'venda', parteDoc: '12345678000190' });
  assert.equal(r.linhas[0].valor, 4.48); assert.equal(r.linhas[0].cclass, '200038'); assert.match(r.avisos.join(' '), /DIFERIMENTO/);
  const f = MT.sugerir({ data: '2027-02-01', prod: { ncm: '0713.33.19', cat: 'Grão (saca 60 kg)' }, tipoOp: 'venda', parteDoc: '12345678000190' });
  assert.equal(f.linhas.length, 0);             // 100% de redução → sem CBS
  delete globalThis.RTC_BASE;
});
