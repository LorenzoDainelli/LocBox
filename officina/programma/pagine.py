from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from officina.programma import NOME

CARTELLA = Path(__file__).resolve().parent / "pagine"
MODELLI = Path(__file__).resolve().parent.parent / "web" / "templates" / "nuovo"
STILI = Path(__file__).resolve().parent.parent / "web" / "statici" / "css"

MOVIMENTO = """const movimentoAcceso = () => !document.body.classList.contains("senza-movimento")
    && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const muovi = (cosa, passi, durata) => cosa.animate(passi, { duration: durata, easing: "cubic-bezier(.2, .8, .2, 1)", fill: "backwards" });"""


@lru_cache(maxsize=1)
def _ambiente():
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    return Environment(loader=FileSystemLoader([str(CARTELLA), str(MODELLI)]),
                       autoescape=select_autoescape(["html"]))


@lru_cache(maxsize=8)
def _stile(nome: str, cartella: Path = STILI) -> str:
    from markupsafe import Markup

    testo = (cartella / nome).read_text(encoding="utf-8")
    return Markup(testo.replace("</", "<\\/"))


@lru_cache(maxsize=1)
def _fotina_viva() -> str:
    from markupsafe import Markup

    testo = (STILI.parent / "js" / "fotina_viva.js").read_text(encoding="utf-8")
    testo = re.sub(r"^import .*\n", "", testo, flags=re.MULTILINE).replace("export ", "")
    return Markup(f"(() => {{\n{MOVIMENTO}\n{testo}\nwindow.fotinaViva = fotinaViva;\n}})();"
                  .replace("</", "<\\/"))


@lru_cache(maxsize=1)
def _carattere() -> str:
    import base64

    from markupsafe import Markup

    dati = (STILI.parent / "caratteri" / "figtree.woff2").read_bytes()
    codificato = base64.b64encode(dati).decode("ascii")
    return Markup('@font-face { font-family: "Figtree"; font-weight: 300 900; '
                  f'src: url(data:font/woff2;base64,{codificato}) format("woff2"); }}')


def _attributi() -> str:
    from officina.programma import aspetto

    try:
        return aspetto.attributi_html(aspetto.leggi())
    except Exception:
        return ""


def _comune(versione: str) -> dict:
    return {"nome": NOME, "versione": versione,
            "carattere": _carattere(),
            "attributi": _attributi(),
            "fondamenta": _stile("fondamenta.css"),
            "componenti": _stile("componenti.css"),
            "stile_fotina": _stile("nuovo/fotina_viva.css"),
            "stile_scena": _stile("scena.css", CARTELLA),
            "viva": _fotina_viva()}


def finestrina(versione: str) -> str:
    return _ambiente().get_template("finestrina.html").render(**_comune(versione))


def attesa(titolo: str, detto: str = "", versione: str = "",
           passi: list[str] | None = None, fotina: str = "sveglia",
           tecnico: str = "", rimetti: str = "") -> str:
    return _ambiente().get_template("attesa.html").render(
        **_comune(versione), titolo=titolo, detto=detto,
        passi=passi or [], fotina=fotina,
        tecnico=tecnico, rimetti=rimetti)


def collegamento_chiuso() -> str:
    return _ambiente().get_template("collegamento_chiuso.html").render(
        **_comune(""), titolo="Il collegamento con il fisso è chiuso", fotina="ferma",
        detto="Il fisso l'ha chiuso, oppure non risponde più. Sul portatile non è rimasto niente.")


def fisso_si_aggiorna() -> str:
    return _ambiente().get_template("fisso_si_aggiorna.html").render(
        **_comune(""), titolo="Il fisso si sta aggiornando", fotina="sveglia",
        detto="Resto qui: quando il fisso riparte mi ricollego da solo.")
