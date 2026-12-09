# Lançamento de NFS-e no Dataclassic (plugin do Claude Code)

Plugin do [Claude Code](https://docs.claude.com/en/docs/claude-code) que ensina o Claude a lançar notas fiscais de serviço (NFS-e) como títulos no **Contas a Receber 04010** do Dataclassic: lê os PDFs/XML, monta o plano do lote, checa duplicidade, confere cada título e gera o relatório de fechamento.

Esta versão **não traz dados de nenhuma empresa**. Você preenche os seus em `dados/` antes do primeiro uso.

## Instalação

No Claude Code:
```
/plugin marketplace add candrem/plugins-nfse-dataclassic
/plugin install lancamento-nfse-dataclassic@nfse-dataclassic
```
Para atualizar: `/plugin marketplace update nfse-dataclassic`.

Requisitos dos scripts: Python 3.10+ e `pip install pypdf openpyxl`.

## Configurar a sua empresa

Na primeira vez, peça ao Claude: *"configure o plugin de lançamento de NFS-e para a minha empresa"*. Ele vai pedir e preencher:

- `dados/config.json`: pastas, prazo de vencimento, alíquota de IRRF e os códigos fixos do 04010 (tipo doc, plano de contas, centro, subcentro, vendedor).
- `dados/empresas.json`: as empresas emitentes (código no Dataclassic, CNPJ, sufixo do título).
- `dados/clientes.json`: clientes já conferidos (pode começar vazio).

Detalhes em `plugins/lancamento-nfse-dataclassic/skills/lancar-nfse-dataclassic/references/personalizar.md`.

> Os arquivos ficam na pasta de instalação do plugin e uma atualização pode trocá-los pelos modelos. Guarde uma cópia dos seus `dados/` ou faça um fork deste repositório (privado) com os seus dados.

## Uso

Peça, por exemplo: *"lance as NFS-e de novembro do município X no Dataclassic"*. O Claude segue o fluxo da skill: concilia emitidas e já lançadas, mostra o plano para você aprovar, lança, confere e entrega o relatório. Ele nunca altera nem exclui títulos existentes.

## Aviso

Use por sua conta e confira os lançamentos. Dataclassic é marca da Databit; este projeto não tem ligação com a empresa.
