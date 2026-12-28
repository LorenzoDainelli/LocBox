const pagina = document.getElementById("tt-pagina");
const tessere = [...pagina.querySelectorAll(".mo-te")];
const filtri = [...document.querySelectorAll("[data-mo-filtro]")];
const vuoto = pagina.querySelector("[data-mo-vuoto]");

filtri.forEach((filtro) => filtro.addEventListener("click", () => {
    const quale = filtro.dataset.moFiltro;
    filtri.forEach((uno) => uno.setAttribute("aria-pressed", String(uno === filtro)));
    tessere.forEach((uno) => {
        uno.hidden = quale !== "tutti" && !uno.dataset.tipo.split(" ").includes(quale);
    });
    vuoto.hidden = tessere.some((uno) => !uno.hidden);
}));

pagina.addEventListener("click", (evento) => {
    const foto = evento.target.closest(".mo-im");
    const tondo = foto?.parentElement.querySelector(".tt-mattonella");
    if (!tondo || !pagina.classList.contains("tt-sceglie")) return;
    evento.preventDefault();
    tondo.click();
});
