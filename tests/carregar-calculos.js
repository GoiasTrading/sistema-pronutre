// Carrega do public/index.html só as funções de cálculo (sem DOM/Firebase) para teste automático.
const fs = require('fs'), vm = require('vm'), path = require('path');
const NOMES = ['CAR_ST', 'by', 'fTr', 'REC', 'txTipo', 'txKg', 'impLiq', 'extraKg', 'ocV', 'allCargas', 'cm', 'alocado', 'calcNeg',
  'qualDe', 'kgFin', 'clDesc', 'descTab', 'tabsDe', 'qModo', 'parseQual', 'tabAuto', 'normB', 'TOL', 'excesso'];
function carregar(S) {
  const src = fs.readFileSync(path.join(__dirname, '..', 'public', 'index.html'), 'utf8').split('\n');
  const blocos = [];
  for (const nome of NOMES) {
    const re = new RegExp(`^(function ${nome}\\b|const ${nome}\\s*=|const [A-Za-z_,\\s=\\[\\]'"]*\\b${nome}=)`);
    const i = src.findIndex(l => re.test(l));
    if (i < 0) throw new Error('declaração não encontrada: ' + nome);
    let j = i + 1;
    while (j < src.length && /^(\s|\}|\))/.test(src[j]) && src[j].trim() !== '') j++;
    blocos.push(src.slice(i, j).join('\n'));
  }
  const ctx = { S, console, Math, Number, String, Array, Object, JSON, Infinity, isNaN };
  vm.createContext(ctx);
  // 'const' de um script não vira propriedade do contexto: exportamos explicitamente
  vm.runInContext(blocos.join('\n') + '\n' + NOMES.map(n => `globalThis.${n}=${n};`).join(''), ctx);
  return ctx;
}
module.exports = { carregar };
