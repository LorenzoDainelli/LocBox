import { CAMBIO, ESCE, INSIEME, muovi, rolla, sale, saleInFila } from "./moti.js";

const pagina = document.querySelector(".pagina-fuori");
const filo = pagina.querySelector(".nd-filo");
const prossimo = pagina.querySelector(".fu-prossimo");
const [mio, suo] = pagina.querySelectorAll(".nd-schermo");
const da = window.navigation?.activation?.from?.url;
const daQui = Boolean(da && new URL(da).pathname === location.pathname);

document.querySelectorAll("[data-specchio]").forEach((copia) => {
    const vero = document.getElementById(copia.dataset.specchio);
    if (!vero) return;
    const segui = () => {
        const prima = copia.textContent;
        if (prima === vero.textContent) return;
        copia.textContent = vero.textContent;
        rolla(copia, prima, 480);
    };
    new MutationObserver(segui).observe(vero, { childList: true, characterData: true, subtree: true });
    segui();
});

const foto = [...filo.querySelectorAll("img")].map((una) => una.src);

function viaggia(quante, ritorno = false) {
    if ("va" in filo.dataset || !foto.length) return;
    const corsa = filo.clientWidth - 42;
    for (let k = 0; k < quante; k += 1) {
        const una = new Image();
        una.src = foto[k % foto.length];
        una.alt = "";
        una.className = "nd-una";
        const moto = muovi(una, [
            { transform: "translateX(0) scale(.3)", opacity: 0 },
            { transform: `translateX(${corsa * .2}px)`, opacity: 1, offset: .2 },
            { transform: `translateX(${corsa * .8}px)`, opacity: 1, offset: .8 },
            { transform: `translateX(${corsa}px) scale(.3)`, opacity: 0 },
        ], 900, k * 110, INSIEME, "both", { direction: ritorno ? "reverse" : "normal" });
        if (!moto) return;
        filo.append(una);
        moto.finished.catch(() => {}).then(() => una.remove());
    }
}

if (prossimo) {
    const testo = prossimo.querySelector(".fu-prossimo-testo");
    if (testo) testo.after(filo);
    else prossimo.prepend(filo);
}
filo.style.setProperty("--corsa", `${filo.clientWidth - 42}px`);
new ResizeObserver(() => filo.style.setProperty("--corsa", `${filo.clientWidth - 42}px`)).observe(filo);

if (!daQui) muovi(mio, [{ opacity: 0, translate: "-60px" }, { translate: "0px" }], 560);
muovi(suo, [{ opacity: 0, translate: "70px" }, { translate: "0px" }], 560, 60);
muovi(filo, [{ clipPath: "inset(-10px 100% -10px 0)" }, { clipPath: "inset(-10px 0% -10px 0)" }], 700, 140);
pagina.querySelectorAll(".nd-peso b, .fu-grosso .numeri").forEach((numero) => {
    if (!numero.children.length) rolla(numero, null, 800);
});
muovi(pagina.querySelector("#fu-barra > span"), [{ transform: "scaleX(0)" }, {}], 700, 200);
pagina.querySelectorAll(".fu-prossimo-testo, .fu-prossimo-vivo, .fu-tasti, .fu-passo, .fu-schede, .fu-pannello:not([hidden])").forEach((cosa, k) => sale(cosa, k));
document.querySelectorAll(".nd-barra > .ba-t").forEach((voce, k) => {
    if (!daQui) muovi(voce, [{ opacity: 0, transform: "translateY(16px)" }, {}], CAMBIO, 40 + k * 28);
});

let ultimo = null;
document.addEventListener("conto", ({ detail }) => {
    const peso = Number(detail?.peso_byte);
    if (!Number.isFinite(peso)) return;
    if (ultimo === null) ultimo = Number(filo.dataset.peso);
    if (peso !== ultimo) {
        viaggia(4, peso < ultimo);
        muovi(suo?.querySelector(".nd-vetro"), [{ transform: "scale(1)" }, { transform: "scale(1.09)" }, { transform: "scale(1)" }], 520, peso > ultimo ? 700 : 0, ESCE);
    }
    ultimo = peso;
});

for (const quale of ["travaso-vivo", "sincronia-viva"]) {
    const vivo = document.getElementById(quale);
    if (!vivo) continue;
    const segui = () => filo.toggleAttribute("data-va", !vivo.hidden);
    new MutationObserver(segui).observe(vivo, { attributes: true, attributeFilter: ["hidden"] });
    segui();
}
if (pagina.querySelector(".fu-prossimo .avviso:not(.forte)") && daQui) viaggia(6);

document.querySelectorAll(".pagina-fuori dialog").forEach((foglio) => {
    let aperto = foglio.open;
    new MutationObserver(() => {
        if (foglio.open && !aperto) saleInFila(foglio.querySelectorAll(".fu-scegli-voce, .fu-tagli-scelta, .fu-tagli-elenco > li, form > *, .fu-passo, .fu-dato, tbody tr"));
        aperto = foglio.open;
    }).observe(foglio, { attributeFilter: ["open"] });
});
