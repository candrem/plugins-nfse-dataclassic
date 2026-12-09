# Personalizar para a sua empresa

Faça uma vez, antes do primeiro lote. Peça ao responsável financeiro os códigos.

## dados/config.json
| Campo | O que é |
|---|---|
| `pastaNotasEmitidas` | Pasta onde ficam as NFS-e emitidas (PDF/XML/relatórios) |
| `pastaLogs` | Onde guardar logs JSON, relatórios e prints de conferência |
| `vencimentoDias` | Dias corridos da emissão até o vencimento |
| `aliquotaIrrf` | % de IRRF esperado (só gera alerta; vale o valor da nota) |
| `cabecalho.tipoDoc` | Tipo de documento da NFS-e no Dataclassic |
| `cabecalho.planoContas` | Conta de receita do plano de contas |
| `cabecalho.centro` / `subcentro` | Centro e subcentro de custo |
| `cabecalho.vendedor` | Código do vendedor |

## dados/empresas.json
Uma entrada por empresa que emite as notas: `codigo` (empresa no Dataclassic), `cnpj`
(só dígitos), `sufixo` (letra do título, ex. `4234/2026A`) e `pastaEmissao` (início do nome
da subpasta da empresa na pasta das notas, se houver).

## dados/clientes.json
Comece com o exemplo ou vazio (`"clientes": []`). A cada cliente conferido pelo CNPJ,
acrescente: `codigo`, `nome`, `cnpj`, `pasta`, `prefixoHistorico`, `anexarPdf`, `contrato`.

## Regras diferentes
Se a sua empresa tem outra regra (ex.: ISS retido também como desconto, vencimento em dia
fixo), anote em `references/regras.md` e avise o agente no início do lote.

## Não coloque aqui
Senhas, tokens ou dados que não devam ir para o GitHub. Se o seu repositório for público,
mantenha `dados/` com valores de exemplo e guarde a versão real só na sua máquina.
