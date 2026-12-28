import { movimentoAcceso } from "./comune.js";

const ESCE = "cubic-bezier(.22, 1, .36, 1)";
const MOLLA = "cubic-bezier(.34, 1.56, .64, 1)";
const INSIEME = "cubic-bezier(.65, 0, .35, 1)";
const velo = document.getElementById("velo-novita");

function anima(el, passi, durata, ritardo = 0, curva = ESCE) {
    if (!el || !movimentoAcceso()) return null;
    return el.animate(passi, { duration: durata, delay: ritardo, easing: curva, fill: "backwards" });
}

function parole(dentro, da, passo) {
    if (!dentro || !movimentoAcceso()) return da;
    if (!dentro.dataset.spezzata) {
        dentro.dataset.spezzata = "1";
        const testi = [];
        const cerca = document.createTreeWalker(dentro, NodeFilter.SHOW_TEXT);
        while (cerca.nextNode()) testi.push(cerca.currentNode);
        for (const testo of testi) {
            const pezzi = document.createDocumentFragment();
            for (const pezzo of testo.textContent.split(/(\s+)/)) {
                if (!pezzo.trim()) { pezzi.append(pezzo); continue; }
                const parola = document.createElement("span");
                parola.className = "nv-parola";
                parola.textContent = pezzo;
                pezzi.append(parola);
            }
            testo.replaceWith(pezzi);
        }
    }
    const tutte = dentro.querySelectorAll(".nv-parola");
    tutte.forEach((parola, i) => anima(parola, [
        { opacity: 0, transform: "translateY(.45em) rotate(2.5deg)" }, { opacity: 1, transform: "none" },
    ], 420, da + i * passo));
    return da + tutte.length * passo;
}

function traccia(segno, da) {
    segno?.querySelectorAll("path, circle, rect, ellipse").forEach((tratto, i) => {
        tratto.setAttribute("pathLength", "1");
        anima(tratto, [{ strokeDasharray: "1 1", strokeDashoffset: 1 }, { strokeDasharray: "1 1", strokeDashoffset: 0 }],
            620, da + i * 70, INSIEME);
    });
}

function entra(voce, da) {
    voce.classList.remove("attende");
    anima(voce.querySelector(".pillola"), [{ opacity: 0, transform: "scale(.4)" }, { opacity: 1, transform: "none" }], 520, da + 90, MOLLA);
    if (voce.classList.contains("nv-tec-v")) {
        anima(voce, [{ opacity: 0, transform: "translateY(26px) scale(.98)" }, { opacity: 1, transform: "none" }], 520, da);
        voce.querySelectorAll("li").forEach((riga, i) => anima(riga, [
            { opacity: 0, transform: "translateX(14px)" }, { opacity: 1, transform: "none" },
        ], 420, da + 140 + i * 60));
        return;
    }
    anima(voce.querySelector(".nv-v-testa .piccolo"), [{ opacity: 0, transform: "translateX(-10px)" }, { opacity: 1, transform: "none" }], 420, da + 190);
    const poi = parole(voce.querySelector(".nv-v-titolo"), da + 200, 38) + 40;
    voce.querySelectorAll(".nv-righe li").forEach((riga, i) => {
        const quando = poi + i * 150;
        const segno = riga.querySelector("svg");
        anima(segno, [{ opacity: 0, transform: "scale(.3) rotate(-30deg)" }, { opacity: 1, transform: "none" }], 520, quando, MOLLA);
        traccia(segno, quando + 60);
        parole(riga.querySelector("p"), quando + 60, 11);
    });
}

if (velo) {
    const foglio = velo.querySelector(".foglio-novita");
    const fotina = velo.querySelector(".nv-tocca");
    const parti = [...velo.querySelectorAll("[data-parte]")];
    const adesso = () => parti.find((parte) => !parte.hidden);
    let guardia = null;
    let segnata = false;
    let esce = false;
    let prima = null;

    const quandoSiVedono = (parte, da) => {
        guardia?.disconnect();
        const voci = [...parte.querySelectorAll(".nv-entra")];
        if (!movimentoAcceso()) { voci.forEach((voce) => voce.classList.remove("attende")); return; }
        voci.forEach((voce) => voce.classList.add("attende"));
        let primo = true;
        guardia = new IntersectionObserver((viste) => {
            const dentro = viste.filter((vista) => vista.isIntersecting);
            dentro.forEach((vista, i) => {
                guardia.unobserve(vista.target);
                entra(vista.target, (primo ? da : 0) + i * 170);
            });
            if (dentro.length) primo = false;
        }, { root: parte.querySelector(".nv-elenco, .nv-tec") });
        voci.forEach((voce) => guardia.observe(voce));
    };

    const sveglia = (da) => {
        const parte = (quale) => fotina.querySelector(quale);
        anima(fotina, [{ opacity: 0, transform: "scale(.3) rotate(-14deg)" }, { opacity: 1, transform: "none" }], 640, da, MOLLA);
        anima(parte(".monte"), [{ transform: "translateY(70px) rotate(45deg)" }, { transform: "rotate(45deg)" }], 620, da + 180);
        anima(parte(".monte.due"), [{ transform: "translateY(80px) rotate(45deg)" }, { transform: "rotate(45deg)" }], 620, da + 270);
        anima(parte(".sole"), [{ transform: "translate(-34px, 74px) scale(.6)" }, { transform: "none" }], 900, da + 330, MOLLA);
        fotina.querySelectorAll(".occhi span").forEach((occhio, i) => anima(occhio, [
            { transform: "scaleY(.08)" }, { transform: "scaleY(.08)", offset: .45 }, { transform: "scaleY(1.15)", offset: .8 }, { transform: "none" },
        ], 900, da + 300 + i * 50));
    };

    const guarda = (evento) => {
        const occhi = fotina.querySelector(".occhi");
        if (velo.hidden || !movimentoAcceso() || !fotina.offsetWidth) return;
        const forma = fotina.getBoundingClientRect();
        const x = evento.clientX - forma.left - forma.width * .4;
        const y = evento.clientY - forma.top - forma.height * .35;
        const lontano = Math.hypot(x, y) || 1;
        const quanto = Math.min(1, lontano / 160) / lontano;
        occhi.style.translate = `${x * quanto * 8}px ${y * quanto * 7}px`;
        fotina.querySelector(".sole").style.translate = `${x * quanto * -2}px ${y * quanto * -2}px`;
    };

    let feste = 0;
    const salta = () => {
        const questa = ++feste;
        fotina.classList.add("ride");
        setTimeout(() => { if (questa === feste) fotina.classList.remove("ride"); }, 900);
        anima(fotina.querySelector(".sole"), [{ transform: "none" }, { transform: "translateY(-9px) scale(1.25)", offset: .5 }, { transform: "none" }], 680, 0, "ease-in-out");
        balza();
    };

    const balza = () => anima(fotina, [
        { transform: "none" }, { transform: "scale(1.12, .86)", offset: .16 },
        { transform: "translateY(-20px) scale(.94, 1.08) rotate(-5deg)", offset: .46 },
        { transform: "scale(1.08, .92)", offset: .76 }, { transform: "none" },
    ], 680, 0, "ease-out");

    const racconta = () => {
        sveglia(120);
        const parte = parti[0];
        anima(parte.querySelector(".nv-apre .piccolo"), [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], 420, 320);
        const poi = parole(parte.querySelector(".nv-titolo"), 380, 45);
        parole(parte.querySelector(".nv-sotto"), poi + 20, 32);
        anima(parte.querySelector(".nv-piede"), [{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" }], 480, 540);
        quandoSiVedono(parte, 640);
    };

    const cambia = async (quale) => {
        const via = adesso();
        const verso = quale === "tecnico" ? 1 : -1;
        if (movimentoAcceso()) {
            await via.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: `translateX(${-38 * verso}px)` }],
                { duration: 170, easing: "ease-in" }).finished;
        }
        if (esce) return;
        const era = foglio.getBoundingClientRect();
        parti.forEach((parte) => { parte.hidden = parte.dataset.parte !== quale; });
        const arriva = adesso();
        arriva.querySelectorAll(".nv-elenco, .nv-tec").forEach((lista) => { lista.scrollTop = 0; });
        [...arriva.children].filter((pezzo) => !pezzo.matches(".nv-elenco, .nv-tec")).forEach((pezzo, i) => anima(pezzo, [
            { opacity: 0, transform: `translateX(${46 * verso}px)` }, { opacity: 1, transform: "none" },
        ], 480, i * 55));
        const ora = foglio.getBoundingClientRect();
        anima(foglio, [era, ora].map((forma) => ({ width: `${forma.width}px`, height: `${forma.height}px`, overflow: "hidden" })), 520, 0, INSIEME);
        if (quale === "tecnico") traccia(arriva.querySelector(".nv-torna svg"), 200);
        else sveglia(0);
        quandoSiVedono(arriva, 160);
        arriva.querySelector("[data-vai]").focus({ preventScroll: true });
    };

    const apri = () => {
        prima = document.activeElement;
        esce = false;
        parti.forEach((parte, i) => { parte.hidden = i > 0; });
        velo.hidden = false;
        anima(velo, [{ backgroundColor: "transparent" }, {}], 360);
        anima(foglio, [{ opacity: 0, transform: "translateY(56px) scale(.94)" }, { opacity: 1, transform: "none" }],
            620, 0, "cubic-bezier(.2, 1.25, .36, 1)");
        racconta();
        velo.querySelector("[data-ho-capito]").focus({ preventScroll: true });
    };

    const segna = async () => {
        document.querySelectorAll("[data-apri-novita]:not(.im *)").forEach((segno) => segno.remove());
        if (segnata) return;
        segnata = true;
        try {
            const risposta = await fetch("/api/novita/lette", { method: "POST", headers: { accept: "application/json" }, keepalive: true });
            segnata = risposta.ok;
        } catch {
            segnata = false;
        }
    };

    const chiudi = async (contenta) => {
        if (esce) return;
        esce = true;
        const verso = [prima, document.getElementById("al-lancia")].find((cosa) => cosa?.isConnected && cosa !== document.body && cosa.offsetWidth && !cosa.matches("[data-apri-novita]:not(.im *)"));
        segna();
        if (movimentoAcceso()) {
            if (contenta && !parti[0].hidden) {
                salta();
                await new Promise((fatto) => setTimeout(fatto, 400));
            }
            velo.animate([{}, { backgroundColor: "transparent" }], { duration: 460, fill: "forwards" }).finished
                .then((fatta) => fatta.cancel());
            const da = foglio.getBoundingClientRect();
            const a = verso?.getBoundingClientRect();
            const dove = a ? `translate(${a.left + a.width / 2 - da.left - da.width / 2}px, ${a.top + a.height / 2 - da.top - da.height / 2}px) scale(.08)` : "translateY(20px) scale(.96)";
            foglio.animate([{ opacity: 1 }, { opacity: 1, offset: .55 }, { opacity: 0 }], { duration: 460, easing: INSIEME, fill: "forwards" }).finished.then((fatta) => { velo.hidden = true; fatta.cancel(); });
            await foglio.animate([{ transform: "none" }, { transform: dove }], { duration: 460, easing: INSIEME }).finished;
            if (a) anima(verso, [{ scale: "1" }, { scale: "1.09", offset: .4 }, { scale: "1" }], 360, 0, "ease-out");
        }
        velo.hidden = true;
        guardia?.disconnect();
        if (prima?.isConnected) prima.focus({ preventScroll: true });
    };

    velo.addEventListener("pointermove", guarda);
    velo.addEventListener("click", (evento) => {
        if (esce) return;
        if (evento.target.closest(".nv-tocca")) salta();
        else if (evento.target.closest("[data-ho-capito]")) chiudi(true);
        else if (evento.target === velo || evento.target.closest("[data-chiudi]")) chiudi(false);
        else if (evento.target.closest("[data-vai]")) cambia(evento.target.closest("[data-vai]").dataset.vai);
    });

    document.addEventListener("keydown", (evento) => {
        if (velo.hidden) return;
        if (evento.key === "Escape") {
            evento.preventDefault();
            evento.stopImmediatePropagation();
            chiudi(false);
            return;
        }
        if (evento.key !== "Tab") return;
        const tasti = [...velo.querySelectorAll("button:not([tabindex='-1'])")].filter((tasto) => tasto.offsetParent);
        const qui = tasti.indexOf(document.activeElement);
        evento.preventDefault();
        tasti[(qui + (evento.shiftKey ? -1 : 1) + tasti.length) % tasti.length]?.focus();
    }, true);

    document.addEventListener("click", (evento) => {
        if (!evento.target.closest("[data-apri-novita]")) return;
        evento.preventDefault();
        apri();
    });

    if (!velo.hidden) apri();
}
