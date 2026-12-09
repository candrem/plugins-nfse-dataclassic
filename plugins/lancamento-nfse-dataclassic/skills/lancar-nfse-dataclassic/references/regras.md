# Regras de lançamento — 04010 Contas a Receber

Valores da sua empresa ficam em `dados/`. Ajuste este arquivo se a sua regra for diferente.

## Identificação

| Campo | Regra |
|---|---|
| Empresa | Pelo CNPJ do **emitente** (prestador), conforme `dados/empresas.json` |
| Nº do Título | `<nº da nota>/<ano><sufixo>`, sufixo da empresa. Ex.: `4234/2026A` |
| Número Doc. Fiscal | Igual ao Nº do Título |
| Cliente | Pesquisar nome com `%` (ex. `%EXEMPLO`) e conferir o **CNPJ do tomador**. Cliente com cadastros por setor: usar o que o usuário indicar |
| Histórico | `<prefixoHistorico> - <SECRETARIA OU SETOR>`, maiúsculas, sem acento. Ex.: `MUNICIPIO DE EXEMPLO - SAUDE`. Campo com limite de tamanho (o plugin alerta acima de 60): resumir e pôr a lista completa em Observações |
| Observações | `<título> - <referência>` (AF/NAF/OS/OC). Ex.: `4234/2026A - af 001234/2026` |

## Datas

| Campo | Regra |
|---|---|
| Data do Título | Data de emissão da nota |
| Venc. e Venc. Original | Emissão + `vencimentoDias` dias corridos |
| Mês de Competência | **Mês dos serviços** (mês do fim do período de trabalho). Ex.: 10/09 a 09/10 → 10/AAAA. Sem período na nota: **perguntar** |

## Valores

| Campo | Regra |
|---|---|
| R$ Bruto | Valor total dos serviços |
| Desconto | **IRRF retido**. Usar o valor da nota mesmo se a alíquota não bater |
| R$ Líquido | Bruto − desconto; deve bater com o líquido da nota |
| ISS | Não entra no desconto (padrão; ajuste se o cliente retém ISS e a sua regra pede desconto) |
| Acresc. | 0,00 |

## Aba 1 – Cabeçalho
Valores fixos de `dados/config.json > cabecalho`: situação, parcelas, tipo doc, previsão,
plano de contas, vendedor, centro, subcentro, status de recebimento.
"Título de PREVISÃO DE CONTRATOS" desmarcado.

## Número do contrato
- Campo **Núm. Contrato** da aba Cabeçalho, em todos os títulos.
- Origem, nesta ordem: texto da nota ou do relatório de emissão ("contrato 22/2024",
  "CONTRATO Nº 73/2026", "Contrato 10-2022" → `10/2022`); `--contrato` no `preparar_lote.py`;
  `contrato` do cliente em `dados/clientes.json`.
- Sem contrato: lance vazio e liste no relatório final. Nunca invente o número.

## Anexo e arquivos
- Anexar o PDF no título: **Docs > Novo**. Confirmar fechando e reabrindo Docs.
- Cliente com `anexarPdf: false`: anexo dispensado.
- Após conferência, mover o PDF para `<pasta do município>\Lancadas Dataclassic - DD-MM-AAAA`.

## Duplicidade e conflitos
- Consultar antes de incluir: Todos os Registros, duvidosos visíveis, Nº Doc com prefixo,
  sem cliente e sem datas.
- Título já existente do mesmo cliente: **não alterar**; relatar diferenças.
- Número ocupado por outro cliente: **não lançar**; o usuário decide a numeração.
