import { chiedi } from "./comune.js";
import { laGara, leColonne } from "./prove_vive.js";

const PARTI = ["gare", "tempi"];
const barre = document.getElementById("bn-barre");

async function iTempi() {
    try {
        const { pagine } = await chiedi("/api/tempi");
        const massimo = Math.max(...pagine.map((p) => p.ms), 1);
        barre.replaceChildren(...pagine.map((pagina) => {
            const colonna = document.createElement("div");
            const quanto = document.createElement("b");
            quanto.textContent = `${pagina.ms} ms`;
            const barra = document.createElement("i");
            barra.style.height = `${Math.max(3, pagina.ms / massimo * 100)}%`;
            const nome = document.createElement("span");
            nome.textContent = pagina.nome;
            colonna.append(quanto, barra, nome);
            return colonna;
        }));
        const [prima] = pagine;
        document.getElementById("bn-tempi-sopra").textContent = prima ? `La più lenta è ${prima.nome}, ${prima.ms} ms` : "Ancora nessun tempo";
        document.getElementById("bn-tempi-sotto").textContent = prima ? "Quanto ci mette il fisso a rispondere, in media." : "Apri qualche pagina e torna qui.";
        leColonne();
    } catch (guasto) {
        barre.replaceChildren();
        document.getElementById("bn-tempi-sopra").textContent = "I tempi non sono arrivati";
        document.getElementById("bn-tempi-sotto").textContent = guasto.message;
    }
}

function mostra() {
    const parte = PARTI.find((nome) => location.hash === `#${nome}`) || "gare";
    for (const nome of PARTI) {
        document.getElementById(nome).hidden = nome !== parte;
        const voce = document.querySelector(`[data-parte="${nome}"]`);
        if (nome === parte) voce.setAttribute("aria-current", "page"); else voce.removeAttribute("aria-current");
    }
    if (parte === "tempi") iTempi(); else laGara();
}

document.querySelector(".bp-barra").addEventListener("click", (evento) => {
    const voce = evento.target.closest("[data-parte]");
    if (!voce || evento.ctrlKey || evento.metaKey) return;
    evento.preventDefault();
    history.replaceState(null, "", `#${voce.dataset.parte}`);
    mostra();
});
document.getElementById("tempi-azzera").addEventListener("click", () => setTimeout(iTempi, 400));
addEventListener("hashchange", mostra);
mostra();
