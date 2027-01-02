from __future__ import annotations

import json
import os
import re
import shutil
import struct
import zipfile
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from officina.errori import ErroreOfficina

CHAT, RICORDI = "chat_media", "memories"
ELENCHI = ("chat_history.json", "snap_history.json")
ELENCO_DEI_RICORDI = "memories_history.json"
VIDEO = {".mp4", ".mov", ".m4v"}
FOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"}
STRATI = {".png", ".webp"}
GIORNO = re.compile(r"^(\d{4}-\d{2}-\d{2})_")
RUOLI = ("media", "overlay", "thumbnail", "metadata")
ORA_ESATTA = 0x5455
MANCA_UNO_ZIP = ("Manca uno degli zip: quello con i messaggi, che dice le date. Mettili tutti "
                 "nella stessa cartella e scegli quella.")
DATE_PERSE = ("I file di questa cartella hanno perso le date di Snapchat, forse quando sono stati "
              "copiati. Scegli gli zip originali: lì le date sono giuste.")
DATE_SBAGLIATE_AL_MASSIMO = 0.02
UN_GIORNO = 86_400
ROTTO_NELLO_ZIP = (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError)
NON_E_UN_EXPORT = ("Qui non trovo gli snap. Scegli la cartella estratta, o gli zip, che Snapchat "
                   "ti ha dato con «I miei dati».")


@dataclass(eq=False)
class Pezzo:
    nome: str
    dove: str
    quando: int
    peso: int
    partenza: Path
    dentro: str | None = None
    ruolo: str = "snap"
    codice: str = ""
    mio: bool | None = None

    @property
    def tipo(self) -> str:
        return PurePosixPath(self.nome).suffix.lower()

    @property
    def e_video(self) -> bool:
        return self.tipo in VIDEO

    def porta(self, arrivo: Path) -> Path:
        arrivo.parent.mkdir(parents=True, exist_ok=True)
        if self.dentro is None:
            shutil.copyfile(self.partenza, arrivo)
            return arrivo
        with zipfile.ZipFile(self.partenza) as chiuso, chiuso.open(self.dentro) as da, \
                open(arrivo, "wb") as a:
            shutil.copyfileobj(da, a, 1 << 20)
        return arrivo

    def byte(self, aperti: dict[Path, zipfile.ZipFile] | None = None) -> bytes:
        if self.dentro is None:
            return self.partenza.read_bytes()
        if aperti is not None:
            if self.partenza not in aperti:
                aperti[self.partenza] = zipfile.ZipFile(self.partenza)
            return aperti[self.partenza].read(self.dentro)
        with zipfile.ZipFile(self.partenza) as chiuso:
            return chiuso.read(self.dentro)


@dataclass
class Snap:
    pezzi: list[Pezzo]
    strati: dict[int, Pezzo] = field(default_factory=dict)
    dubbi: list[str] = field(default_factory=list)
    forse_segue: list[Snap] = field(default_factory=list, repr=False, compare=False)

    @property
    def quando(self) -> int:
        return min(p.quando for p in self.pezzi)

    @property
    def e_video(self) -> bool:
        return self.pezzi[0].e_video

    @property
    def mio(self) -> bool | None:
        detti = {p.mio for p in self.pezzi} - {None}
        return detti.pop() if len(detti) == 1 else None


def _ora_nello_zip(info: zipfile.ZipInfo) -> int:
    dati, posto = info.extra, 0
    while posto + 4 <= len(dati):
        quale, lungo = struct.unpack_from("<HH", dati, posto)
        if quale == ORA_ESATTA and lungo >= 5 and posto + 9 <= len(dati) and dati[posto + 4] & 1:
            return struct.unpack_from("<i", dati, posto + 5)[0]
        posto += 4 + lungo
    try:
        return int(datetime(*info.date_time, tzinfo=timezone.utc).timestamp())
    except ValueError:
        return 0


def _che_ruolo(nome: str, dove: str) -> tuple[str, str]:
    gambo = GIORNO.sub("", PurePosixPath(nome).stem)
    if dove == RICORDI:
        for fine, ruolo in (("-main", "snap"), ("-overlay", "overlay")):
            if gambo.endswith(fine):
                return ruolo, gambo[:-len(fine)]
        return "altro", gambo
    for ruolo in RUOLI:
        if gambo.startswith(f"{ruolo}~"):
            return ("snap" if ruolo == "media" else ruolo), gambo
    return "snap", gambo


def _dalla_cartella(radice: Path) -> tuple[list[Pezzo], dict[str, bytes]]:
    pezzi, elenchi = [], {}
    for qui, _, nomi in os.walk(radice):
        dove = Path(qui).name
        for nome in nomi:
            strada = Path(qui) / nome
            if nome in (*ELENCHI, ELENCO_DEI_RICORDI):
                elenchi[nome] = strada.read_bytes()
            elif dove in (CHAT, RICORDI) and strada.is_file():
                stato = strada.stat()
                pezzi.append(Pezzo(nome, dove, int(stato.st_mtime), stato.st_size, strada))
    return pezzi, elenchi


def _dallo_zip(strada: Path) -> tuple[list[Pezzo], dict[str, bytes]]:
    pezzi, elenchi = [], {}
    with zipfile.ZipFile(strada) as chiuso:
        for info in chiuso.infolist():
            posto = PurePosixPath(info.filename)
            if info.is_dir():
                continue
            if posto.name in (*ELENCHI, ELENCO_DEI_RICORDI):
                elenchi[posto.name] = chiuso.read(info)
            elif posto.parent.name in (CHAT, RICORDI):
                pezzi.append(Pezzo(posto.name, posto.parent.name, _ora_nello_zip(info),
                                   info.file_size, strada, info.filename))
    return pezzi, elenchi


def _secondo(voce: dict) -> int | None:
    try:
        return int(voce["Created(microseconds)"]) // 1000
    except (KeyError, TypeError, ValueError):
        pass
    try:
        detto = datetime.strptime(str(voce.get("Created")).replace(" UTC", " +0000"),
                                  "%Y-%m-%d %H:%M:%S %z")
    except ValueError:
        return None
    return int(detto.timestamp())


def _messaggi(elenchi: dict[str, bytes]) -> tuple[dict[str, tuple], dict[int, set]]:
    per_codice: dict[str, tuple] = {}
    al_secondo: dict[int, set] = defaultdict(set)
    for nome in ELENCHI:
        if nome not in elenchi:
            continue
        try:
            dati = json.loads(elenchi[nome].decode("utf-8-sig", "replace"))
        except ValueError:
            continue
        for voci in dati.values() if isinstance(dati, dict) else ():
            for voce in voci if isinstance(voci, list) else ():
                quando = _secondo(voce) if isinstance(voce, dict) else None
                if quando is None:
                    continue
                mio = bool(voce.get("IsSender"))
                if str(voce.get("Media Type", "")).upper() in ("MEDIA", "IMAGE", "VIDEO"):
                    al_secondo[quando].add(mio)
                for codice in str(voce.get("Media IDs") or "").split("|"):
                    chiave = codice.strip()
                    if chiave and (chiave not in per_codice or quando < per_codice[chiave][0]):
                        per_codice[chiave] = quando, mio
    return per_codice, al_secondo


def _dentro_c_e_un_export(strada: Path) -> bool:
    try:
        with zipfile.ZipFile(strada) as chiuso:
            return any(PurePosixPath(n).parent.name in (CHAT, RICORDI)
                       or PurePosixPath(n).name in ELENCHI for n in chiuso.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def riconosci(strada: Path) -> list[Path]:
    if strada.is_file():
        return [strada] if strada.suffix.lower() == ".zip" and _dentro_c_e_un_export(strada) else []
    try:
        qui = sorted(strada.iterdir())
    except OSError:
        return []
    chiusi = [p for p in qui if p.suffix.lower() == ".zip" and p.is_file()
              and _dentro_c_e_un_export(p)]
    if chiusi:
        return chiusi
    if strada.name in (CHAT, RICORDI) and (strada.parent / "json").is_dir():
        return [strada.parent]
    for radice in (strada, *(p for p in qui if p.is_dir())):
        if (radice / CHAT).is_dir() and (radice / "json").is_dir():
            return [radice]
    return []


def _le_date_tornano(pezzi: list[Pezzo], al_secondo: dict[int, set]) -> int:
    sbagliate = []
    for pezzo in pezzi:
        detto = GIORNO.match(pezzo.nome)
        if detto is None or pezzo.dove == CHAT and pezzo.quando in al_secondo:
            continue
        giorno = datetime.strptime(detto.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        inizio = int(giorno.timestamp())
        if not inizio - UN_GIORNO <= pezzo.quando < inizio + 2 * UN_GIORNO:
            sbagliate.append((pezzo, inizio + UN_GIORNO // 2))
    nelle_chat = sum(p.dove == CHAT for p in pezzi)
    if sum(p.dove == CHAT for p, _ in sbagliate) > max(1, nelle_chat * DATE_SBAGLIATE_AL_MASSIMO):
        raise ErroreOfficina(DATE_PERSE)
    for pezzo, mezzogiorno in sbagliate:
        pezzo.quando = mezzogiorno
    return len(sbagliate)


def leggi(strade: list[Path], conti: dict[str, int] | None = None) -> list[Pezzo]:
    pezzi: list[Pezzo] = []
    elenchi: dict[str, bytes] = {}
    for strada in strade:
        try:
            nuovi, detti = (_dalla_cartella if strada.is_dir() else _dallo_zip)(strada)
        except (OSError, zipfile.BadZipFile) as guasto:
            raise ErroreOfficina(NON_E_UN_EXPORT) from guasto
        pezzi += nuovi
        for nome, dati in detti.items():
            if len(dati) > len(elenchi.get(nome, b"")):
                elenchi[nome] = dati
    unici = {(p.dove, p.nome, p.quando, p.peso): p for p in reversed(pezzi)}
    buoni = [p for p in unici.values() if p.peso and p.tipo in VIDEO | FOTO]
    letti, pezzi = len(pezzi), buoni
    vuoti = sum(not p.peso for p in unici.values())
    if not pezzi:
        raise ErroreOfficina(NON_E_UN_EXPORT)
    if not any(nome in elenchi for nome in ELENCHI):
        raise ErroreOfficina(MANCA_UNO_ZIP)
    per_codice, al_secondo = _messaggi(elenchi)
    a_mezzogiorno = _le_date_tornano(pezzi, al_secondo)
    for pezzo in pezzi:
        pezzo.ruolo, pezzo.codice = _che_ruolo(pezzo.nome, pezzo.dove)
        if pezzo.dove == RICORDI:
            pezzo.mio = True
        elif pezzo.codice in per_codice:
            pezzo.quando, pezzo.mio = per_codice[pezzo.codice]
        elif len(al_secondo.get(pezzo.quando, ())) == 1:
            pezzo.mio = next(iter(al_secondo[pezzo.quando]))
    if conti is not None:
        ruoli = Counter(p.ruolo for p in pezzi)
        conti.update({
            "file": letti, "ripetuti": letti - len(unici), "vuoti": vuoti,
            "di un tipo sconosciuto": len(unici) - len(pezzi) - vuoti,
            "elenchi dei messaggi": sum(nome in elenchi for nome in ELENCHI),
            "messaggi letti": len(al_secondo), "data dal codice": sum(
                p.dove == CHAT and p.codice in per_codice for p in pezzi),
            "data dal giorno, a mezzogiorno": a_mezzogiorno,
            "non si sa di chi": sum(p.mio is None for p in pezzi if p.ruolo == "snap"),
            **{f"ruolo {r}": q for r, q in sorted(ruoli.items())}})
    return sorted(pezzi, key=lambda p: (p.quando, p.nome))


def _si_legge(pezzo: Pezzo) -> bool:
    try:
        pezzo.byte()
    except ROTTO_NELLO_ZIP:
        return False
    return True


def metti_gli_strati(pezzi: list[Pezzo]) -> tuple[list[Snap], list[Pezzo]]:
    snap = [Snap([p]) for p in pezzi if p.ruolo == "snap"]
    strati = [p for p in pezzi if p.ruolo == "overlay" and p.tipo in STRATI]
    soli = [p for p in strati if not _si_legge(p)]
    rotti = {id(p) for p in soli}
    senza = {(p.dove, p.codice if p.dove == RICORDI else p.quando) for p in soli}
    strati = [p for p in strati if id(p) not in rotti]
    ricordi = {s.pezzi[0].codice: s for s in snap if s.pezzi[0].dove == RICORDI}
    al_secondo: dict[int, list[Snap]] = defaultdict(list)
    for uno in snap:
        if uno.pezzi[0].dove == CHAT and uno.pezzi[0].nome.find("media~") >= 0:
            al_secondo[uno.quando].append(uno)
    nelle_chat: dict[int, list[Pezzo]] = defaultdict(list)
    for strato in strati:
        if strato.dove == RICORDI:
            suo = ricordi.get(strato.codice)
            if suo is None:
                soli.append(strato)
            else:
                suo.strati[0] = strato
        else:
            nelle_chat[strato.quando].append(strato)
    for quando, loro in nelle_chat.items():
        suoi = al_secondo.get(quando, [])
        uguali = len({p.byte() for p in loro}) == 1
        if not suoi or len(loro) > len(suoi) or len(loro) < len(suoi) and not uguali:
            soli += loro
            for uno in suoi:
                uno.dubbi.append("scritta")
            continue
        for n, uno in enumerate(suoi):
            uno.strati[0] = loro[min(n, len(loro) - 1)]
            if len(suoi) > 1 and (not uguali or len(loro) != len(suoi)):
                uno.dubbi.append("scritta")
    for uno in snap:
        primo = uno.pezzi[0]
        if not uno.strati and "scritta" not in uno.dubbi and (
                primo.dove == RICORDI or "media~" in primo.nome) and (
                primo.dove, primo.codice if primo.dove == RICORDI else primo.quando) in senza:
            uno.dubbi.append("scritta")
    return snap, soli
