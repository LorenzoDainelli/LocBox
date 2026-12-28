from __future__ import annotations

import json
import sqlite3

from officina.archivio.database import tutti
from officina.modello import posti
from officina.modello.nodi import discendenti

GENERI = ("cose", "luoghi")


def le_ultime(connessione: sqlite3.Connection, quante: int) -> list[int]:
    return [riga["id"] for riga in tutti(
        connessione, "SELECT f.id FROM scatti s JOIN file_media f ON f.scatto_id = s.id "
        "AND f.ruolo = 'principale' WHERE s.fuori_archivio = 0 AND s.evidenziato = 0 "
        "ORDER BY s.id DESC LIMIT ?", quante)]


def l_ultima(connessione: sqlite3.Connection) -> dict | None:
    trovate = tutti(
        connessione, "SELECT s.id AS scatto_id, f.id AS file_id FROM scatti s JOIN file_media f "
        "ON f.scatto_id = s.id AND f.ruolo = 'principale' WHERE s.fuori_archivio = 0 "
        "AND s.evidenziato = 0 ORDER BY s.id DESC LIMIT 1")
    return dict(trovate[0]) if trovate else None


def del_ramo(connessione: sqlite3.Connection, nodo_id: int, quante: int) -> list[dict]:
    return [dict(riga) for riga in tutti(
        connessione, "SELECT s.id AS scatto_id, f.id AS file_id FROM (SELECT DISTINCT scatto_id "
        "FROM etichette WHERE stato = 'si' AND nodo_id IN (SELECT value FROM json_each(?))) e "
        "CROSS JOIN scatti s ON s.id = e.scatto_id "
        "CROSS JOIN file_media f ON f.scatto_id = s.id AND f.ruolo = 'principale' "
        "WHERE s.fuori_archivio = 0 AND s.evidenziato = 0 ORDER BY +s.id DESC LIMIT ?",
        json.dumps(discendenti(connessione, nodo_id)), quante)]


def dei_nodi(connessione: sqlite3.Connection, genere: str) -> dict[int, int]:
    if genere == "luoghi":
        return {voce["id"]: voce["copertina"] for voce in posti.riepilogo(connessione)
                if voce["copertina"]}
    padri = {riga["id"]: riga["genitore_id"]
             for riga in tutti(connessione, "SELECT id, genitore_id FROM nodi WHERE stato != 'cestino'")}
    scelti: dict[int, int] = {}
    for riga in tutti(connessione,
                      "SELECT e.nodo_id, max(e.scatto_id) AS scatto FROM etichette e "
                      "JOIN scatti s ON s.id = e.scatto_id "
                      "WHERE e.stato = 'si' AND s.fuori_archivio = 0 AND s.evidenziato = 0 "
                      "GROUP BY e.nodo_id"):
        nodo, scatto = riga["nodo_id"], riga["scatto"]
        visti: set[int] = set()
        while nodo in padri and nodo not in visti:
            visti.add(nodo)
            scelti[nodo] = max(scatto, scelti.get(nodo, 0))
            nodo = padri[nodo]
    numeri = sorted(set(scelti.values()))
    file_di: dict[int, int] = {}
    file_di.update((riga["scatto_id"], riga["id"]) for riga in tutti(
        connessione, "SELECT scatto_id, id FROM file_media WHERE ruolo = 'principale' "
        "AND scatto_id IN (SELECT value FROM json_each(?))", json.dumps(numeri)))
    return {nodo: file_di[scatto] for nodo, scatto in scelti.items() if scatto in file_di}
