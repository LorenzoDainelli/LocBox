import { movimentoAcceso } from "./comune.js";
import { fotinaViva } from "./fotina_viva.js";

const pagina = document.querySelector(".bv");
const segreto = pagina.querySelector("input[type='password']");
fotinaViva(pagina.querySelector(".fv"), { campo: segreto });

if (movimentoAcceso()) {
    [...pagina.querySelectorAll(":scope > :is(h1, section, .bv-piede)")].forEach((pezzo, i) => {
        pezzo.animate([{ opacity: 0, transform: "translateY(18px)" }, { opacity: 1, transform: "none" }],
            { duration: 420, delay: i * 60, easing: "cubic-bezier(.22, 1, .36, 1)", fill: "backwards" });
    });
}

pagina.querySelectorAll("details.bv-apre").forEach((parte) => {
    parte.addEventListener("toggle", () => {
        if (!parte.open) return;
        const dentro = parte.querySelector("summary").nextElementSibling;
        dentro.querySelector("input:not([type='hidden'])")?.focus({ preventScroll: true });
        if (movimentoAcceso()) {
            dentro.animate([{ opacity: 0, transform: "translateY(-8px)" }, { opacity: 1, transform: "none" }],
                { duration: 320, easing: "cubic-bezier(.22, 1, .36, 1)" });
        }
    });
});
