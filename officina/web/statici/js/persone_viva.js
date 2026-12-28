import { movimentoAcceso } from "./comune.js";
import { CAMBIO, ESCE, INSIEME, MOLLA, muovi, rolla, sale, via } from "./moti.js";

const SPUNTA = '<i class="pn-ok" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path pathLength="24" d="M5 12.5l4.5 4.5L19 7.5"/></svg></i>';
const uno = (dove, cosa) => dove.querySelector(cosa);
const tutti = (cosa, dove = document) => [...dove.querySelectorAll(cosa)];
const inVista = (posto) => posto.width > 0 && posto.bottom > 0 && posto.top < innerHeight;
const pagina = uno(document, ".pn-pagina, .pn-mazzo, .pn-persona");

const arrivano = new IntersectionObserver((visti) => {
    visti.filter((visto) => visto.isIntersecting).forEach(({ target: cosa }, k) => {
        arrivano.unobserve(cosa);
        cosa.classList.remove("pn-attesa");
        muovi(cosa, [{ opacity: 0, transform: "translateY(26px) scale(.92)" }, {}], 440, Math.min(k, 10) * 32);
    });
}, { rootMargin: "0px 0px -16px" });

export function nascono(cose) {
    if (!movimentoAcceso()) return;
    const letti = cose.map((cosa) => [cosa, cosa.getBoundingClientRect()]).filter(([, posto]) => posto.width);
    let k = 0;
    for (const [cosa, posto] of letti) {
        if (inVista(posto)) {
            muovi(cosa, [{ opacity: 0, transform: "translateY(22px) scale(.9)" }, {}], 460, 40 + Math.min(k, 22) * 26);
            k += 1;
        } else if (posto.top >= innerHeight) {
            cosa.classList.add("pn-attesa");
            arrivano.observe(cosa);
        }
    }
}

const contano = (cose) => cose.filter((cosa) => inVista(cosa.getBoundingClientRect())).forEach((cosa) => rolla(cosa, null, 620));

function entrano() {
    if (pagina.matches(".pn-persona")) {
        nascono(tutti(":scope > .pn-lato > :not(.fp-tasto)", pagina));
        nascono(tutti(".pn-scatti > a, .pn-schede > button", pagina));
        tutti(".pn-voce i", pagina).forEach((barra, k) => muovi(barra, [{ clipPath: "inset(0 100% 0 0 round 2px)" }, { clipPath: "inset(0 0 0 0 round 2px)" }], 600, 240 + k * 60));
        contano(tutti(".pn-voce b, .pn-compagni small", pagina));
    } else if (uno(pagina, ".pn-coppia")) {
        nascono(tutti(".pn-stessa, .pn-risposte", pagina));
        tutti(".mz-lato", pagina).forEach((lato, k) => muovi(lato, [{ opacity: 0, transform: `translateX(${k ? 70 : -70}px) scale(.92)` }, {}], 520, 60));
        tutti(".mz-lato .vo-faccia", pagina).forEach((faccia, k) => muovi(faccia, [{ opacity: 0, transform: "scale(.5)" }, {}], 360, 220 + (k % 6) * 45, MOLLA));
    } else if (uno(pagina, ".pn-chi")) {
        muovi(uno(pagina, ".pn-grande"), [{ opacity: 0, transform: "scale(.8)" }, {}], 520, 40);
        tutti(".pn-volti .vo-faccia", pagina).forEach((faccia, k) => muovi(faccia, [{ opacity: 0, transform: "scale(.5)" }, {}], 360, 160 + Math.min(k, 14) * 30, MOLLA));
        tutti(".pn-domanda > *", pagina).forEach((parte, k) => sale(parte, k + 2));
        nascono(tutti(".pn-coda > a", pagina));
    } else {
        nascono(tutti(".pe-pannello:not([hidden]) :is(h2, .pe-griglia > *)", pagina));
        contano(tutti(".pe-pannello:not([hidden]) .pe-faccia .numeri", pagina));
    }
    nascono(tutti(".pn-vuoto > *", pagina));
}

function siAvvicinano() {
    let punto = null;
    let attesa = 0;
    let mosse = [];
    const calma = () => {
        mosse.forEach((tondo) => { tondo.style.translate = ""; tondo.style.scale = ""; });
        mosse = [];
    };
    const muove = () => {
        attesa = 0;
        if (!punto || document.documentElement.classList.contains("pn-trascina")) { calma(); return; }
        const letti = tutti(".pe-griglia.grande .pe-faccia", pagina).map((faccia) => [uno(faccia, ".pe-tondo"), faccia.getBoundingClientRect()]);
        calma();
        for (const [tondo, posto] of letti) {
            if (!inVista(posto)) continue;
            const x = punto[0] - posto.left - posto.width / 2;
            const y = punto[1] - posto.top - posto.width / 2;
            const forza = Math.max(0, 1 - Math.hypot(x, y) / 250);
            if (!forza) continue;
            tondo.style.translate = `${x * forza * .07}px ${y * forza * .07}px`;
            tondo.style.scale = 1 + forza * forza * .07;
            mosse.push(tondo);
        }
    };
    pagina.addEventListener("pointermove", (evento) => {
        if (evento.pointerType !== "mouse" || !movimentoAcceso()) return;
        punto = [evento.clientX, evento.clientY];
        attesa ||= requestAnimationFrame(muove);
    }, { passive: true });
    pagina.addEventListener("pointerleave", () => { punto = null; attesa ||= requestAnimationFrame(muove); });
}

function siAlternano() {
    const lette = new Map();
    let adesso = null;
    const basta = () => {
        if (!adesso) return;
        clearInterval(adesso.orologio);
        adesso.img.src = adesso.sua;
        adesso = null;
    };
    const facceDi = (chi) => {
        if (!lette.has(chi)) {
            lette.set(chi, fetch(`/api/persone/${chi}/volti`).then((risposta) => (risposta.ok ? risposta.json() : { volti: [] }))
                .then((dati) => dati.volti.map((volto) => `/volto/${volto}?lato=180`)).catch(() => []));
        }
        return lette.get(chi);
    };
    document.addEventListener("pointerover", async (evento) => {
        if (evento.pointerType !== "mouse") return;
        const faccia = evento.target.closest?.(".pe-griglia.grande .pe-faccia") || null;
        if (faccia === (adesso?.faccia || null)) return;
        basta();
        const img = faccia && uno(faccia, ".pe-tondo img");
        if (!img || !movimentoAcceso()) return;
        const mio = { faccia, img, sua: img.getAttribute("src"), orologio: 0 };
        adesso = mio;
        const altre = await facceDi(faccia.dataset.gruppo);
        if (adesso !== mio || altre.length < 2) return;
        let k = 0;
        mio.orologio = setInterval(async () => {
            const nuova = new Image();
            nuova.src = altre[k = (k + 1) % altre.length];
            await nuova.decode().catch(() => {});
            if (adesso !== mio || !nuova.naturalWidth) return;
            img.src = nuova.src;
            muovi(img, [{ opacity: .3 }, {}], 180);
        }, 650);
    });
}

export function onda(tondo) {
    if (!tondo || !movimentoAcceso()) return;
    const cerchio = document.createElement("i");
    cerchio.className = "pn-onda";
    tondo.append(cerchio);
    via(cerchio, [{ opacity: .9 }, { opacity: 0, transform: "scale(1.32)" }], 480);
}

function siScelgono() {
    tutti(".pn-pagina .pe-faccia[data-gruppo] .pe-tondo").forEach((tondo) => tondo.insertAdjacentHTML("beforeend", SPUNTA));
    document.addEventListener("faccia-scelta", ({ target: faccia, detail: scelta }) => {
        muovi(uno(faccia, ".pn-ok"), [{ scale: scelta ? .4 : .8 }, { scale: 1 }], 360, 0, MOLLA);
        if (scelta) onda(uno(faccia, ".pe-tondo"));
    });
    document.addEventListener("change", (evento) => {
        const casella = evento.target.closest?.("[data-volto]");
        if (!casella) return;
        muovi(casella.closest("label"), [{ transform: "scale(.82)" }, { transform: "none" }], 360, 0, MOLLA);
        const quante = tutti("[data-volto]:checked").length;
        if (quante === 0 || (quante === 1 && casella.checked)) tutti(".pn-sbagliate, .pn-premi").forEach((riga) => sale(riga));
    });
}

function siTrascinano() {
    if (!uno(pagina, ".pe-griglia .pe-faccia[data-gruppo]")) return;
    const radice = document.documentElement;
    let preme = null;
    let porta = null;
    let blocca = false;
    const lascia = () => {
        clearTimeout(preme?.attesa);
        preme?.anello?.cancel();
        preme = null;
    };
    const quella = (evento) => evento.target.closest?.(".pn-pagina #pe-persone .pe-faccia[data-gruppo]");
    const puoStare = (da, meta) => meta && meta !== da && (meta.dataset.haNome || !da.dataset.haNome);
    pagina.addEventListener("dragstart", (evento) => { if (quella(evento)) evento.preventDefault(); });
    pagina.addEventListener("pointerdown", (evento) => {
        blocca = false;
        lascia();
        const faccia = quella(evento);
        if (!faccia || evento.button || evento.ctrlKey || evento.shiftKey) return;
        preme = {
            faccia, x: evento.clientX, y: evento.clientY, topo: evento.pointerType !== "touch",
            anello: muovi(uno(faccia, ".pe-tondo"), [{ boxShadow: "0 0 0 0 var(--accento)" }, { boxShadow: "0 0 0 4px var(--accento)" }], 300, 0, "linear"),
        };
        preme.attesa = setTimeout(() => {
            lascia();
            blocca = true;
            faccia.dispatchEvent(new CustomEvent("persona-tenuta", { bubbles: true }));
        }, 300);
    });
    const solleva = () => {
        const { faccia, topo } = preme;
        lascia();
        if (!topo) return;
        const ombra = document.createElement("div");
        ombra.className = "pn-ombra";
        ombra.append(uno(faccia, ".pe-tondo").cloneNode(true));
        ombra.firstChild.removeAttribute("style");
        document.body.append(ombra);
        porta = { faccia, ombra, su: null };
        faccia.classList.add("pn-via");
        radice.classList.add("pn-trascina");
    };
    const segna = (meta) => {
        if (meta === porta.su) return;
        porta.su?.classList.remove("pn-qui");
        porta.su = meta;
        meta?.classList.add("pn-qui");
        porta.scritta?.remove();
        porta.scritta = null;
        if (!meta) return;
        const posto = meta.getBoundingClientRect();
        porta.scritta = document.createElement("div");
        porta.scritta.className = "pn-unisci-a";
        porta.scritta.textContent = meta.dataset.haNome ? `Unisci a ${uno(meta, "b").textContent}` : "Unisci";
        porta.scritta.style.left = `${posto.left + posto.width / 2}px`;
        porta.scritta.style.top = `${Math.max(66, posto.top - 30)}px`;
        document.body.append(porta.scritta);
        sale(porta.scritta);
    };
    document.addEventListener("pointermove", (evento) => {
        if (preme && Math.hypot(evento.clientX - preme.x, evento.clientY - preme.y) > 6) solleva();
        if (!porta) return;
        porta.ombra.style.transform = `translate(${evento.clientX - 46}px, ${evento.clientY - 46}px)`;
        if (movimentoAcceso()) porta.ombra.style.rotate = `${Math.max(-14, Math.min(14, (evento.clientX - (porta.x ?? evento.clientX)) * 1.6))}deg`;
        porta.x = evento.clientX;
        const sotto = document.elementFromPoint(evento.clientX, evento.clientY)?.closest?.("#pe-persone .pe-faccia[data-gruppo]");
        segna(puoStare(porta.faccia, sotto) ? sotto : null);
        const zona = uno(document, ".zona-principale");
        const posto = zona.getBoundingClientRect();
        const giu = evento.clientY > Math.min(innerHeight, posto.bottom) - 50 ? 14 : evento.clientY < Math.max(60, posto.top) + 40 ? -14 : 0;
        if (giu) (zona.scrollHeight > zona.clientHeight + 1 ? zona : window).scrollBy(0, giu);
    });
    const posa = (buona) => {
        lascia();
        if (!porta) return;
        const { faccia, ombra, su } = porta;
        segna(null);
        porta = null;
        blocca = true;
        faccia.classList.remove("pn-via");
        radice.classList.remove("pn-trascina");
        if (buona && su) {
            ombra.remove();
            faccia.dispatchEvent(new CustomEvent("persona-portata", { bubbles: true, detail: su }));
            return;
        }
        const casa = uno(faccia, ".pe-tondo").getBoundingClientRect();
        via(ombra, [{}, { transform: `translate(${casa.left + casa.width / 2 - 46}px, ${casa.top + casa.height / 2 - 46}px)`, rotate: "0deg" }], 300);
    };
    document.addEventListener("pointerup", () => posa(true));
    document.addEventListener("pointercancel", () => posa(false));
    window.addEventListener("click", (evento) => {
        if (!blocca) return;
        blocca = false;
        if (!evento.detail || !evento.target.closest?.(".pn-pagina")) return;
        evento.preventDefault();
        evento.stopImmediatePropagation();
    }, true);
}

function siIngrandiscono() {
    const grande = uno(pagina, ".pn-chi .pn-grande img");
    if (!grande) return;
    const sua = grande.getAttribute("src");
    let quale = null;
    document.addEventListener("pointerover", async (evento) => {
        if (evento.pointerType !== "mouse") return;
        const faccia = evento.target.closest?.(".pn-volti .mz-f") || null;
        if (faccia === quale) return;
        quale = faccia;
        const nuova = new Image();
        nuova.src = faccia ? `/volto/${uno(faccia, "input").value}?lato=420` : sua;
        await nuova.decode().catch(() => {});
        if (quale !== faccia || grande.src === nuova.src || !nuova.naturalWidth) return;
        grande.src = nuova.src;
        muovi(grande.parentElement, [{ opacity: .5, transform: faccia ? "scale(.97)" : "none" }, {}], 220);
    });
}

function siAprono() {
    const schede = uno(document, ".pn-schede");
    if (schede) {
        const linea = document.createElement("i");
        schede.append(linea);
        schede.classList.add("viva");
        let era = null;
        const segue = () => {
            const sua = uno(schede, "[aria-selected=true]");
            const [dove, larga] = [sua.offsetLeft, sua.offsetWidth];
            if (!larga || (era && era[0] === dove && era[1] === larga)) return;
            linea.style.cssText = `left:${dove}px;width:${larga}px`;
            if (!era) muovi(linea, [{ transform: "scaleX(0)", transformOrigin: "0 0" }, { transform: "none", transformOrigin: "0 0" }], CAMBIO, 200);
            else muovi(linea, [{ transform: `translateX(${era[0] - dove}px) scaleX(${era[1] / larga})`, transformOrigin: "0 0" }, { transform: "none", transformOrigin: "0 0" }], CAMBIO, 0, INSIEME);
            era = [dove, larga];
        };
        segue();
        document.fonts.ready.then(segue);
        schede.addEventListener("click", (evento) => {
            const tasto = evento.target.closest("[role=tab]");
            if (!tasto) return;
            segue();
            nascono(tutti(".vo-faccia, .ps-ritaglio, .ps-capo, .pn-scatti > a, .prosa", document.getElementById(tasto.getAttribute("aria-controls"))));
        });
    }
    tutti(".pe-linguette [role=tab]").forEach((tasto) => tasto.addEventListener("click", () => {
        const pannello = document.getElementById(tasto.getAttribute("aria-controls"));
        nascono(tutti("h2, .pe-griglia > *", pannello));
        contano(tutti(".pe-faccia .numeri", pannello));
    }));
    document.addEventListener("pointermove", (evento) => {
        const foto = evento.target.closest?.(".pn-scatti a");
        if (!foto) return;
        const posto = foto.getBoundingClientRect();
        foto.style.setProperty("--mx", `${(.5 - (evento.clientX - posto.left) / posto.width) * 10}px`);
        foto.style.setProperty("--my", `${(.5 - (evento.clientY - posto.top) / posto.height) * 10}px`);
    }, { passive: true });
}

function siSeparano() {
    const lati = tutti(".pn-coppia .mz-lato");
    if (lati.length !== 2) return;
    const tasti = tutti("[data-risposta]");
    const tende = (risposta) => lati.forEach((lato, k) => {
        const verso = k ? 1 : -1;
        lato.style.translate = { si: `${-verso * 14}px`, no: `${verso * 14}px` }[risposta] || "";
        lato.style.opacity = risposta === "non_so" ? ".6" : "";
    });
    tasti.forEach((tasto) => {
        tasto.addEventListener("pointerenter", () => tende(tasto.dataset.risposta));
        tasto.addEventListener("pointerleave", () => tende(""));
    });
    window.movimenti = Object.assign(window.movimenti || {}, {
        async rispostaSuiDoppioni(risposta) {
            if (!movimentoAcceso()) return;
            const [una, altra] = lati.map((lato) => lato.getBoundingClientRect().left);
            await Promise.all(lati.map((lato, k) => {
                const passo = risposta === "si"
                    ? { transform: `translateX(${(k ? -1 : 1) * (altra - una) / 2}px) scale(.9)`, opacity: .4 }
                    : { transform: `translateX(${k ? 60 : -60}px)`, opacity: 0 };
                return muovi(lato, [{}, passo], 260, 0, ESCE, "forwards")?.finished.catch(() => {});
            }));
        },
    });
}

if (pagina) {
    entrano();
    siAvvicinano();
    siAlternano();
    siScelgono();
    siTrascinano();
    siIngrandiscono();
    siAprono();
    siSeparano();
}
