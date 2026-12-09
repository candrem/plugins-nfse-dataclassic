#!/usr/bin/env python3
"""Extrai os dados das NFS-e (PDF ou XML) de uma pasta para um JSON.

Uso:
    python extrair_nfse.py <pasta_ou_arquivos...> -o extraido.json [--recursivo]

Campos extraídos por nota (null quando não encontrado; NUNCA invente):
    numero, emissao (AAAA-MM-DD), cnpjPrestador, cnpjTomador, razaoTomador,
    bruto, irrf, iss, issRetido, liquido, discriminacao, referencia (AF/NAF/OS/OC), contrato (nº/ano, da discriminação),
    setor (do nome do arquivo), periodo (texto do período de trabalho, se houver),
    arquivo, origem ("pdf" | "xml"), avisos [lista].

Leitura de PDF: pypdf; se o texto vier vazio, tenta `pdftotext -layout`.
PDF escaneado (sem texto) gera aviso "pdf_sem_texto": o agente deve ler a imagem.
XML: ABRASF (CompNfse/InfNfse) e padrão nacional (NFSe/infNFSe).
Os layouts de PDF variam por prefeitura: confira SEMPRE os campos com o PDF
antes de lançar. Os avisos indicam o que não foi encontrado.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
import xml.etree.ElementTree as ET

MOEDA = r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})"
CNPJ = r"(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})"


RE_CONTRATO = re.compile(r"contrato\s*(?:administrativo\s*)?(?:n[ºo°.]*\s*)?[:\-]?\s*(\d{1,6})\s*[/-]\s*(\d{4})", re.I)


def achar_contrato(txt):
    """'contrato 22/2024', 'Contrato 000396/2024', 'CONTRATO Nº 73/2026', 'Contrato 10-2022' -> nº/ano como escrito (ex. 22/2024, 000396/2024)."""
    m = RE_CONTRATO.search(txt or "")
    return f"{m[1]}/{m[2]}" if m else None


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def num(s):
    if s is None:
        return None
    s = s.strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def so_digitos(s):
    return re.sub(r"\D", "", s or "") or None


def data_iso(s):
    if not s:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", s)
    if m:
        return f"{m[3]}-{m[2]}-{m[1]}"
    return None


# ---------------------------------------------------------------- nome do arquivo
def dados_do_nome(nome):
    """Padrões vistos: 'Exemplo - AF 001234-2026 - SECRETARIA DE SAUDE - NF 1234.pdf',
    'Exemplo - NAF 000123-0001 - Saúde - Hospital ... - NF 1235.pdf',
    'NF 2701 - SEC. OBRAS.pdf', '2753 - GABINETE DO PREFEITO.pdf'."""
    base = Path(nome).stem
    r = {"numeroArquivo": None, "referenciaArquivo": None, "setorArquivo": None}
    m = re.search(r"\bNF\s*(\d+)", base, re.I) or re.match(r"^(\d{3,})\s*-", base)
    if m:
        r["numeroArquivo"] = m[1]
    m = re.search(r"\b(NAF|AF|OS|OC)\s+([\d./-]+)", base, re.I)
    if m:
        r["referenciaArquivo"] = f"{m[1].upper()} {m[2].strip('-')}"
    partes = [p.strip() for p in base.split(" - ")]
    resto = [p for p in partes
             if not re.match(r"^(NF\s*\d+|\d{3,}|(NAF|AF|OS|OC)\s+[\d./-]+)$", p, re.I)]
    if len(resto) >= 2 and not re.search(r"\d", resto[0]):
        resto = resto[1:]  # primeiro pedaço costuma ser o município
    if resto:
        r["setorArquivo"] = " - ".join(resto)
    return r


# ---------------------------------------------------------------- PDF
def texto_pdf(caminho):
    txt = ""
    try:
        from pypdf import PdfReader
        txt = "\n".join((p.extract_text() or "") for p in PdfReader(str(caminho)).pages)
    except Exception as e:  # noqa: BLE001
        txt = ""
        sys.stderr.write(f"[aviso] pypdf falhou em {caminho.name}: {e}\n")
    if len(txt.strip()) < 50:
        try:
            txt = subprocess.run(["pdftotext", "-layout", str(caminho), "-"],
                                 capture_output=True, text=True, timeout=60).stdout
        except Exception:  # noqa: BLE001
            pass
    return txt


def valor_apos(txt, rotulos, janela=120):
    for rot in rotulos:
        m = re.search(rot + r"[^\d\n]{0,60}?(?:R\$\s*)?" + MOEDA, txt, re.I)
        if m:
            return num(m.group(m.lastindex))
        m = re.search(rot, txt, re.I)
        if m:
            m2 = re.search(MOEDA, txt[m.end():m.end() + janela])
            if m2:
                return num(m2[1])
    return None


def cnpjs_por_bloco(txt):
    """Tenta separar prestador e tomador pelos títulos dos blocos."""
    up = sem_acento(txt).upper()
    pres = tom = None
    i_p = re.search(r"PRESTADOR", up)
    i_t = re.search(r"TOMADOR", up)
    if i_p:
        m = re.search(CNPJ, txt[i_p.end():i_p.end() + 800])
        pres = so_digitos(m[1]) if m else None
    if i_t:
        m = re.search(CNPJ, txt[i_t.end():i_t.end() + 800])
        tom = so_digitos(m[1]) if m else None
    todos = [so_digitos(c) for c in re.findall(CNPJ, txt)]
    if not pres and todos:
        pres = todos[0]
    if not tom:
        outros = [c for c in todos if c != pres]
        tom = outros[0] if outros else None
    return pres, tom


def extrair_pdf(caminho):
    txt = texto_pdf(caminho)
    n = {"arquivo": caminho.name, "origem": "pdf", "avisos": []}
    if len(txt.strip()) < 50:
        n["avisos"].append("pdf_sem_texto: ler o PDF visualmente")
        return n
    up = sem_acento(txt)
    m = (re.search(r"N[uú]mero\s+da\s+N(?:FS-?e|ota)[^\d]{0,30}(\d+)", up, re.I)
         or re.search(r"N[ºo°]\s*(?:da\s*)?(?:NFS-?e|Nota)[^\d]{0,20}(\d+)", up, re.I)
         or re.search(r"NFS-?e\s*N[ºo°.]?\s*[:\-]?\s*(\d+)", up, re.I))
    n["numero"] = str(int(m[1])) if m else None
    m = re.search(r"(?:Data\s*(?:e\s*Hora\s*)?(?:da\s*)?Emiss[aã]o|Emitida\s*em)[^\d]{0,40}(\d{2}/\d{2}/\d{4})", up, re.I)
    n["emissao"] = data_iso(m[1]) if m else None
    n["cnpjPrestador"], n["cnpjTomador"] = cnpjs_por_bloco(txt)
    m = re.search(r"TOMADOR.{0,300}?(?:Raz[aã]o\s*Social|Nome)[^\n:]*[:\n]\s*([^\n]+)", up, re.I | re.S)
    n["razaoTomador"] = m[1].strip() if m else None
    n["bruto"] = valor_apos(up, [r"Valor\s*(?:Total\s*)?(?:dos\s*)?Servi[cç]os", r"Valor\s*Bruto", r"Valor\s*Total\s*da\s*Nota"])
    n["irrf"] = valor_apos(up, [r"\bIRRF\b", r"\bIR\s*\(R\$\)", r"Imposto\s*de\s*Renda", r"\bIR\b"])
    n["iss"] = valor_apos(up, [r"Valor\s*(?:do\s*)?ISS(?:QN)?\b"])
    n["issRetido"] = bool(re.search(r"ISS\s*Retido[^\n]{0,20}(Sim|\bS\b)", up, re.I))
    n["liquido"] = valor_apos(up, [r"Valor\s*L[ií]quido"])
    m = re.search(r"Discrimina[cç][aã]o\s*(?:dos\s*)?(?:Servi[cç]os)?\s*[:\n](.{0,1500}?)(?:\n\s*(?:Valor|C[oó]digo|VALOR)|$)", txt, re.I | re.S)
    n["discriminacao"] = re.sub(r"\s+", " ", m[1]).strip() if m else None
    m = re.search(r"\b(NAF|AF|OS|OC|Ordem\s+de\s+Compra|Autoriza[cç][aã]o\s+de\s+Fornecimento)\s*(?:N[ºo°.]?\s*)?[:\-]?\s*(\d[\d./-]*\d)", up, re.I)
    n["referencia"] = f"{m[1].upper()} {m[2]}" if m else None
    m = re.search(r"(?:per[ií]odo|refer[eê]nte\s+a)[^\d]{0,30}(\d{2}/\d{2}(?:/\d{2,4})?\s*(?:a|at[eé]|-)\s*\d{2}/\d{2}(?:/\d{2,4})?)", up, re.I)
    n["periodo"] = m[1] if m else None
    n["contrato"] = achar_contrato(n.get("discriminacao") or up)
    return n


# ---------------------------------------------------------------- XML
def _txt(el, *caminhos):
    for c in caminhos:
        for e in el.iter():
            if e.tag.split("}")[-1] == c and (e.text or "").strip():
                return e.text.strip()
    return None


def _bloco(root, nome):
    for e in root.iter():
        if e.tag.split("}")[-1] == nome:
            return e
    return None


def _primeiro(root, *nomes):
    for nome in nomes:
        b = _bloco(root, nome)
        if b is not None:
            return b
    return None


def extrair_xml(caminho):
    n = {"arquivo": caminho.name, "origem": "xml", "avisos": []}
    root = ET.parse(caminho).getroot()
    pres = _primeiro(root, "PrestadorServico", "Prestador", "emit", "prest")
    tom = _primeiro(root, "TomadorServico", "Tomador", "toma")
    n["numero"] = _txt(root, "Numero", "nNFSe")
    if n["numero"]:
        n["numero"] = str(int(re.sub(r"\D", "", n["numero"]) or 0))
    n["emissao"] = data_iso(_txt(root, "DataEmissao", "dhEmi", "dhProc"))
    n["cnpjPrestador"] = so_digitos(_txt(pres, "Cnpj", "CNPJ")) if pres is not None else None
    n["cnpjTomador"] = so_digitos(_txt(tom, "Cnpj", "CNPJ")) if tom is not None else None
    n["razaoTomador"] = _txt(tom, "RazaoSocial", "xNome") if tom is not None else None
    n["bruto"] = num(_txt(root, "ValorServicos", "vServ"))
    n["irrf"] = num(_txt(root, "ValorIr", "vRetIRRF"))
    n["iss"] = num(_txt(root, "ValorIss", "vISSQN"))
    ret_abrasf = _txt(root, "IssRetido")          # ABRASF: 1 = retido, 2 = não retido
    ret_nac = _txt(root, "tpRetISSQN")            # nacional: 1 = não retido, 2/3 = retido
    n["issRetido"] = (ret_abrasf == "1") if ret_abrasf else (ret_nac in ("2", "3"))
    n["liquido"] = num(_txt(root, "ValorLiquidoNfse", "vLiq"))
    n["discriminacao"] = _txt(root, "Discriminacao", "xDescServ")
    n["referencia"] = None
    n["periodo"] = None
    if n["discriminacao"]:
        d = sem_acento(n["discriminacao"])
        m = re.search(r"\b(NAF|AF|OS|OC)\s*(?:N[ºo°.]?\s*)?[:\-]?\s*(\d[\d./-]*\d)", d, re.I)
        n["referencia"] = f"{m[1].upper()} {m[2]}" if m else None
        m = re.search(r"(\d{2}/\d{2}(?:/\d{2,4})?\s*(?:a|at[eé]|-)\s*\d{2}/\d{2}(?:/\d{2,4})?)", d, re.I)
        n["periodo"] = m[1] if m else None
    n["contrato"] = achar_contrato(n["discriminacao"])
    return n


# ---------------------------------------------------------------- principal
def completar(n):
    f = dados_do_nome(n["arquivo"])
    if not n.get("numero") and f["numeroArquivo"]:
        n["numero"] = f["numeroArquivo"]
        n["avisos"].append("numero_lido_do_nome_do_arquivo")
    elif f["numeroArquivo"] and n.get("numero") and f["numeroArquivo"] != n["numero"]:
        n["avisos"].append(f"numero_divergente: PDF {n['numero']} x arquivo {f['numeroArquivo']}")
    if not n.get("referencia") and f["referenciaArquivo"]:
        n["referencia"] = f["referenciaArquivo"]
    n["setor"] = f["setorArquivo"] if " - " in Path(n["arquivo"]).stem else None
    for campo in ("numero", "emissao", "cnpjPrestador", "cnpjTomador", "bruto", "liquido"):
        if n.get(campo) in (None, ""):
            n["avisos"].append(f"faltou_{campo}")
    if n.get("irrf") is None:
        n["avisos"].append("irrf_nao_encontrado (confirmar se é zero)")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entradas", nargs="+")
    ap.add_argument("-o", "--saida", default="extraido.json")
    ap.add_argument("--recursivo", action="store_true", help="incluir subpastas (exceto 'Lancadas*')")
    a = ap.parse_args()
    arquivos = []
    for e in a.entradas:
        p = Path(e)
        if p.is_dir():
            it = p.rglob("*") if a.recursivo else p.iterdir()
            arquivos += [x for x in it if x.suffix.lower() in (".pdf", ".xml")
                         and not any(part.lower().startswith("lancadas") for part in x.relative_to(p).parts)]
        elif p.exists():
            arquivos.append(p)
    notas = []
    xml_por_num = {}
    for f in sorted(arquivos):
        try:
            n = extrair_xml(f) if f.suffix.lower() == ".xml" else extrair_pdf(f)
        except Exception as e:  # noqa: BLE001
            n = {"arquivo": f.name, "origem": f.suffix[1:].lower(), "avisos": [f"erro_leitura: {e}"]}
        n["caminho"] = str(f)
        raiz = Path(a.entradas[0])
        sub = str(f.parent.relative_to(raiz)) if raiz.is_dir() and f.is_relative_to(raiz) else ""
        n["subpasta"] = "" if sub == "." else sub
        n = completar(n)
        if n["origem"] == "xml" and n.get("numero"):
            xml_por_num[n["numero"]] = n
        notas.append(n)
    # Se houver PDF e XML da mesma nota, o XML prevalece nos valores e o PDF fica como anexo.
    final = []
    for n in notas:
        if n["origem"] == "pdf" and n.get("numero") in xml_por_num:
            x = xml_por_num[n["numero"]]
            x["pdfAnexo"] = n["caminho"]
            for k in ("bruto", "irrf", "liquido"):
                if n.get(k) is not None and x.get(k) is not None and abs(n[k] - x[k]) > 0.005:
                    x["avisos"].append(f"{k}_pdf_diferente_do_xml: {n[k]} x {x[k]}")
            continue
        final.append(n)
    Path(a.saida).write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    com_aviso = sum(1 for n in final if n["avisos"])
    print(f"{len(final)} notas extraídas -> {a.saida} ({com_aviso} com avisos)")


if __name__ == "__main__":
    main()
