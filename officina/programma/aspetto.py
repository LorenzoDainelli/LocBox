from __future__ import annotations

import re
from pathlib import Path

from officina.errori import ErroreOfficina
from officina.programma import carta

SCELTE: dict[str, tuple[str, ...]] = {
    "tema": ("sistema", "scuro", "chiaro"),
    "accento": ("arancio", "bianco"),
}

FONDAMENTA = Path(__file__).resolve().parent.parent / "web" / "statici" / "css" / "fondamenta.css"
PER_L_AGGIORNAMENTO = ("fondo", "pozzo", "linea-forte", "ink", "tenue", "accento", "su-accento")

PARTENZA: dict[str, str] = {
    "tema": "sistema",
    "accento": "arancio",
}

SEMPRE_SCURO = True
TINTA = "tinta"
NESSUNA_TINTA = "nessuna"
TRE_COLORI = re.compile(r"#[0-9A-F]{6}(,#[0-9A-F]{6}){2}")


def leggi() -> dict[str, str]:
    scritto = carta.leggi().get("aspetto")
    fuori = dict(PARTENZA)
    if isinstance(scritto, dict):
        for chiave, valore in scritto.items():
            if chiave in SCELTE and valore in SCELTE[chiave]:
                fuori[chiave] = valore
        tinta = scritto.get(TINTA)
        if isinstance(tinta, str) and TRE_COLORI.fullmatch(tinta):
            fuori[TINTA] = tinta
    if SEMPRE_SCURO:
        fuori["tema"] = "scuro"
    return fuori


def _imposta_la_tinta(valore: str) -> dict[str, str]:
    if valore != NESSUNA_TINTA and not TRE_COLORI.fullmatch(valore):
        raise ErroreOfficina("Questo non è un colore.")
    tutta = carta.leggi()
    attuale = dict(tutta["aspetto"]) if isinstance(tutta.get("aspetto"), dict) else {}
    attuale.pop(TINTA, None)
    attuale["accento"] = PARTENZA["accento"]
    if valore != NESSUNA_TINTA:
        attuale[TINTA] = valore
    carta.aggiorna(aspetto=attuale)
    return leggi()


def imposta(chiave: str, valore: str) -> dict[str, str]:
    if chiave == TINTA:
        return _imposta_la_tinta(valore)
    if chiave not in SCELTE:
        raise ErroreOfficina(f"Non conosco la voce «{chiave}» dell'aspetto.")
    if valore not in SCELTE[chiave]:
        raise ErroreOfficina(f"«{valore}» non è una scelta possibile per «{chiave}».")
    tutta = carta.leggi()
    attuale = tutta.get("aspetto") if isinstance(tutta.get("aspetto"), dict) else {}
    carta.aggiorna(aspetto={**attuale, chiave: valore})
    return leggi()


def attributi_html(scelte: dict[str, str]) -> str:
    pezzi = []
    if scelte["tema"] == "scuro":
        pezzi.append('data-theme="dark"')
    elif scelte["tema"] == "chiaro":
        pezzi.append('data-theme="light"')
    if TINTA in scelte:
        chiara, scura, scritta = scelte[TINTA].split(",")
        pezzi.append('data-accento="tinta" '
                     f'style="--tinta-chiara:{chiara};--tinta-scura:{scura};--tinta-scritta:{scritta}"')
    elif scelte["accento"] == "bianco":
        pezzi.append('data-accento="bianco"')
    return " ".join(pezzi)


def _blocco(testo: str, testa: str) -> dict[str, str]:
    inizio = testo.index(testa)
    corpo = testo[testo.index("{", inizio) + 1:testo.index("}", inizio)]
    return dict(re.findall(r"--([a-z-]+)\s*:\s*([^;]+);", corpo))


def _risolvi(nome: str, *blocchi: dict[str, str]) -> str:
    for _ in range(8):
        valore = next((b[nome] for b in blocchi if nome in b), "").strip()
        rimando = re.fullmatch(r"var\(--([a-z-]+)\)", valore)
        if rimando is None:
            break
        nome = rimando.group(1)
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", valore):
        raise ErroreOfficina(f"Il colore «{nome}» delle pagine non è un colore semplice.")
    return valore[1:].upper()


def colori_per_l_aggiornamento(scelte: dict[str, str], chiaro_di_sistema: bool) -> str:
    testo = FONDAMENTA.read_text(encoding="utf-8")
    tavolozza = _blocco(testo, ":root {")
    chiaro = scelte["tema"] == "chiaro" or (scelte["tema"] == "sistema" and chiaro_di_sistema)
    if chiaro:
        tavolozza = {**tavolozza, **_blocco(testo, ':root[data-theme="light"] {')}
    if TINTA in scelte:
        tavolozza = {**tavolozza, "accento": scelte[TINTA].split(",")[0 if chiaro else 1]}
    elif scelte["accento"] == "bianco":
        tavolozza = {**tavolozza, "accento": "var(--ink)", "su-accento": "var(--fondo)"}
    return ",".join(_risolvi(nome, tavolozza) for nome in PER_L_AGGIORNAMENTO)
