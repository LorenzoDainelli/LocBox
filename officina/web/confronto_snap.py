from __future__ import annotations

import threading
import time
from collections import Counter
from statistics import median

from officina import registro
from officina.archivio.database import tutti
from officina.errori import ErroreOfficina
from officina.modello import file_media
from officina.sicuro import dall_archivio
from officina.sicuro.dall_archivio import InMemoria
from officina.snap import confronto, scelta
from officina.web import diario_snap, lavori

STATO = "snap_confronto"
SALVA_OGNI = 20

lavoro = lavori.Lavoro("il confronto degli snap")
basta = threading.Event()


def _fatte(archivio) -> dict[str, dict]:
    tenute = archivio.stato(STATO) or {}
    return dict(tenute.get("voci") or {}) if tenute.get("versione") == confronto.VERSIONE else {}


def _quali(archivio) -> dict[str, tuple[int, int, int]]:
    with archivio.lettura() as connessione:
        return {f"{r['chiave']}:{r['file']}": (r["id"], r["file"], r["video"]) for r in tutti(
            connessione,
            "SELECT s.id, s.chiave, s.video, f.id AS file FROM snap s "
            "JOIN file_media f ON f.scatto_id = s.gia_scatto AND f.ruolo = 'principale' "
            "WHERE s.qui = 1 AND s.gia = 'sicuro' AND s.unito_a IS NULL ORDER BY s.id")}


def _misura(archivio, quale: int, file: int) -> dict:
    with archivio.lettura() as connessione:
        snap = scelta.intero(connessione, quale).snap
        vecchio = file_media.da_guardare(connessione, file)
    if vecchio is None:
        raise ErroreOfficina(scelta.NON_C_E)
    strati = {n: p.byte() for n, p in snap.strati.items()}
    with dall_archivio.attento(vecchio):
        if snap.e_video:
            detto = confronto.video(vecchio, [InMemoria(p.byte()) for p in snap.pezzi], strati,
                                    basta.is_set)
        else:
            with dall_archivio.in_lettura(vecchio) as letto:
                dati = letto.read()
            detto = confronto.foto(dati, snap.pezzi[0].byte(), strati.get(0))
    return {**detto, "video": snap.e_video, "scritta": bool(strati)} if detto else {}


def _gira(archivio) -> None:
    fatte, quali = _fatte(archivio), _quali(archivio)
    voci = {chiave: fatte[chiave] for chiave in quali if chiave in fatte}
    partito, saltati = time.monotonic(), 0
    diario_snap.dimentica(archivio, "confronto di qualità")

    def salva() -> None:
        archivio.salva_stato(STATO, {"versione": confronto.VERSIONE, "voci": voci})

    lavoro.numeri.update(fatti=len(voci), totale=len(quali), saltati=0)
    nuove = 0
    for chiave, (quale, file, _) in quali.items():
        if chiave in voci:
            continue
        if basta.is_set():
            break
        try:
            detto = _misura(archivio, quale, file)
        except ErroreOfficina as guasto:
            diario_snap.guasto(archivio, "confronto di qualità", guasto)
            detto, saltati = {}, saltati + 1
        except Exception as guasto:                     # noqa: BLE001
            registro.avviso("snap.confronto_saltato", **registro.dove_si_e_rotto(guasto))
            diario_snap.guasto(archivio, "confronto di qualità", guasto)
            detto, saltati = {}, saltati + 1
        if detto:
            voci[chiave] = detto
            nuove += 1
            if nuove % SALVA_OGNI == 0:
                salva()
        lavoro.numeri.update(fatti=len(voci), saltati=saltati,
                             secondi=round(time.monotonic() - partito))
    if nuove:
        salva()


def parti(archivio) -> bool:
    if lavoro.sta_lavorando or not set(_quali(archivio)) - set(_fatte(archivio)):
        return False
    basta.clear()
    return lavoro.parti(lambda: _gira(archivio), "snap")


def ferma(entro: float = 0.0) -> None:
    basta.set()
    lavoro.aspetta_che_finisca(entro)


def _riga(nome: str, voci: list[dict]) -> list[str]:
    if not voci:
        return []
    conti = Counter(v["esito"] for v in voci)
    righe = [f"{nome}: {len(voci)}",
             *(f"  {esito}: {conti[esito]}" for esito in confronto.ESITI if conti[esito])]
    if ricche := sorted(v["ricchezza"] for v in voci if "ricchezza" in v):
        righe.append(f"  dettagli nuovo/vecchio: minimo {ricche[0]:g} · metà {median(ricche):g} · massimo {ricche[-1]:g}")
    misure = Counter(
        "più grande il nuovo" if v["nuovo"][0] * v["nuovo"][1] > v["vecchio"][0] * v["vecchio"][1]
        else "più grande il vecchio" if v["nuovo"] != v["vecchio"] else "stessa misura"
        for v in voci if "nuovo" in v and "vecchio" in v)
    righe += [f"  {cosa}: {quante}" for cosa, quante in misure.most_common()]
    pacchetti = [v["uguali"] for v in voci if "uguali" in v]
    if pacchetti:
        righe.append(f"  parte non ricompressa: metà {median(pacchetti):g}")
    return righe


def dettagli(archivio) -> str:
    fatte, quali = _fatte(archivio), _quali(archivio)
    voci = [fatte[chiave] for chiave in quali if chiave in fatte]
    numeri = lavoro.numeri
    corre, rotto = ("sì" if vero else "no" for vero in (lavoro.sta_lavorando, lavoro.guasto))
    righe = [f"confronto degli snap · versione {confronto.VERSIONE}",
             (f"misurati {len(voci)} di {len(quali)} · sta lavorando: {corre} "
              f"· saltati {numeri.get('saltati', 0)} · secondi {numeri.get('secondi', 0)} · guasto: {rotto}")]
    for nome, video, scritta in (("foto senza scritta", False, False), ("foto con la scritta", False, True),
                                 ("video senza scritta", True, False), ("video con la scritta", True, True)):
        righe += _riga(nome, [v for v in voci if (v["video"], v["scritta"]) == (video, scritta)])
    return "\n".join(righe)
