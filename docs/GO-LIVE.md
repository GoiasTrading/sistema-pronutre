# Roteiro para entrar em operação (primeira semana de janeiro/2027)

Marque cada item. Os itens 1–6 são os únicos que dependem de você ou do computador; o resto do sistema já está pronto e testado.

## Antes de publicar
1. Criar o segredo **KS_PASS** no GitHub (Settings › Secrets and variables › Actions) com a senha do keystore do Android. Confirmar que o repositório é **privado**.
2. **Testar as regras do Firestore no emulador** (`firebase emulators:start --only firestore`) com um usuário de cada papel (Gestão, Comercial, Financeiro, Logística, Operacional, Diretoria, Servidor): conferir que cada um lê e grava só o que a matriz de acessos permite. Só então publicar o PR.
3. **Passar o Firebase para o plano Blaze** (com alerta de orçamento, por exemplo R$ 50/mês). No plano gratuito (Spark) a cota de leituras do Firestore é de 50 mil por dia; com ~100 pessoas, tempo real e histórico carregado a cada login, a cota pode estourar no meio da operação e o sistema para. Conferir a cota atual no console.

## No computador servidor
4. Instalar conforme `computador-servidor/LEIA-ME.txt` (usuário Servidor, config.ini, Tailscale, HD marcado).
5. **Ensaio de restauração** (uma vez): rodar `python restaurar.py --dia <ontem>` (simulação) e conferir que mostra tudo "igual". Depois apagar um registro de teste no ERP e recriá-lo com `--aplicar --confirmo`.
6. Deixar o PC ligado e sem suspensão; conferir o log em `logs\servidor.log` no primeiro dia.

## Motor tributário (CBS) — validar com o contador ANTES de operar
- 2027: só CBS (PIS/COFINS extintos, ignorados nos cálculos). Alíquota cheia assumida **11,2%** (premissa a confirmar).
- Reduções: 60% farelo/torta e grãos in natura; 100% cesta básica (feijão); 60% óleos. Regras marcadas "validar".
- Em Impostos → painel "Regras do motor": o Gestão clica em **Validar** por regra, só depois ela vale em produção.
- PF produtor: sem crédito de CBS (crédito presumido não parametrizado) + Funrural 1,5%. Confirmar.
- Valores são **estimativa**; a apuração efetiva vem do XML da NF (quando importado).

- **Base oficial da Receita (RTC)** carregada em `public/rtc-base.js` (V0074, 26/11/2026, recorte agro). Atualizar quando a Receita publicar versão nova: clonar `ReceitaFederal/calculadora-rtc-regime-regular` e rodar `python3 tools/gerar-base-rtc.py <pasta>`; depois publicar.
- A base oficial **confirmou** as reduções (farelo/torta/linter/grãos/óleos 60%; feijão 100%). Ela **não traz** a alíquota cheia de CBS 2027: o 11,2% segue sendo premissa.
- **Diferimento (cClassTrib 515001):** farelo, torta, grãos e linter aparecem como possíveis operações com CBS diferida (LC 214 art. 138 §2). O sistema calcula como tributada com redução e avisa; o contador decide. Pode mudar o caixa do mês.
- Informe o **NCM** em cada produto: sem NCM o motor cai na classe da categoria.

## Cadastros iniciais (Cadastros / Configurações)
Filiais, usuários reais (cada um faz o "Primeiro acesso"), matriz de acessos, contas bancárias (1 ou 2), saldo inicial, tabelas de desconto por produto, alíquota de CBS do frete (padrão 11,2%), produtos e parceiros. O sistema já começa zerado (sem dados de exemplo).

## Piloto de 30 a 60 dias, em paralelo com o Excel
- Todo dia: comparar o resultado de cada negócio no ERP com o Excel.
- **Critério para desligar o Excel:** 30 dias seguidos sem divergência de resultado por negócio acima de 0,5%, nenhuma NF ou ticket duplicado, saldo bancário conferido todo dia, backup restaurado com sucesso uma vez.
- Treinar cada papel com os manuais em `/manuais` (PDF por módulo).

## Depois da entrada em operação (ondas)
IBS (0,1% em 2027-28, hoje não calculado); motor tributário no servidor (calculadoras oficiais da RTC); conferência automática contrato × NF × financeiro; alçadas de aprovação por valor e margem; posição comercial e marcação a mercado; aditivos e versões de contrato; CIOT/CT-e/MDF-e/piso ANTT; conciliação por OFX; mais de um CNPJ.
