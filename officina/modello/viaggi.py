from __future__ import annotations

import json
import math
import sqlite3
from collections import defaultdict

from officina.archivio import memoria
from officina.archivio.database import tutti
from officina.errori import OperazioneNonPermessa
from officina.modello import luoghi, mappa, posti

FOTO_DEL_VIAGGIO = 5
FOTO_DEL_GRUPPO = 8
RAGGIO_DEL_GRUPPO = 3000.0
LATO_DELLA_CELLA = 0.01
GRUPPI_AL_MASSIMO = 400
GRUPPO_CAMBIATO = "Questi scatti nel frattempo sono cambiati: riapri «Da mettere»."

_ricordi = memoria.Ricordi("viaggi", 8)

SCATTI_BUONI = "s.fuori_archivio = 0 AND s.evidenziato = 0"
NEL_PERIODO = "(? IS NULL OR s.giorno >= ?) AND (? IS NULL OR s.giorno <= ?)"


def in_json(connessione: sqlite3.Connection, dal: str | None = None,
            al: str | None = None) -> bytes:
    return _ricordi.prendi(connessione, (dal, al), lambda: json.dumps(
        _tutto(connessione, dal, al), separators=(",", ":"), allow_nan=False).encode())


def _tutto(connessione: sqlite3.Connection, dal: str | None, al: str | None) -> dict:
    voci = {voce["id"]: voce for voce in posti.riepilogo(connessione)}
    tappe, volte = _tappe(connessione, voci, dal, al)
    gruppi = _gruppi(connessione, dal, al)
    fermi = [{"id": voce["posto_id"], "nome": voce["nome"], "percorso": voce["percorso"]}
             for voce in posti.dove_sono(connessione)]
    for voce in fermi:
        voce["foto"] = [f for f in posti.foto_del_ramo(connessione, voce["id"], 0, FOTO_DEL_GRUPPO)
                        if f["file_id"]]
    foto = _le_foto(connessione, [numero for tappa in tappe for numero in tappa["foto"]]
                    + [numero for gruppo in gruppi for numero in gruppo["foto"]])
    for blocco in (*tappe, *gruppi):
        blocco["foto"] = [foto[numero] for numero in blocco["foto"] if numero in foto]
    return {
        "mesi": [[m["mese"], m["quanti"]] for m in mappa.mesi(connessione)],
        "luoghi": [{"id": voce["id"], "nome": voce["nome"], "genitore": voce["genitore"],
                    "lat": voce["coordinate"]["latitudine"], "lon": voce["coordinate"]["longitudine"],
                    "a_mano": voce["coordinate"]["da"] in ("a_mano", "scatto"),
                    "scatti": volte[voce["id"]], "copertina": voce["copertina"]}
                   for voce in voci.values() if _suo(voce)],
        "tappe": tappe, "gruppi": gruppi, "fermi": fermi}


def _suo(voce: dict) -> bool:
    return voce["coordinate"] is not None and voce["coordinate"]["da"] != "padre"


def _dove_cade(voci: dict[int, dict]) -> dict[int, tuple[int, int]]:
    fuori = {}
    for numero in voci:
        qui, passi = numero, 0
        while qui is not None and qui in voci and not _suo(voci[qui]):
            qui, passi = voci[qui]["genitore"], passi + 1
        if qui is not None and qui in voci:
            fuori[numero] = (qui, _profondita(voci, numero))
    return fuori


def _profondita(voci: dict[int, dict], numero: int) -> int:
    quante = 0
    while voci[numero]["genitore"] in voci:
        numero = voci[numero]["genitore"]
        quante += 1
    return quante


def _in_mesi(giorno: str) -> int:
    return int(giorno[:4]) * 12 + int(giorno[5:7])


def _tappe(connessione: sqlite3.Connection, voci: dict[int, dict], dal: str | None,
           al: str | None) -> tuple[list[dict], dict[int, int]]:
    cade = _dove_cade(voci)
    cursore = connessione.cursor()
    cursore.row_factory = None
    volte: dict[int, int] = defaultdict(int)
    di_ognuno: dict[int, tuple[int, str]] = {}
    for scatto_id, giorno, posto_id in cursore.execute(
            "SELECT s.id, s.giorno, n.posto_id FROM scatti s "
            "JOIN posti_negli_scatti n ON n.scatto_id = s.id "
            f"WHERE {SCATTI_BUONI} AND {NEL_PERIODO} "
            "ORDER BY s.giorno IS NULL, s.giorno, s.istante_utc, s.id", (dal, dal, al, al)):
        if posto_id not in cade:
            continue
        gia = di_ognuno.get(scatto_id)
        if gia is None or cade[posto_id][1] > cade[gia[0]][1]:
            di_ognuno[scatto_id] = (posto_id, giorno or "")
    tappe: list[dict] = []
    for scatto_id, (posto_id, giorno) in di_ognuno.items():
        dove = cade[posto_id][0]
        volte[dove] += 1
        if not giorno:
            continue
        ultima = tappe[-1] if tappe else None
        if (ultima is None or ultima["luogo"] != dove
                or _in_mesi(giorno) - _in_mesi(ultima["al"]) > 1):
            ultima = {"luogo": dove, "dal": giorno, "al": giorno, "foto": [], "dentro": []}
            tappe.append(ultima)
        ultima["al"] = giorno
        ultima["foto"].append(scatto_id)
        nome = voci[posto_id]["nome"]
        if posto_id != dove and nome not in ultima["dentro"]:
            ultima["dentro"].append(nome)
    for tappa in tappe:
        tappa["scatti"] = len(tappa["foto"])
        tappa["foto"] = _sparse(tappa["foto"], FOTO_DEL_VIAGGIO)
    return tappe, volte


def _sparse(numeri: list[int], quante: int) -> list[int]:
    if len(numeri) <= quante:
        return numeri
    return [numeri[round(k * (len(numeri) - 1) / (quante - 1))] for k in range(quante)]


def _senza_luogo(connessione: sqlite3.Connection, dal: str | None,
                 al: str | None) -> list[tuple]:
    cursore = connessione.cursor()
    cursore.row_factory = None
    return cursore.execute(
        "SELECT s.id, s.latitudine, s.longitudine, s.giorno FROM scatti s "
        f"WHERE {SCATTI_BUONI} AND s.posto_non_so = 0 AND {NEL_PERIODO} "
        "AND s.latitudine BETWEEN -90 AND 90 AND s.longitudine BETWEEN -180 AND 180 "
        "AND NOT EXISTS (SELECT 1 FROM posti_negli_scatti n JOIN posti p ON p.id = n.posto_id "
        "WHERE n.scatto_id = s.id AND p.stato = 'attivo') "
        "ORDER BY s.giorno IS NULL, s.giorno, s.istante_utc, s.id", (dal, dal, al, al)).fetchall()


def _raccolti(connessione: sqlite3.Connection, dal: str | None = None,
              al: str | None = None) -> list[list[tuple]]:
    celle: dict[tuple[int, int], list[tuple]] = defaultdict(list)
    for riga in _senza_luogo(connessione, dal, al):
        celle[(math.floor(riga[1] / LATO_DELLA_CELLA),
               math.floor(riga[2] / LATO_DELLA_CELLA))].append(riga)
    fasce: dict[int, list[tuple[float, float, list[tuple]]]] = defaultdict(list)
    passo = RAGGIO_DEL_GRUPPO / luoghi.METRI_PER_GRADO
    gruppi: list[list[tuple]] = []
    for righe in sorted(celle.values(), key=lambda r: (-len(r), r[0][0])):
        lat = sum(r[1] for r in righe) / len(righe)
        lon = sum(r[2] for r in righe) / len(righe)
        fascia = math.floor(lat / passo)
        vicino = min(((luoghi.distanza_metri(lat, lon, a, o), k, gruppo)
                      for vicina in (fascia - 1, fascia, fascia + 1)
                      for k, (a, o, gruppo) in enumerate(fasce.get(vicina, ()))),
                     default=None, key=lambda v: v[0])
        if vicino is not None and vicino[0] <= RAGGIO_DEL_GRUPPO:
            vicino[2].extend(righe)
            continue
        gruppo = list(righe)
        fasce[fascia].append((lat, lon, gruppo))
        gruppi.append(gruppo)
    return sorted(gruppi, key=lambda g: (-len(g), g[0][0]))


def _gruppi(connessione: sqlite3.Connection, dal: str | None, al: str | None) -> list[dict]:
    fuori = []
    for righe in _raccolti(connessione, dal, al)[:GRUPPI_AL_MASSIMO]:
        giorni = sorted(r[3] for r in righe if r[3])
        fuori.append({
            "primo": min(r[0] for r in righe), "scatti": len(righe),
            "lat": sum(r[1] for r in righe) / len(righe),
            "lon": sum(r[2] for r in righe) / len(righe),
            "dal": giorni[0] if giorni else None, "al": giorni[-1] if giorni else None,
            "foto": _sparse([r[0] for r in righe], FOTO_DEL_GRUPPO)})
    return fuori


def scatti_del_gruppo(connessione: sqlite3.Connection, primo: int, quanti: int,
                      dal: str | None = None, al: str | None = None) -> list[int]:
    for righe in _raccolti(connessione, dal, al):
        if min(r[0] for r in righe) == primo:
            if len(righe) == quanti:
                return [r[0] for r in righe]
            break
    raise OperazioneNonPermessa(GRUPPO_CAMBIATO)


def _le_foto(connessione: sqlite3.Connection, numeri: list[int]) -> dict[int, list]:
    unici = list(dict.fromkeys(numeri))
    fuori: dict[int, list] = {}
    for riga in tutti(
            connessione,
            "SELECT s.id, min(f.id) AS file_id, s.larghezza, s.altezza FROM scatti s "
            "JOIN file_media f ON f.scatto_id = s.id AND f.ruolo = 'principale' "
            "WHERE s.id IN (SELECT value FROM json_each(?)) GROUP BY s.id", json.dumps(unici)):
        largo, alto = riga["larghezza"] or 4, riga["altezza"] or 3
        fuori[riga["id"]] = [riga["id"], riga["file_id"], round(largo / alto, 3)]
    return fuori
