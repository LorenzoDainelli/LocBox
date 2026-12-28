const SENZA_MOVIMENTO = matchMedia("(prefers-reduced-motion: reduce)");
const fermo = () => SENZA_MOVIMENTO.matches || document.body.classList.contains("senza-movimento");

function fra(posti, x) {
    const meta = posti.map(([l, w]) => l + w / 2);
    const k = meta.findIndex((centro) => centro > x);
    if (k < 0) return posti.at(-1);
    if (!k) return posti[0];
    const quanto = Math.max(0, Math.min(1, ((x - meta[k - 1]) / (meta[k] - meta[k - 1]) - .5) * 1.8 + .5));
    const morbido = quanto * quanto * (3 - 2 * quanto);
    return [0, 1].map((j) => posti[k - 1][j] + (posti[k][j] - posti[k - 1][j]) * morbido);
}

export function anima(riga) {
    if (riga.dataset.animata) return;
    riga.dataset.animata = "1";
    const pillola = document.createElement("i");
    pillola.className = "ba-pillola";
    pillola.setAttribute("aria-hidden", "true");
    riga.prepend(pillola);
    let posti = [], casa = null, ora = null, x = null, passo = 0, prima = 0;

    const misura = () => {
        const voci = [...riga.querySelectorAll(":scope > .ba-t" + (riga.dataset.solo || ""))].filter((v) => v.offsetWidth);
        posti = voci.map((v) => [v.offsetLeft, v.offsetWidth]);
        const accesa = voci.findIndex((v) => v.matches(".su, [aria-selected='true'], [aria-current='page'], [aria-pressed='true']"));
        casa = accesa < 0 || riga.dataset.solo ? null : posti[accesa];
    };
    const scrivi = () => {
        pillola.style.setProperty("--sinistra", `${ora[0]}px`);
        pillola.style.setProperty("--destra", `${riga.offsetWidth - ora[0] - ora[1]}px`);
    };
    const vai = (quando) => {
        passo = 0;
        const meta = x === null ? casa : fra(posti, x);
        if (!meta) return;
        const quota = 1 - Math.exp(-Math.min(50, quando - prima) / (x === null ? 90 : 45));
        prima = quando;
        ora = [0, 1].map((j) => ora[j] + (meta[j] - ora[j]) * quota);
        const fine = Math.abs(meta[0] - ora[0]) + Math.abs(meta[1] - ora[1]) < .3;
        if (fine) ora = [...meta];
        scrivi();
        if (!fine) passo = requestAnimationFrame(vai);
    };
    const muovi = (dove) => {
        x = dove;
        const meta = x === null ? casa : posti.length ? fra(posti, x) : null;
        riga.classList.toggle("ba-viva", Boolean(meta));
        if (!meta) return;
        if (!ora || fermo()) {
            ora = [...meta];
            scrivi();
            return;
        }
        if (!passo) {
            prima = performance.now();
            passo = requestAnimationFrame(vai);
        }
    };
    const torna = () => {
        misura();
        if (!casa) ora = null;
        muovi(null);
    };
    riga.addEventListener("pointerenter", misura);
    riga.addEventListener("pointermove", (evento) => {
        if (evento.pointerType !== "mouse" || evento.target.closest(".tendina-dentro") || !posti.length) return;
        const qui = evento.clientX - riga.getBoundingClientRect().left;
        const ultima = posti.at(-1);
        if (qui < posti[0][0] - 6 || qui > ultima[0] + ultima[1] + 6) torna();
        else muovi(qui);
    });
    riga.addEventListener("pointerleave", torna);
    new MutationObserver(torna).observe(riga, { subtree: true, attributes: true, attributeFilter: ["aria-selected", "aria-current", "aria-pressed", "hidden"] });
    new ResizeObserver(torna).observe(riga);
    document.fonts?.ready.then(torna);
}

document.querySelectorAll("[data-barra-animata]").forEach(anima);
