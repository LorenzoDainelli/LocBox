from __future__ import annotations

import os
from pathlib import Path

from fastapi.templating import Jinja2Templates

CARTELLA = Path(__file__).resolve().parent / "templates"
DENTRO = "nuovo"
VARIABILE = "OFFICINA_ASPETTO_NUOVO"
PRONTE: frozenset[str] = frozenset()


def disegnate() -> frozenset[str]:
    return frozenset(foglio.name for foglio in (CARTELLA / DENTRO).glob("*.html")
                     if (CARTELLA / foglio.name).is_file())


def accese(chieste: str | None) -> frozenset[str]:
    if chieste is None:
        return PRONTE & disegnate()
    if chieste.strip() == "tutte":
        return disegnate()
    volute = {nome.strip().removesuffix(".html") + ".html" for nome in chieste.split(",")}
    return disegnate() & volute


class Pagine(Jinja2Templates):
    def __init__(self, directory: str) -> None:
        super().__init__(directory=directory)
        self.nuove = accese(os.environ.get(VARIABILE))

    def get_template(self, name: str):
        return super().get_template(f"{DENTRO}/{name}" if name in self.nuove else name)
