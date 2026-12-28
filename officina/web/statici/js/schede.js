document.querySelectorAll("[role=tablist]").forEach((elenco) => {
    if (elenco.classList.contains("pe-linguette")) return;
    const tasti = [...elenco.querySelectorAll("[role=tab][aria-controls]")];
    const apri = (tasto) => tasti.forEach((altro) => {
        const suo = altro === tasto;
        altro.setAttribute("aria-selected", String(suo));
        altro.tabIndex = suo ? 0 : -1;
        document.getElementById(altro.getAttribute("aria-controls")).hidden = !suo;
    });
    tasti.forEach((tasto, i) => {
        tasto.addEventListener("click", () => apri(tasto));
        tasto.addEventListener("keydown", (evento) => {
            const verso = { ArrowRight: 1, ArrowLeft: -1 }[evento.key];
            if (!verso) return;
            evento.preventDefault();
            const altro = tasti[(i + verso + tasti.length) % tasti.length];
            apri(altro);
            altro.focus();
        });
    });
});
