import { CAMBIO, INSIEME, MOLLA, muovi, sale, saleInFila } from "./moti.js";

const pannello = document.getElementById("pannello");
const tela = document.querySelector(".mappa-nuova .mappa-corpo");
let titolo = "";

function contenuto() {
    const nome = pannello.querySelector("h2")?.textContent || "";
    if (!nome) return;
    const cose = [...pannello.children].filter((cosa) => !cosa.hidden).flatMap((cosa) => (cosa.matches(".pn-parte, .as-corpo") ? [...cosa.children] : cosa.matches("[popover]") ? [] : [cosa]));
    if (nome !== titolo) saleInFila(cose);
    titolo = nome;
    pannello.querySelectorAll(".provini > *, .as-copertina > *").forEach((foto, k) => muovi(foto, [{ opacity: 0, transform: "scale(.8)" }, {}], 380, 120 + k * 22, MOLLA));
}

if (pannello) {
    new MutationObserver(contenuto).observe(pannello, { childList: true });
    pannello.addEventListener("click", (evento) => {
        const tasto = evento.target.closest("[data-pn-vai]");
        if (!tasto) return;
        const parte = pannello.querySelector(`[data-pn="${tasto.dataset.pnVai}"]`);
        const verso = tasto.dataset.pnVai === "parole" ? 1 : -1;
        muovi(parte, [{ opacity: 0, transform: `translateX(${24 * verso}px)` }, {}], CAMBIO, 0, INSIEME);
    });
}

document.addEventListener("nodo-creato", (evento) => {
    const id = evento.detail.nodo_id;
    let resta = 40;
    const cerca = () => {
        const nato = tela?.querySelector(`[data-sat="${id}"], .nodo[data-nodo="${id}"]`);
        if (nato) {
            nato.classList.add("an-nato");
            nato.addEventListener("animationend", (fine) => { if (fine.animationName === "an-nato") nato.classList.remove("an-nato"); });
        } else if (resta--) requestAnimationFrame(cerca);
    };
    setTimeout(cerca, 120);
});

function leFacce() {
    document.querySelectorAll(".muro-facce a").forEach((faccia, k) => {
        muovi(faccia.querySelector(".faccia-grande") || faccia, [{ opacity: 0, transform: "scale(.8)" }, {}], 420, Math.min(k, 24) * 22, MOLLA);
        muovi(faccia.querySelector(".come-si-chiama"), [{ opacity: 0 }, {}], 240, 80 + Math.min(k, 24) * 22);
    });
}

const persone = document.querySelector(".mappa-nuova .tela-persone");
if (persone) {
    let vista = persone.offsetWidth > 0;
    new MutationObserver(() => {
        const ora = persone.offsetWidth > 0;
        if (ora && !vista) leFacce();
        vista = ora;
    }).observe(document.querySelector(".mappa-nuova"), { subtree: true, attributeFilter: ["hidden", "class"] });
    new MutationObserver((cambi) => {
        if (persone.offsetWidth && cambi.some((c) => c.addedNodes.length)) leFacce();
    }).observe(persone.querySelector(".muro-facce") || persone, { childList: true });
}

document.querySelectorAll(".mappa-nuova .an-testa > *").forEach((cosa, k) => sale(cosa, k));
