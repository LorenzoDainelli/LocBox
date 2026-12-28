from __future__ import annotations

import contextlib
import json
import sqlite3
import threading
import weakref
from dataclasses import dataclass, field

from officina.archivio.database import adesso, tutti
from officina.errori import OperazioneNonPermessa
from officina.modello import cambiamenti, posti

QUANTI_GESTI = 50
QUANTE_RIGHE = 200_000

ETICHETTA = "etichetta"
GALLERIA = "galleria"
LUOGHI = "luoghi"
PERSONE = "persone"
ZONE = (ETICHETTA, GALLERIA, LUOGHI, PERSONE)
TUTTO_O_NIENTE = frozenset({LUOGHI, PERSONE})

DEGLI_SCATTI = "{} IN (SELECT value FROM json_each(?))"
DEI_CORPI = ("corpo_id IN (SELECT id FROM corpi WHERE scatto_id IN "
             "(SELECT value FROM json_each(?)))")


A_CHI = {"persona_id", "persona_prima", "una_id", "altra_id"}
SOLO = {"volti": ("persona_id", "deciso_da"), "non_volti": ("persona_prima",)}


@dataclass(frozen=True)
class Tavola:
    nome: str
    chiave: tuple[str, ...]
    dove: str = ""
    colonne: tuple[str, ...] = ()


def _di_scatto(nome: str, *chiave: str, colonne: tuple[str, ...] = ()) -> Tavola:
    return Tavola(nome, chiave, DEGLI_SCATTI.format("scatto_id"), colonne)


SCATTI = Tavola("scatti", ("id",), DEGLI_SCATTI.format("id"), (
    "cuore", "cuore_il", "evidenziato", "evidenziato_il", "nessuna_persona", "posto_non_so",
    "fuori_archivio", "sembra_schermata", "data_locale", "fuso_minuti", "istante_utc",
    "giorno", "origine_data"))
ETICHETTE = _di_scatto("etichette", "scatto_id", "nodo_id")
POSTI_QUI = _di_scatto("posti_negli_scatti", "scatto_id", "posto_id")
MOSSE = Tavola("mosse_dei_luoghi", ("id",))

UNO_SCATTO = (
    SCATTI, ETICHETTE, POSTI_QUI,
    _di_scatto("persone_negli_scatti", "scatto_id", "persona_id"),
    _di_scatto("oggetti_trovati", "id"),
    _di_scatto("volti", "id", colonne=("persona_id", "deciso_da")),
    _di_scatto("tagli", "id", colonne=("rivisto_il",)),
    Tavola("corpi_delle_persone", ("corpo_id", "persona_id"), DEI_CORPI),
    _di_scatto("proposte_dei_corpi", "corpo_id", "persona_id"),
)
TANTI_SCATTI = (SCATTI, ETICHETTE, _di_scatto("segnalazioni", "id"))
SCATTI_E_LUOGHI = (SCATTI, POSTI_QUI, MOSSE)
POSTI = Tavola("posti", ("id",))
SOLO_I_LUOGHI = (POSTI,)
LUOGHI_DEGLI_SCATTI = (POSTI, *SCATTI_E_LUOGHI)
TUTTI_I_LUOGHI = (
    POSTI,
    Tavola("scatti", ("id",), colonne=("posto_non_so",)),
    Tavola("posti_negli_scatti", ("scatto_id", "posto_id")),
    MOSSE,
)


@dataclass
class Gesto:
    righe: list[tuple[Tavola, tuple, dict | None, dict | None]] = field(default_factory=list)
    insieme: object = None

    def scatti(self) -> list[int]:
        visti: dict[int, None] = {}
        for tavola, chiave, prima, dopo in self.righe:
            if tavola.nome == "scatti":
                visti[chiave[0]] = None
                continue
            for riga in (prima, dopo):
                if riga and riga.get("scatto_id") is not None:
                    visti[riga["scatto_id"]] = None
        return list(visti)


class Storia:

    def __init__(self) -> None:
        self.lucchetto = threading.RLock()
        self.fatti: dict[str, list[Gesto]] = {zona: [] for zona in ZONE}
        self.disfatti: dict[str, list[Gesto]] = {zona: [] for zona in ZONE}

    def segna(self, zona: str, gesto: Gesto) -> None:
        if not gesto.righe:
            return
        with self.lucchetto:
            fatti = self.fatti[zona]
            if gesto.insieme is not None and fatti and fatti[-1].insieme == gesto.insieme:
                fatti[-1].righe.extend(gesto.righe)
            else:
                fatti.append(gesto)
            self.disfatti[zona].clear()
            while len(fatti) > 1 and (len(fatti) > QUANTI_GESTI or
                                      sum(len(g.righe) for g in fatti) > QUANTE_RIGHE):
                fatti.pop(0)
            if len(fatti[0].righe) > QUANTE_RIGHE:
                fatti.clear()


_storie: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_lucchetto = threading.Lock()


def di(archivio) -> Storia:
    with _lucchetto:
        storia = _storie.get(archivio)
        if storia is None:
            storia = _storie[archivio] = Storia()
        return storia


SOLO_LE_PERSONE = (Tavola("persone", ("id",)),)
SOLO_I_FORSE = (Tavola("forse_stessa_persona", ("id",)),)
PERSONE_E_VOLTI = (*SOLO_LE_PERSONE, Tavola("volti", ("id",), colonne=SOLO["volti"]))


def tavole_delle_persone(connessione: sqlite3.Connection) -> tuple[Tavola, ...]:
    fuori = [*SOLO_LE_PERSONE]
    for (nome,) in connessione.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid").fetchall():
        colonne = connessione.execute(f'PRAGMA table_info("{nome}")').fetchall()
        if nome == "persone" or not {riga[1] for riga in colonne} & A_CHI:
            continue
        chiave = tuple(riga[1] for riga in sorted((r for r in colonne if r[5]),
                                                  key=lambda r: r[5]))
        if chiave:
            fuori.append(Tavola(nome, chiave, colonne=SOLO.get(nome, ())))
    return tuple(fuori)


def _fotografa(connessione: sqlite3.Connection, tavole, scatti: str) -> list[dict]:
    fuori = []
    for tavola in tavole:
        colonne = ", ".join((*tavola.chiave, *tavola.colonne)) if tavola.colonne else "*"
        righe = tutti(connessione, f"SELECT {colonne} FROM {tavola.nome}"
                      + (f" WHERE {tavola.dove}" if tavola.dove else ""),
                      *([scatti] if tavola.dove else []))
        fuori.append({tuple(riga[c] for c in tavola.chiave): tuple(riga) for riga in righe}
                     | {None: righe[0].keys() if righe else ()})
    return fuori


def _differenze(tavole, prima: list[dict], dopo: list[dict]) -> list[tuple]:
    righe = []
    for tavola, ieri, oggi in zip(tavole, prima, dopo, strict=True):
        nomi = ieri.pop(None) or oggi.get(None) or ()
        oggi.pop(None, None)
        for chiave in ieri.keys() | oggi.keys():
            vecchia, nuova = ieri.get(chiave), oggi.get(chiave)
            if vecchia == nuova:
                continue
            if vecchia is None or nuova is None:
                righe.append((tavola, chiave,
                              dict(zip(nomi, vecchia, strict=True)) if vecchia else None,
                              dict(zip(nomi, nuova, strict=True)) if nuova else None))
                continue
            cambiate = [i for i, (a, b) in enumerate(zip(vecchia, nuova, strict=True)) if a != b]
            righe.append((tavola, chiave, {nomi[i]: vecchia[i] for i in cambiate},
                          {nomi[i]: nuova[i] for i in cambiate}))
    return righe


@contextlib.contextmanager
def ricorda(archivio, connessione: sqlite3.Connection, zona: str, tavole, scatti=(),
            insieme: object = None):
    elenco = json.dumps([int(n) for n in scatti])
    prima = _fotografa(connessione, tavole, elenco)
    yield
    dopo = _fotografa(connessione, tavole, elenco)
    di(archivio).segna(zona, Gesto(_differenze(tavole, prima, dopo), insieme))


def _com_e(connessione: sqlite3.Connection, tavola: Tavola, chiave: tuple) -> dict | None:
    dove = " AND ".join(f"{c} = ?" for c in tavola.chiave)
    riga = connessione.execute(f"SELECT * FROM {tavola.nome} WHERE {dove}", chiave).fetchone()
    return None if riga is None else dict(zip(riga.keys(), tuple(riga), strict=True))


def _come_lasciata(ora: dict | None, attesa: dict | None) -> bool:
    if ora is None or attesa is None:
        return ora is attesa
    return all(ora.get(colonna) == valore for colonna, valore in attesa.items())


def _la_usa_qualcuno(connessione: sqlite3.Connection, nome: str, numero: int) -> bool:
    for (altra,) in connessione.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for riga in connessione.execute(f'PRAGMA foreign_key_list("{altra}")').fetchall():
            if riga[2] == nome and connessione.execute(
                    f'SELECT 1 FROM "{altra}" WHERE "{riga[3]}" = ? LIMIT 1',
                    (numero,)).fetchone():
                return True
    return False


def _metti(connessione: sqlite3.Connection, tavola: Tavola, chiave: tuple,
           com_era: dict | None, voluta: dict | None) -> bool:
    dove = " AND ".join(f"{c} = ?" for c in tavola.chiave)
    try:
        if voluta is None:
            if (tavola.nome in ("posti", "persone")
                    and _la_usa_qualcuno(connessione, tavola.nome, chiave[0])):
                return False
            connessione.execute(f"DELETE FROM {tavola.nome} WHERE {dove}", chiave)
        elif com_era is None:
            connessione.execute(
                f"INSERT INTO {tavola.nome} ({', '.join(voluta)}) "
                f"VALUES ({', '.join('?' * len(voluta))})", tuple(voluta.values()))
        else:
            connessione.execute(
                f"UPDATE {tavola.nome} SET {', '.join(f'{c} = ?' for c in voluta)} WHERE {dove}",
                (*voluta.values(), *chiave))
    except sqlite3.IntegrityError:
        return False
    return True


def _nell_ordine(righe: list[tuple]) -> list[tuple]:
    def quando(voce):
        tavola, chiave, com_era, voluta = voce
        madre = tavola.nome in ("posti", "persone")
        numero = chiave[0] if madre else 0
        if com_era is None:
            return (1 if madre else 3, numero)
        if voluta is None:
            return (4 if madre else 0, -numero)
        return (2, numero)
    return sorted(righe, key=quando)


def _annota(connessione: sqlite3.Connection, messe: list[tuple]) -> None:
    quando = adesso()
    storico, voci, luoghi = [], [], set()
    for tavola, chiave, com_era, voluta in messe:
        if tavola.nome == "posti_negli_scatti":
            luoghi.add(chiave[1])
        if tavola.nome != "etichette":
            continue
        scatto_id, nodo_id = chiave
        azione = "tolta" if voluta is None else "messa" if com_era is None else "cambiata"
        stato = None if voluta is None else voluta.get("stato")
        storico.append((scatto_id, nodo_id, azione, stato, "utente", quando))
        voce = {"scatto_id": scatto_id, "nodo_id": nodo_id, "origine": "utente"}
        voci.append((azione, voce | ({"stato": stato} if stato else {})))
    if storico:
        connessione.executemany(
            "INSERT INTO storico_etichette (scatto_id, nodo_id, azione, stato, origine, "
            "avvenuto_il) VALUES (?, ?, ?, ?, ?, ?)", storico)
        cambiamenti.annota_tanti(connessione, "etichetta", voci)
    for posto_id in luoghi:
        if posti.per_id(connessione, posto_id) is not None:
            posti.ricalcola_coordinate(connessione, posto_id)


def _porta(archivio, zona: str, indietro: bool) -> dict:
    if zona not in ZONE:
        raise OperazioneNonPermessa("Qui non c'è niente da annullare.")
    storia = di(archivio)
    with archivio.scrittura() as connessione, storia.lucchetto:
        da, verso = ((storia.fatti, storia.disfatti) if indietro
                     else (storia.disfatti, storia.fatti))
        if not da[zona]:
            return {"fatto": False, "scatti": [], "quanti": 0, "rimasti": 0}
        gesto = da[zona][-1]
        righe = [(t, k, dopo, prima) if indietro else (t, k, prima, dopo)
                 for t, k, prima, dopo in gesto.righe]
        buone = [voce for voce in righe
                 if _come_lasciata(_com_e(connessione, voce[0], voce[1]), voce[2])]
        rimaste = len(righe) - len(buone)
        if zona in TUTTO_O_NIENTE and rimaste:
            da[zona].pop()
            return {"fatto": False, "scatti": [], "quanti": 0, "rimasti": rimaste}
        messe = []
        for voce in _nell_ordine(buone):
            if _metti(connessione, *voce):
                messe.append(voce)
            elif zona in TUTTO_O_NIENTE:
                da[zona].pop()
                raise OperazioneNonPermessa(
                    "Nel frattempo è cambiato qualcos'altro: resta tutto com'è.")
            else:
                rimaste += 1
        _annota(connessione, messe)
        da[zona].pop()
        chieste = {(id(t), k) for t, k, *_ in messe}
        fatto = Gesto([voce for voce in gesto.righe if (id(voce[0]), voce[1]) in chieste])
        if fatto.righe:
            verso[zona].append(fatto)
        scatti = fatto.scatti()
        return {"fatto": bool(messe), "scatti": scatti[:50], "quanti": len(scatti),
                "rimasti": rimaste,
                "corpi": any(t.nome in ("corpi_delle_persone", "persone_negli_scatti")
                             for t, *_ in messe)}


def dimentica_la_mossa(archivio, mossa: int) -> None:
    storia = di(archivio)
    with storia.lucchetto:
        for pila in (*storia.fatti.values(), *storia.disfatti.values()):
            pila[:] = [gesto for gesto in pila if not any(
                tavola.nome == MOSSE.nome and chiave == (mossa,)
                for tavola, chiave, *_ in gesto.righe)]


def annulla(archivio, zona: str) -> dict:
    return _porta(archivio, zona, True)


def rifai(archivio, zona: str) -> dict:
    return _porta(archivio, zona, False)
