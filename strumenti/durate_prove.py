from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

CASA = Path(__file__).resolve().parent.parent
FILE_DELLE_DURATE = CASA / "prove" / "durate.json"
SOGLIA = 2.0
TOTALE = re.compile(r"@totale (\d+)/(\d+) (\d+) (\d+\.\d+)\s*$")
PREPARAZIONE = re.compile(r"@preparazione (\d+\.\d+) (.+?)\s*$")
DURATA = re.compile(r"@durata (\d+\.\d+) (.+?)\s*$")


def pezzi_nei_registri(righe) -> dict[tuple[int, int], dict]:
    pezzi: dict[tuple[int, int], dict] = {}
    blocco = None
    for riga in righe:
        if trovato := TOTALE.search(riga):
            numero, quanti, prove, secondi = trovato.groups()
            blocco = {"quante": int(prove), "secondi": float(secondi),
                      "preparazioni": {}, "prove": {}}
            pezzi[int(numero), int(quanti)] = blocco
        elif blocco is None:
            continue
        elif trovato := PREPARAZIONE.search(riga):
            blocco["preparazioni"][trovato.group(2)] = float(trovato.group(1))
        elif trovato := DURATA.search(riga):
            blocco["prove"][trovato.group(2)] = float(trovato.group(1))
    return pezzi


def le_durate(pezzi: dict[tuple[int, int], dict], soglia: float = SOGLIA) -> dict:
    divisioni = {quanti for _, quanti in pezzi}
    if len(divisioni) != 1:
        raise ValueError("servono i registri di una sola corsa, divisa in un solo modo"
                         if divisioni else "nei registri non ci sono i tempi («@totale»)")
    quanti = divisioni.pop()
    mancano = [numero for numero in range(1, quanti + 1) if (numero, quanti) not in pezzi]
    if mancano:
        raise ValueError(f"mancano i pezzi {', '.join(map(str, mancano))} di {quanti}")
    lente: dict[str, float] = {}
    preparazioni: dict[str, list[float]] = {}
    quante, secondi = 0, 0.0
    for blocco in pezzi.values():
        quante += blocco["quante"]
        secondi += blocco["secondi"]
        lente.update({nome: tempo for nome, tempo in blocco["prove"].items() if tempo >= soglia})
        for nome, tempo in blocco["preparazioni"].items():
            preparazioni.setdefault(nome, []).append(tempo)
    altre = quante - len(lente)
    tipico = (secondi - sum(lente.values())) / altre if altre > 0 else soglia
    return {"tipico": max(0.001, round(tipico, 3)),
            "preparazioni": {nome: round(statistics.median(tempi), 2)
                             for nome, tempi in preparazioni.items()
                             if statistics.median(tempi) >= soglia},
            "prove": {nome: round(tempo, 1) for nome, tempo in lente.items()}}


def main(argomenti: list[str] | None = None) -> int:
    lettore = argparse.ArgumentParser(
        description="Rifà prove/durate.json dai registri di tutti i pezzi di una corsa di prove. "
                    "I registri si scaricano con "
                    "«gh api repos/DEPOSITO/actions/runs/CORSA/jobs?per_page=100» e poi "
                    "«gh api repos/DEPOSITO/actions/jobs/LAVORO/logs > pezzo.txt».")
    lettore.add_argument("registri", nargs="+", type=Path)
    lettore.add_argument("--uscita", type=Path, default=FILE_DELLE_DURATE)
    scelti = lettore.parse_args(argomenti)
    try:
        righe = [riga for registro in scelti.registri
                 for riga in registro.read_text(encoding="utf-8-sig", errors="replace").splitlines()]
        durate = le_durate(pezzi_nei_registri(righe))
    except (OSError, ValueError) as guaio:
        print(f"non rifaccio il file: {guaio}", file=sys.stderr)
        return 1
    scelti.uscita.write_text(
        json.dumps(durate, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"{len(durate['prove'])} prove lente, {len(durate['preparazioni'])} preparazioni, "
          f"le altre {durate['tipico']} secondi l'una: {scelti.uscita}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
