@goto inizio
r"""
:inizio
@echo off
title Controllo degli snap
set "TROVATO="
for /d %%d in ("%LOCALAPPDATA%\Programs\*") do if exist "%%d\app\officina\" if exist "%%d\python\python.exe" set "TROVATO=%%d\python\python.exe"
if not defined TROVATO for /d %%d in ("%ProgramFiles%\*") do if exist "%%d\app\officina\" if exist "%%d\python\python.exe" set "TROVATO=%%d\python\python.exe"
if not defined TROVATO goto manca
"%TROVATO%" -I -x "%~f0"
pause
exit /b
:manca
echo Non trovo LocBox su questo computer.
pause
exit /b
"""
import json
import os
import re
import struct
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

CARTELLE = {"chat_media", "memories", "json", "html", "shared_story", "bitmoji", "my_ai"}
ELENCHI = ("chat_history.json", "snap_history.json", "memories_history.json")
CAMPI = {"From", "Media Type", "Created", "Content", "Conversation Title", "IsSender",
         "Created(microseconds)", "IsSaved", "Media IDs", "Type", "Date", "Location",
         "Download Link", "Media Download Url"}
VIDEO = {"mp4", "mov", "m4v"}
PIENO, FRA_DUE = 9.3, 12
NOTI = ("media~", "overlay~", "thumbnail~", "metadata~", "b~")


def forma(nome):
    gambo, _, tipo = nome.rpartition(".")
    tipo = tipo.lower() if gambo and re.fullmatch(r"[A-Za-z0-9]{1,5}", tipo) else "altro"
    gambo = gambo or nome
    pezzi = []
    data = re.match(r"\d{4}-\d{2}-\d{2}[_ -]?", gambo)
    if data:
        pezzi.append("DATA_")
        gambo = gambo[data.end():]
    ruolo = ""
    while True:
        noto = next((n for n in NOTI if gambo.startswith(n)), None)
        if noto is None:
            break
        pezzi.append(noto)
        ruolo = ruolo or noto[:-1]
        gambo = gambo[len(noto):]
    coda = ""
    for fine in ("-main", "-overlay"):
        if gambo.endswith(fine):
            coda, gambo, ruolo = fine, gambo[:-len(fine)], fine[1:]
    doppio = re.search(r"([ _]\(?\d{1,3}\)?)$", gambo)
    if doppio:
        coda, gambo = "(copia)" + coda, gambo[:doppio.start()]
    if not gambo:
        pezzi.append("vuoto")
    elif re.fullmatch(r"[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}", gambo):
        pezzi.append("UUID")
    elif re.fullmatch(r"[0-9a-fA-F]{32}", gambo):
        pezzi.append("ESA32")
    elif re.fullmatch(r"[A-Za-z0-9_=+-]{20,}", gambo):
        pezzi.append("CODICE")
    else:
        pezzi.append("ALTRO")
    return "".join(pezzi) + coda, tipo, ruolo or "senza"


def cartella_di(pezzi):
    return next((p.lower() for p in pezzi if p.lower() in CARTELLE), "altra")


class File:
    def __init__(self, pezzi, quando, peso, apri):
        self.nome, self.quando, self.peso, self.apri = pezzi[-1], quando, peso, apri
        self.cartella = cartella_di(pezzi[:-1])
        self.forma, self.tipo, self.ruolo = forma(self.nome)
        gambo = self.nome.rpartition(".")[0]
        self.numero = re.sub(r"^\d{4}-\d{2}-\d{2}_", "", gambo)
        self.durata = None


def ora_dello_zip(info):
    extra, posto = info.extra, 0
    while posto + 4 <= len(extra):
        quale, lungo = struct.unpack_from("<HH", extra, posto)
        if quale == 0x5455 and lungo >= 5 and extra[posto + 4] & 1:
            return struct.unpack_from("<i", extra, posto + 5)[0], True
        posto += 4 + lungo
    try:
        return int(datetime(*info.date_time, tzinfo=timezone.utc).timestamp()), False
    except ValueError:
        return 0, False


def dalla_cartella(radice):
    fuori = []
    for dove, _, nomi in os.walk(radice):
        for nome in nomi:
            strada = Path(dove) / nome
            if nome.lower().endswith(".zip"):
                continue
            try:
                stato = strada.stat()
            except OSError:
                continue
            pezzi = (Path(radice).name, *strada.relative_to(radice).parts)
            fuori.append(File(pezzi, int(stato.st_mtime // 1), stato.st_size,
                              lambda s=strada: open(s, "rb")))
    return fuori


def dallo_zip(strada, righe):
    fuori, nomi, precise = [], Counter(), 0
    chiuso = zipfile.ZipFile(strada)
    for info in chiuso.infolist():
        if info.is_dir():
            continue
        quando, precisa = ora_dello_zip(info)
        precise += precisa
        nomi[info.filename] += 1
        fuori.append(File(tuple(info.filename.split("/")), quando, info.file_size,
                          lambda i=info: chiuso.open(i)))
    ripetuti = [n for n in nomi.values() if n > 1]
    righe.append(f"  file {len(fuori)} · con ora esatta UTC {precise} · nomi ripetuti "
                 f"{len(ripetuti)} (copie in tutto {sum(ripetuti)})")
    return fuori


def durata(file):
    try:
        with file.apri() as f:
            fine = file.peso
            posto = 0
            while posto + 8 <= fine:
                f.seek(posto)
                testa = f.read(16)
                if len(testa) < 8:
                    return None
                lungo, nome = struct.unpack(">I4s", testa[:8])
                corpo = 8
                if lungo == 1 and len(testa) == 16:
                    lungo, corpo = struct.unpack(">Q", testa[8:])[0], 16
                elif lungo == 0:
                    lungo = fine - posto
                if lungo < corpo:
                    return None
                if nome == b"moov":
                    fine, posto = posto + lungo, posto + corpo
                    continue
                if nome == b"mvhd":
                    f.seek(posto + corpo)
                    dati = f.read(32)
                    if dati[0] == 1:
                        scala, quanto = struct.unpack(">IQ", dati[20:32])
                    else:
                        scala, quanto = struct.unpack(">II", dati[12:20])
                    return quanto / scala if scala else None
                posto += lungo
    except Exception:
        return None
    return None


def leggi(file):
    with file.apri() as f:
        return json.loads(f.read().decode("utf-8-sig", "replace"))


def i_messaggi(dati):
    if not isinstance(dati, dict):
        return
    for numero, voci in enumerate(dati.values()):
        for voce in voci if isinstance(voci, list) else ():
            if isinstance(voce, dict):
                yield numero, voce


def istante(voce):
    try:
        return int(voce["Created(microseconds)"]) // 1000
    except (KeyError, TypeError, ValueError):
        pass
    try:
        quando = datetime.strptime(str(voce.get("Created") or voce.get("Date")),
                                   "%Y-%m-%d %H:%M:%S UTC")
        return int(quando.replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None


def conta(conto, quanti=40):
    return " · ".join(f"{k} {n}" for k, n in conto.most_common(quanti)) or "niente"


def elenchi(tutti, righe):
    messaggi, di_chi = defaultdict(list), {}
    for nome in ELENCHI:
        trovati = [f for f in tutti if f.nome.lower() == nome]
        if not trovati:
            righe.append(f"  {nome}: non c'è")
            continue
        try:
            dati = leggi(trovati[0])
        except ValueError:
            righe.append(f"  {nome}: non si legge")
            continue
        quanti, tipi, campi, ignoti, con_id, senza_ora = 0, Counter(), Counter(), 0, 0, 0
        chat = set()
        for numero, voce in i_messaggi(dati):
            quanti += 1
            chat.add(numero)
            for campo in voce:
                if campo in CAMPI:
                    campi[campo] += 1
                else:
                    ignoti += 1
            tipo = str(voce.get("Media Type", ""))
            tipi[tipo if re.fullmatch(r"[A-Za-z_]{1,24}", tipo) else "altro"] += 1
            quando = istante(voce)
            if quando is None:
                senza_ora += 1
            elif tipo.upper() != "TEXT":
                messaggi[quando].append((nome, numero))
            codici = [c.strip() for c in str(voce.get("Media IDs") or "").split("|") if c.strip()]
            con_id += bool(codici)
            for codice in codici:
                di_chi[codice] = (quando, numero, len(codici))
        righe.append(f"  {nome}: gruppi {len(chat)} · voci {quanti} · con Media IDs {con_id} "
                     f"· senza ora {senza_ora} · campi sconosciuti {ignoti}")
        righe.append(f"    tipi: {conta(tipi)}")
        righe.append(f"    campi: {conta(campi)}")
    return messaggi, di_chi


def aggancio(chat, messaggi, di_chi, righe):
    nomi = {f.numero for f in chat}
    presi = sum(c in nomi for c in di_chi)
    righe.append(f"  Media IDs {len(di_chi)} · con il loro file {presi}")
    righe.append(f"  file chat {len(chat)} · trovati per codice {sum(f.numero in di_chi for f in chat)}")
    stessa_ora = Counter()
    for f in chat:
        per_codice = di_chi.get(f.numero)
        if per_codice and per_codice[0] is not None:
            scarto = f.quando - per_codice[0]
            vicino = round(scarto / 3600)
            stessa_ora[f"{vicino:+d} ore" if abs(scarto - vicino * 3600) <= 2 and abs(vicino) < 15
                       else "altro"] += 1
    righe.append(f"  ora del file contro ora del messaggio, per codice: {conta(stessa_ora)}")
    senza = [f for f in chat if f.numero not in di_chi]
    migliori = {ore: sum(any(f.quando - ore * 3600 + p in messaggi for p in (0, 1, -1))
                         for f in senza) for ore in range(-3, 4)}
    righe.append(f"  file senza codice {len(senza)} · con un messaggio nello stesso secondo, "
                 "secondo il fuso: " + " · ".join(f"{o:+d} ore {n}" for o, n in migliori.items()))


def insieme(chat, righe):
    al_secondo = defaultdict(list)
    for f in chat:
        al_secondo[f.quando].append(f)
    firme = Counter()
    for gruppo in al_secondo.values():
        conto = Counter(f"{f.ruolo}.{f.tipo}" for f in gruppo)
        firme[" + ".join(f"{k}x{n}" if n > 1 else k for k, n in sorted(conto.items()))
              if len(conto) < 7 else "misto"] += 1
    for firma, n in firme.most_common(18):
        righe.append(f"    {n} volte: {firma}")


def i_video(video, di_chi, righe):
    for n, f in enumerate(video, 1):
        f.durata = durata(f)
        if n % 200 == 0:
            print(f"  video letti {n} di {len(video)}", flush=True)
    fasce = Counter()
    for f in video:
        d = f.durata
        fasce["non si legge" if d is None else "sotto 9,3 s" if d < PIENO else "9,3-10,5 s"
              if d <= 10.5 else "10,5-12 s" if d <= 12 else "oltre 12 s"] += 1
    righe.append(f"  video {len(video)} · durate: {conta(fasce)}")
    pieni_insieme = Counter(Counter(f.quando for f in video if (f.durata or 0) >= PIENO).values())
    righe.append("  video pieni nello stesso secondo: " + (" · ".join(
        f"{k} insieme {n}" for k, n in sorted(pieni_insieme.items())) or "niente"))
    per_chat = defaultdict(dict)
    for f in video:
        if f.durata is None:
            continue
        dove = per_chat[di_chi[f.numero][1] if f.numero in di_chi else None]
        prima = dove.get(f.quando)
        if prima is None or f.durata > prima.durata:
            dove[f.quando] = f
    lunghe, scarti = Counter(), Counter()
    for dove in per_chat.values():
        fila = [dove[q] for q in sorted(dove)]
        quanti = 0
        for n, f in enumerate(fila):
            quanti += 1
            dopo = fila[n + 1] if n + 1 < len(fila) else None
            scarto = dopo.quando - f.quando if dopo else None
            if f.durata >= PIENO and scarto is not None and scarto <= FRA_DUE:
                scarti[scarto] += 1
                continue
            lunghe[quanti] += 1
            quanti = 0
    righe.append("  file di pezzi uno dietro l'altro: " + " · ".join(
        f"{k} pezzi {n}" for k, n in sorted(lunghe.items())))
    righe.append("  secondi fra un pezzo e il dopo: " + (" · ".join(
        f"{k} s {n}" for k, n in sorted(scarti.items())) or "niente"))


def le_forme(tutti, righe):
    conto, pesi = Counter(), Counter()
    for f in tutti:
        chiave = f"{f.cartella} / {f.forma}.{f.tipo}"
        conto[chiave] += 1
        pesi[chiave] += f.peso
    for chiave, n in conto.most_common(45):
        righe.append(f"    {n} · {pesi[chiave] / 1e6:.0f} MB · {chiave}")
    if len(conto) > 45:
        righe.append(f"    altre forme {len(conto) - 45}")


def controlla(strade):
    righe = ["controllo degli snap · versione 1"]
    zip_, sciolti = [], []
    for strada in map(Path, strade):
        if strada.is_dir():
            sciolti += dalla_cartella(strada)
            zip_ += sorted(strada.glob("*.zip"))
        elif strada.suffix.lower() == ".zip" and strada.is_file():
            zip_.append(strada)
    chiusi = []
    for n, strada in enumerate(dict.fromkeys(s.resolve() for s in zip_), 1):
        righe.append(f"zip {n}")
        try:
            chiusi += dallo_zip(strada, righe)
        except (OSError, zipfile.BadZipFile):
            righe.append("  non si legge")
    for nome, tutti in (("cartella estratta", sciolti), ("dentro gli zip", chiusi)):
        righe.append(f"{nome}: file {len(tutti)} · {sum(f.peso for f in tutti) / 1e6:.0f} MB")
        if not tutti:
            continue
        print(f"Guardo: {nome}", flush=True)
        le_forme(tutti, righe)
        messaggi, di_chi = elenchi(tutti, righe)
        chat = [f for f in tutti if f.cartella == "chat_media"]
        righe.append("  nello stesso secondo, chat:")
        insieme(chat, righe)
        aggancio(chat, messaggi, di_chi, righe)
        if tutti is sciolti or not sciolti:
            for dove in ("chat_media", "memories"):
                video = [f for f in tutti if f.cartella == dove and f.tipo in VIDEO]
                if video:
                    righe.append(f"  {dove}:")
                    i_video(video, di_chi, righe)
    return "\n".join(righe)


def chiedi():
    print("Trascina in questa finestra la cartella estratta e premi Invio.")
    testo = input("> ").strip()
    strade = [testo.strip('"')]
    print("Ora trascina il primo zip e premi Invio (solo Invio per saltare).")
    while True:
        testo = input("> ").strip().strip('"')
        if not testo:
            return strade
        strade.append(testo)
        print("Un altro zip, oppure solo Invio per cominciare.")


def principale():
    for flusso in (sys.stdout, sys.stderr):
        flusso.reconfigure(errors="replace")
    strade = [s for s in sys.argv[1:] if s] or chiedi()
    if not any(Path(s).exists() for s in strade):
        print("Non trovo la cartella o gli zip.")
        return
    print("Sto guardando, può volerci qualche minuto. Non cambio niente.", flush=True)
    try:
        testo = controlla(strade)
    except Exception as errore:
        giro = errore.__traceback__
        while giro.tb_next:
            giro = giro.tb_next
        testo = f"controllo degli snap · guasto {type(errore).__name__} riga {giro.tb_lineno}"
    print("\n" + testo + "\n")
    if os.name == "nt":
        try:
            subprocess.run("clip", input=testo.encode("utf-16"), check=True, shell=True)
            print("Copiato: incollalo nella chat con Ctrl V.")
        except (OSError, subprocess.SubprocessError):
            print("Non riesco a copiarlo: selezionalo con il mouse e premi Invio.")


if __name__ == "__main__":
    principale()
