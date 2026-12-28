import { CAMBIO, ESCE, INSIEME, muovi, rolla, sale, saleInFila } from "./moti.js";

const pagina = document.querySelector(".pagina-fuori");
const filo = pagina.querySelector(".nd-filo");
const [mio, suo] = pagina.querySelectorAll(".nd-schermo");
const da = window.navigation?.activation?.from?.url;
const daQui = Boolean(da && new URL(da).pathname === location.pathname);
const fermo = () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("senza-movimento");

const numeri = new Map([...pagina.querySelectorAll("#peso-totale, #quanti-scatti")].map((numero) => [numero, numero.textContent]));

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

filo.style.setProperty("--corsa", `${filo.clientWidth - 42}px`);
new ResizeObserver(() => filo.style.setProperty("--corsa", `${filo.clientWidth - 42}px`)).observe(filo);

if (!daQui) muovi(mio, [{ opacity: 0, translate: "-60px" }, { translate: "0px" }], 560);
muovi(suo, [{ opacity: 0, translate: "70px" }, { translate: "0px" }], 560, 60);
muovi(filo, [{ clipPath: "inset(-10px 100% -10px 0)" }, { clipPath: "inset(-10px 0% -10px 0)" }], 700, 140);
pagina.querySelectorAll(".nd-peso, #quanti-scatti").forEach((numero) => {
    if (!numero.children.length) rolla(numero, null, 800);
});
muovi(pagina.querySelector("#fu-barra > span"), [{ transform: "scaleX(0)" }, {}], 700, 200);
pagina.querySelectorAll(".nd-mezzo > :not(.nd-filo, .nd-vivo), .nd-colonne > section, .nd-centro").forEach((cosa, k) => sale(cosa, k));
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
        muovi(suo?.querySelector(".nd-disegno"), [{ transform: "scale(1)" }, { transform: "scale(1.09)" }, { transform: "scale(1)" }], 520, peso > ultimo ? 700 : 0, ESCE);
    }
    ultimo = peso;
    numeri.forEach((prima, numero) => {
        const adesso = numero.id === "peso-totale" ? detail.peso : detail.scatti;
        if (adesso === undefined || adesso === prima) return;
        numero.textContent = adesso;
        numeri.set(numero, adesso);
        rolla(numero, prima, 480);
    });
    if (detail.quanti_scatti !== undefined && document.getElementById("travaso-vivo")?.hidden) {
        document.querySelectorAll("#tasto-cavo, #tasto-parti").forEach((tasto) => { tasto.disabled = !detail.quanti_scatti; });
    }
});

for (const quale of ["travaso-vivo", "sincronia-viva"]) {
    const vivo = document.getElementById(quale);
    if (!vivo) continue;
    const barra = vivo.querySelector(".barretta > span");
    const detto = vivo.querySelector("[data-nd-quanto]");
    const segui = () => {
        const quanto = parseFloat(barra.style.width) || 0;
        filo.toggleAttribute("data-va", !vivo.hidden);
        filo.style.setProperty("--fatto", quanto / 100);
        detto.textContent = `${Math.floor(quanto)}%`;
    };
    new MutationObserver(segui).observe(vivo, { attributes: true, attributeFilter: ["hidden"] });
    new MutationObserver(segui).observe(barra, { attributes: true, attributeFilter: ["style"] });
    segui();
}
if (pagina.querySelector(".nd-esito .avviso:not(.forte)") && daQui) viaggia(6);

document.querySelectorAll(".pagina-fuori dialog").forEach((foglio) => {
    let aperto = foglio.open;
    new MutationObserver(() => {
        if (foglio.open && !aperto) saleInFila(foglio.querySelectorAll(".fu-scegli-voce, .fu-tagli-scelta, .fu-tagli-elenco > li, form > *, .riquadro, .fu-dato, tbody tr"));
        aperto = foglio.open;
    }).observe(foglio, { attributeFilter: ["open"] });
});

document.addEventListener("pointermove", (evento) => {
    if (evento.pointerType !== "mouse" || fermo()) return;
    pagina.querySelectorAll(".nd-disegno").forEach((disegno) => {
        const posto = disegno.getBoundingClientRect();
        const lato = (evento.clientX - posto.left - posto.width / 2) / innerWidth;
        const alto = (evento.clientY - posto.top - posto.height / 2) / innerHeight;
        disegno.style.transform = `perspective(700px) rotateY(${lato * 22}deg) rotateX(${-alto * 16}deg)`;
    });
}, { passive: true });

document.addEventListener("click", (evento) => {
    const tasto = evento.target.closest("button[form]");
    const modulo = tasto?.form;
    if (!modulo?.dataset.ndModulo) return;
    if (modulo.checkValidity() && !("chiede" in tasto.dataset)) return;
    evento.preventDefault();
    const finestra = document.getElementById(modulo.dataset.ndModulo);
    const conferma = finestra.querySelector("[data-nd-conferma]");
    conferma.textContent = tasto.textContent.trim();
    conferma.onclick = () => { if (modulo.reportValidity()) modulo.requestSubmit(tasto); };
    finestra.showModal();
    finestra.querySelector("input, select")?.focus();
});
document.querySelectorAll("[data-nd-modulo]").forEach((modulo) => {
    modulo.addEventListener("keydown", (evento) => {
        if (evento.key !== "Enter" || !evento.target.matches("input")) return;
        evento.preventDefault();
        modulo.querySelector("[data-nd-conferma]").click();
    });
});
