#!/usr/bin/env python3
"""Registra o andamento do lote e gera o log + relatório de fechamento.

Marcar um título depois de conferido no sistema (pode repetir a qualquer momento):
    python registrar_lote.py plano.json marcar 4248/2026A --salvo --anexado --conferido [--obs "..."]
    python registrar_lote.py plano.json marcar 2796/2026A --revisao "número ocupado por outro cliente"

Fechar (gera <municipio>-<data>.json no formato dos logs e <municipio>-<data>-relatorio.html):
    python registrar_lote.py plano.json fechar --pasta-log "<...>/automacao-dataclassic" \
        --consulta-qtd 35 --consulta-liquido 33113,83 [--parada "Pausa pedida após 4234"]

--consulta-qtd/--consulta-liquido: o que a consulta final do 04010 mostrou no rodapé
("Total de Registros" e "Valor Título"). O relatório compara com a soma dos títulos salvos.
"""
import argparse
import html
import json
from datetime import date, datetime
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parent.parent / "dados" / "config.json").read_text(encoding="utf-8"))


def brl(v):
    return f"{(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(s):
    return round(float(str(s).replace(".", "").replace(",", ".")), 2) if "," in str(s) else round(float(s), 2)


def salvar(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def marcar(a, d):
    alvo = [t for t in d["titulos"] if t["titulo"].upper() == a.titulo.upper()]
    if not alvo:
        raise SystemExit(f"título {a.titulo} não está no plano")
    t = alvo[0]
    if t.get("bloqueado") and a.salvo and not a.forcar:
        raise SystemExit(f"{t['titulo']} está bloqueado ({t['alertas']}). Use --forcar só com autorização expressa do usuário.")
    if a.salvo:
        t["salvo"] = True
        t["status"] = "salvo"
        t["salvoEm"] = datetime.now().isoformat(timespec="seconds")
    if a.anexado:
        t["pdfAnexado"] = True
    if a.conferido:
        t["conferido"] = True
    if a.revisao:
        t["status"] = "revisao_manual"
        t["motivoRevisao"] = a.revisao
    if a.obs:
        t.setdefault("observacoesExecucao", []).append(a.obs)
    salvar(a.plano, d)
    print(f"{t['titulo']}: status={t['status']} anexado={t.get('pdfAnexado', False)} conferido={t.get('conferido', False)}")


def fechar(a, d):
    hoje = date.today().isoformat()
    sal = [t for t in d["titulos"] if t.get("salvo")]
    rev = [t for t in d["titulos"] if t["status"] == "revisao_manual" or (t.get("bloqueado") and not t.get("salvo"))]
    pend = [t for t in d["titulos"] if not t.get("salvo") and t not in rev]
    falhas = [t for t in sal if not t.get("conferido") or (t.get("anexarPdf") and not t.get("pdfAnexado"))]
    soma = {k: round(sum(t[k] or 0 for t in sal), 2) for k in ("bruto", "desconto", "liquido")}
    cons = None
    if a.consulta_qtd is not None:
        cons = {"quantidade": a.consulta_qtd, "liquido": num(a.consulta_liquido) if a.consulta_liquido else None}
        cons["coincide"] = cons["quantidade"] == len(sal) and (cons["liquido"] is None or abs(cons["liquido"] - soma["liquido"]) < 0.01)
    sem_periodo = [t["titulo"] for t in d["titulos"] if any(x.startswith("sem_periodo") for x in t["alertas"])]
    sem_contrato = [t["titulo"] for t in sal if not t.get("contrato")]
    log = {
        "modulo": "04010", "lote": d["municipio"], "dataExecucao": hoje,
        "regras": {"vencimento": f"Emissão + {CONFIG.get('vencimentoDias')} dias corridos", "desconto": CONFIG.get("descontos"),
                   **CONFIG.get("cabecalho", {})},
        "notas": d["titulos"],
        "fechamento": {"quantidadeLancada": len(sal), "quantidadePendente": len(pend), "revisaoManual": len(rev),
                       "brutoLancado": soma["bruto"], "irrfLancado": soma["desconto"], "liquidoLancado": soma["liquido"],
                       "ultimaNotaLancada": sal[-1]["titulo"] if sal else None,
                       "primeiraPendente": pend[0]["titulo"] if pend else None,
                       "semPeriodo": sem_periodo, "semContrato": sem_contrato, "conferenciaSistema": cons, "parada": a.parada,
                       "incompletos": [t["titulo"] for t in falhas]},
    }
    nome = f"{a.prefixo or d['municipio'].lower().replace(' ', '-')}-{hoje}"
    pasta = Path(a.pasta_log or ".")
    salvar(pasta / f"{nome}.json", log)

    def tab(lst, extra=""):
        if not lst:
            return "<p>Nenhum.</p>"
        rows = "".join(f"<tr><td>{t['titulo']}</td><td>{html.escape(t['historico'])}</td><td>{t['competencia']}</td>"
                       f"<td class=n>{brl(t['bruto'])}</td><td class=n>{brl(t['desconto'])}</td><td class=n>{brl(t['liquido'])}</td>"
                       f"<td><small>{html.escape(t.get('motivoRevisao') or '; '.join(x for x in t['alertas'] if x.startswith(('BLOQUEIO', 'CONFERIR'))) or extra)}</small></td></tr>"
                       for t in lst)
        return ("<table><tr><th>Título</th><th>Histórico</th><th>Comp.</th><th>Bruto</th><th>IRRF</th>"
                f"<th>Líquido</th><th>Obs.</th></tr>{rows}</table>")
    ok = "" if cons is None else (
        f"<p class={'ok' if cons['coincide'] else 'nota'}>Consulta final do 04010: {cons['quantidade']} registros, "
        f"R$ {brl(cons['liquido'])} — {'confere' if cons['coincide'] else 'NÃO CONFERE'} com os {len(sal)} títulos salvos "
        f"(R$ {brl(soma['liquido'])}).</p>")
    (pasta / f"{nome}-relatorio.html").write_text(f"""<!doctype html><meta charset=utf-8>
<title>{html.escape(d['municipio'])} — fechamento {hoje}</title>
<style>body{{font:15px/1.5 Arial,sans-serif;color:#1b2e40;max-width:1150px;margin:32px auto;padding:0 24px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border:1px solid #cbd5df;padding:7px;vertical-align:top}}
th{{background:#173f60;color:#fff}}.n{{text-align:right;white-space:nowrap}}.nota{{background:#fff4d9;border-left:4px solid #b7780a;padding:12px}}
.ok{{background:#eaf5ee;border-left:4px solid #378354;padding:12px}}</style>
<h1>{html.escape(d['municipio'])} — fechamento de lançamentos de {date.today():%d/%m/%Y}</h1>
<p>Dataclassic · 04010 Contas a Receber. Lançados: <b>{len(sal)}</b> · líquido <b>R$ {brl(soma['liquido'])}</b>
(bruto R$ {brl(soma['bruto'])}, IRRF R$ {brl(soma['desconto'])}) · pendentes: <b>{len(pend)}</b> · revisão manual: <b>{len(rev)}</b>.</p>
{ok}{f"<p class=nota>{html.escape(a.parada)}</p>" if a.parada else ""}
{f"<p class=nota>Salvos sem conferência ou sem anexo: {', '.join(t['titulo'] for t in falhas)}</p>" if falhas else ""}
<h2>Revisão manual</h2>{tab(rev)}
<h2>Pendentes (não lançados)</h2>{tab(pend)}
<h2>Lançados SEM nº do contrato (corrigir manualmente no campo Núm. Contrato)</h2><p>{', '.join(sem_contrato) or 'Nenhum.'}</p>
<h2>Sem período de trabalho na descrição</h2><p>{', '.join(sem_periodo) or 'Nenhuma.'}</p>
<h2>Lançados</h2>{tab(sal)}
""", encoding="utf-8")
    print(f"log: {pasta / (nome + '.json')}\nrelatório: {pasta / (nome + '-relatorio.html')}")
    print(f"lançados {len(sal)} (R$ {brl(soma['liquido'])}) · pendentes {len(pend)} · revisão {len(rev)}"
          + (f" · consulta {'CONFERE' if cons['coincide'] else 'NÃO CONFERE'}" if cons else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plano")
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("marcar")
    m.add_argument("titulo")
    for f in ("salvo", "anexado", "conferido", "forcar"):
        m.add_argument(f"--{f}", action="store_true")
    m.add_argument("--revisao")
    m.add_argument("--obs")
    f = sp.add_parser("fechar")
    f.add_argument("--pasta-log")
    f.add_argument("--prefixo")
    f.add_argument("--consulta-qtd", type=int)
    f.add_argument("--consulta-liquido")
    f.add_argument("--parada")
    a = ap.parse_args()
    d = json.loads(Path(a.plano).read_text(encoding="utf-8"))
    marcar(a, d) if a.cmd == "marcar" else fechar(a, d)


if __name__ == "__main__":
    main()
