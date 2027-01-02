from __future__ import annotations

import hashlib
import io
import threading
import time
from pathlib import Path

from officina import registro
from officina.errori import ErroreOfficina
from officina.sicuro.dall_archivio import InMemoria
from officina.snap import cuciture, esportazione, gia_presenti, prepara, scelta
from officina.web import confronto_snap, diario_snap, lavori

CARTELLA = "Snap di LocBox"
LAVORO_A_PARTE = "~in lavorazione"
GRUPPO = "Snapchat"
MISURA = 640
CAPIENZA = 6
PIU_PESANTE_IL_VIDEO = 6
PIU_PESANTE_LA_FOTO = 25
PARTE_DEGLI_SNAP = 90
NON_CI_SONO = "Non trovo più i file di Snapchat. Rimettili dov'erano, poi riprova."
STA_GIA_IMPORTANDO = "C'è già un'importazione in corso. Aspetta che finisca, poi riprova."
STA_LAVORANDO = "Sto già lavorando agli snap. Aspetta che finisca."
ROVINATO = "Questo snap è rovinato dentro lo zip: non si riesce a leggere."
NON_SI_UNISCONO = ("Questi due video sono registrati in modo diverso: per unirli dovrei ricomprimerli e "
                   "perderebbero qualità. Li lascio separati.")
NESSUNO = "Prima scegli almeno uno snap da tenere."

lavoro = lavori.Lavoro("gli snap di Snapchat", avvisa=True)
basta = threading.Event()
_uniti: dict[tuple, bytes] = {}
_serratura = threading.Lock()


def _passo(nome: str) -> None:
    lavoro.numeri["passo"] = nome


def _export(archivio) -> dict:
    return archivio.stato(scelta.STATO) or {}


def dove_vanno(archivio) -> Path | None:
    detto = _export(archivio).get("arrivo")
    return Path(detto) if detto else None


def come_va(archivio) -> dict:
    export = _export(archivio)
    return {**lavoro.come_va(), "stato": export.get("stato", ""), "arrivo": export.get("arrivo", ""),
            "ultimi": export.get("ultimi", 0), "tornati": export.get("tornati", 0),
            "cosa_fa": lavoro.numeri.get("cosa_fa", "")}


def restano(archivio) -> int | None:
    if not _export(archivio).get("stato"):
        return None
    with archivio.lettura() as connessione:
        return connessione.execute(
            "SELECT count(*) FROM snap WHERE qui = 1 AND importato_il IS NULL AND unito_a IS NULL "
            "AND (scelta IS NULL AND (gia IS NULL OR gia <> 'sicuro') OR scelta = 'si')"
        ).fetchone()[0]


def parti(archivio, strade: list[Path]) -> None:
    if lavoro.sta_lavorando:
        raise ErroreOfficina(STA_LAVORANDO)
    prima = _export(archivio)
    arrivo = prima.get("arrivo") or str(strade[0].parent / CARTELLA)
    archivio.salva_stato(scelta.STATO, {"strade": [str(s) for s in strade], "stato": "prepara",
                                        "arrivo": arrivo})
    _avvia(archivio, prima if prima.get("stato") == "scelta" else None)


def riprendi(archivio) -> None:
    if lavoro.sta_lavorando:
        raise ErroreOfficina(STA_LAVORANDO)
    if not _export(archivio).get("strade"):
        raise ErroreOfficina(esportazione.NON_E_UN_EXPORT)
    _avvia(archivio)


def _avvia(archivio, prima: dict | None = None) -> None:
    confronto_snap.ferma(5)
    basta.clear()
    with _serratura:
        _uniti.clear()
    if not lavoro.parti(lambda: _prepara_o_torna(archivio, prima), "snap"):
        raise ErroreOfficina(STA_LAVORANDO)


def _prepara_o_torna(archivio, prima: dict | None) -> None:
    fatto = False
    diario_snap.azzera(archivio)
    try:
        with diario_snap.lavoro(archivio, "leggere gli zip", basta.is_set):
            fatto = _prepara(archivio)
    finally:
        if not fatto and prima is not None:
            archivio.salva_stato(scelta.STATO, prima)


def _prepara(archivio) -> bool:
    from officina.immagini import consegna

    lavoro.numeri["cosa_fa"] = "prepara"
    export = _export(archivio)
    strade = [Path(s) for s in export["strade"]]
    if not all(s.exists() for s in strade):
        raise ErroreOfficina(NON_CI_SONO)
    _passo("Leggo le date dai messaggi")
    viste: dict[str, object] = {}
    forme: dict[str, float] = {}

    gia_visti: set[str] = set()
    uno_alla_volta = threading.Lock()

    def guarda(snap, dati: bytes, segno: str) -> None:
        with uno_alla_volta:
            if segno in gia_visti:
                return
            gia_visti.add(segno)
        nome = nome_dell_anteprima(archivio, segno)
        try:
            immagine = gia_presenti.come_si_vede(snap, InMemoria(dati))
        except Exception as guasto:                     # noqa: BLE001
            registro.avviso("snap.anteprima_non_fatta", **registro.dove_si_e_rotto(guasto))
            diario_snap.guasto(archivio, "anteprima", guasto)
            immagine = None
        if immagine is None:
            if "non si legge" not in snap.dubbi:
                snap.dubbi.append("non si legge")
            return
        forme[segno] = round(immagine.width / immagine.height, 4)
        viste[segno] = gia_presenti.piccola(immagine)
        if not archivio.c_e_miniatura(nome):
            archivio.scrivi_miniatura(nome, consegna.da_immagine(immagine)[0])

    def al_passo(fatti: int, tutti: int) -> None:
        _passo("Rimetto le scritte e guardo i video")
        lavoro.a_che_punto_a_pezzi(fatti * PARTE_DEGLI_SNAP, tutti * 100)

    partito = time.monotonic()
    try:
        piano = prepara.progetta(strade, al_passo, guarda, basta.is_set)
        diario_snap.segna(archivio, "snap trovati", {
            "zip o cartelle": len(strade), **piano.conti(), "video illeggibili": len(piano.guasti),
            "secondi": round(time.monotonic() - partito, 1)})
        diario_snap.segna(archivio, "file negli zip", piano.lettura)
        _passo("Guardo quali hai già in LocBox")
        partito = time.monotonic()
        dentro = gia_presenti.leggi(archivio, lambda fatti, tutti: lavoro.a_che_punto_a_pezzi(
            PARTE_DEGLI_SNAP * tutti + 9 * fatti, 100 * tutti),
            lambda errore: diario_snap.guasto(archivio, "miniatura di uno scatto che hai già", errore))
    except prepara.Fermato:
        registro.evento("snap.fermato")
        return False
    trovati = {}
    for uno in piano.snap:
        vista = viste.get(piano.impronte[id(uno.pezzi[0])])
        if vista is not None:
            lunga = sum(piano.visti[id(p)].durata for p in uno.pezzi if id(p) in piano.visti)
            suo = dentro.cerca(vista, lunga if uno.e_video else None, len(uno.pezzi))
            if suo is not None:
                trovati[id(uno)] = suo
    diario_snap.segna(archivio, "confronto con LocBox", {
        "scatti guardati": len(dentro.scatti), "di sicuro": sum(t.come == gia_presenti.SICURO for t in trovati.values()),
        "forse": sum(t.come == gia_presenti.FORSE for t in trovati.values()),
        "secondi": round(time.monotonic() - partito, 1)})
    with archivio.scrittura() as connessione:
        scelta.salva(connessione, piano, forme, gia_presenti.uno_a_uno(trovati))
    archivio.salva_stato(scelta.STATO, {**_export(archivio), "stato": "scelta", "ultimi": 0})
    registro.evento("snap.preparati", snap=len(piano.snap), copie=piano.copie,
                    guasti=len(piano.guasti), uniti=sum(len(s.pezzi) > 1 for s in piano.snap))
    confronto_snap.parti(archivio)
    return True


def nome_dell_anteprima(archivio, segno: str) -> str:
    return archivio.nome_miniatura(f"snap:{segno}", MISURA)


def anteprima(archivio, quale: int) -> bytes | None:
    from officina.immagini import consegna

    with archivio.lettura() as connessione:
        riga = connessione.execute("SELECT anteprima FROM snap WHERE id = ?", (quale,)).fetchone()
        voce = scelta.intero(connessione, quale)
    nome = nome_dell_anteprima(archivio, riga["anteprima"])
    dati = archivio.leggi_miniatura(nome)
    if dati is None:
        immagine = gia_presenti.come_si_vede(voce.snap, InMemoria(_byte(voce.snap.pezzi[0])))
        if immagine is None:
            return None
        dati = consegna.da_immagine(immagine)[0]
        archivio.scrivi_miniatura(nome, dati)
    return dati


def _byte(pezzo: esportazione.Pezzo) -> bytes:
    try:
        return pezzo.byte()
    except esportazione.ROTTO_NELLO_ZIP as guasto:
        raise ErroreOfficina(ROVINATO) from guasto
    except (OSError, KeyError) as guasto:
        raise ErroreOfficina(NON_CI_SONO) from guasto


def da_guardare(archivio, quale: int) -> tuple[bytes, str]:
    with archivio.lettura() as connessione:
        snap = scelta.intero(connessione, quale).snap
    if not snap.e_video:
        tipo = snap.pezzi[0].tipo.lstrip(".")
        return _byte(snap.pezzi[0]), f"image/{'jpeg' if tipo == 'jpg' else tipo}"
    if len(snap.pezzi) == 1:
        return _byte(snap.pezzi[0]), "video/mp4"
    chiave = quale, tuple((str(p.partenza), p.dentro) for p in snap.pezzi)
    with _serratura:
        pronto = _uniti.get(chiave)
    if pronto is None:
        sorgenti = [InMemoria(_byte(p)) for p in snap.pezzi]
        if not cuciture.si_attaccano(sorgenti):
            return sorgenti[0].apri().read(), "video/mp4"
        fuori = io.BytesIO()
        cuciture.attacca(sorgenti, fuori)
        pronto = fuori.getvalue()
        with _serratura:
            _uniti[chiave] = pronto
            while len(_uniti) > CAPIENZA:
                _uniti.pop(next(iter(_uniti)))
    return pronto, "video/mp4"


def a_pezzi(archivio, quale: int) -> list[int]:
    if lavoro.sta_lavorando:
        raise ErroreOfficina(STA_LAVORANDO)
    with archivio.lettura() as connessione:
        pezzi = scelta.i_suoi_pezzi(connessione, quale)
    impronte = [hashlib.blake2b(_byte(p), digest_size=16).hexdigest() for p in pezzi]
    with archivio.scrittura() as connessione:
        return scelta.a_pezzi(connessione, quale, impronte)


def controlla_che_si_uniscano(archivio, coppie: list[dict]) -> None:
    with archivio.lettura() as connessione:
        loro = [[*scelta.i_suoi_pezzi(connessione, prima), *scelta.i_suoi_pezzi(connessione, dopo)]
                for prima, dopo in scelta.unite_a_mano(connessione, coppie)]
    for pezzi in loro:
        if not cuciture.si_attaccano([InMemoria(_byte(p)) for p in pezzi]):
            raise ErroreOfficina(NON_SI_UNISCONO)


def lo_strato(archivio, quale: int, numero: int) -> tuple[bytes, str]:
    with archivio.lettura() as connessione:
        strati = scelta.intero(connessione, quale, con_la_scritta=True).snap.strati
    if numero not in strati:
        raise ErroreOfficina(scelta.NON_C_E)
    return _byte(strati[numero]), f"image/{strati[numero].tipo.lstrip('.')}"


def cambia_arrivo(archivio, dove: Path) -> None:
    if lavoro.sta_lavorando:
        raise ErroreOfficina(STA_LAVORANDO)
    archivio.salva_stato(scelta.STATO, {**_export(archivio), "arrivo": str(dove)})


def importa(archivio, sta_importando, fai_partire) -> None:
    from officina.importazione import scansione

    if lavoro.sta_lavorando:
        raise ErroreOfficina(STA_LAVORANDO)
    if sta_importando():
        raise ErroreOfficina(STA_GIA_IMPORTANDO)
    arrivo = dove_vanno(archivio)
    with archivio.lettura() as connessione:
        quali = scelta.da_importare(connessione)
        peso = sum(_peso_previsto(scelta.intero(connessione, q).snap) for q in quali)
    if not quali or arrivo is None:
        raise ErroreOfficina(NESSUNO)
    try:
        arrivo.mkdir(parents=True, exist_ok=True)
        spazio = scansione.controlla_spazio(peso, arrivo)
    except OSError as guasto:
        raise ErroreOfficina(f"Non riesco a scrivere in «{arrivo}». Scegli un'altra cartella."
                             ) from guasto
    if not spazio.basta:
        raise ErroreOfficina(f"Lo spazio sul disco non basta: {spazio.a_parole()}.")
    basta.clear()
    def salva() -> None:
        with diario_snap.lavoro(archivio, "salvare gli snap", basta.is_set):
            _importa(archivio, quali, arrivo, sta_importando, fai_partire)

    if not lavoro.parti(salva, "snap"):
        raise ErroreOfficina(STA_LAVORANDO)


def _del_disco(guasto: Exception) -> bool:
    return isinstance(guasto, MemoryError) or (
        isinstance(guasto, OSError) and guasto.errno is not None
        and type(guasto).__module__ == "builtins")


def _peso_previsto(snap) -> int:
    peso = sum(p.peso for p in snap.pezzi)
    return peso * (PIU_PESANTE_IL_VIDEO if snap.e_video else PIU_PESANTE_LA_FOTO) if snap.strati else peso


def _importa(archivio, quali: list[int], arrivo: Path, sta_importando, fai_partire) -> None:
    lavoro.numeri["cosa_fa"] = "importa"
    _passo("Scrivo gli snap che hai tenuto")
    a_parte = arrivo / LAVORO_A_PARTE
    fatti: dict[int, Path] = {}
    tornati = 0
    with archivio.lettura() as connessione:
        presi = scelta.nomi_presi(connessione)
    presi |= {p.stem for p in arrivo.iterdir()}
    for n, quale in enumerate(quali, 1):
        if basta.is_set():
            return
        with archivio.lettura() as connessione:
            voce = scelta.intero(connessione, quale)
        if voce.nome and (arrivo / voce.nome).is_file():
            fatti[quale] = arrivo / voce.nome
        else:
            nome = prepara.nome_di(voce.snap, presi)
            try:
                esito = prepara.prepara(voce.snap, arrivo / nome, a_parte)
            except Exception as guasto:
                if not voce.snap.pezzi[0].partenza.exists():
                    raise ErroreOfficina(NON_CI_SONO) from guasto
                if _del_disco(guasto):
                    raise
                diario_snap.guasto(archivio, "snap non salvato", guasto)
                esito = {"fatto": False, "perche": "guasto"}
            with archivio.scrittura() as connessione:
                if esito["fatto"]:
                    scelta.segna_il_nome(connessione, quale, nome)
                    fatti[quale] = arrivo / nome
                else:
                    scelta.rimetti_in_dubbio(connessione, quale, esito["perche"])
                    tornati += 1
                    diario_snap.guasto(archivio, "snap tornato in dubbio", esito["perche"])
        lavoro.a_che_punto_a_pezzi(n, len(quali))
    if a_parte.is_dir() and not any(a_parte.iterdir()):
        a_parte.rmdir()
    while sta_importando():
        _passo("Aspetto che finisca l'altra importazione")
        if basta.wait(1.0):
            return
    if fatti:
        fai_partire(arrivo, set(fatti.values()))
    with archivio.scrittura() as connessione:
        scelta.segna_importati(connessione, list(fatti))
        date = scelta.rimetti_le_date(connessione)
    archivio.salva_stato(scelta.STATO, {**_export(archivio), "ultimi": len(fatti),
                                        "tornati": tornati})
    diario_snap.segna(archivio, "snap salvati", {
        "chiesti": len(quali), "scritti": len(fatti), "tornati in dubbio": tornati, "date corrette": date})
    registro.evento("snap.importati", fatti=len(fatti), tornati=tornati, date=date)


def dettagli(archivio) -> str:
    export, dove = _export(archivio), dove_vanno(archivio)
    strade = [Path(s) for s in export.get("strade") or []]
    lavora = "sì" if lavoro.sta_lavorando else "no"
    salvati = "c'è" if dove and dove.is_dir() else "non ancora creata"
    return diario_snap.dettagli(archivio, [
        (f"stato: {export.get('stato') or 'niente'} · sta lavorando: {lavora} "
         f"· a che punto: {lavoro.numeri.get('percento', 0)}% · passo: {lavoro.numeri.get('passo', 'nessuno')}"),
        (f"zip ancora al loro posto: {sum(s.exists() for s in strade)} di {len(strade)} "
         f"· cartella dove si salvano: {salvati}")])


def ferma(entro: float = 0.0) -> None:
    basta.set()
    confronto_snap.basta.set()
    scadenza = time.monotonic() + entro
    while lavoro.sta_lavorando and time.monotonic() < scadenza:
        time.sleep(0.05)
