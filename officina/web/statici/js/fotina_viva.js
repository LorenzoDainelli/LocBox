import { movimentoAcceso } from "./comune.js";
import { muovi } from "./moti.js";

const RIPOSO = { y: 80, g: 0, x: 0, ox: 0, oy: 0, pa: 1, pb: 1, r: 0, s: 0, ma: 0, mb: 0, mx: 0, k: 1 };
const MOLLE = {
    y: [190, 15], g: [150, 11], x: [120, 15], ox: [260, 26], oy: [260, 26], pa: [900, 52], pb: [900, 52],
    r: [500, 40], s: [70, 13], ma: [260, 21], mb: [260, 21], mx: [90, 14], k: [260, 13],
};
const FOTO = [["#9CCBE6", "#4E8A5B"], ["#F2B48C", "#7A4B6B"], ["#F6E3B4", "#C98A3E"], ["#B9D8C2", "#3F7A78"], ["#D9C9E8", "#6B5A9A"]];
const PASSO = 0.006;

const fra = (n, a, b) => Math.max(a, Math.min(b, n));
const caso = (a, b) => a + Math.random() * (b - a);

export const arrivaInVolo = () => Boolean(window.fotinaInVolo?.());

export function fotinaViva(tasto, { campo = null, attesa = () => 0, umoreDiPartenza = "", lavora = () => false, sonnecchia = false, entra = true } = {}) {
    const q = (s) => tasto.querySelector(s);
    const pezzi = {
        corpo: q(".fv-corpo"), sole: q(".fv-sole"), monte: q(".fv-monte"), occhi: q(".fv-occhi"),
        a: q(".fv-a"), b: q(".fv-b"), ride: q(".fv-ride"), manoA: q(".fv-mano-a"), manoB: q(".fv-mano-b"), cade: q(".fv-cade"),
    };
    const stato = { ...RIPOSO };
    const spinte = Object.fromEntries(Object.keys(RIPOSO).map((k) => [k, 0]));
    let umore = "";
    let dito = { x: 0, y: 0, t: -1e6 };
    let occhiata = null;
    let prima = performance.now();
    let batte = prima + 1500;
    let mosso = prima;
    let foto = null;
    let prossima = prima + 1900;
    let quale = 0;
    let gira = 0;

    const sposta = (el, t) => el.setAttribute("transform", t);

    function disegna() {
        const v = stato;
        sposta(pezzi.corpo, `translate(${v.x} ${v.y}) rotate(${v.g} 100 150) translate(100 166) scale(${2 - v.k} ${v.k}) translate(-100 -166)`);
        sposta(pezzi.sole, `translate(${-v.mx * .6} ${v.s * 96})`);
        sposta(pezzi.monte, `translate(${v.mx} 0)`);
        sposta(pezzi.occhi, `translate(${95 + v.ox} ${78 + v.oy})`);
        sposta(pezzi.a, `translate(-17 0) scale(1 ${Math.max(.1, v.pa)})`);
        sposta(pezzi.b, `translate(17 0) scale(1 ${Math.max(.1, v.pb)})`);
        const ride = fra(v.r, 0, 1);
        pezzi.a.style.opacity = pezzi.b.style.opacity = 1 - ride;
        pezzi.ride.style.opacity = ride;
        sposta(pezzi.manoA, `translate(${78 + v.ox * .3} ${205 - v.ma * 125}) rotate(${-10 + v.ma * 4})`);
        sposta(pezzi.manoB, `translate(${112 + v.ox * .3} ${205 - v.mb * 125}) rotate(${10 - v.mb * 4})`);
        pezzi.manoA.style.opacity = v.ma > .04 ? 1 : 0;
        pezzi.manoB.style.opacity = v.mb > .04 ? 1 : 0;
    }

    function dove(ora) {
        const t = { ...RIPOSO };
        const scritto = Boolean(campo?.value);
        const chiaro = campo?.type === "text";
        const segue = ora - dito.t < 2600;
        const avanti = Math.min(1, -.7 + (campo?.value.length || 0) * .09);
        let gx = 0;
        let gy = 0;
        if (foto) { gx = (foto.x - 95) / 60; gy = Math.max(-1, (foto.y - 130) / 70); }
        else if (segue) { gx = dito.x; gy = dito.y; }
        else if (occhiata) { [gx, gy] = occhiata; }
        if (campo && document.activeElement === campo && !segue) { gx = avanti; gy = 1; }
        if (scritto && !chiaro) { t.ma = t.mb = 1; t.y = 88; gx = gy = 0; }
        else if (scritto) { t.ma = 1; t.mb = .62; t.pb = 1.08; t.y = 86; gx = avanti; gy = 1; }

        if (umore === "sonno") { t.pa = t.pb = .1; t.y = 96 + Math.sin(ora / 900) * 2.5; t.g = 5; t.s = 1; t.ma = t.mb = gx = gy = 0; }
        else if (umore === "assonnata") { t.pa = t.pb = .48 + Math.sin(ora / 500) * .08; t.y = 90; t.g = 3; t.s = .42; gx = 0; gy = .8; }
        else if (umore === "guarda") { t.pa = t.pb = 1.22; t.y = 66; t.ma = t.mb = gx = 0; gy = .2; }
        else if (umore === "felice") { t.r = 1; t.y = 60; t.ma = t.mb = gx = gy = 0; }
        else if (umore === "no") { t.pa = t.pb = .36; t.ma = t.mb = 0; gy = .3; }
        else if (umore === "segno") { t.ma = t.mb = 0; }
        else if (attesa() > 0) { const f = Math.min(1, attesa() / 30); t.y = 84 + f * 92; t.s = f; t.ma = t.mb = gx = 0; gy = -.4; }

        if (umore === "segno") gx = 0;
        t.ox = gx * 9;
        t.oy = umore === "segno" ? 12 : gy * (gy < 0 ? 12 : 9);
        t.g += gx * 5;
        t.x = gx * 4;
        t.mx = -gx * 5;
        if (!umore && !scritto) {
            t.y += Math.sin(ora / 1100) * 1.6;
            if (ora > batte) {
                if (ora - batte < 110) t.pa = t.pb = .08;
                else batte = ora + (Math.random() < .22 ? 260 : caso(2400, 6000));
            }
        }
        return t;
    }

    function fotoCheCade(ora, dt) {
        if (!pezzi.cade) return;
        if (!foto) {
            if (ora < prossima || umore || !lavora()) return;
            const [cielo, terra] = FOTO[quale++ % FOTO.length];
            foto = { x: caso(64, 128), y: -34, vy: 20, vx: caso(-12, 12), g: caso(-25, 25), vg: caso(-45, 45), presa: false };
            pezzi.cade.innerHTML = `<g><rect x="-25" y="-21" width="50" height="42" rx="5" fill="#FAF9F5"/><path d="M-20 -16h40v32h-40z" fill="${cielo}"/><path d="M-20 16v-10l13-12 11 10 7-6 9 8v10z" fill="${terra}"/></g>`;
        }
        foto.vy += 150 * dt;
        foto.y += foto.vy * dt;
        foto.x += foto.vx * dt;
        foto.g += foto.vg * dt;
        sposta(pezzi.cade.firstChild, `translate(${foto.x} ${foto.y}) rotate(${foto.g})`);
        if (!foto.presa && foto.y > 104) {
            foto.presa = true;
            spingi("y", 110);
            spingi("k", -1.8);
            spingi("s", -1.2);
        }
        if (foto.y > 190) {
            foto = null;
            pezzi.cade.replaceChildren();
            prossima = ora + caso(900, 2400);
        }
    }

    function siAddormenta(ora) {
        if (!occhiata || ora > occhiata[2]) {
            occhiata = Math.random() < .45 ? [0, 0, ora + 1500] : [caso(-1, 1), caso(-.7, .7), ora + caso(900, 2500)];
        }
        if (!sonnecchia || attesa() > 0) return;
        const fermaDa = ora - mosso;
        if (!umore && fermaDa > 22000 && !campo?.value) cambia("assonnata");
        else if (umore === "assonnata" && fermaDa > 31000) cambia("sonno");
    }

    function passo(ora) {
        gira = 0;
        let dt = fra((ora - prima) / 1000, 0, .05);
        prima = ora;
        siAddormenta(ora);
        fotoCheCade(ora, dt);
        const verso = dove(ora);
        for (; dt > 0; dt -= PASSO) {
            const h = Math.min(PASSO, dt);
            for (const k in stato) {
                const [tira, frena] = MOLLE[k];
                spinte[k] += ((verso[k] - stato[k]) * tira - spinte[k] * frena) * h;
                stato[k] += spinte[k] * h;
            }
        }
        disegna();
        parti();
    }

    function parti() {
        if (document.hidden || gira || !tasto.isConnected) return;
        if (!movimentoAcceso()) {
            Object.assign(stato, dove(0));
            disegna();
            return;
        }
        gira = requestAnimationFrame(passo);
    }

    function spingi(k, quanto) { if (movimentoAcceso()) spinte[k] += quanto; }

    function cambia(nuovo) {
        umore = nuovo;
        tasto.classList.toggle("dorme", nuovo === "sonno");
        if (!movimentoAcceso()) parti();
    }

    function sveglia() {
        mosso = performance.now();
        if (umore !== "sonno" && umore !== "assonnata") return;
        const dormiva = umore === "sonno";
        cambia("");
        spingi("y", dormiva ? -420 : -160);
        if (dormiva) spingi("k", 3.5);
    }

    function salta(verso = Math.random() < .5 ? -1 : 1) {
        spingi("y", -430);
        spingi("k", 4.5);
        spingi("g", verso * 120);
        spingi("s", -6);
        batte = performance.now();
    }

    tasto.addEventListener("click", (evento) => {
        const r = tasto.getBoundingClientRect();
        salta(evento.clientX > r.left + r.width / 2 ? 1 : -1);
    });
    document.addEventListener("pointermove", (evento) => {
        const r = tasto.getBoundingClientRect();
        const x = evento.clientX - r.left - r.width / 2;
        const y = evento.clientY - r.top - r.height * .75;
        const lontano = Math.hypot(x, y) || 1;
        const forza = Math.min(1, lontano / 200);
        dito = { x: x / lontano * forza, y: y / lontano * forza, t: performance.now() };
        if (sonnecchia) sveglia();
    }, { passive: true });
    document.addEventListener("visibilitychange", () => { prima = performance.now(); parti(); });

    const inVolo = arrivaInVolo();
    cambia(inVolo ? "segno" : umoreDiPartenza);
    if (inVolo) {
        stato.oy = 12;
        setTimeout(() => {
            if (umore !== "segno") return;
            cambia(umoreDiPartenza);
            spingi("y", -300);
            spingi("k", -2.5);
        }, 600);
    } else if (entra && movimentoAcceso()) {
        stato.y = 200;
        muovi(tasto, [{ opacity: 0, transform: "scale(.86)" }, {}], 420);
    }
    disegna();
    parti();

    return {
        cambia, sveglia, salta, spingi,
        umore: () => umore,
        guardaIlCampo(nuovo) { campo = nuovo; },
        parte() {
            cambia("felice");
            spingi("y", -520);
            spingi("k", 4);
            spingi("g", (Math.random() < .5 ? -1 : 1) * 70);
        },
        no() {
            cambia("no");
            [0, 130, 260, 390].forEach((quando, i) => setTimeout(() => spingi("g", (i % 2 ? 1 : -1) * (230 - i * 40)), quando));
            spingi("mx", 120);
        },
    };
}
