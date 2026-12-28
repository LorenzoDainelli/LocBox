import { movimentoAcceso } from "./comune.js";
import { fotinaViva } from "./fotina_viva.js";
import { INSIEME, MOLLA, muovi } from "./moti.js";

const pagina = document.querySelector(".bv");
const segreto = pagina.querySelector("input[type='password']");
const passi = [...pagina.querySelectorAll(".bv-alto nav a")];
const passoDi = (indirizzo) => passi.findIndex((a) => new URL(a.href).pathname === new URL(indirizzo, location.href).pathname);
const da = window.navigation?.activation?.from?.url;
const prima = da ? passoDi(da) : -1;
const adesso = passoDi(location.href);
const verso = prima < 0 ? 0 : Math.sign(adesso - prima);
const tasto = pagina.querySelector(".fv");

fotinaViva(tasto, { campo: segreto, entra: false });
if (prima < 0) muovi(tasto, [{ opacity: 0, transform: "scale(.6)" }, {}], 560, 80, MOLLA);
pagina.querySelectorAll(":scope > :is(h1, section, .bv-piede)").forEach((pezzo) => {
    muovi(pezzo, [{ opacity: 0, transform: `translateX(${verso * 60}px)` }, {}], 420);
});
pagina.querySelectorAll("[role='alert']:not(:empty)").forEach((guasto) => {
    muovi(guasto, [{ opacity: 0, transform: "translateY(8px)" }, {}], 320);
});

pagina.addEventListener("invalid", (evento) => {
    muovi(evento.target, [0, -7, 6, -4, 2, 0].map((x) => ({ transform: `translateX(${x}px)` })), 380, 0, "linear", "none");
}, true);

pagina.querySelectorAll("details.bv-apre").forEach((parte) => {
    parte.addEventListener("toggle", () => {
        if (!parte.open) return;
        const dentro = parte.querySelector("summary").nextElementSibling;
        dentro.querySelector("input:not([type='hidden'])")?.focus({ preventScroll: true });
        muovi(dentro, [{ opacity: 0, transform: "translateY(8px)" }, {}], 320);
    });
});

const titolo = pagina.querySelector("h1");
new MutationObserver(() => muovi(titolo, [{ opacity: 0, transform: "translateY(8px)" }, {}], 320))
    .observe(titolo, { childList: true });

let esce = false;
document.addEventListener("click", async (evento) => {
    const via = evento.target.closest("a[href='/']");
    if (!via || esce || !movimentoAcceso() || evento.ctrlKey || evento.metaKey || evento.shiftKey) return;
    evento.preventDefault();
    esce = true;
    muovi(tasto, [{}, { transform: "scale(1.6)", opacity: 0 }], 480, 0, INSIEME, "forwards");
    await muovi(pagina, [{}, { opacity: 0 }], 480, 0, INSIEME, "forwards").finished.catch(() => {});
    location.href = via.href;
});
window.addEventListener("pageshow", (evento) => {
    if (!evento.persisted) return;
    esce = false;
    [tasto, pagina].forEach((cosa) => cosa.getAnimations().forEach((moto) => moto.cancel()));
});
