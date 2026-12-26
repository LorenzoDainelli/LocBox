import { copiaNegliAppunti, seleziona } from "/statici/js/appunti.js";

const COPIATI_MS = 3000;

export function tastoTecnici(tasto, prendi) {
    if (tasto.dataset.pronto) return;
    tasto.dataset.pronto = "1";
    const testa = tasto.parentElement;
    const riserva = testa.querySelector(".tecnici-riserva");
    const testo = testa.querySelector(".tecnici-testo");
    const detto = testa.querySelector("[role=status]");
    const larga = (nome) => {
        const riga = document.createRange();
        riga.selectNodeContents(tasto.querySelector(nome));
        tasto.style.width = `${Math.ceil(riga.getBoundingClientRect().width) + 36}px`;
    };
    let orologio;
    tasto.addEventListener("click", async () => {
        if (tasto.hasAttribute("aria-busy")) return;
        tasto.setAttribute("aria-busy", "true");
        const preso = prendi();
        try {
            const copiato = await copiaNegliAppunti(preso);
            riserva.hidden = copiato;
            if (!copiato) {
                testo.textContent = await preso;
                seleziona(testo);
                return;
            }
            larga(".tecnici-prima");
            tasto.getBoundingClientRect();
            tasto.classList.add("copiati");
            larga(".tecnici-dopo");
            detto.textContent = "Copiati!";
            clearTimeout(orologio);
            orologio = setTimeout(() => {
                tasto.classList.remove("copiati");
                larga(".tecnici-prima");
                detto.textContent = "";
            }, COPIATI_MS);
        } catch (errore) {
            riserva.hidden = false;
            testo.textContent = errore.message;
        } finally {
            tasto.removeAttribute("aria-busy");
        }
    });
}
