from __future__ import annotations

from itertools import pairwise

from officina.ritocco import bordo_portato, maschere
from officina.web import due_sensi, taglio_del_resto

VERSIONE = "1"
PORTATO = "bordo portato"
PRIMO_GIRO = "bordo portato, primo giro"
CON_DI_PIU = "bordo portato, più sagome"
POCHE, TANTE = "poche sagome", "più sagome"
SENZA, VICINO, FUSO, SICURO, RIPESCA = MODI = (
    "senza taglio", "dal più vicino", "dai due lati", "dove la controprova regge",
    "controprova e ripescati")
MANGIA = 0.05


def _ferme(note: dict[int, bytes]) -> list[int]:
    return sorted(int(f) for f, dati in note.items() if dati)


def _intera(dati: bytes):
    return maschere.intera(maschere.apri(dati))


def porta(note: dict[int, bytes], letti: list[int], quadro,
          controlla=lambda: None) -> tuple[list[dict[int, bytes]], dict[tuple[int, int], tuple]]:
    ferme, servono = _ferme(note), {*letti, *note}
    avanti: dict[int, bytes] = {}
    indietro: dict[int, bytes] = {}
    arrivi: dict[tuple[int, int], tuple] = {}
    if not ferme or not letti:
        return [avanti, indietro], arrivi

    def cammina(da: int, arrivo: int, dove: dict[int, bytes]) -> bytes:
        passo = 1 if arrivo > da else -1
        sagoma, ultima = _intera(note[da]), b""
        chi = bordo_portato.Portatore(quadro(da))
        for f in range(da + passo, arrivo + passo, passo):
            controlla()
            mappa = chi.avanti(quadro(f))
            if f not in servono:
                continue
            piena = bordo_portato.portata(sagoma, mappa)
            ultima = maschere.comprimi(piena, (0, 0), piena.shape[1], piena.shape[0])
            if f not in note:
                dove[f] = ultima
        return ultima

    for una, altra in pairwise(ferme):
        arrivi[una, altra] = (quanto_mangia(note[altra], cammina(una, altra, avanti)),
                              quanto_mangia(note[una], cammina(altra, una, indietro)))
    if max(letti) > ferme[-1]:
        cammina(ferme[-1], max(letti), avanti)
    if min(letti) < ferme[0]:
        cammina(ferme[0], min(letti), indietro)
    return [avanti, indietro], arrivi


def quanto_mangia(nota: bytes, arrivata: bytes) -> float:
    if not arrivata:
        return 1.0
    intera = int(maschere.apri(nota).maschera.sum())
    resta = maschere.apri(taglio_del_resto.taglia(nota, arrivata))
    return round(1.0 - (int(resta.maschera.sum()) if resta else 0) / intera, 4)


def _intorno(f: int, ferme: list[int]) -> tuple[int | None, int | None]:
    return (max((t for t in ferme if t < f), default=None),
            min((t for t in ferme if t > f), default=None))


def unisci(modo: str, base: dict[int, bytes], sensi: list[dict[int, bytes]],
           arrivi: dict[tuple[int, int], tuple], note: dict[int, bytes], letti: list[int],
           controlla=lambda: None) -> dict[int, bytes | None]:
    ferme, fuori = _ferme(note), {}
    for f in letti:
        controlla()
        sua = base.get(f)
        if modo == SENZA:
            fuori[f] = sua
            continue
        una, altra = _intorno(f, ferme)
        vie = [(f - una, 0)] if una is not None else []
        vie += [(altra - f, 1)] if altra is not None else []
        vie.sort()
        if modo in (SICURO, RIPESCA):
            voti = arrivi.get((una, altra), (1.0, 1.0))
            vie = [via for via in vie if voti[via[1]] <= MANGIA]
        if modo == FUSO and len(vie) == 2:
            lungo = altra - una
            linea = due_sensi.fondi(*(senso.get(f) or None for senso in sensi),
                                    ((altra - f) / lungo, (f - una) / lungo))
        else:
            linea = sensi[vie[0][1]].get(f) if vie else None
        fuori[f] = (linea or sua if modo == RIPESCA and not sua
                    else taglio_del_resto.taglia(sua, linea) if sua else sua)
    return fuori


def inventati(risposte: dict[int, bytes], trovate: dict, letti: list[int]) -> int:
    return sum(1 for f in letti if not risposte[f] and trovate.get(f))


def righe(causa: dict, numeri) -> list[str]:
    fuori = []
    for quante in (POCHE, TANTE):
        dati = (causa.get(PORTATO) or {}).get(quante)
        if not dati:
            continue
        fuori.append(f"    {PORTATO}, {quante}: sagome {dati['tenute']} · tratti {dati['tratti']} · "
                     f"reggono {dati['reggono']} di {2 * dati['tratti']}")
        if dati["arrivi"]:
            fuori.append("      mangiato all'arrivo sulla sagoma nota: " + " · ".join(
                f"{una}-{altra} {avanti} {indietro}" for una, altra, avanti, indietro
                in dati["arrivi"]))
        for modo in MODI:
            conti = dati["modi"][modo]
            if "tutti" not in conti:
                continue
            fuori.append(f"      {modo}: {numeri(conti['tutti'])} · inventati "
                         f"{dati['inventati'][modo]}")
            fuori.extend(f"        {quali}: {numeri(conto)}" for quali, conto in conti.items()
                         if quali != "tutti")
        for nome, conti in dati["bordo"].items():
            fuori.extend(f"      {nome}, {quali}: {numeri(conto)}"
                         for quali, conto in conti.items())
    return fuori


__all__ = ["CON_DI_PIU", "FUSO", "MODI", "POCHE", "PORTATO", "PRIMO_GIRO", "RIPESCA", "SENZA",
           "SICURO", "TANTE", "VERSIONE", "VICINO", "inventati", "porta", "quanto_mangia", "righe",
           "unisci"]
