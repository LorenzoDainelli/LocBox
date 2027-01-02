from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from officina.archivio.database import adesso, tutti
from officina.errori import ErroreOfficina
from officina.importazione import metadati
from officina.modello import scatti
from officina.snap.esportazione import Pezzo, Snap
from officina.snap.gia_presenti import FORSE, SICURO, Riscontro
from officina.snap.prepara import Piano

STATO = "snap_export"
SI, NO = "si", "no"
SCELTE = (SI, NO, None)
DIVERSO = "no"
DIVISA = "divisa:"
GIA = (SICURO, FORSE, DIVERSO, None)
SCRIVI = {
    "scelta": "UPDATE snap SET scelta = ? WHERE id = ? AND importato_il IS NULL",
    "gia": "UPDATE snap SET gia = ? WHERE id = ? AND importato_il IS NULL",
    "scritta": "UPDATE snap SET scritta = ? WHERE id = ? AND importato_il IS NULL",
    "scritta_dubbia": "UPDATE snap SET scritta_dubbia = ? WHERE id = ? AND importato_il IS NULL",
}
NON_C_E = "Questo snap non c'è più. Ricarica la pagina."
NON_VALIDA = "Questa scelta non la capisco. Ricarica la pagina."


@dataclass
class Voce:
    id: int
    snap: Snap
    nome: str | None
    scritta: bool


def _scrivi_un_pezzo(pezzo: Pezzo) -> list:
    return [pezzo.nome, pezzo.dove, pezzo.quando, pezzo.peso, str(pezzo.partenza), pezzo.dentro]


def _leggi_un_pezzo(scritto: list) -> Pezzo:
    nome, dove, quando, peso, partenza, dentro = scritto
    return Pezzo(nome, dove, quando, peso, Path(partenza), dentro)


def chiave_di(snap: Snap, impronte: dict[int, str]) -> str:
    conto = hashlib.blake2b(digest_size=16)
    for n, pezzo in enumerate(snap.pezzi):
        conto.update(impronte[id(pezzo)].encode())
        if n in snap.strati:
            conto.update(snap.strati[n].byte())
    return conto.hexdigest()


def _metti(connessione: sqlite3.Connection, uno: Snap, piano: Piano, forme: dict[str, float],
           suo: Riscontro | None) -> int:
    anteprima = piano.impronte[id(uno.pezzi[0])]
    return connessione.execute(
        "INSERT INTO snap (chiave, quando, video, mio, durate, forma, pezzi, strati, "
        "anteprima, rovinato, scritta_dubbia, gia, gia_scatto) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (chiave) DO UPDATE SET "
        "quando = excluded.quando, mio = excluded.mio, durate = excluded.durate, "
        "pezzi = excluded.pezzi, strati = excluded.strati, rovinato = excluded.rovinato, "
        "qui = 1, "
        "gia = CASE WHEN gia = 'no' OR gia = 'sicuro' AND gia_scatto IS NOT NULL "
        "THEN gia ELSE excluded.gia END, "
        "gia_scatto = CASE WHEN gia = 'no' OR gia = 'sicuro' AND gia_scatto IS NOT NULL "
        "THEN gia_scatto ELSE excluded.gia_scatto END RETURNING id",
        (chiave_di(uno, piano.impronte), uno.quando, int(uno.e_video),
         None if uno.mio is None else int(uno.mio),
         json.dumps([round(piano.visti[id(p)].durata, 2) if id(p) in piano.visti else 0
                     for p in uno.pezzi]),
         forme.get(anteprima, 0.5625),
         json.dumps([_scrivi_un_pezzo(p) for p in uno.pezzi]),
         json.dumps({n: _scrivi_un_pezzo(p) for n, p in uno.strati.items()}),
         anteprima, int("non si legge" in uno.dubbi), int("scritta" in uno.dubbi),
         suo.come if suo else None, suo.scatto_id if suo else None)).fetchone()[0]


def _gia_divisa(connessione: sqlite3.Connection, chiave: str) -> bool:
    return connessione.execute("SELECT 1 FROM snap WHERE chiave = ?",
                               (DIVISA + chiave,)).fetchone() is not None


def salva(connessione: sqlite3.Connection, piano: Piano, forme: dict[str, float],
          gia: dict[int, Riscontro]) -> None:
    connessione.execute("UPDATE snap SET qui = 0")
    righe: dict[int, tuple[int, int]] = {}
    for uno in piano.snap:
        parti = [uno]
        if len(uno.pezzi) > 1 and _gia_divisa(connessione, chiave_di(uno, piano.impronte)):
            parti = [Snap([p], {0: uno.strati[n]} if n in uno.strati else {}, uno.dubbi)
                     for n, p in enumerate(uno.pezzi)]
        sue = [_metti(connessione, parte, piano, forme, None if n else gia.get(id(uno)))
               for n, parte in enumerate(parti)]
        righe[id(uno)] = sue[0], sue[-1]
    for uno in piano.snap:
        for dopo in uno.forse_segue:
            connessione.execute("INSERT OR IGNORE INTO snap_coppie (prima, dopo) VALUES (?, ?)",
                                (righe[id(uno)][1], righe[id(dopo)][0]))


def a_pezzi(connessione: sqlite3.Connection, quale: int, impronte: list[str]) -> list[int]:
    riga = connessione.execute("SELECT * FROM snap WHERE id = ? AND qui = 1 AND importato_il IS NULL",
                               (quale,)).fetchone()
    if riga is None:
        raise ErroreOfficina(NON_C_E)
    pezzi, strati, durate = (json.loads(riga[c]) for c in ("pezzi", "strati", "durate"))
    if len(pezzi) < 2:
        return [quale]
    if len(pezzi) != len(impronte):
        raise ErroreOfficina(NON_C_E)
    chiavi = []
    for n, (scritto, impronta) in enumerate(zip(pezzi, impronte, strict=True)):
        pezzo = _leggi_un_pezzo(scritto)
        suo = {0: _leggi_un_pezzo(strati[str(n)])} if str(n) in strati else {}
        chiavi.append(chiave_di(Snap([pezzo], suo), {id(pezzo): impronta}))
    for chiave in (*chiavi, DIVISA + riga["chiave"]):
        connessione.execute("UPDATE snap SET chiave = 'vecchia:' || id || ':' || chiave, qui = 0 "
                            "WHERE chiave = ? AND id <> ?", (chiave, quale))
    nuova = ("INSERT INTO snap (chiave, quando, video, mio, durate, forma, pezzi, strati, anteprima, "
             "rovinato, scritta_dubbia, scritta, unito_a, qui) "
             "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id")
    comuni = riga["rovinato"], riga["scritta_dubbia"], riga["scritta"]
    connessione.execute(nuova, (
        DIVISA + riga["chiave"], riga["quando"], riga["video"], riga["mio"], riga["durate"],
        riga["forma"], riga["pezzi"], riga["strati"], riga["anteprima"], *comuni, None, 0)).fetchone()
    dopo = connessione.execute("SELECT id FROM snap WHERE unito_a = ?", (quale,)).fetchall()
    suoi = [quale]
    for n, chiave in enumerate(chiavi):
        strato = json.dumps({0: strati[str(n)]} if str(n) in strati else {})
        mie = json.dumps([durate[n]]), json.dumps([pezzi[n]]), strato, impronte[n]
        if not n:
            connessione.execute("UPDATE snap SET chiave = ?, durate = ?, pezzi = ?, strati = ?, "
                                "anteprima = ?, nome = NULL WHERE id = ?", (chiave, *mie, quale))
            continue
        suoi.append(connessione.execute(nuova, (
            chiave, _leggi_un_pezzo(pezzi[n]).quando, riga["video"], riga["mio"], mie[0],
            riga["forma"], *mie[1:], *comuni, suoi[-1], 1)).fetchone()[0])
    connessione.executemany("UPDATE snap SET unito_a = ? WHERE id = ?",
                            [(suoi[-1], r[0]) for r in dopo])
    connessione.execute("UPDATE snap_coppie SET prima = ? WHERE prima = ?", (suoi[-1], quale))
    return suoi


def elenco(connessione: sqlite3.Connection) -> dict:
    righe = tutti(
        connessione,
        "SELECT s.id, s.quando, s.video, s.mio, s.durate, s.forma, s.strati, s.rovinato, "
        "s.scritta_dubbia, s.scritta, s.gia, s.scelta, s.unito_a, "
        "(SELECT f.id FROM file_media f WHERE f.scatto_id = s.gia_scatto "
        " AND f.ruolo = 'principale') AS gia_file "
        "FROM snap s WHERE s.qui = 1 AND s.importato_il IS NULL ORDER BY s.quando, s.id")
    ci_sono = {r["id"] for r in righe}
    return {
        "snap": [{"id": r["id"], "quando": r["quando"], "video": bool(r["video"]),
                  "mio": None if r["mio"] is None else bool(r["mio"]),
                  "durate": json.loads(r["durate"]), "forma": r["forma"],
                  "strati": [int(n) for n in json.loads(r["strati"])],
                  "rovinato": bool(r["rovinato"]), "scritta_dubbia": bool(r["scritta_dubbia"]),
                  "scritta": bool(r["scritta"]),
                  "gia": r["gia"] if r["gia"] == DIVERSO or r["gia_file"] else None,
                  "gia_file": r["gia_file"], "scelta": r["scelta"], "unito_a": r["unito_a"]}
                 for r in righe],
        "coppie": [{"prima": r["prima"], "dopo": r["dopo"], "risposta": r["risposta"]}
                   for r in tutti(connessione, "SELECT * FROM snap_coppie ORDER BY prima, dopo")
                   if r["prima"] in ci_sono and r["dopo"] in ci_sono]}


def scegli(connessione: sqlite3.Connection, snap: list[dict], coppie: list[dict]) -> None:
    permessi = {"scelta": SCELTE, "gia": GIA, "scritta": (True, False),
                "scritta_dubbia": (True, False)}
    for uno in snap:
        for campo, buoni in permessi.items():
            if campo not in uno:
                continue
            valore = uno[campo]
            if not any(valore is b or isinstance(b, str) and valore == b for b in buoni):
                raise ErroreOfficina(NON_VALIDA)
            if isinstance(valore, bool):
                valore = int(valore)
            if not connessione.execute(SCRIVI[campo], (valore, int(uno["id"]))).rowcount:
                raise ErroreOfficina(NON_C_E)
    for una in coppie:
        prima, dopo, risposta = int(una["prima"]), int(una["dopo"]), una.get("risposta")
        if risposta not in SCELTE:
            raise ErroreOfficina(NON_VALIDA)
        if not connessione.execute("UPDATE snap_coppie SET risposta = ? WHERE prima = ? AND dopo = ?",
                                   (risposta, prima, dopo)).rowcount:
            _coppia_a_mano(connessione, prima, dopo, risposta)
        connessione.execute("UPDATE snap SET nome = NULL WHERE id = ?",
                            (_catena(connessione, prima)[-1],))
        if risposta == SI:
            connessione.execute("UPDATE snap SET unito_a = NULL WHERE unito_a = ? AND qui = 0", (prima,))
            if dopo in _catena(connessione, prima) or connessione.execute(
                    "SELECT 1 FROM snap WHERE unito_a = ? AND id <> ? "
                    "OR id = ? AND unito_a IS NOT NULL AND unito_a <> ?",
                    (prima, dopo, dopo, prima)).fetchone():
                raise ErroreOfficina(NON_VALIDA)
            connessione.execute("UPDATE snap SET unito_a = ?, scelta = NULL WHERE id = ?",
                                (prima, dopo))
        else:
            connessione.execute("UPDATE snap SET unito_a = NULL WHERE id = ? AND unito_a = ?",
                                (dopo, prima))


def _coppia_a_mano(connessione: sqlite3.Connection, prima: int, dopo: int,
                   risposta: str | None) -> None:
    if prima == dopo or risposta is None:
        raise ErroreOfficina(NON_VALIDA)
    quanti = connessione.execute("SELECT count(*) FROM snap WHERE id IN (?, ?) AND video = 1 "
                                 "AND qui = 1 AND importato_il IS NULL", (prima, dopo)).fetchone()[0]
    if quanti != 2:
        raise ErroreOfficina(NON_C_E)
    connessione.execute("INSERT INTO snap_coppie (prima, dopo, risposta) VALUES (?, ?, ?)",
                        (prima, dopo, risposta))


def unite_a_mano(connessione: sqlite3.Connection, coppie: list[dict]) -> list[tuple[int, int]]:
    return [(int(c["prima"]), int(c["dopo"])) for c in coppie if c.get("risposta") == SI
            and not connessione.execute("SELECT 1 FROM snap_coppie WHERE prima = ? AND dopo = ?",
                                        (int(c["prima"]), int(c["dopo"]))).fetchone()]


def _catena(connessione: sqlite3.Connection, da: int) -> list[int]:
    fuori = [da]
    while (riga := connessione.execute("SELECT unito_a FROM snap WHERE id = ?",
                                       (fuori[-1],)).fetchone()) and riga[0] is not None \
            and riga[0] not in fuori:
        fuori.append(riga[0])
    return fuori


def intero(connessione: sqlite3.Connection, quale: int, con_la_scritta: bool | None = None) -> Voce:
    riga = connessione.execute("SELECT * FROM snap WHERE id = ?", (quale,)).fetchone()
    if riga is None:
        raise ErroreOfficina(NON_C_E)
    scritta = bool(riga["scritta"]) if con_la_scritta is None else con_la_scritta
    snap, visti, ora = Snap([]), set(), riga
    while ora is not None and ora["id"] not in visti:
        visti.add(ora["id"])
        gia = len(snap.pezzi)
        snap.pezzi += [_leggi_un_pezzo(p) for p in json.loads(ora["pezzi"])]
        if scritta:
            snap.strati |= {gia + int(n): _leggi_un_pezzo(p)
                            for n, p in json.loads(ora["strati"]).items()}
        ora = connessione.execute("SELECT * FROM snap WHERE unito_a = ? ORDER BY quando, id",
                                  (ora["id"],)).fetchone()
    return Voce(riga["id"], snap, riga["nome"], scritta)


def i_suoi_pezzi(connessione: sqlite3.Connection, quale: int) -> list[Pezzo]:
    riga = connessione.execute("SELECT pezzi FROM snap WHERE id = ?", (quale,)).fetchone()
    if riga is None:
        raise ErroreOfficina(NON_C_E)
    return [_leggi_un_pezzo(p) for p in json.loads(riga["pezzi"])]


def da_importare(connessione: sqlite3.Connection) -> list[int]:
    return [r["id"] for r in tutti(
        connessione, "SELECT id FROM snap WHERE scelta = 'si' AND importato_il IS NULL AND qui = 1 "
                     "AND unito_a IS NULL ORDER BY quando, id")]


def nomi_presi(connessione: sqlite3.Connection) -> set[str]:
    return {r["nome"].rsplit(".", 1)[0] for r in tutti(
        connessione, "SELECT nome FROM snap WHERE nome IS NOT NULL")}


def segna_il_nome(connessione: sqlite3.Connection, quale: int, nome: str) -> None:
    connessione.execute("UPDATE snap SET nome = ? WHERE id = ?", (nome, quale))


def segna_importati(connessione: sqlite3.Connection, quali: list[int]) -> None:
    ora = adesso()
    for quale in quali:
        giu: list[int] = [quale]
        while giu:
            connessione.execute("UPDATE snap SET importato_il = ? WHERE id = ?", (ora, giu[-1]))
            sotto = connessione.execute("SELECT id FROM snap WHERE unito_a = ? "
                                        "AND importato_il IS NULL", (giu.pop(),)).fetchall()
            giu += [r[0] for r in sotto]


def rimetti_le_date(connessione: sqlite3.Connection) -> int:
    cambiate = 0
    for riga in tutti(
            connessione,
            "SELECT n.gia_scatto AS scatto, min(n.quando) AS quando FROM snap n "
            "JOIN scatti s ON s.id = n.gia_scatto "
            "WHERE n.qui = 1 AND n.gia = 'sicuro' GROUP BY n.gia_scatto"):
        quando = metadati.data_di_snapchat(datetime.fromtimestamp(riga["quando"], timezone.utc))
        nuova = *quando, metadati.DA_SNAPCHAT, riga["scatto"]
        connessione.execute(
            "UPDATE file_media SET data_locale = ?, fuso_minuti = ?, istante_utc = ?, "
            "origine_data = ? WHERE scatto_id = ? AND origine_data IN ('assente', 'nome', 'file')",
            nuova)
        if connessione.execute(
                "UPDATE scatti SET data_locale = ?, fuso_minuti = ?, istante_utc = ?, "
                "origine_data = ?, giorno = ? WHERE id = ? "
                "AND origine_data IN ('assente', 'nome', 'file', 'dedotta')",
                (*nuova[:4], quando[0][:10], riga["scatto"])).rowcount:
            scatti.marca_senza_data(connessione, riga["scatto"])
            cambiate += 1
        _non_e_una_schermata(connessione, riga["scatto"])
    return cambiate


def _non_e_una_schermata(connessione: sqlite3.Connection, scatto: int) -> None:
    if not connessione.execute(
            "UPDATE scatti SET sembra_schermata = 0 WHERE id = ? AND sembra_schermata = 1 "
            "AND NOT EXISTS (SELECT 1 FROM segnalazioni WHERE scatto_id = scatti.id "
            "AND tipo = 'schermata' AND risolta = 1)", (scatto,)).rowcount:
        return
    connessione.execute("UPDATE file_media SET sembra_schermata = 0 WHERE scatto_id = ?", (scatto,))
    connessione.execute("UPDATE segnalazioni SET risolta = 1 WHERE tipo = 'schermata' "
                        "AND scatto_id = ?", (scatto,))


def rimetti_in_dubbio(connessione: sqlite3.Connection, quale: int, perche: str) -> None:
    connessione.execute("UPDATE snap SET scelta = NULL, nome = NULL, "
                        "scritta_dubbia = CASE WHEN ? = 'scritta' THEN 1 ELSE scritta_dubbia END, "
                        "rovinato = CASE WHEN ? = 'guasto' THEN 1 ELSE rovinato END "
                        "WHERE id = ?", (perche, perche, quale))
    if perche == "pezzi":
        connessione.execute("UPDATE snap_coppie SET risposta = 'no' WHERE prima = ?", (quale,))
        connessione.execute("UPDATE snap SET unito_a = NULL WHERE unito_a = ?", (quale,))
