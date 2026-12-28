import { leggiDatiIncorporati } from "/statici/js/comune.js";
import { creaMappa, fermo } from "/statici/js/mappa_viva.js";

const casa = document.getElementById("lg-accanto");
const menu = document.getElementById("lg-menu");
const { luogo, foto } = leggiDatiIncorporati("lg-dati") || {};

if (luogo?.coordinate) {
    const { latitudine: lat, longitudine: lon } = luogo.coordinate;
    const mappa = creaMappa(casa, { ...casa.dataset, vuoto() {}, zona() {} });
    const prima = foto?.find((f) => f.file_id);
    mappa.mostra([{ chiave: "qui", lat, lon, nome: luogo.nome, scatti: luogo.scatti, su: true, foto: prima ? `/miniatura/${Number(prima.file_id)}` : "" }], [0, 0, 0, 0]);
    mappa.poni(lat, lon, fermo() ? 15000 : 4000);
    mappa.vola(lat, lon, 15000, 900);
}

menu.addEventListener("click", () => menu.hidePopover());
menu.addEventListener("beforetoggle", (evento) => {
    if (evento.newState !== "open") return;
    const tasto = document.querySelector('[popovertarget="lg-menu"]').getBoundingClientRect();
    menu.style.left = `${Math.min(tasto.left, innerWidth - 262)}px`;
    menu.style.top = `${tasto.bottom + 6}px`;
});
if (!fermo()) {
    [...document.querySelectorAll("#lg-figli > *, #lg-foto > *")].slice(0, 24).forEach((cosa, k) => cosa.animate(
        [{ opacity: 0, transform: "translateY(22px) scale(.94)" }, {}],
        { duration: 380, delay: k * 22, easing: "cubic-bezier(.2, .8, .2, 1)", fill: "backwards" }));
}
