import { mandaModulo } from "./comune.js";
const pagina = document.querySelector("[data-ia]");
const carte = [...pagina.querySelectorAll("[data-lavoro]")];
const quanto = pagina.querySelector("[data-in-quanto]");
const nome = pagina.querySelector("[data-in-nome]");
const arco = (chiave) => pagina.querySelector(`[data-arco="${chiave}"]`);
let scelta = null;

function scrivi() {
    if (!scelta) return;
    const testo = `${Math.floor(Number(arco(scelta.dataset.lavoro).dataset.quota))}%`;
    if (quanto.textContent !== testo) quanto.textContent = testo;
    const titolo = scelta.querySelector("h2").textContent;
    const fatti = scelta.querySelector("[data-fatti]"), resta = scelta.querySelector("[data-manca]");
    nome.textContent = !fatti ? titolo : scelta.dataset.passoOra ? `${titolo}, ${scelta.dataset.passoOra}`
        : `${titolo}, ${fatti.textContent} di ${scelta.querySelector("[data-totale]").textContent} ${scelta.dataset.lavoro === "corpi" ? "passaggi" : "scatti"}${resta?.textContent.replace(/^ · /, ", ") || ""}`;
}

function scegli(carta) {
    scelta = carta;
    carte.forEach((altra) => {
        altra.classList.toggle("aperta", altra === carta);
        altra.querySelector("h2").setAttribute("aria-expanded", String(altra === carta));
    });
    scrivi();
}

carte.forEach((carta) => {
    const chiave = carta.dataset.lavoro, titolo = carta.querySelector("h2"), casella = carta.querySelector("[data-scelta]");
    titolo.setAttribute("role", "button");
    titolo.tabIndex = 0;
    titolo.addEventListener("click", () => scegli(carta));
    carta.querySelector(".ia-icona").addEventListener("click", () => scegli(carta));
    titolo.addEventListener("keydown", (evento) => {
        if (evento.key !== "Enter" && evento.key !== " ") return;
        evento.preventDefault();
        scegli(carta);
    });
    const spento = () => arco(chiave).classList.toggle("in-spento", !casella.checked && !carta.classList.contains("attiva") && !casella.disabled);
    casella.addEventListener("change", spento);
    spento();
    const largo = (acceso) => arco(chiave).classList.toggle("in-largo", acceso);
    carta.addEventListener("pointerenter", () => largo(true));
    carta.addEventListener("pointerleave", () => largo(false));
    const barra = carta.querySelector("[data-barra]");
    if (!barra) return;
    new MutationObserver(() => {
        const quota = parseFloat(barra.style.width) || 0;
        arco(chiave).dataset.quota = quota;
        arco(chiave).setAttribute("stroke-dasharray", `${(quota * .2402).toFixed(2)} 100`);
        scrivi();
    }).observe(barra, { attributes: true, attributeFilter: ["style"] });
    new MutationObserver(scrivi).observe(carta, { attributes: true, attributeFilter: ["data-passo-ora"] });
});
scegli(pagina.querySelector(".ia-carta.attiva") || carte.find((carta) => carta.querySelector("[data-scelta]").checked) || carte[0]);

async function rileggiQuantoManca() {
    if (pagina.dataset.corre === "1" || pagina.dataset.daSole === "1") return;
    const risposta = await fetch(location.href).catch(() => null);
    if (!risposta?.ok) return;
    const nuova = new DOMParser().parseFromString(await risposta.text(), "text/html");
    carte.forEach((carta) => {
        const chiave = carta.dataset.lavoro;
        const sua = nuova.querySelector(`[data-lavoro="${chiave}"]`), suo = nuova.querySelector(`[data-arco="${chiave}"]`);
        if (!sua || !suo) return;
        carta.querySelector(".ia-stato")?.replaceChildren(...sua.querySelector(".ia-stato").childNodes);
        carta.querySelector(".ia-num")?.replaceChildren(...sua.querySelector(".ia-num").childNodes);
        arco(chiave).dataset.quota = suo.dataset.quota;
        arco(chiave).setAttribute("stroke-dasharray", suo.getAttribute("stroke-dasharray"));
        const casella = carta.querySelector("[data-scelta]"), voluta = sua.querySelector("[data-scelta]");
        if (casella.disabled !== voluta.disabled) {
            casella.disabled = voluta.disabled;
            casella.checked = voluta.checked;
            casella.dispatchEvent(new Event("change"));
        }
    });
    scrivi();
}

document.querySelectorAll("[data-in-lente]").forEach((tasto) => tasto.addEventListener("click", async () => {
    const acceso = !tasto.classList.contains("acceso");
    const errore = tasto.parentElement.querySelector("[data-in-lente-errore]");
    const segna = (si) => {
        tasto.classList.toggle("acceso", si);
        tasto.setAttribute("aria-checked", String(si));
    };
    segna(acceso);
    errore.hidden = true;
    try {
        await mandaModulo("/api/impostazione", { chiave: tasto.dataset.inLente, valore: acceso ? "1" : "" });
        await rileggiQuantoManca();
    } catch (guasto) {
        segna(!acceso);
        errore.textContent = guasto.message;
        errore.hidden = false;
    }
}));
