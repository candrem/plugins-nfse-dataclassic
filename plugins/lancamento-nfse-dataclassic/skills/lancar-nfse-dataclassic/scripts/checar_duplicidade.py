#!/usr/bin/env python3
"""Cruza o plano do lote com títulos que JÁ EXISTEM no 04010.

Uso:
    python checar_duplicidade.py plano.json --listagem consulta.csv [--listagem outra.xlsx] \
        [--logs "pasta/automacao-dataclassic"] -o plano.json

--listagem: o resultado da consulta do 04010 (F5-Filtrar com "Todos os Registros",
    "Ocultar títulos DUVIDOSOS" desmarcado, Nº Doc com o prefixo da faixa, ex. 42%/2026A,
    SEM filtro de cliente e SEM datas) exportado pelo botão "Exportar" (CSV/XLSX),
    ou transcrito pelo agente para CSV com as colunas da grade:
    Nº Doc;Historico;Nome Fantasia;Data;Venc.;Valor Titulo;Data Baixa;Valor Pago
--logs: pasta com JSON de lotes anteriores (formato do registrar_lote.py); títulos com
    "salvo": true entram como existentes.

Classificação gravada em cada título (campo "duplicidade"):
    novo                    -> pode incluir
    existente_mesmo_cliente -> NÃO incluir nem alterar; vai para revisão manual
                               (listar divergências de valor/datas)
    ocupado_outro_cliente   -> NÃO incluir; conflito de numeração para o usuário decidir
A consulta no sistema continua obrigatória: este script só organiza o resultado.
"""
import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().upper()


def num(s):
    if s in (None, ""):
        return None
    if isinstance(s, (int, float)):
        return round(float(s), 2)
    s = str(s).strip().replace("R$", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def chave(t):
    return norm(t).replace(" ", "")


def ler_listagem(p):
    p = Path(p)
    linhas = []
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        ws = load_workbook(p, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        cab = [norm(c) for c in rows[0]]
        linhas = [dict(zip(cab, r)) for r in rows[1:]]
    else:
        txt = p.read_text(encoding="utf-8-sig", errors="replace")
        dial = csv.Sniffer().sniff(txt[:2000], delimiters=";,\t")
        rd = csv.DictReader(txt.splitlines(), dialect=dial)
        linhas = [{norm(k): v for k, v in r.items()} for r in rd]

    def col(r, *nomes):
        for n in nomes:
            for k in r:
                if k and k.startswith(norm(n)):
                    return r[k]
        return None

    out = []
    for r in linhas:
        t = col(r, "Nº DOC", "N DOC", "NO DOC", "NUMERO", "TITULO")
        if not t:
            continue
        out.append({"titulo": chave(t), "historico": norm(col(r, "HISTORICO")),
                    "fantasia": norm(col(r, "NOME FANTASIA", "FANTASIA")),
                    "emissao": str(col(r, "DATA") or ""), "vencimento": str(col(r, "VENC") or ""),
                    "valor": num(col(r, "VALOR TITULO", "VALOR")), "baixa": str(col(r, "DATA BAIXA") or ""),
                    "fonte": p.name})
    return out


def ler_logs(pasta):
    out = []
    for f in Path(pasta).glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict):
            continue
        listas = [v for k, v in d.items() if isinstance(v, list) and k in ("notas", "titulos", "setembro", "outubro")]
        for lst in listas:
            for n in lst:
                if isinstance(n, dict) and n.get("titulo") and (n.get("salvo") or n.get("status") == "salvo"):
                    out.append({"titulo": chave(n["titulo"]), "historico": norm(n.get("historico")),
                                "fantasia": "", "emissao": n.get("emissao", ""), "vencimento": n.get("vencimento", ""),
                                "valor": num(n.get("liquido")), "baixa": "", "fonte": f.name})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plano")
    ap.add_argument("--listagem", action="append", default=[])
    ap.add_argument("--logs")
    ap.add_argument("-o", "--saida")
    a = ap.parse_args()
    plano = json.loads(Path(a.plano).read_text(encoding="utf-8"))
    existentes = []
    for l in a.listagem:
        existentes += ler_listagem(l)
    if a.logs:
        existentes += ler_logs(a.logs)
    if not a.listagem:
        print("ATENÇÃO: sem --listagem do sistema. Resultado vale só contra os logs; consulte o 04010 antes de incluir.")
    por_titulo = {}
    for e in existentes:
        por_titulo.setdefault(e["titulo"], []).append(e)

    cont = {"novo": 0, "existente_mesmo_cliente": 0, "ocupado_outro_cliente": 0}
    for t in plano["titulos"]:
        achados = por_titulo.get(chave(t["titulo"]), [])
        mun = norm(plano["municipio"])
        if not achados:
            t["duplicidade"] = "novo"
        else:
            mesmo = [e for e in achados if mun in e["historico"] or mun in e["fantasia"]
                     or norm(t.get("clienteNome")) in (e["historico"] + " " + e["fantasia"])]
            if mesmo:
                e = mesmo[0]
                t["duplicidade"] = "existente_mesmo_cliente"
                div = []
                if e["valor"] is not None and t.get("liquido") is not None and abs(e["valor"] - t["liquido"]) > 0.01:
                    div.append(f"liquido sistema {e['valor']} x nota {t['liquido']}")
                t["existente"] = {**e, "divergencias": div}
            else:
                t["duplicidade"] = "ocupado_outro_cliente"
                t["existente"] = achados[0]
            t["bloqueado"] = True
            t["alertas"].append(f"BLOQUEIO {t['duplicidade']}: {t['existente']['historico'] or t['existente']['fonte']}")
        cont[t["duplicidade"]] += 1
    plano["duplicidadeChecada"] = {"listagens": a.listagem, "logs": a.logs, **cont}
    plano["bloqueados"] = sum(t["bloqueado"] for t in plano["titulos"])
    Path(a.saida or a.plano).write_text(json.dumps(plano, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"novos {cont['novo']} · existentes do mesmo cliente {cont['existente_mesmo_cliente']}"
          f" · número ocupado por outro cliente {cont['ocupado_outro_cliente']}")
    for t in plano["titulos"]:
        if t["duplicidade"] != "novo":
            print(f"  {t['titulo']}: {t['duplicidade']} -> {t['existente']['historico']}")


if __name__ == "__main__":
    main()
