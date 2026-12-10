# Auditoria do ERP Pronutre — 10/12/2026

Base: commit 72b1e21 (main). Escopo: `public/index.html` (ERP), regras do Firestore, workflows, computador servidor, módulos Mapa e Inteligência.

## Validado (automático)
- Sintaxe JS de todas as páginas (ERP, Inteligência, Mapa, demo de preços, protótipo) e do programa Python do servidor: ok.
- 12 cenários de cálculo (`tests/calculos.test.js`, rodam no CI): compra↔venda, venda sem compra, múltiplos fornecedores, entrega parcial, quebra de peso, desconto de qualidade, impostos pelo líquido, alocação, frete por rota, projetado × realizado, casos-limite e precisão: **12/12 passam**.

## Corrigido nesta branch
| # | Problema | Correção |
|---|---|---|
| 1 | Senha do keystore Android escrita em texto no workflow (`aplicativos.yml`), com o próprio keystore no repositório | Workflow passa a ler o segredo `KS_PASS`. **Ação sua:** criar o segredo (Settings › Secrets › Actions) com a mesma senha; ver "Pendências" |
| 2 | Qualquer usuário logado podia alterar/apagar anexos (`arquivos`) | Regra: só o servidor e a Gestão alteram/apagam; todos continuam criando e lendo |
| 3 | Baixa de título podia ser repetida (pagamento em duplicidade) ou maior que o título | `aplicaBaixa` recusa valor ≤ 0, título já baixado e valor acima do título |
| 4 | Conta avulsa já baixada podia ser excluída | Exclusão bloqueada: estornar a baixa antes |
| 5 | Contrato com pagamentos lançados podia ser excluído | Exclusão bloqueada: estornar ou cancelar |
| 6 | `__pycache__` versionado | Removido + `.gitignore` |
| 7 | CI só conferia sintaxe | Agora também roda os testes e compila o programa do servidor |

## Pendências (não corrigidas, exigem decisão ou ambiente)
1. **Senha do keystore já está no histórico do Git.** Trocar a senha/keystore quebra a atualização do app Android já instalado; decidir entre manter (repositório privado) ou migrar o app. Confirmar que o repositório é privado.
2. **Gravação concorrente:** o negócio guarda as cargas dentro do mesmo documento e a gravação sobrescreve o documento inteiro (última gravação vence). Com ~100 pessoas no campo e uso offline há risco de perder lançamento. Solução: mover cargas para subcoleção ou gravar por campo/transação.
3. **Regras e cálculos só no navegador:** o plano Spark não tem Cloud Functions. Saldos, alocação e aprovações não são validados no servidor. Plano Blaze + Functions.
4. **Regras do Firestore não testadas** (sem emulador neste ambiente). Testar com o emulador antes de publicar.
5. Não implementados (diretrizes): motor tributário versionado e CBS/IBS, conferência automática contrato × NF × financeiro, alçadas de aprovação, posição comercial e marcação a mercado, aditivos/versões de contrato, CIOT/CT-e/MDF-e/piso ANTT, OFX, multi-CNPJ.
6. Backup: restauração nunca testada (servidor no PC, HD externo).
