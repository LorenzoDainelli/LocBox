from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

CASA = Path(__file__).resolve().parent.parent / "sviluppo" / "emulatore"
APRE_STILE = "<style>\n"
CHIUDE_STILE = "\n</style>"
APRE_CODICE = "\n<script>{\n"
IMMAGINI = '\n</script><script type="application/json" id="stampe">'
PEZZI = ("testa.html", "stile.css", "corpo.html", "programma.js", "immagini.html")


def dividi(pagina: str) -> dict[str, str]:
    testa, resto = pagina.split(APRE_STILE, 1)
    stile, resto = resto.split(CHIUDE_STILE, 1)
    corpo, resto = resto.split(APRE_CODICE, 1)
    codice, immagini = resto.split(IMMAGINI, 1)
    return dict(zip(PEZZI, (testa, stile, corpo, codice, immagini), strict=True))


def unisci(pezzi: dict[str, str]) -> str:
    testa, stile, corpo, codice, immagini = (pezzi[nome] for nome in PEZZI)
    return (testa + APRE_STILE + stile + CHIUDE_STILE + corpo + APRE_CODICE + codice
            + IMMAGINI + immagini)


def _leggi(percorso: Path) -> str:
    return percorso.read_bytes().decode("utf-8")


def smonta(pagina: Path, casa: Path = CASA) -> None:
    testo = _leggi(pagina)
    pezzi = dividi(testo)
    if unisci(pezzi) != testo:
        raise ValueError("i pezzi rimessi insieme non danno la pagina di partenza")
    casa.mkdir(parents=True, exist_ok=True)
    for nome, dentro in pezzi.items():
        (casa / nome).write_bytes(dentro.encode("utf-8"))


def monta(casa: Path = CASA) -> bytes:
    return unisci({nome: _leggi(casa / nome) for nome in PEZZI}).encode("utf-8")


def main(argomenti: list[str] | None = None) -> int:
    leggi = argparse.ArgumentParser(description="Smonta o rimonta l'emulatore di LocBox")
    leggi.add_argument("cosa", choices=("smonta", "monta"))
    leggi.add_argument("pagina", type=Path)
    scelte = leggi.parse_args(argomenti)
    if scelte.cosa == "smonta":
        smonta(scelte.pagina)
    else:
        scelte.pagina.write_bytes(monta())
    print(hashlib.sha256(monta()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
