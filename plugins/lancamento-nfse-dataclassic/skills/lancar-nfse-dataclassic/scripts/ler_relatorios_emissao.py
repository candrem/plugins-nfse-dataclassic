#!/usr/bin/env python3
"""Inventaria as NFS-e EMITIDAS a partir dos relatórios HTML de emissão e dos DANFSe.

Uso:
    python ler_relatorios_emissao.py "<...>\\NOTAS FISCAIS DE SERVIÇOS EMITIDAS\\Exercicio 2026" \
        -o emitidas.json [--mes NOVEMBRO]

Estrutura esperada da pasta (exemplo):
    Exercicio <ano>\\<Empresa (pastaEmissao em dados/empresas.json)>\\<MÊS>\\<MUNICÍPIO>\\...
    com relatórios HTML da emissão (tabela "NFS-e / DANFSe | OS | Parcial | Setor | Bruto | IRRF |
    Líquido | Status | Pendência") e, às vezes, os DANFSe em PDF.

O que sai (formato aceito pelo preparar_lote.py):
    numero, chave (50 dígitos), cnpjPrestador (da chave), empresaPasta, municipio, setor, referencia (OS),
    bruto, irrf, liquido, contrato (nº/ano, do texto da linha), status, emissao (da chave/portal; conferir), linkDanfse, fonte (relatório),
    avisos.
Só entram notas com status "emitida". Rascunhos e pendentes vão para o resumo, não para o lote.
A mesma nota em vários relatórios (por município e consolidado) é unificada pela chave/número.

Chave de acesso NFS-e nacional (50 dígitos):
    [0:7] município emissor · [7] ambiente · [8] tipo inscrição · [9:23] CNPJ emitente ·
    [23:36] número NFS-e · [36:40] AAMM da emissão · [40:49] código · [49] DV
"""
import argparse
import html as H
import json
import re
import sys
from collections import Counter
from pathlib import Path

# nome da subpasta da empresa -> CNPJ (dados/empresas.json, campo pastaEmissao); maior nome primeiro
EMPRESAS_PASTA = dict(sorted(((e["pastaEmissao"].upper(), e["cnpj"]) for e in json.loads(
    (Path(__file__).resolve().parent.parent / "dados" / "empresas.json").read_text(encoding="utf-8"))["empresas"]
    if e.get("pastaEmissao")), key=lambda kv: -len(kv[0])))


RE_CONTRATO = re.compile(r"contrato\s*(?:administrativo\s*)?(?:n[ºo°.]*\s*)?[:\-]?\s*(\d{1,6})\s*[/-]\s*(\d{4})", re.I)


def achar_contrato(txt):
    """'contrato 22/2024', 'Contrato 000396/2024', 'CONTRATO Nº 73/2026', 'Contrato 10-2022' -> nº/ano como escrito (ex. 22/2024, 000396/2024)."""
    m = RE_CONTRATO.search(txt or "")
    return f"{m[1]}/{m[2]}" if m else None


def limpa(s):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def num(s):
    s = (s or "").replace("R$", "").strip()
    if not re.search(r"\d", s):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def decodifica_chave(ch):
    if not ch or len(ch) != 50:
        return {}
    return {"cnpjPrestador": ch[9:23], "numero": str(int(ch[23:36])), "anoMesEmissao": f"20{ch[36:38]}-{ch[38:40]}"}


def contexto(caminho, raiz):
    partes = Path(caminho).relative_to(raiz).parts
    emp = partes[0] if len(partes) > 1 else ""
    mes = partes[1] if len(partes) > 2 else ""
    mun = partes[2] if len(partes) > 3 else ""
    if mun.lower().endswith(".html"):
        mun = ""
    mun = re.sub(r"^MUNI?CI?PIO DE\s+", "", mun, flags=re.I).strip()
    return emp, mes, mun


def ler_tabela_padrao(txt):
    """Tabela com cabeçalho 'NFS-e / DANFSe'."""
    notas = []
    for tb in re.findall(r"<table.*?</table>", txt, flags=re.S | re.I):
        linhas = re.findall(r"<tr.*?</tr>", tb, flags=re.S | re.I)
        if not linhas:
            continue
        cab = [limpa(c).lower() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", linhas[0], flags=re.S | re.I)]
        if not cab or "nfs-e" not in cab[0]:
            continue
        idx = {k: next((i for i, c in enumerate(cab) if c.startswith(k)), None)
               for k in ("os", "parcial", "setor", "bruto", "irrf", "líquido", "status", "pend")}
        for tr in linhas[1:]:
            cr = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S | re.I)
            if len(cr) < 5:
                continue
            c0 = cr[0]
            m = re.search(r"NFS-?e\s*(\d+)", limpa(c0))
            chaves = re.findall(r"\b(\d{50})\b", c0)
            g = lambda k: limpa(cr[idx[k]]) if idx[k] is not None and idx[k] < len(cr) else ""
            pend = g("pend")
            mc = re.search(r"Compet[eê]ncia no portal:\s*(\d{2}/\d{2}/\d{4})", pend)
            mf = re.search(r"Fonte:\s*(.+?)(?:Compet|$)", pend)
            notas.append({
                "numero": m[1] if m else None, "chave": chaves[0] if chaves else None,
                "linkDanfse": next(iter(re.findall(r'href="([^"]*DANFSe[^"]*)"', c0)), None),
                "setor": g("setor"), "referencia": ("OS " + g("os")) if g("os") else None,
                "parcial": g("parcial") or None,
                "bruto": num(g("bruto")), "irrf": num(g("irrf")), "liquido": num(g("líquido")),
                "status": g("status").lower(), "dataPortal": mc[1] if mc else None,
                "fonteOS": mf[1].strip() if mf else None,
                "contrato": achar_contrato(" ".join(limpa(c) for c in cr)),
            })
    return notas


def ler_details(txt):
    """Formato 'details/summary': 'NFS-e 3073 · Setor · Empenho 925 · R$ 485,40'."""
    notas = []
    for d in re.findall(r"<details>.*?</details>", txt, flags=re.S | re.I):
        s = limpa(re.search(r"<summary>(.*?)</summary>", d, flags=re.S).group(1)) if "<summary>" in d else ""
        m = re.match(r"NFS-?e\s*(\d+)\s*·\s*(.*?)\s*·\s*(Empenho\s*\S+)?\s*·?\s*R\$\s*([\d.,]+)", s)
        if not m:
            continue
        corpo = limpa(d)
        chaves = re.findall(r"(\d{50})", d)
        notas.append({"numero": m[1], "chave": chaves[0] if chaves else None, "linkDanfse": None,
                      "setor": m[2], "referencia": m[3], "parcial": None, "bruto": num(m[4]),
                      "irrf": None, "liquido": None,
                      "status": "emitida" if re.search(r"\bEmitida\b", corpo) else "outro",
                      "dataPortal": None, "fonteOS": None, "contrato": achar_contrato(corpo)})
    return notas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raiz")
    ap.add_argument("-o", "--saida", default="emitidas.json")
    ap.add_argument("--mes", help="só a subpasta deste mês (ex. NOVEMBRO)")
    a = ap.parse_args()
    raiz = Path(a.raiz)
    todas, resumo = {}, Counter()
    for f in sorted(raiz.rglob("*.htm*")):
        emp, mes, mun = contexto(f, raiz)
        if a.mes and mes.upper() != a.mes.upper():
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        notas = ler_tabela_padrao(txt) or ler_details(txt)
        for n in notas:
            resumo[(emp, mun or "(consolidado)", n["status"] or "?")] += 1
            if n["status"] not in ("emitida", "emitido") or not n["numero"]:
                continue
            ch = decodifica_chave(n["chave"])
            cnpj = ch.get("cnpjPrestador") or next((v for k, v in EMPRESAS_PASTA.items() if emp.upper().startswith(k)), None)
            chave_unica = n["chave"] or f"{cnpj}-{n['numero']}"
            avisos = []
            if ch and ch["numero"] != n["numero"]:
                avisos.append(f"numero_relatorio_{n['numero']}_difere_da_chave_{ch['numero']}")
            if n["irrf"] is None:
                avisos.append("irrf_nao_informado_no_relatorio")
            emissao = None
            if n["dataPortal"]:
                d, m_, y = n["dataPortal"].split("/")
                emissao = f"{y}-{m_}-{d}"
                avisos.append("emissao_pela_data_do_portal (conferir no DANFSe)")
            else:
                avisos.append("faltou_emissao (pegar no DANFSe)")
            reg = {
                "arquivo": f.name, "caminho": str(f), "origem": "relatorio", "subpasta": "",
                "numero": n["numero"], "chave": n["chave"], "cnpjPrestador": cnpj, "empresaPasta": emp,
                "municipio": mun, "cnpjTomador": None, "razaoTomador": None, "emissao": emissao,
                "anoMesEmissao": ch.get("anoMesEmissao"), "setor": n["setor"], "referencia": n["referencia"],
                "bruto": n["bruto"], "irrf": n["irrf"], "liquido": n["liquido"], "iss": None, "issRetido": False,
                "periodo": None, "linkDanfse": n["linkDanfse"], "fonteOS": n["fonteOS"], "contrato": n.get("contrato"), "avisos": avisos,
            }
            if chave_unica in todas:
                ant = todas[chave_unica]
                for k, v in reg.items():
                    if ant.get(k) in (None, "") and v not in (None, ""):
                        ant[k] = v
                if not ant["municipio"] and mun:
                    ant["municipio"] = mun
                ant.setdefault("relatorios", []).append(f.name)
            else:
                reg["relatorios"] = [f.name]
                todas[chave_unica] = reg
    lst = sorted(todas.values(), key=lambda r: (r["cnpjPrestador"] or "", int(r["numero"])))
    Path(a.saida).write_text(json.dumps(lst, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(lst)} NFS-e emitidas únicas -> {a.saida}")
    nomes = {v: k for k, v in EMPRESAS_PASTA.items()}
    for c in sorted({r["cnpjPrestador"] for r in lst}, key=str):
        nums = sorted(int(r["numero"]) for r in lst if r["cnpjPrestador"] == c)
        faltam = [n for n in range(nums[0], nums[-1] + 1) if n not in nums]
        print(f"  {nomes.get(c, c)}: {len(nums)} notas, nº {nums[0]} a {nums[-1]}; "
              f"{len(faltam)} números da faixa sem relatório: {faltam[:40]}{' ...' if len(faltam) > 40 else ''}")
    print("Status por município (todas as linhas de relatório):")
    for (e, m, s), q in sorted(resumo.items()):
        print(f"  {e[:20]:20} {m[:32]:32} {s:22} {q}")


if __name__ == "__main__":
    main()
