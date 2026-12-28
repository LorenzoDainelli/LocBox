from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import BaseLoader

CARTELLA = Path(__file__).resolve().parent / "templates"
DENTRO = "nuovo"
PRIMA = "vecchia/"
VARIABILE = "OFFICINA_ASPETTO_NUOVO"
PRONTE: frozenset[str] = frozenset({
    "_ag_importazione.html",
    "_albero.html",
    "_galleria_testa.html",
    "_navigazione.html",
    "_novita.html",
    "banco-prove.html",
    "benvenuto-cartella.html",
    "benvenuto-chiave.html",
    "benvenuto-lavoro.html",
    "benvenuto-modelli.html",
    "benvenuto.html",
    "blocco.html",
    "cassetto.html",
    "fuori.html",
    "galleria.html",
    "importazione.html",
    "impostazioni.html",
    "intelligenza.html",
    "luoghi.html",
    "luogo.html",
    "mazzo.html",
    "miglioramento-rivedi.html",
    "miglioramento.html",
    "officina.html",
    "perche-mancano.html",
    "persona.html",
    "persone.html",
    "prova_sul_video.html",
    "ritocco-rivedi.html",
    "ritocco-tagli.html",
    "ritocco.html",
    "scatto.html",
    "schermo_coperta.html",
    "stampa.html",
    "taglio.html",
})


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


def e_natale(oggi: date | None = None) -> bool:
    oggi = oggi or date.today()
    return oggi.month == 12 or (oggi.month == 1 and oggi.day <= 6)


class Scelta(BaseLoader):
    def __init__(self, vero: BaseLoader, nuove: frozenset[str]) -> None:
        self.vero = vero
        self.nuove = nuove

    def get_source(self, environment, template):
        if template.startswith(PRIMA):
            dove = template.removeprefix(PRIMA)
        else:
            dove = f"{DENTRO}/{template}" if template in self.nuove else template
        return self.vero.get_source(environment, dove)

    def list_templates(self):
        return self.vero.list_templates()


class Pagine(Jinja2Templates):
    def __init__(self, directory: str) -> None:
        super().__init__(directory=directory)
        self.nuove = accese(os.environ.get(VARIABILE))
        self.env.loader = Scelta(self.env.loader, self.nuove)
        self.env.globals["nuova"] = self.nuove.__contains__
        self.env.globals["e_natale"] = e_natale
