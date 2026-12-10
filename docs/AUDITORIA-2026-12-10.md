# Auditoria do ERP Pronutre — 10/12/2026

Base: commit 72b1e21 (main). Escopo: `public/index.html` (ERP), regras do Firestore, workflows, computador servidor, módulos Mapa e Inteligência.

## Validado (automático)
- Sintaxe JS de todas as páginas (ERP, Inteligência, Mapa, demo de preços, protótipo) e do programa Python do servidor: ok.
- 12 cenários de cálculo (`tests/calculos.test.js`, rodam no CI): compra↔venda, venda sem compra, múltiplos fornecedores, entrega parcial, quebra de peso, desconto de qualidade, impostos pelo líquido, alocação, frete por rota, projetado × realizado, casos-limite e precisão: **12/12 passam**.
- Teste de fumaça em Chrome sem tela (`tests/fumaca.py`, roda no CI): as 19 telas do menu abrem sem erro de JavaScript e sem tela vazia (protótipo com dados de exemplo).
- Já existem e funcionam na tela: DRE, cobrança/crédito, cotação→negócio, mercado/preços, impostos, fluxo de caixa, Campo, aprovações, histórico, manuais, aplicativos Windows/Android e instalação como app (PWA).

## Corrigido nesta branch
| # | Problema | Correção |
|---|---|---|
| 1 | Senha do keystore Android escrita em texto no workflow (`aplicativos.yml`), com o próprio keystore no repositório | Workflow passa a ler o segredo `KS_PASS`. **Ação sua:** criar o segredo (Settings › Secrets › Actions) com a mesma senha; ver "Pendências" |
| 2 | Qualquer usuário logado podia alterar/apagar anexos (`arquivos`) | Regra: só o servidor e a Gestão alteram/apagam; todos continuam criando e lendo |
| 3 | Baixa de título podia ser repetida (pagamento em duplicidade) ou maior que o título | `aplicaBaixa` recusa valor ≤ 0, título já baixado e valor acima do título |
| 4 | Conta avulsa já baixada podia ser excluída | Exclusão bloqueada: estornar a baixa antes |
| 5 | Contrato com pagamentos lançados podia ser excluído | Exclusão bloqueada: estornar ou cancelar |
| 6 | `__pycache__` versionado | Removido + `.gitignore` |
| 7 | CI só conferia sintaxe | Agora também roda os testes de cálculo, o teste de fumaça e compila o programa do servidor |
| 9 | Havia cópia de segurança, mas **nenhuma forma de restaurar** | Novo `computador-servidor/restaurar.py` (simula por padrão, nunca apaga, recria o que falta). Testado contra um Firestore de mentira (`tests/test_restaurar.py`, no CI) |
| 8 | **Restauração por texto colado no sistema em uso** substituía e apagava os dados de todos (o sincronizador apaga no Firebase o que some da tela) | Bloqueada quando está no Firebase; a tela de cópia de segurança passa a explicar e só oferece copiar |

## Motor tributário e simulação de 30 dias
- `public/motor-tributario.js`: regras de CBS versionadas (fonte, vigência, classe do produto por NCM), sugestão por contrato, validação pelo Gestão. PIS/COFINS removidos (extintos em 2027).
- `tests/simulacao_30dias.py`: 150 cargas (5/dia, ~6 dias até a descarga), 2 negócios (farelo e milho), pagamentos, fretes, recebimentos e apuração mensal comparados com cálculo independente (42 comparações) + salvaguardas + todas as telas. Resultado: OK.
- Defeito achado e corrigido: Funrural da apuração usava base líquida de desconto de qualidade; o negócio usava base bruta. Unificado em bruto (peso carregado).
- Desempenho com 150 cargas: telas ≤ ~110 ms; estado 0,5 MB.

## Base oficial da Receita (RTC)
- Clonados `calculadora-rtc-regime-regular` (API Java 25 + banco SQLite) e `calculadora-rtc-gerador-danfse` (Go, DANFSe de NFS-e).
- Banco oficial gerado aplicando os 75 scripts flyway em SQLite (0 violações de FK) → `tools/gerar-base-rtc.py` → `public/rtc-base.js` (130 classificações do agro, 43 KB).
- Motor usa a redução e o cClassTrib oficiais por NCM; tela Impostos mostra produtos × classificação; avisa diferimento 515001.
- A API em si não foi instalada como serviço: exige Java 25 (ambiente tem 21) e o ERP roda em Firebase sem backend. Caminho futuro: rodar a API na máquina servidor e chamar `/regime-geral` para a apuração efetiva (cálculo no servidor).
- DANFSe: só para NFS-e (serviço). Não se aplica a venda de mercadoria; relevante só se a Pronutre emitir nota de serviço (ex.: corretagem).

## Exploração adversarial (tests/exploracao.py)
Falhas achadas e corrigidas:
- Carga já carregada podia ser cancelada com frete ou fornecedor já pago, sem aviso → agora bloqueia até estornar.
- Edição de peso/cancelamento depois da baixa deixava saldo diferente do contrato sem alerta → nova pendência "Contratos com diferença entre pago/recebido e entregue" (após o prazo de recebimento).
- Mudar o preço de contrato com carga carregada regravava o passado sem perguntar → pede confirmação.
- Baixa aceitava data futura, data inválida, valor acima de R$ 1 bi, conta inexistente e baixa sem conta → recusados.
- Cadastro aceitava CNPJ/CPF inválido e CNPJ duplicado (contra o princípio de cadastro único) → valida dígitos e recusa duplicado.
- `accReset` (restaurar acessos) e `simSalvar` sem guarda de perfil no despachante → guardados.
Conferido sem falha: HTML injetado em nomes (escapado em todas as telas), arredondamento, tamanho dos documentos (≈300 B por lançamento: contrato aguenta milhares de cargas).

## Pendências (não corrigidas, exigem decisão ou ambiente)
1. **Senha do keystore já está no histórico do Git.** Trocar a senha/keystore quebra a atualização do app Android já instalado; decidir entre manter (repositório privado) ou migrar o app. Confirmar que o repositório é privado.
2. **Gravação concorrente (risco menor que o estimado):** cada carga, título e contrato é um documento próprio, então duas pessoas editando itens diferentes não se sobrescrevem. O risco que sobra é duas pessoas editarem o **mesmo** item ao mesmo tempo (última gravação vence), em especial as baixas de um mesmo contrato (lista `lanc` dentro do contrato). Mitigar com transação por documento.
3. **Regras e cálculos só no navegador:** o plano Spark não tem Cloud Functions. Saldos, alocação e aprovações não são validados no servidor. Plano Blaze + Functions.
4. **Regras do Firestore não testadas** (sem emulador neste ambiente). Testar com o emulador antes de publicar.
5. Não implementados (diretrizes): motor tributário versionado e CBS/IBS, conferência automática contrato × NF × financeiro, alçadas de aprovação, posição comercial e marcação a mercado, aditivos/versões de contrato, CIOT/CT-e/MDF-e/piso ANTT, OFX, multi-CNPJ.
6. Backup: a restauração agora existe e é testada com banco simulado, mas falta o **ensaio real** no PC servidor (simular, depois restaurar uma coleção de teste) antes de janeiro.
