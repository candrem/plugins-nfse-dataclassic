# Plugin: lancamento-nfse-dataclassic (v1.0.0)

Ensina um agente Claude a lançar NFS-e no Contas a Receber 04010 do Dataclassic.

## Conteúdo
- `skills/lancar-nfse-dataclassic/SKILL.md` — fluxo completo e princípios
- `references/` — personalização, regras, mapa da tela 04010, checklist de conferência, operação
- `dados/` — **modelos** para preencher: `config.json`, `empresas.json`, `clientes.json`
- `scripts/`
  - `ler_relatorios_emissao.py` — inventaria as NFS-e emitidas pelos relatórios HTML da emissão
  - `conciliar_emitidas.py` — cruza emitidas com a consulta do 04010: lançadas, conflitos, a lançar
  - `extrair_nfse.py` — lê PDFs/XML (ABRASF e padrão nacional)
  - `preparar_lote.py` — gera o plano do lote (JSON/CSV/HTML) com todos os campos e alertas
  - `checar_duplicidade.py` — cruza o plano com a consulta exportada do 04010 e com logs anteriores
  - `registrar_lote.py` — marca títulos salvos/anexados/conferidos e gera log + relatório de fechamento
  - `mover_lancadas.py` — move PDFs conferidos para `Lancadas Dataclassic - DD-MM-AAAA` (simula por padrão)

Requisitos: Python 3.10+, `pip install pypdf openpyxl`.
