import { ESCE, muovi, sale } from "./moti.js";

const radice = document.documentElement;
const pieno = (acceso) => {
    const lastra = document.querySelector("#lastra-video:not([hidden])") || document.getElementById("lastra-principale");
    const era = lastra?.getBoundingClientRect();
    radice.classList.toggle("ft-pieno", acceso);
    const ora = lastra?.getBoundingClientRect();
    if (era?.width && ora.width) {
        muovi(lastra, [{ transformOrigin: "0 0", transform: `translate(${era.left - ora.left}px, ${era.top - ora.top}px) scale(${era.width / ora.width}, ${era.height / ora.height})` }, { transformOrigin: "0 0", transform: "none" }], 360, 0, ESCE, "none");
    }
    try { sessionStorage.setItem("ft.pieno", acceso ? "1" : "0"); } catch (errore) { }
};
document.querySelector("[data-pieno]")?.addEventListener("click", () => pieno(true));
document.querySelector("[data-esci-pieno]")?.addEventListener("click", () => pieno(false));
document.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape" || evento.defaultPrevented || !radice.classList.contains("ft-pieno")) return;
    if (document.querySelector("dialog[open]")) return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    pieno(false);
}, true);
document.querySelector("[data-vedi-tagli]")?.addEventListener("click", () => {
    if (document.getElementById("ft-info").hidden) document.querySelector("[data-apri-info]").click();
});

document.querySelectorAll(".ft-scheda").forEach((scheda) => {
    new MutationObserver(() => {
        if (scheda.hidden) return;
        [...scheda.children].filter((parte) => parte.offsetHeight).slice(0, 14).forEach((parte, k) => sale(parte, k + 2));
    }).observe(scheda, { attributeFilter: ["hidden"] });
});

const LARGA = 52;
const fila = document.getElementById("sc-fila");

function disegna(scatti) {
    const mio = scatti.findIndex((s) => s.id === Number(fila.dataset.scatto));
    if (mio < 0 || scatti.length < 2) return;
    const nastro = document.createElement("div");
    nastro.className = "sc-nastro";
    scatti.forEach((s, i) => {
        const voce = document.createElement("a");
        voce.href = `/scatto/${s.id}${fila.dataset.coda}`;
        voce.style.left = `${(i - mio) * LARGA}px`;
        voce.setAttribute("aria-label", `Scatto ${i - mio > 0 ? "+" : ""}${i - mio}`);
        voce.dataset.sfoglia = i < mio ? "-1" : "1";
        if (i === mio) {
            voce.setAttribute("aria-current", "true");
            voce.setAttribute("aria-label", "Questo scatto");
        }
        if (s.file) {
            const foto = new Image();
            foto.alt = "";
            foto.decoding = "async";
            foto.src = `/miniatura/${s.file}`;
            voce.append(foto);
        }
        nastro.append(voce);
    });
    fila.append(nastro);
    let da = null;
    try {
        const prima = JSON.parse(sessionStorage.getItem("sc.fila") || "null");
        if (prima && Date.now() - prima.quando < 5000) da = scatti.findIndex((s) => s.id === prima.id);
        sessionStorage.setItem("sc.fila", JSON.stringify({ id: scatti[mio].id, quando: Date.now() }));
        window.addEventListener("pagehide", () => sessionStorage.setItem("sc.fila", JSON.stringify({ id: scatti[mio].id, quando: Date.now() })));
    } catch (errore) { }
    if (!window.movimenti?.acceso()) return;
    if (da !== null && da >= 0 && da !== mio) {
        nastro.animate([{ transform: `translateX(${(mio - da) * LARGA}px)` }, { transform: "none" }], { duration: 460, easing: "cubic-bezier(.16,1,.3,1)" });
    } else {
        nastro.animate([{ opacity: 0, transform: "translateY(12px)" }, { opacity: 1, transform: "none" }], { duration: 360, easing: "cubic-bezier(.16,1,.3,1)" });
    }
}

if (fila) {
    const parti = async () => {
        try {
            const risposta = await fetch(`/api/scatto/${fila.dataset.scatto}/intorno${fila.dataset.coda}`, { priority: "low" });
            if (risposta.ok) disegna((await risposta.json()).scatti);
        } catch (errore) { }
    };
    if (document.readyState === "complete") parti();
    else window.addEventListener("load", parti, { once: true });
}

const titoloDellaModifica = document.getElementById("ritocca-titolo");
if (titoloDellaModifica) titoloDellaModifica.textContent = "Modifica";
