(function () {
    const SOLE = /^\/(blocco|schermo\/coperta)(\/|$)/;
    const radice = document.documentElement;
    const fermo = () => document.body?.classList.contains("senza-movimento")
        || matchMedia("(prefers-reduced-motion: reduce)").matches;
    const sola = (indirizzo) => SOLE.test(new URL(indirizzo, location.href).pathname);
    const quale = () => {
        const segno = document.querySelector(sola(location.href) ? ".fv[data-vola]" : ".alta .al-nome svg");
        const posto = segno?.getBoundingClientRect();
        return posto?.width && posto.top >= 0 && posto.bottom <= innerHeight ? segno : null;
    };
    const chiE = (indirizzo) => /^\/persone\/(\d+)$/.exec(new URL(indirizzo, location.href).pathname)?.[1];
    const ilVolto = (altra) => {
        const qui = location.pathname;
        const aperta = chiE(qui);
        const tondo = aperta && new URL(altra, location.href).pathname === "/persone"
            ? document.querySelector(".pn-lato .ps-copertina")
            : qui === "/persone" && chiE(altra) && document.querySelector(`.pn-pagina .pe-faccia[data-gruppo="${chiE(altra)}"] .pe-tondo`);
        const posto = tondo && tondo.getBoundingClientRect();
        return posto?.width && posto.bottom > 60 && posto.top < innerHeight ? tondo : null;
    };
    const volaIlVolto = (evento, altra) => {
        const tondo = evento.viewTransition && altra && !fermo() ? ilVolto(altra) : null;
        if (!tondo) return false;
        radice.dataset.vola = "volto";
        tondo.style.viewTransitionName = "volto";
        evento.viewTransition.finished.finally(() => {
            tondo.style.viewTransitionName = "";
            delete radice.dataset.vola;
        });
        return true;
    };
    const vola = (evento, altra) => {
        if (volaIlVolto(evento, altra)) return;
        const segno = evento.viewTransition && altra && !fermo() && sola(altra) !== sola(location.href) ? quale() : null;
        if (!segno) return;
        radice.dataset.vola = sola(location.href) ? "sola" : "barra";
        segno.style.viewTransitionName = "fotina";
        evento.viewTransition.finished.finally(() => {
            segno.style.viewTransitionName = "";
            delete radice.dataset.vola;
        });
    };
    window.fotinaInVolo = () => {
        const da = window.navigation?.activation?.from?.url;
        return Boolean(da && "onpagereveal" in window && !fermo() && !sola(da) && sola(location.href));
    };
    window.addEventListener("pageswap", (evento) => vola(evento, evento.activation?.entry?.url));
    window.addEventListener("pagereveal", (evento) => vola(evento, window.navigation?.activation?.from?.url));
})();
