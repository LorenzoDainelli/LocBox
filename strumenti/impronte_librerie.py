from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

CASA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CASA))

from officina.programma import librerie

UV = ("uv", "pip", "compile", "--universal", "--python-version", "3.13", "--generate-hashes",
      "--only-binary", ":all:", "--no-header", "--no-annotate", "--quiet")


def _risolvi(richieste: list[str], vincoli: Path, dove: Path, da_sole: bool) -> str:
    (dove / "richieste.in").write_text("\n".join(richieste) + "\n", encoding="utf-8")
    fuori = dove / "fuori.txt"
    fuori.unlink(missing_ok=True)
    subprocess.run([*UV, str(dove / "richieste.in"), "-o", str(fuori),
                    *(("--no-deps",) if da_sole else ("--constraint", str(vincoli)))],
                   check=True, stdout=subprocess.DEVNULL)
    return fuori.read_text(encoding="utf-8")


def _versioni(testo: str) -> list[str]:
    return [riga.split(";")[0].rstrip("\\ ") for riga in testo.splitlines()
            if "==" in riga and not riga.startswith((" ", "#"))]


def fai() -> str:
    decise = _versioni((CASA / "installatore" / "librerie-del-programma.txt")
                       .read_text(encoding="utf-8"))
    pezzi = []
    with tempfile.TemporaryDirectory() as posto:
        dove = Path(posto)
        vincoli = dove / "vincoli.txt"
        for chiave, richieste in librerie.gruppi().items():
            vincoli.write_text("\n".join(decise) + "\n", encoding="utf-8")
            testo = _risolvi(richieste, vincoli, dove, chiave not in librerie.CON_LE_DIPENDENZE)
            pezzi.append(f"[{chiave}]\n{testo.strip()}\n")
            if chiave == "modelli":
                decise = list(dict.fromkeys([*decise, *_versioni(testo)]))
    return "\n".join(pezzi)


if __name__ == "__main__":
    librerie.ELENCO.write_text(fai(), encoding="utf-8")
