/* Motor tributário Pronutre — regras PARAMETRIZADAS, versionadas e com fonte legal.
   Nenhuma regra é considerada validada até a Gestão/contador marcar (cfg.mtValid). Estimativa ≠ apuração efetiva (XML da NF-e).
   Premissa de negócio (dez/2026): operação a partir de jan/2027 → só CBS (PIS/COFINS extintos); IBS (0,1% em 2027-28) não é calculado. */
(function (raiz, fabrica) {
  const M = fabrica();
  if (typeof module === 'object' && module.exports) module.exports = M; else raiz.MT = M;
})(typeof self !== 'undefined' ? self : this, function () {
  const VERSAO = '2026-12-10.1';
  const CBS_CHEIA_2027 = 11.2; // % — premissa (referência 2027 menos 0,1 p.p., ADCT art. 127). CONFERIR com o contador / resolução do Senado.
  const FONTE_CBS = 'ADCT arts. 125-129; LC 214/2025 arts. 346-347 (alíquota de referência a confirmar)';
  const FONTE_AGRO = 'LC 214/2025 (insumos agropecuários, Anexo IX / produtos in natura): redução de 60%; cClassTrib 200038/515001 (banco RTC)';

  /* classes de produto → redução de alíquota */
  const CLASSES = {
    'insumo-agro': { nome: 'Insumo agropecuário (farelo, torta, coprodutos)', reducao: 60, fonte: FONTE_AGRO },
    'in-natura': { nome: 'Produto agropecuário in natura (grãos, caroço)', reducao: 60, fonte: 'LC 214/2025 (produtos in natura): redução de 60%. NCM sem vínculo no banco RTC: VALIDAR' },
    'alimento-60': { nome: 'Óleo vegetal (alimento, Anexo VII)', reducao: 60, fonte: 'cClassTrib 200034 (banco RTC). Óleo bruto/semi-refinado: VALIDAR' },
    'cesta': { nome: 'Cesta básica nacional (feijão)', reducao: 100, fonte: 'cClassTrib 200003 (Anexo I)' },
    'padrao': { nome: 'Alíquota padrão', reducao: 0, fonte: FONTE_CBS },
  };
  /* regras por vigência */
  const REGRAS = [
    { id: 'CBS-2026-TESTE', tributo: 'cbs', de: '2026-01-01', ate: '2026-12-31', aliqCheia: 0.9, informativa: true, fonte: 'LC 214/2025 art. 346', obs: 'Alíquota de teste, compensada com PIS/COFINS. Não gera recolhimento.' },
    { id: 'CBS-2027', tributo: 'cbs', de: '2027-01-01', ate: null, aliqCheia: CBS_CHEIA_2027, fonte: FONTE_CBS, obs: 'Revisão anual da alíquota de referência.' },
  ];
  const NCM_CLASSE = [ // prefixo sem pontos → classe
    ['2304', 'insumo-agro'], ['2306', 'insumo-agro'], ['120110', 'insumo-agro'],
    ['1512', 'alimento-60'], ['1507', 'alimento-60'], ['1511', 'alimento-60'],
    ['0713', 'cesta'],
    ['1201', 'in-natura'], ['1005', 'in-natura'], ['1007', 'in-natura'], ['1207', 'in-natura'], ['1206', 'in-natura'], ['1202', 'in-natura'], ['1008', 'in-natura'],
  ];
  const CAT_CLASSE = { 'Grão (saca 60 kg)': 'in-natura', 'Farelo': 'insumo-agro', 'Óleo': 'alimento-60', 'Caroço / oleaginosa': 'in-natura', 'Outro': 'padrao' };

  const dig = s => String(s || '').replace(/\D/g, '');
  const arred = (v, d = 4) => Math.round((v + Number.EPSILON) * 10 ** d) / 10 ** d;

  function classeDe(prod) {
    const n = dig(prod && prod.ncm);
    if (n) { const c = NCM_CLASSE.slice().sort((a, b) => b[0].length - a[0].length).find(([p]) => n.startsWith(p)); if (c) return c[1]; }
    return CAT_CLASSE[prod && prod.cat] || 'padrao';
  }
  /* classificação OFICIAL (banco da calculadora RTC da Receita, recorte agro): NCM → cClassTrib, redução de CBS, anexo, diferimento */
  function baseRtc() { return typeof RTC_BASE !== 'undefined' ? RTC_BASE : (typeof globalThis !== 'undefined' && globalThis.RTC_BASE) || null; }
  function oficial(ncm, base) {
    base = base || baseRtc(); const n = dig(ncm); if (!base || n.length < 4) return null;
    const ok = base.itens.filter(i => n.startsWith(i.ncm) && !(i.exc || []).some(e => n.startsWith(e)));
    if (!ok.length) return null;
    const tam = Math.max(...ok.map(i => i.ncm.length)), top = ok.filter(i => i.ncm.length === tam);
    const normal = top.filter(i => !i.difer), dif = top.filter(i => i.difer);
    const p = (normal[0] || dif[0]);
    return { cls: p.cls, desc: p.desc, red: p.red, anexo: p.anexo, fund: p.fund, difer: dif.length ? dif[0].cls : (p.difer ? p.cls : null), versao: base.versao, alternativas: [...new Set(normal.map(i => i.cls))] };
  }
  function regraCbs(data) {
    const d = String(data || '').slice(0, 10);
    return REGRAS.find(r => r.tributo === 'cbs' && d >= r.de && (!r.ate || d <= r.ate)) || null;
  }
  /* alíquota efetiva (%) da CBS para uma classe na data */
  function cbs(data, classe, of) {
    const r = regraCbs(data); if (!r) return { aliq: 0, cheia: 0, reducao: 0, regra: null, informativa: true, motivo: 'sem regra de CBS na data' };
    const c0 = CLASSES[classe] || CLASSES.padrao, c = of && of.red != null ? { ...c0, reducao: of.red, fonte: `cClassTrib ${of.cls} (${of.desc}) — banco oficial RTC ${of.versao}` } : c0;
    const efetiva = r.informativa ? 0 : arred(r.aliqCheia * (1 - c.reducao / 100));
    return { aliq: efetiva, cheia: r.aliqCheia, reducao: c.reducao, regra: r.id, classe: CLASSES[classe] ? classe : 'padrao', fonte: c.fonte + ' · ' + r.fonte, informativa: !!r.informativa };
  }
  /* ICMS interestadual (resolução do Senado 22/89): só referência; diferimento/redução de base por UF não são calculados */
  const SUL_SUDESTE = ['SP', 'RJ', 'MG', 'PR', 'RS', 'SC'], DESTINO_7 = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'PA', 'PB', 'PE', 'PI', 'RN', 'RO', 'RR', 'SE', 'TO'];
  function icmsInterestadual(ufO, ufD) {
    if (!ufO || !ufD || ufO === ufD) return null;
    return SUL_SUDESTE.includes(ufO) && DESTINO_7.includes(ufD) ? 7 : 12;
  }
  /* sugestão de linhas de imposto para um contrato (o usuário confere e pode editar) */
  function sugerir(o) {
    const cl = classeDe(o.prod), of = oficial(o.prod && o.prod.ncm), r = cbs(o.data, cl, of), linhas = [], avisos = [];
    if (!of) avisos.push(baseRtc() ? 'NCM sem classificação no banco oficial RTC (ou NCM não informada no produto): usada a classe da categoria. Informe o NCM do produto e valide.' : 'Base oficial RTC não carregada: usada a classe da categoria.');
    else if (of.difer) avisos.push(`cClassTrib ${of.difer} (LC 214 art. 138 §2): operação com insumo agropecuário pode estar sujeita a DIFERIMENTO da CBS. O sistema calcula como tributada com redução; confirmar com o contador se a CBS é recolhida na operação.`);
    const pf = dig(o.parteDoc).length === 11;
    if (r.informativa && r.regra) avisos.push('Em 2026 a CBS é só de teste (compensada com PIS/COFINS): nenhuma linha gerada.');
    else if (!r.regra) avisos.push('Sem regra de CBS para a data do contrato.');
    else if (o.tipoOp === 'compra' && pf) avisos.push('Fornecedor pessoa física (produtor rural não contribuinte): o crédito presumido de CBS ainda não está parametrizado — definir com o contador. Funrural sugerido abaixo.');
    else if (r.aliq > 0) linhas.push({ nome: 'CBS', modo: '%', valor: r.aliq, regra: r.regra, mtv: VERSAO, classe: r.classe, fonte: r.fonte, estimado: true, cclass: of && of.cls, rtc: of && of.versao });
    if (o.tipoOp === 'compra' && pf) linhas.push({ nome: 'Funrural + RAT + Senar', modo: '%', valor: 1.5, regra: 'FUNRURAL-PJ', mtv: VERSAO, fonte: 'Lei 8.212/91 art. 25 e Lei 8.870/94 (1,2% + 0,1% + 0,2%) — conferir', estimado: true });
    const ic = icmsInterestadual(o.ufO, o.ufD);
    avisos.push(ic ? `ICMS: operação interestadual, alíquota de referência ${ic}%; diferimento/redução de base por UF não são calculados — lançar o ICMS à mão conforme a operação.` : 'ICMS: lançar à mão conforme a operação (interna ou com diferimento).');
    return { linhas, avisos, classe: cl, regra: r };
  }
  /* regras que ainda precisam de validação (valid = mapa id → {por,em}) */
  function pendentes(valid) {
    valid = valid || {};
    const ids = [...REGRAS.filter(r => !r.informativa).map(r => r.id), ...Object.keys(CLASSES).filter(k => k !== 'padrao').map(k => 'CLASSE-' + k), 'FUNRURAL-PJ'];
    return ids.filter(id => !valid[id]).map(id => ({ id, descr: descreve(id) }));
  }
  function descreve(id) {
    const r = REGRAS.find(x => x.id === id); if (r) return `CBS ${r.aliqCheia}% cheia (vigência ${r.de}${r.ate ? ' a ' + r.ate : ' em diante'}) — ${r.fonte}`;
    if (id === 'FUNRURAL-PJ') return 'Funrural + RAT + Senar 1,5% sobre compra de produtor pessoa física';
    const c = CLASSES[id.replace('CLASSE-', '')]; return c ? `${c.nome}: redução de ${c.reducao}% — ${c.fonte}` : id;
  }
  return { oficial, baseRtc, VERSAO, CBS_CHEIA_2027, REGRAS, CLASSES, classeDe, regraCbs, cbs, icmsInterestadual, sugerir, pendentes, descreve, arred };
});
