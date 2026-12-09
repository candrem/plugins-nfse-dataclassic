#!/usr/bin/env python3
"""Concilia as NFS-e EMITIDAS com o que já está lançado no 04010 do Dataclassic.

Uso:
    python conciliar_emitidas.py emitidas.json --listagem consulta_1.csv --listagem consulta_2.csv \
        -o conciliacao   [--ano 2026]

emitidas.json: saída do ler_relatorios_emissao.py (ou do extrair_nfse.py).
--listagem: grade da consulta do 04010 (Todos os Registros, duvidosos visíveis, sem cliente e sem
    datas, Nº Doc por prefixo da faixa, ex.: 44%/2026A, 45%/2026A...), exportada pelo
    botão Exportar ou transcrita para CSV com as colunas da grade:
    Nº Doc;Cliente;Historico;Nome Fantasia;Data;Venc.;Valor Titulo;Data Baixa;Valor Pago
    Junte TODAS as faixas de número das notas emitidas.

Classificação de cada nota emitida:
    lancada              título existe, histórico do mesmo município e líquido igual
    lancada_divergente   título existe para o mesmo município mas o valor difere (revisar)
    numero_ocupado       título com esse número é de outro cliente (conflito; usuário decide)
    a_lancar             não existe no 04010
Gera conciliacao.json (as notas a_lancar entram direto no preparar_lote.py), .csv e .html.
"""
import argparse
import csv
import html
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

SUFIXO = {e["cnpj"]: e["sufixo"] for e in json.loads((Path(__file__).resolve().parent.parent / "dados" / "empresas.json").read_text(encoding="utf-8"))["empresas"]}


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().upper()


def num(s):
    s = str(s or "").replace("R$", "").strip()
    if not re.search(r"\d", s):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def brl(v):
    return "" if v is None else f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def ler_listagem(p):
    p = Path(p)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        rows = list(load_workbook(p, read_only=True, data_only=True).active.iter_rows(values_only=True))
        cab = [norm(c) for c in rows[0]]
        linhas = [dict(zip(cab, r)) for r in rows[1:]]
    else:
        txt = p.read_text(encoding="utf-8-sig", errors="replace")
        dial = csv.Sniffer().sniff(txt[:2000], delimiters=";,\t")
        linhas = [{norm(k): v for k, v in r.items()} for r in csv.DictReader(txt.splitlines(), dialect=dial)]

    def col(r, *nomes):
        for n in nomes:
            for k in r:
                if k and k.startswith(norm(n)):
                    return r[k]
        return None
    out = {}
    for r in linhas:
        t = norm(col(r, "Nº DOC", "N DOC", "NO DOC")).replace(" ", "")
        if t:
            out[t] = {"titulo": t, "cliente": col(r, "CLIENTE"), "historico": norm(col(r, "HISTORICO")),
                      "fantasia": norm(col(r, "NOME FANTASIA")), "data": col(r, "DATA"),
                      "valor": num(col(r, "VALOR TITULO")), "baixa": col(r, "DATA BAIXA"), "fonte": p.name}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("emitidas")
    ap.add_argument("--listagem", action="append", default=[], required=True)
    ap.add_argument("-o", "--saida", default="conciliacao")
    ap.add_argument("--ano", default="2026")
    a = ap.parse_args()
    notas = json.loads(Path(a.emitidas).read_text(encoding="utf-8"))
    lanc = {}
    for l in a.listagem:
        lanc.update(ler_listagem(l))
    cont = Counter()
    for n in notas:
        suf = SUFIXO.get(n.get("cnpjPrestador") or "", "?")
        tit = f"{n['numero']}/{(n.get('emissao') or a.ano)[:4]}{suf}"
        n["titulo"] = tit
        e = lanc.get(tit.upper())
        mun = norm(n.get("municipio"))
        if not e:
            n["conciliacao"] = "a_lancar"
        elif mun and (mun in e["historico"] or mun in e["fantasia"]):
            ok = e["valor"] is None or n.get("liquido") is None or abs(e["valor"] - n["liquido"]) < 0.01
            n["conciliacao"] = "lancada" if ok else "lancada_divergente"
            n["noSistema"] = e
        else:
            n["conciliacao"] = "numero_ocupado"
            n["noSistema"] = e
        cont[n["conciliacao"]] += 1
    out = {"listagens": a.listagem, "resumo": dict(cont), "notas": notas}
    Path(a.saida + ".json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(a.saida + "-a-lancar.json").write_text(
        json.dumps([n for n in notas if n["conciliacao"] == "a_lancar"], ensure_ascii=False, indent=2), encoding="utf-8")
    with open(a.saida + ".csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["titulo", "municipio", "setor", "bruto", "irrf", "liquido", "conciliacao", "no_sistema", "valor_sistema"])
        for n in notas:
            s = n.get("noSistema") or {}
            w.writerow([n["titulo"], n.get("municipio"), n.get("setor"), brl(n.get("bruto")), brl(n.get("irrf")),
                        brl(n.get("liquido")), n["conciliacao"], s.get("historico", ""), brl(s.get("valor"))])
    grupos = Counter((n["conciliacao"], n.get("municipio") or "?", n["titulo"][-1]) for n in notas)
    tot = lambda c: sum(n.get("liquido") or 0 for n in notas if n["conciliacao"] == c)
    rotulo = {"a_lancar": "A lançar", "lancada": "Já lançadas", "lancada_divergente": "Lançadas com divergência",
              "numero_ocupado": "Número ocupado por outro cliente"}
    sec = ""
    for c in ("numero_ocupado", "lancada_divergente", "a_lancar", "lancada"):
        lst = [n for n in notas if n["conciliacao"] == c]
        if not lst:
            continue
        rows = "".join(
            f"<tr><td>{html.escape(n['titulo'])}</td><td>{html.escape(n.get('municipio') or '')}</td>"
            f"<td>{html.escape(n.get('setor') or '')}</td><td class=n>{brl(n.get('bruto'))}</td>"
            f"<td class=n>{brl(n.get('irrf'))}</td><td class=n>{brl(n.get('liquido'))}</td>"
            f"<td><small>{html.escape((n.get('noSistema') or {}).get('historico', ''))} {brl((n.get('noSistema') or {}).get('valor'))}</small></td></tr>"
            for n in lst)
        sec += (f"<h2>{rotulo[c]} — {len(lst)} (líquido R$ {brl(tot(c))})</h2><table><tr><th>Título</th><th>Município</th>"
                f"<th>Setor</th><th>Bruto</th><th>IRRF</th><th>Líquido</th><th>No sistema</th></tr>{rows}</table>")
    resumo_mun = "".join(f"<tr><td>{m}</td><td>{s}</td><td>{rotulo[c]}</td><td class=n>{q}</td></tr>"
                         for (c, m, s), q in sorted(grupos.items(), key=lambda x: (x[0][1], x[0][0])))
    Path(a.saida + ".html").write_text(f"""<!doctype html><meta charset=utf-8><title>Conciliação NFS-e x Dataclassic</title>
<style>body{{font:14px/1.45 Arial,sans-serif;color:#1b2e40;max-width:1200px;margin:28px auto;padding:0 20px}}
table{{border-collapse:collapse;width:100%;margin:10px 0 24px}}td,th{{border:1px solid #cbd5df;padding:6px;vertical-align:top}}
th{{background:#173f60;color:#fff;text-align:left}}.n{{text-align:right;white-space:nowrap}}</style>
<h1>Conciliação das NFS-e emitidas com o Contas a Receber (04010)</h1>
<p>{len(notas)} notas emitidas · {' · '.join(f'{rotulo[k]}: {v}' for k, v in cont.items())}</p>
<h2>Por município</h2><table><tr><th>Município</th><th>Empresa</th><th>Situação</th><th>Qtde</th></tr>{resumo_mun}</table>
{sec}""", encoding="utf-8")
    print(" · ".join(f"{rotulo[k]}: {v}" for k, v in cont.items()), f"-> {a.saida}.json/.csv/.html")


if __name__ == "__main__":
    main()
