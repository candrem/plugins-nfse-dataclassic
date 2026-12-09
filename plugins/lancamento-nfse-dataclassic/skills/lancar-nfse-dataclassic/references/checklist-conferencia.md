# Checklist de conferência

## Antes do lote
- [ ] Município, pasta de origem e empresa(s) emitente(s) identificados
- [ ] Competência definida pelo usuário (por lote e por subpasta)
- [ ] Exceções do usuário anotadas (sem anexo, numeração especial, parada)
- [ ] `plano.html` revisado: sem BLOQUEIO não resolvido; alertas CONFERIR vistos no PDF
- [ ] Totais do plano batem com o relatório consolidado do lote, se houver (quantidade, bruto, IRRF, líquido)
- [ ] Notas sem período de trabalho separadas para o relatório final
- [ ] Consulta de duplicidade feita no 04010 (Todos os Registros, duvidosos visíveis, Nº Doc com %, sem cliente, sem datas) e `checar_duplicidade.py` rodado
- [ ] Cliente conferido pelo CNPJ do tomador

## Para cada título (depois do F10 e de reabrir)
- [ ] Título aparece na consulta após F5 (gravação às vezes falha sem aviso)
- [ ] Nº do Título e Nº Doc. Fiscal = `<nota>/<ano><sufixo>` corretos para a empresa
- [ ] Empresa conforme CNPJ do emitente (`dados/empresas.json`)
- [ ] Cliente correto (código e fantasia)
- [ ] Data do Título = emissão
- [ ] Mês de Competência conforme definido
- [ ] Venc. e Venc. Original = emissão + `vencimentoDias`
- [ ] R$ Bruto = valor dos serviços da nota
- [ ] Desconto = IRRF da nota; ISS não deduzido
- [ ] R$ Líquido = líquido da nota
- [ ] Histórico com município e setor; Observações com título e referência
- [ ] Cabeçalho conforme `dados/config.json > cabecalho`
- [ ] PDF anexado em Docs e vínculo confirmado (ou dispensa registrada)
- [ ] `registrar_lote.py marcar <título> --salvo --anexado --conferido`

## Fechamento
- [ ] Consulta final (Nº Doc da faixa, `%<MUNICÍPIO>`, emissão do lote, Todos os Registros, F5)
- [ ] Rodapé: Total de Registros = títulos salvos; Valor Título = líquido somado; Valor pago 0,00
- [ ] Print da consulta final salvo na `pastaLogs`
- [ ] `registrar_lote.py fechar` → "CONFERE"
- [ ] PDFs movidos para `Lancadas Dataclassic - DD-MM-AAAA` (simulação antes); print da pasta
- [ ] Relatório entregue: lançados, pendentes, revisão manual, sem período, onde retomar
