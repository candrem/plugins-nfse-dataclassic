---
name: lancar-nfse-dataclassic
description: Lança NFS-e emitidas como títulos no Contas a Receber 04010 do Dataclassic, a partir dos PDFs/XML ou relatórios de emissão, com checagem de duplicidade, conferência e relatório de fechamento. Usa a configuração da empresa em dados/.
---

# Lançar NFS-e no Dataclassic (04010 – Contas a Receber)

Use esta skill quando o usuário pedir para lançar, conferir ou retomar um lote de notas
fiscais de serviço (NFS-e) no Dataclassic.

## Antes do primeiro uso: configurar
Os arquivos de `dados/` vêm como **modelo**. Se ainda tiverem `00000000000000`,
`MINHA EMPRESA` ou `<...>`, pare e ajude o usuário a preenchê-los (ver
`references/personalizar.md`):
- `dados/config.json` — pastas, prazo de vencimento, alíquota de IRRF esperada e os
  códigos fixos da aba Cabeçalho (tipo doc, plano de contas, centro, subcentro, vendedor).
- `dados/empresas.json` — empresas emitentes: código no Dataclassic, CNPJ e sufixo do título.
- `dados/clientes.json` — clientes já conferidos (pode começar só com o exemplo).

Arquivos de apoio (leia quando chegar na etapa):
- `references/regras.md` — regras de preenchimento.
- `references/tela-04010.md` — campos e botões da tela, ordem de digitação.
- `references/checklist-conferencia.md` — conferência por título e do lote.
- `references/acesso-e-operacao.md` — como operar o sistema com segurança. **Leia antes de tocar na tela.**
- `scripts/` — Python 3 (pypdf; openpyxl só para listagem .xlsx).

## Princípios (não negociáveis)

1. **Nunca alterar, excluir ou sobrescrever título existente.** Existente = pular e
   relatar para revisão manual.
2. **Usar os valores expressos na nota**, mesmo que o IRRF não dê a alíquota exata.
3. **Não presumir**: competência, cliente, setor ou período que não estiverem claros
   viram pergunta ao usuário ou item do relatório. Nunca invente dados.
4. **Consultar duplicidade no sistema antes de incluir** cada faixa de números.
5. **Conferir depois de gravar** (F5 na consulta e reabrir o título). Só então marcar
   como salvo, anexar e mover o PDF.
6. Parar quando o usuário pedir e registrar exatamente onde parou.
7. **Ficar somente no Dataclassic**: não abrir outros programas nem usar atalhos
   globais de teclado; prefira o mouse para navegar.
8. Orientações pontuais do usuário (ex.: "não anexar PDF deste cliente") valem só para o
   caso dito; registre-as no log.

## Fluxo

### Etapa padrão: conciliar emitidas x lançadas (sempre antes de lançar)
Algumas notas podem ter sido lançadas à mão por outras pessoas. Antes de qualquer inclusão:
1. Inventariar as emitidas da pasta configurada em `pastaNotasEmitidas`:
   ```
   python scripts/ler_relatorios_emissao.py "<pastaNotasEmitidas>" -o emitidas.json [--mes NOVEMBRO]
   ```
   Lê os relatórios HTML da emissão (só status "emitida"), unifica a mesma nota em vários
   relatórios e mostra a faixa de números por empresa. Use também `extrair_nfse.py` nos
   DANFSe em PDF, quando existirem.
2. No 04010, consultar cada prefixo da faixa (ex. `44%/2026A`), Todos os Registros,
   duvidosos visíveis, sem cliente e sem datas. Exportar ou transcrever a grade para um CSV.
3. ```
   python scripts/conciliar_emitidas.py emitidas.json --listagem consulta.csv -o conciliacao
   ```
   Resultado: já lançadas, lançadas com divergência, número ocupado por outro cliente
   (conflito) e **a lançar**. Mostre o `conciliacao.html` ao usuário. O arquivo
   `conciliacao-a-lancar.json` entra direto no `preparar_lote.py`.

### 0. Acessar
- O usuário abre o Dataclassic e faz o login; peça e aguarde. Veja
  `references/acesso-e-operacao.md`.

### 1. Preparar
- Confirme com o usuário: município/cliente (subpasta), competência do lote (e por
  subpasta, ex. `SETEMBRO=09/2026`) e se há exceções. Sem resposta sobre competência,
  deixe "A DEFINIR" e não lance esses títulos.
- Ignore subpastas `Lancadas*`.
- Rode:
  ```
  python scripts/extrair_nfse.py "<pasta do município>" --recursivo -o extraido.json
  python scripts/preparar_lote.py extraido.json -o plano --municipio "<Município>" \
      --competencia-pelo-periodo [--competencia MM/AAAA] [--competencia-subpasta SETEMBRO=09/2026] \
      [--competencia-sem-periodo MM/AAAA] [--cliente-unico <código>] [--contrato nº/ano]
  ```
  Competência = mês dos serviços (fim do período de trabalho). `--competencia-sem-periodo`
  e `--cliente-unico` só com orientação do usuário para o lote.
- Se houver relatório consolidado do lote, confira quantidade, bruto, IRRF e líquido.
- Abra cada PDF com aviso (e por amostragem os demais) e confira número, emissão,
  CNPJs, bruto, IRRF e líquido contra o `plano.html`. PDF sem texto: leia a imagem.
- Mostre ao usuário o resumo do plano (quantidade, totais, bloqueios, alertas) antes de
  começar a digitar, salvo se ele já autorizou o lote inteiro.

### 2. Checar duplicidade no 04010
- Na consulta (F5-Filtrar): **Todos os Registros**, "Ocultar títulos DUVIDOSOS"
  desmarcado, **Nº Doc** com o prefixo da faixa, sem filtro de cliente e sem datas.
- Exporte a grade (botão Exportar) ou transcreva para CSV e rode:
  ```
  python scripts/checar_duplicidade.py plano.json --listagem consulta.csv --logs "<pastaLogs>"
  ```
- `existente_mesmo_cliente` e `ocupado_outro_cliente` ficam bloqueados: não lance,
  vão para revisão manual com os dados do registro existente.

### 3. Conferir o cliente
- Pesquise o cliente pelo nome com prefixo `%` (ex. `%EXEMPLO`) e confirme que o
  **CNPJ do tomador** na nota é o do cadastro. Use o código conferido.
- Cliente novo conferido: acrescente em `dados/clientes.json`.

### 4. Incluir cada título (Ins-Novo)
Siga `references/tela-04010.md`. Resumo por título:
- Nº do Título e Número Doc. Fiscal: `<nº nota>/<ano><sufixo da empresa>`.
- Data do Título = emissão; Mês de Competência; Venc. = emissão + `vencimentoDias`
  (e Venc. Original igual).
- Histórico `<prefixoHistorico> - <SETOR>` em maiúsculas sem acento.
- Cliente; Empresa conforme CNPJ do emitente (`dados/empresas.json`).
- R$ Bruto = valor dos serviços; Desconto = IRRF; conferir R$ Líquido = bruto − IRRF.
- Aba Cabeçalho: valores de `dados/config.json > cabecalho`.
- Núm. Contrato: da nota, de `--contrato` ou do `contrato` do cliente. Faltou: deixe vazio;
  o fechamento lista esses títulos.
- Observações: `<título> - <AF/NAF/OS/OC nº>`.
- F10-Salvar. Avisos do sistema sobre desconto podem aparecer: leia, reconheça e confirme
  que gravou.
- Docs > Novo: anexe o PDF da nota (exceto clientes com `anexarPdf: false`). Feche e
  reabra Docs para confirmar o vínculo.
- Conferência do título (checklist) e então:
  `python scripts/registrar_lote.py plano.json marcar <título> --salvo --anexado --conferido`

### 5. Fechar o lote
- Consulta final: Nº Doc da faixa, cliente `%<MUNICÍPIO>`, emissão do lote, Todos os
  Registros; F5. Anote "Total de Registros" e "Valor Título" do rodapé e guarde print.
- ```
  python scripts/registrar_lote.py plano.json fechar --pasta-log "<pastaLogs>" \
      --consulta-qtd N --consulta-liquido V [--parada "..."]
  ```
  Se "NÃO CONFERE", investigue antes de mover arquivos.
- Mover PDFs lançados (primeiro simule, depois execute):
  ```
  python scripts/mover_lancadas.py plano.json --origem "<pasta do município>"
  python scripts/mover_lancadas.py plano.json --origem "<pasta do município>" --executar
  ```
- Entregue ao usuário: relatório HTML, prints de conferência, pendências, revisões
  manuais, notas sem período e onde retomar.

## Retomar um lote interrompido
Leia o último log (`<municipio>-<data>.json`): `fechamento.primeiraPendente`. Refaça a
checagem de duplicidade da faixa restante antes de continuar.
