#!/usr/bin/env python3
"""Move para "Lancadas Dataclassic - DD-MM-AAAA" os PDFs dos títulos salvos E conferidos.

Uso:
    python mover_lancadas.py plano.json --origem "<pasta das notas do município>"
    python mover_lancadas.py plano.json --origem "..." --executar

Sem --executar só mostra o que faria (simulação). Nunca apaga nada; não sobrescreve
arquivo com o mesmo nome no destino. Pendentes e revisão manual ficam na origem.
"""
import argparse
import json
import shutil
from datetime import date
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plano")
    ap.add_argument("--origem", required=True)
    ap.add_argument("--data", default=date.today().strftime("%d-%m-%Y"))
    ap.add_argument("--executar", action="store_true")
    a = ap.parse_args()
    d = json.loads(Path(a.plano).read_text(encoding="utf-8"))
    destino = Path(a.origem) / f"Lancadas Dataclassic - {a.data}"
    movidos = ficam = 0
    for t in d["titulos"]:
        src = Path(t.get("caminho") or Path(a.origem) / t["arquivo"])
        pronto = t.get("salvo") and t.get("conferido") and (t.get("pdfAnexado") or not t.get("anexarPdf"))
        if not pronto:
            ficam += 1
            continue
        alvo = destino / src.name
        if alvo.exists():
            print(f"JÁ EXISTE no destino, não movido: {alvo.name}")
            continue
        print(("MOVER " if a.executar else "[simulação] mover ") + f"{src.name} -> {destino.name}\\")
        if a.executar:
            destino.mkdir(exist_ok=True)
            shutil.move(str(src), str(alvo))
            t["pastaAtual"] = str(destino)
        movidos += 1
    if a.executar:
        Path(a.plano).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{movidos} {'movidos' if a.executar else 'a mover'}; {ficam} ficam na origem.")


if __name__ == "__main__":
    main()
