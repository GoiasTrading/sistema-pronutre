// Cenários de validação do núcleo de cálculo (seção 26 das diretrizes). Rodar: node --test tests/
const test = require('node:test'), assert = require('node:assert/strict');
const { carregar } = require('./carregar-calculos');
const perto = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol, `${a} ≠ ${b}`);

function mundo(extra = {}) {
  const S = { contratos: [], negocios: [], produtos: [], tabDesc: [], motoristas: [], cfg: { pisAl: 1.65, cofAl: 7.6, frCred: false }, ...extra };
  return { S, ctx: carregar(S) };
}
const ctr = (id, tipo, preco, volKg, o = {}) => ({ id, tipo, preco, volKg, impostos: [], custos: [], lanc: [], ...o });
const neg = (o = {}) => ({ id: 'n1', status: 'Aberto', compras: [], vendas: [], rotas: [], cargas: [], custos: [], ...o });
const carga = (o = {}) => ({ id: 'g' + Math.random(), status: 'Entregue', compra: 'c1', venda: 'v1', pesoOrig: 30000, pesoDest: 30000, freteT: 0, rota: 'r1', ...o });

test('1. compra vinculada à venda: resultado = receita − compra − frete', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 2.0, 100000), ctr('v1', 'venda', 2.3, 100000));
  const n = neg({ compras: [{ cid: 'c1', kg: 100000 }], vendas: [{ cid: 'v1', kg: 100000 }], rotas: [{ id: 'r1', kg: 100000, frete: { base: 100 } }] });
  const r = ctx.calcNeg(n);
  perto(r.rec, 230000); perto(r.compra, 200000); perto(r.frete, 10000);
  perto(r.res, 20000); perto(r.porT, 200); perto(r.porSc, 12); perto(r.marg, 20000 / 230000 * 100);
});

test('2. venda sem compra definida não quebra e mostra resultado sem custo de compra', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('v1', 'venda', 2.3, 50000));
  const r = ctx.calcNeg(neg({ vendas: [{ cid: 'v1', kg: 50000 }] }));
  perto(r.compra, 0); perto(r.rec, 115000); assert.ok(Number.isFinite(r.res));
});

test('3. compras de múltiplos fornecedores somam kg e custo', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 2.0, 60000), ctr('c2', 'compra', 2.1, 40000), ctr('v1', 'venda', 2.5, 100000));
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'c1', kg: 60000 }, { cid: 'c2', kg: 40000 }], vendas: [{ cid: 'v1', kg: 100000 }] }));
  perto(r.kgC, 100000); perto(r.compra, 120000 + 84000);
});

test('4. entrega parcial: saldo do contrato e carga cancelada fora da conta', () => {
  const { S, ctx } = mundo();
  const v = ctr('v1', 'venda', 2.3, 100000); S.contratos.push(ctr('c1', 'compra', 2, 100000), v);
  S.negocios.push(neg({ compras: [{ cid: 'c1', kg: 100000 }], vendas: [{ cid: 'v1', kg: 100000 }], cargas: [
    carga({ pesoOrig: 30000, pesoDest: 30000 }), carga({ status: 'Em trânsito', pesoOrig: 30000, pesoDest: 0 }), carga({ status: 'Cancelada', pesoOrig: 30000 })] }));
  const m = ctx.cm(v);
  perto(m.done, 30000); perto(m.tran, 30000); perto(m.rest, 40000);
});

test('5. quebra de peso: origem 30.000 → destino 29.900 = 100 kg de quebra', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 2, 30000), ctr('v1', 'venda', 2.5, 30000));
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'c1', kg: 30000 }], vendas: [{ cid: 'v1', kg: 30000 }], cargas: [carga({ pesoOrig: 30000, pesoDest: 29900 })] }));
  perto(r.quebra, 100); perto(r.kgEnt, 29900);
});

test('6. desconto de qualidade (1:1 sobre o padrão) reduz o peso pago', () => {
  const { S, ctx } = mundo();
  const c = ctr('c1', 'compra', 2, 30000, { qualEd: true, qual: [{ nome: 'Umidade', pad: 14, tipo: 'max', desc: true, modo: 'lin' }] });
  S.contratos.push(c);
  const g = carga({ clC: { Umidade: 16 }, pesoOrig: 30000 });
  perto(ctx.clDesc(g, 'C', c).kg, 600);            // 2 pontos × 1% × 30.000 kg
  perto(ctx.kgFin(g, c), 29400);
  perto(ctx.kgFin(carga({ clC: { Umidade: 13 } }), c), 30000); // abaixo do padrão: sem desconto nem bônus
});

test('7. impostos entram só pelo líquido (débito − crédito); crédito que sobra não vira ganho', () => {
  const { S, ctx } = mundo();
  const comp = ctr('c1', 'compra', 2, 10000, { impostos: [{ nome: 'ICMS', modo: '%', valor: 12 }] });
  const vend = ctr('v1', 'venda', 3, 10000, { impostos: [{ nome: 'ICMS', modo: '%', valor: 7 }] });
  const r = ctx.impLiq([[vend, 10000]], [[comp, 10000]], 0);
  perto(r.d.icms.deb, 2100); perto(r.d.icms.cred, 2400); perto(r.d.icms.liq, 0); perto(r.tot, 0);
});

test('8. alocação: soma por contrato, ignora negócio cancelado e o negócio em edição', () => {
  const { S, ctx } = mundo();
  S.negocios.push(neg({ id: 'a', compras: [{ cid: 'c1', kg: 40000 }] }), neg({ id: 'b', compras: [{ cid: 'c1', kg: 25000 }] }), neg({ id: 'x', status: 'Cancelado', compras: [{ cid: 'c1', kg: 99999 }] }));
  perto(ctx.alocado('c1'), 65000); perto(ctx.alocado('c1', 'a'), 25000);
});

test('9. frete: rotas com preços diferentes ponderam pelo volume', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 2, 100000), ctr('v1', 'venda', 2.5, 100000));
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'c1', kg: 100000 }], vendas: [{ cid: 'v1', kg: 100000 }],
    rotas: [{ id: 'r1', kg: 60000, frete: { base: 100 } }, { id: 'r2', kg: 40000, frete: { base: 200 } }] }));
  perto(r.frete, 6000 + 8000);
});

test('10. realizado × projetado: carga entregue entra no realizado com peso corrigido', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 2, 30000), ctr('v1', 'venda', 2.5, 30000));
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'c1', kg: 30000 }], vendas: [{ cid: 'v1', kg: 30000 }], cargas: [carga({ freteT: 100 })] }));
  perto(r.rRec, 75000); perto(r.rComp, 60000); perto(r.rFr, 3000); perto(r.rRes, 12000);
});

test('11. caso-limite: negócio vazio e contrato inexistente não geram NaN', () => {
  const { ctx } = mundo();
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'inexistente', kg: 1000 }] }));
  for (const k of ['res', 'porT', 'porSc', 'marg', 'rRes', 'frete']) assert.ok(Number.isFinite(r[k]), k);
});

test('12. precisão: 3 casas de preço × milhares de kg sem deriva relevante', () => {
  const { S, ctx } = mundo();
  S.contratos.push(ctr('c1', 'compra', 1.337, 1234567), ctr('v1', 'venda', 1.4219, 1234567));
  const r = ctx.calcNeg(neg({ compras: [{ cid: 'c1', kg: 1234567 }], vendas: [{ cid: 'v1', kg: 1234567 }] }));
  perto(r.res, 1234567 * (1.4219 - 1.337), 1e-4);
});

test('13. CBS: débito na venda, crédito na compra e no frete; só o líquido entra no resultado', () => {
  const { S, ctx } = mundo(); S.cfg.cbsAl = 11.2; S.cfg.frCred = true;
  const comp = ctr('c1', 'compra', 2.0, 10000, { impostos: [{ nome: 'CBS', modo: '%', valor: 4.48 }] });
  const vend = ctr('v1', 'venda', 2.5, 10000, { impostos: [{ nome: 'CBS', modo: '%', valor: 4.48 }] });
  const r = ctx.impLiq([[vend, 10000]], [[comp, 10000]], 1000);
  perto(r.d.cbs.deb, 1120); perto(r.d.cbs.cred, 896 + 112); perto(r.d.cbs.liq, 112); perto(r.tot, 112);
});
test('14. PIS/COFINS lançados por engano são ignorados (extintos em 2027) e não viram custo', () => {
  const { S, ctx } = mundo();
  const c = ctr('v1', 'venda', 2.5, 10000, { impostos: [{ nome: 'PIS', modo: '%', valor: 1.65 }, { nome: 'COFINS', modo: '%', valor: 7.6 }, { nome: 'Funrural', modo: '%', valor: 1.5 }] });
  perto(ctx.extraKg(c), 2.5 * 0.015);            // só o Funrural é custo
  perto(ctx.impLiq([[c, 10000]], [], 0).tot, 0);
});
test('15. CBS maior no crédito que no débito: crédito não vira ganho (fica para o mês seguinte)', () => {
  const { S, ctx } = mundo(); S.cfg.cbsAl = 0;
  const comp = ctr('c1', 'compra', 3, 10000, { impostos: [{ nome: 'CBS', modo: '%', valor: 11.2 }] });
  const vend = ctr('v1', 'venda', 2, 10000, { impostos: [{ nome: 'CBS', modo: '%', valor: 4.48 }] });
  perto(ctx.impLiq([[vend, 10000]], [[comp, 10000]], 0).tot, 0);
});
