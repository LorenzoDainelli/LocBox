from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
WEB = RADICE / "officina" / "web"
JS = WEB / "statici" / "js"
PAGINE = WEB / "templates"
STRADA = re.compile(r"[\"'`(=](/(?!statici|/)[a-z{][^\"'`\s>)]*)")
IMPORTATI = re.compile(r"(?:from|import)\s*\(?\s*[\"'](/statici/js/[^\"']+)[\"']")
CARICATI = re.compile(r"/statici/js/[\w/]+\.js")
INCLUSI = re.compile(r"{%-?\s*(?:include|extends|from)\s+\"([^\"]+)\"")


BUCHI = re.compile(r"\$\{(?:[^{}]|\{[^{}]*\})*\}|\{\{.*?\}\}", re.DOTALL)
CUCITURE = re.compile(r"[\"'`]\s*\+\s*[\w.()\[\]]+\s*(?:\+\s*[\"'`]|(?=[;,)\s]))")


COSTANTI = re.compile(r"(?:const|let)\s+(\w+)\s*=\s*([^;]*?[\"'`]/[a-z][^;]*);")
PEZZI = re.compile(r"[\"'`](/[a-z][\w/-]*)[\"'`]")


def senza_buchi(testo: str) -> str:
    basi = {nome: PEZZI.findall(valore) for nome, valore in COSTANTI.findall(testo)}

    def riempi(trovato) -> str:
        nomi, resto = basi.get(trovato[1], []), trovato[2]
        return " ".join(f"`{nome}{resto}`" for nome in nomi) or trovato[0]

    testo = re.sub(r"`\$\{(\w+)\}([^`]*)`", riempi, testo)
    return CUCITURE.sub("{}", BUCHI.sub("{}", testo))


def in_forma(strada: str) -> str:
    return strada.split("?")[0].split("#")[0].rstrip("/") or "/"


def forma_della_strada(strada: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", strada).rstrip("/") or "/"


def _con_gli_inclusi(nome: str, visti: set[str]) -> str:
    if nome in visti or (nome == "base.html" and visti) or not (PAGINE / nome).is_file():
        return ""
    visti.add(nome)
    testo = (PAGINE / nome).read_text(encoding="utf-8")
    return testo + "".join(_con_gli_inclusi(altro, visti) for altro in INCLUSI.findall(testo))


def _con_gli_importati(indirizzo: str, visti: set[str]) -> str:
    file = JS / indirizzo.removeprefix("/statici/js/")
    if indirizzo in visti or not file.is_file() or "terzi" in file.parts:
        return ""
    visti.add(indirizzo)
    testo = file.read_text(encoding="utf-8")
    return testo + "".join(_con_gli_importati(altro, visti) for altro in IMPORTATI.findall(testo))


def _una_pagina(nome: str, per_forma) -> dict:
    schede: set[str] = set()
    testo = _con_gli_inclusi(nome, schede)
    script: set[str] = set()
    codice = "".join(_con_gli_importati(uno, script) for uno in CARICATI.findall(testo))
    chieste = {in_forma(una) for una in STRADA.findall(senza_buchi(testo + codice))}
    trovate = [una for forma, strade in per_forma.items()
               if any(_combacia(chiesta, forma) for chiesta in chieste) for una in strade]
    return {"schede": sorted(schede), "script": sorted(uno.split("/js/")[1] for uno in script),
            "strade": sorted({(metodo, una.path) for una in trovate
                              for metodo in una.methods - {"HEAD"}}, key=lambda c: c[::-1])}


def _combacia(chiesta: str, forma: str) -> bool:
    if chiesta == forma:
        return True
    di_chi_chiede, della_strada = chiesta.split("/"), forma.split("/")
    return (len(di_chi_chiede) == len(della_strada) and "{}" in chiesta
            and any(uno and uno != "{}" for uno in di_chi_chiede)
            and all(uno == altro or "{}" in (uno, altro)
                    for uno, altro in zip(di_chi_chiede, della_strada, strict=True))
            and all(altro != "{}" or "{}" in uno or uno.isdecimal()
                    for uno, altro in zip(di_chi_chiede, della_strada, strict=True)))


def pagine(tutte) -> dict[str, dict]:
    import inspect

    per_forma = defaultdict(list)
    for strada in tutte:
        per_forma[forma_della_strada(strada.path)].append(strada)
    fuori: dict[str, dict] = {}
    for strada in tutte:
        if "GET" not in strada.methods:
            continue
        for nome in re.findall(r"\"([\w/]+\.html)\"", inspect.getsource(strada.endpoint)):
            fuori[f"{strada.path} · {nome}"] = _una_pagina(nome, per_forma)
    fuori["ogni pagina · base.html"] = _una_pagina("base.html", per_forma)
    return fuori


def senza_chiamanti(tutte) -> list[tuple[str, str]]:
    testi = [file.read_text(encoding="utf-8") for file in
             (*PAGINE.glob("*.html"), *(uno for uno in JS.rglob("*.js") if "terzi" not in uno.parts),
              *(uno for uno in (RADICE / "officina").rglob("*.py") if "finto" not in uno.parts))]
    chieste = {in_forma(una) for testo in testi for una in STRADA.findall(
        senza_buchi(re.sub(r"@\w+\.(?:get|post)\([^)]*\)", "", testo)))}
    return sorted({(una.path, metodo) for una in tutte for metodo in una.methods - {"HEAD"}
                   if not any(_combacia(chiesta, forma_della_strada(una.path))
                              for chiesta in chieste)})


def main() -> int:
    sys.path.insert(0, str(RADICE))
    from officina.web import server

    tutte = [una for una in server.tutte_le_strade() if hasattr(una, "methods")]
    trovate = pagine(tutte)
    for nome, dentro in sorted(trovate.items()):
        print(f"\n## {nome}\n")
        print("- schede: " + ", ".join(dentro["schede"]))
        print("- script: " + (", ".join(dentro["script"]) or "nessuno"))
        for metodo, strada in dentro["strade"]:
            if metodo != "GET" or strada.startswith("/api/"):
                print(f"- {metodo} {strada}")
    print("\n## Strade che nessuno chiama\n")
    for strada, metodo in senza_chiamanti(tutte):
        print(f"- {metodo} {strada}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
