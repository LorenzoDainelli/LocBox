from __future__ import annotations

import re
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
EMULATORE = RADICE / "sviluppo" / "emulatore"
CHIAMATA = re.compile(
    r"(?<![\w$.])(anima|sale|cresce|conta|rolla|rulla|onda|vola|volaIn|viaggia|scuoti|spinta|sfuma|fantasma|muoviSat)\("
    r"|\.animate\("
    r"|(?<![\w$])requestAnimationFrame\(")
DEFINITA = re.compile(r"(?:const|let|function|,|;)\s*$")
REGOLA = re.compile(r"([^{}]+)\{([^{}]*)\}")


def nel_programma(testo: str) -> list[tuple[int, str, str]]:
    trovati = []
    for riga, contenuto in enumerate(testo.split("\n"), 1):
        for pezzo in CHIAMATA.finditer(contenuto):
            if DEFINITA.search(contenuto[max(0, pezzo.start() - 9):pezzo.start()]):
                continue
            nome = pezzo.group(1) or pezzo.group(0).strip(".(")
            intorno = contenuto[max(0, pezzo.start() - 30):pezzo.end() + 90]
            trovati.append((riga, nome, " ".join(intorno.split())))
    return trovati


def nello_stile(testo: str) -> list[tuple[str, str, str]]:
    trovati = []
    for regola in REGOLA.finditer(testo):
        for come in ("animation", "transition"):
            valore = re.search(rf"(?:^|;)\s*{come}:([^;]+)", regola.group(2))
            if valore and "none" not in valore.group(1):
                trovati.append((" ".join(regola.group(1).split())[-110:], come, valore.group(1).strip()[:90]))
    return trovati


def main() -> None:
    programma = nel_programma((EMULATORE / "programma.js").read_text(encoding="utf-8"))
    stile = nello_stile((EMULATORE / "stile.css").read_text(encoding="utf-8"))
    for riga, nome, intorno in programma:
        print(f"js:{riga}\t{nome}\t{intorno}")
    for dove, come, valore in stile:
        print(f"css\t{come}\t{dove}\t{valore}")


if __name__ == "__main__":
    main()
