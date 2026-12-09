#!/usr/bin/env python3
"""Monta o PLANO DO LOTE: o que será digitado em cada título do 04010, com alertas.

Uso:
    python preparar_lote.py extraido.json -o plano --municipio "Exemplo" \
        [--competencia 10/2026] [--competencia-subpasta SETEMBRO=09/2026 ...] \
        [--competencia-pelo-periodo] [--competencia-sem-periodo 09/2026] [--cliente-unico 00000000] [--contrato 1/2026] \
        [--dias-vencimento N] [--aliquota-irrf P]

Gera plano.json, plano.csv (separador ;) e plano.html para o usuário revisar
ANTES de qualquer inclusão no Dataclassic. Nada é lançado por este script.

Regras aplicadas (ver references/regras.md):
  título = <nº nota>/<ano da emissão><sufixo da empresa>   (sufixo em dados/empresas.json)
  vencimento = emissão + vencimentoDias (dados/config.json); vencimento original = vencimento
  desconto = IRRF retido (ISS não entra); líquido = bruto - IRRF
  fixos da aba Cabeçalho: dados/config.json > cabecalho
"""
import argparse
import csv
import html
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
CONFIG = json.loads((AQUI / "dados" / "config.json").read_text(encoding="utf-8"))
FIXOS = CONFIG["cabecalho"]
NAO_CONFIGURADO = [k for k, v in FIXOS.items() if str(v).startswith("<")]


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def carregar(nome):
    return json.loads((AQUI / "dados" / nome).read_text(encoding="utf-8"))


def brl(v):
    if v is None:
        return ""
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def br_data(iso):
    if not iso:
        return ""
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("extraido")
    ap.add_argument("-o", "--saida", default="plano")
    ap.add_argument("--municipio", required=True, help="nome da pasta/município do lote")
    ap.add_argument("--competencia", help="MM/AAAA padrão do lote (sem isso, fica 'A DEFINIR')")
    ap.add_argument("--competencia-subpasta", action="append", default=[],
                    help="SUBPASTA=MM/AAAA, ex.: SETEMBRO=09/2026")
    ap.add_argument("--competencia-pelo-periodo", action="store_true",
                    help="competência = mês/ano do FIM do período de trabalho (10/09 a 09/10/2026 -> 10/2026)")
    ap.add_argument("--competencia-sem-periodo", help="MM/AAAA para notas sem período na descrição (só se o usuário mandar)")
    ap.add_argument("--cliente-unico", help="código do cliente a usar em todas as notas (só com orientação do usuário)")
    ap.add_argument("--contrato", help="nº do contrato (ex. 22/2024) para as notas sem contrato no texto (só com orientação do usuário)")
    ap.add_argument("--dias-vencimento", type=int, default=CONFIG.get("vencimentoDias", 30))
    ap.add_argument("--aliquota-irrf", type=float, default=CONFIG.get("aliquotaIrrf", 4.8), help="%% esperado, só para alerta")
    a = ap.parse_args()

    empresas = {e["cnpj"]: e for e in carregar("empresas.json")["empresas"]}
    clientes = {c["cnpj"]: c for c in carregar("clientes.json")["clientes"]}
    comp_sub = dict(x.split("=", 1) for x in a.competencia_subpasta)
    comp_sub = {sem_acento(k).upper(): v for k, v in comp_sub.items()}
    notas = json.loads(Path(a.extraido).read_text(encoding="utf-8"))

    plano, vistos = [], {}
    for n in notas:
        al = list(n.get("avisos", []))
        if NAO_CONFIGURADO:
            al.append("BLOQUEIO config_nao_preenchida: preencha dados/config.json > cabecalho (" + ", ".join(NAO_CONFIGURADO) + ")")
        emp = empresas.get(n.get("cnpjPrestador") or "")
        cli = clientes.get(n.get("cnpjTomador") or "")
        if a.cliente_unico:
            cli = next((c for c in clientes.values() if c["codigo"] == a.cliente_unico),
                       {"codigo": a.cliente_unico, "nome": n.get("razaoTomador")})
        if not emp:
            al.append(f"BLOQUEIO emitente_desconhecido: CNPJ {n.get('cnpjPrestador')}")
        if not cli:
            al.append(f"CONFERIR cliente_nao_cadastrado_no_plugin: CNPJ tomador {n.get('cnpjTomador')} (pesquisar no 04010 por %NOME e conferir CNPJ)")
        emissao = n.get("emissao")
        venc = None
        if emissao:
            venc = (date.fromisoformat(emissao) + timedelta(days=a.dias_vencimento)).isoformat()
        ano = emissao[:4] if emissao else "????"
        titulo = f"{n.get('numero')}/{ano}{emp['sufixo'] if emp else '?'}"
        if titulo in vistos:
            al.append(f"BLOQUEIO numero_repetido_no_lote: {vistos[titulo]}")
        vistos[titulo] = n["arquivo"]

        bruto, irrf, liq = n.get("bruto"), n.get("irrf"), n.get("liquido")
        if irrf is None and bruto is not None and liq is not None:
            irrf = round(bruto - liq, 2)
            al.append("irrf_deduzido_de_bruto_menos_liquido")
        if bruto is not None and irrf is not None:
            if liq is None:
                liq = round(bruto - irrf, 2)
            elif abs(round(bruto - irrf, 2) - liq) > 0.01:
                iss_ret = n.get("iss") if n.get("issRetido") else None
                al.append(f"CONFERIR liquido_diferente_de_bruto_menos_irrf: {brl(bruto)} - {brl(irrf)} != {brl(liq)}"
                          + (f" (ISS retido {brl(iss_ret)}?)" if iss_ret else ""))
            if bruto:
                pct = irrf / bruto * 100
                if abs(pct - a.aliquota_irrf) > 0.05:
                    al.append(f"CONFERIR irrf_{pct:.2f}%_diferente_de_{a.aliquota_irrf}% (usar o valor expresso na nota)")

        sub = sem_acento(n.get("subpasta") or "").upper()
        comp = next((v for k, v in comp_sub.items() if k and k in sub), None)
        if not comp and a.competencia_pelo_periodo and n.get("periodo"):
            datas = re.findall(r"\d{2}/(\d{2})(?:/(\d{2,4}))?", n["periodo"])
            if datas:
                mes, ano = datas[-1]
                ano = ano or (emissao or "????")[:4]
                comp = f"{mes}/{'20' + ano if len(ano) == 2 else ano}"
        if not comp and not n.get("periodo") and a.competencia_sem_periodo:
            comp = a.competencia_sem_periodo
        comp = comp or a.competencia
        if not comp:
            comp = "A DEFINIR"
            al.append("BLOQUEIO competencia_a_definir: perguntar ao usuário")
        if not n.get("periodo"):
            al.append("sem_periodo_na_descricao (informar no relatório final)")

        prefixo = (cli or {}).get("prefixoHistorico") or f"MUNICIPIO DE {sem_acento(a.municipio).upper()}"
        setor = sem_acento(n.get("setor") or "").upper().strip()
        setor = re.sub(r"\s+", " ", setor)
        historico = f"{prefixo} - {setor}" if setor else prefixo
        if not setor:
            al.append("CONFERIR setor_nao_identificado_para_o_historico")
        if len(historico) > 60:
            al.append(f"CONFERIR historico_com_{len(historico)}_caracteres (campo pode cortar; abreviar)")
        obs = f"{titulo} - {n['referencia']}" if n.get("referencia") else titulo
        contrato = n.get("contrato") or a.contrato or (cli or {}).get("contrato")
        if not contrato:
            al.append("sem_contrato: lançar com Núm. Contrato vazio e listar no relatório final para correção manual")
        elif n.get("contrato") and (cli or {}).get("contrato") and n["contrato"] != cli["contrato"]:
            al.append(f"CONFERIR contrato_da_nota_{n['contrato']}_difere_do_cadastro_{cli['contrato']}")

        plano.append({
            "arquivo": n["arquivo"],
            "caminho": n.get("caminho"),
            "numero": n.get("numero"),
            "titulo": titulo,
            "numeroDocFiscal": titulo,
            "dataTitulo": emissao,
            "competencia": comp,
            "vencimento": venc,
            "vencimentoOriginal": venc,
            "empresa": emp["codigo"] if emp else None,
            "empresaNome": emp["nome"] if emp else None,
            "cliente": cli["codigo"] if cli else None,
            "clienteNome": cli["nome"] if cli else n.get("razaoTomador"),
            "cnpjTomador": n.get("cnpjTomador"),
            "historico": historico,
            "observacoes": obs,
            "contrato": contrato,
            "bruto": bruto,
            "desconto": irrf,
            "liquido": liq,
            "anexarPdf": (cli or {}).get("anexarPdf", True),
            **FIXOS,
            "alertas": al,
            "bloqueado": any(x.startswith("BLOQUEIO") for x in al),
            "status": "planejado",
        })
    plano.sort(key=lambda p: (p["empresa"] or "", int(p["numero"]) if (p["numero"] or "").isdigit() else 0))

    tot = {k: round(sum(p[k] or 0 for p in plano), 2) for k in ("bruto", "desconto", "liquido")}
    saida = {"municipio": a.municipio, "geradoEm": date.today().isoformat(), "totais": tot,
             "quantidade": len(plano), "bloqueados": sum(p["bloqueado"] for p in plano), "titulos": plano}
    Path(a.saida + ".json").write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")

    cols = ["titulo", "dataTitulo", "competencia", "vencimento", "empresa", "cliente", "contrato", "historico",
            "observacoes", "bruto", "desconto", "liquido", "anexarPdf", "arquivo", "alertas"]
    with open(a.saida + ".csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        for p in plano:
            w.writerow([" | ".join(p[c]) if c == "alertas" else
                        brl(p[c]) if c in ("bruto", "desconto", "liquido") else
                        br_data(p[c]) if c in ("dataTitulo", "vencimento") else p[c] for c in cols])

    linhas = "".join(
        f"<tr class='{'blq' if p['bloqueado'] else ('alt' if p['alertas'] else '')}'>"
        f"<td>{html.escape(p['titulo'])}</td><td>{br_data(p['dataTitulo'])}</td><td>{p['competencia']}</td>"
        f"<td>{br_data(p['vencimento'])}</td><td>{p['empresa'] or '?'}</td><td>{p['cliente'] or '?'}</td><td>{p.get('contrato') or '?'}</td>"
        f"<td>{html.escape(p['historico'])}</td><td class=n>{brl(p['bruto'])}</td><td class=n>{brl(p['desconto'])}</td>"
        f"<td class=n>{brl(p['liquido'])}</td><td>{'sim' if p['anexarPdf'] else 'não'}</td>"
        f"<td><small>{html.escape(p['arquivo'])}<br>{'<br>'.join(html.escape(x) for x in p['alertas'])}</small></td></tr>"
        for p in plano)
    (Path(a.saida + ".html")).write_text(f"""<!doctype html><meta charset=utf-8>
<title>Plano do lote - {html.escape(a.municipio)}</title>
<style>body{{font:14px Arial,sans-serif;margin:24px;color:#1b2e40}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccd5df;padding:6px;vertical-align:top}}th{{background:#173f60;color:#fff}}
.n{{text-align:right;white-space:nowrap}}.blq{{background:#fde2e2}}.alt{{background:#fff6dc}}</style>
<h1>Plano do lote — {html.escape(a.municipio)}</h1>
<p>{len(plano)} notas · bruto R$ {brl(tot['bruto'])} · IRRF R$ {brl(tot['desconto'])} · líquido R$ {brl(tot['liquido'])}
· <b>{saida['bloqueados']} bloqueadas</b> (vermelho) · amarelo = conferir.</p>
<p>Fixos: tipo doc {html.escape(str(FIXOS.get("tipoDoc")))} · plano {html.escape(str(FIXOS.get("planoContas")))} · centro {html.escape(str(FIXOS.get("centro")))} · subcentro {html.escape(str(FIXOS.get("subcentro")))} · vendedor {html.escape(str(FIXOS.get("vendedor")))} · {html.escape(str(FIXOS.get("parcelas")))} parcela(s) · {html.escape(str(FIXOS.get("situacao")))} · {html.escape(str(FIXOS.get("recebimento")))}.</p>
<table><tr><th>Título</th><th>Data</th><th>Comp.</th><th>Venc.</th><th>Emp.</th><th>Cliente</th><th>Contrato</th><th>Histórico</th>
<th>Bruto</th><th>Desconto (IRRF)</th><th>Líquido</th><th>Anexo</th><th>Arquivo / alertas</th></tr>{linhas}
<tr><th colspan=8>Total</th><th class=n>{brl(tot['bruto'])}</th><th class=n>{brl(tot['desconto'])}</th><th class=n>{brl(tot['liquido'])}</th><th colspan=2></th></tr></table>
""", encoding="utf-8")
    print(f"{len(plano)} títulos planejados, {saida['bloqueados']} bloqueados. Líquido R$ {brl(tot['liquido'])}."
          f" -> {a.saida}.json/.csv/.html")


if __name__ == "__main__":
    main()
