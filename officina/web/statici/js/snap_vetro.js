import { movimentoAcceso } from "./comune.js";

const SUONO = "snap.suono";
const CON = '<svg class="icona" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h3.5L12 18V6L7.500 9.500zM15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11"/></svg>';
const SENZA = '<svg class="icona" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.500v5h3.500L12 18V6L7.500 9.500zM16 10l4.500 4.500M20.500 10L16 14.500"/></svg>';

export function el(testo) {
    const foglio = document.createElement("template");
    foglio.innerHTML = testo.trim();
    return foglio.content.firstElementChild;
}

export const icona = (quale) => document.querySelector(`#snap template[data-icona="${quale}"]`).innerHTML;
export const durata = (secondi) => {
    const interi = Math.round(secondi);
    return interi < 60 ? `${interi} s` : `${Math.floor(interi / 60)}:${String(interi % 60).padStart(2, "0")}`;
};

function ricorda(valore) {
    try {
        if (valore === undefined) return localStorage.getItem(SUONO) === "1";
        localStorage.setItem(SUONO, valore ? "1" : "0");
    } catch (errore) { }
    return valore;
}

export class Vetro {
    constructor() {
        this.video = null;
        this.giro = 0;
        this.con = Boolean(ricorda());
        this.pronte = [];
        this.taglio = 1;
        this.alTaglio = () => {};
    }

    forma(x) {
        return Math.max(.45, Math.min(1.9, x.forma));
    }

    misura(x, corpo, due) {
        const alto = Math.max(240, corpo.clientHeight - 104 - 24 - (due ? 30 : 0));
        const largo = Math.max(160, (corpo.clientWidth - (due ? 620 : 680)) / (due ? 2 : 1));
        const a = Math.min(alto, largo / this.forma(x));
        return `width:${Math.round(a * this.forma(x))}px;height:${Math.round(a)}px`;
    }

    strati(x) {
        return x.scritte.map((n) => `<img class="sn-strato${x.scritta ? "" : " via"}" data-pezzo="${n}" src="/snap/${x.id}/strato/${n}" alt="">`).join("");
    }

    uno(x, corpo) {
        const sopra = x.video && !x.rovinato
            ? `<video src="/snap/${x.id}/guarda" poster="/snap/${x.id}/anteprima" loop playsinline preload="auto"></video>${this.strati(x)}<div class="sn-tempo"><button type="button" data-sn="gioca" aria-label="Ferma">${icona("pausa")}</button><div class="sn-filo" data-sn="salta">${this.giunte(x)}<i></i></div><span>${durata(x.durata)}</span><button type="button" data-sn="suono" aria-label="${this.con ? "Togli l'audio" : "Metti l'audio"}">${this.con ? CON : SENZA}</button></div>`
            : `<img class="sn-intera" src="/snap/${x.id}/guarda" alt="" decoding="async" hidden>${this.strati(x)}`;
        const vetro = el(`<div class="sn-vetro" style="${this.misura(x, corpo)}"><img src="/snap/${x.id}/${!x.video && x.scritte.length ? "guarda" : "anteprima"}" alt="Snap del ${x.giorno}, ore ${x.ora}">${sopra}</div>`);
        const intera = vetro.querySelector(".sn-intera");
        if (intera) intera.addEventListener("load", () => { intera.hidden = false; });
        return vetro;
    }

    giunte(x) {
        let gia = 0;
        return x.tempi.slice(0, -1).map((t) => {
            gia += t;
            return `<b style="left:${gia * 100 / x.durata}%"></b>`;
        }).join("");
    }

    coppia(x, corpo, una, altra, detti) {
        const misura = this.misura(x, corpo, true);
        return el(`<div class="sn-due"><figure><div class="sn-vetro" style="${misura}">${una}</div><figcaption>${detti[0]}</figcaption></figure><figure><div class="sn-vetro" style="${misura}">${altra}</div><figcaption>${detti[1]}</figcaption></figure></div>`);
    }

    scena(x, domanda, corpo) {
        this.ferma();
        const mia = `<img src="/snap/${x.id}/anteprima" alt="">`;
        if (domanda === "pezzi") {
            const scena = this.coppia(x, corpo, `${mia}<video src="/snap/${x.id}/guarda" muted preload="auto"></video>`,
                `<img src="/snap/${x.coppia.dopo}/anteprima" alt=""><video src="/snap/${x.coppia.dopo}/guarda" muted preload="auto"></video>`, ["Fine del primo", "Inizio del secondo"]);
            const primo = scena.querySelector("video");
            primo.addEventListener("loadedmetadata", () => { primo.currentTime = Math.max(0, primo.duration - .05); }, { once: true });
            return scena;
        }
        if (domanda === "stesso" || (x.gia === "sicuro" && x.scelta !== "si")) {
            return this.coppia(x, corpo, mia, `<img src="/miniatura/${x.gia_file}" alt="">`, ["Da Snapchat", "In LocBox"]);
        }
        const vetro = this.uno(x, corpo);
        this.nuovo = vetro.querySelector("video");
        this.tempi = x.tempi;
        this.taglio = 1;
        vetro.querySelector(".sn-filo b")?.classList.add("qui");
        return vetro;
    }

    parti() {
        const video = this.nuovo;
        this.nuovo = null;
        if (!video) return;
        this.video = video;
        const segna = () => { if (this.video === video) this.segna(); };
        video.addEventListener("play", segna);
        video.addEventListener("pause", segna);
        video.addEventListener("error", () => { video.hidden = true; });
        video.muted = !this.con;
        if (movimentoAcceso()) video.play().catch(() => { video.muted = true; return video.play().catch(() => {}); });
        this.segna();
    }

    segna() {
        cancelAnimationFrame(this.giro);
        const video = this.video;
        const vetro = video?.closest(".sn-vetro");
        if (!vetro) return;
        const tasto = vetro.querySelector("[data-sn=gioca]");
        tasto.innerHTML = icona(video.paused ? "gioca" : "pausa");
        tasto.setAttribute("aria-label", video.paused ? "Guarda" : "Ferma");
        const filo = vetro.querySelector(".sn-filo i");
        const strati = vetro.querySelectorAll(".sn-strato");
        const passo = () => {
            filo.style.transform = `scaleX(${video.duration ? video.currentTime / video.duration : 0})`;
            this.cercaIlTaglio(video, vetro);
            if (strati.length && this.tempi.length > 1) {
                let pezzo = 0;
                let gia = this.tempi[0];
                while (video.currentTime >= gia && pezzo < this.tempi.length - 1) gia += this.tempi[pezzo += 1];
                strati.forEach((s) => { s.hidden = Number(s.dataset.pezzo) !== pezzo; });
            }
            if (!video.paused && this.video === video) this.giro = requestAnimationFrame(passo);
        };
        passo();
    }

    cercaIlTaglio(video, vetro) {
        if (this.tempi.length < 3) return;
        let gia = 0;
        let vicino = Infinity;
        let quale = 1;
        for (let n = 1; n < this.tempi.length; n += 1) {
            gia += this.tempi[n - 1];
            const lontano = Math.abs(video.currentTime - gia);
            if (lontano < vicino) [vicino, quale] = [lontano, n];
        }
        if (quale === this.taglio) return;
        this.taglio = quale;
        vetro.querySelectorAll(".sn-filo b").forEach((b, n) => b.classList.toggle("qui", n === quale - 1));
        this.alTaglio(quale, this.tempi.length);
    }

    gioca() {
        if (!this.video) return;
        if (this.video.paused) this.video.play().catch(() => {});
        else this.video.pause();
    }

    suono() {
        this.con = !this.con;
        ricorda(this.con);
        if (this.video) this.video.muted = !this.con;
        const tasto = document.querySelector("#snap [data-sn=suono]");
        tasto.innerHTML = this.con ? CON : SENZA;
        tasto.setAttribute("aria-label", this.con ? "Togli l'audio" : "Metti l'audio");
    }

    salta(filo, evento) {
        if (!this.video?.duration) return;
        const posto = filo.getBoundingClientRect();
        this.video.currentTime = Math.max(0, Math.min(.999, (evento.clientX - posto.left) / posto.width)) * this.video.duration;
        this.segna();
    }

    scritta(si) {
        document.querySelectorAll("#snap .sn-strato").forEach((s) => s.classList.toggle("via", !si));
    }

    prepara(vicini) {
        this.pronte = vicini.filter(Boolean).flatMap((x) => [`/snap/${x.id}/anteprima`, ...(x.video ? [] : [`/snap/${x.id}/guarda`])]).map((dove) => {
            const immagine = new Image();
            immagine.src = dove;
            return immagine;
        });
    }

    ferma() {
        cancelAnimationFrame(this.giro);
        this.nuovo = null;
        if (!this.video) return;
        this.video.pause();
        this.video.removeAttribute("src");
        this.video.load();
        this.video = null;
    }
}
