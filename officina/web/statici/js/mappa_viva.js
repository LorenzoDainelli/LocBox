const VASTA = { y: .44, z: 2600, w: 3380, h: 2300 };
const Z_MASSIMA = 2 ** 21;
const LONTANO_DAL_BORDO = 80;

export const mx = (lon) => (lon + 180) / 360;
export const my = (lat) => (1 - Math.log(Math.tan(Math.PI / 4 + Math.max(-85.0511, Math.min(85.0511, lat)) * Math.PI / 360)) / Math.PI) / 2;
const lonDi = (x) => ((x * 360 - 180 + 540) % 360 + 360) % 360 - 180;
const latDi = (y) => Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180 / Math.PI;
const SENZA_MOVIMENTO = matchMedia("(prefers-reduced-motion: reduce)");
export const fermo = () => SENZA_MOVIMENTO.matches || document.body.classList.contains("senza-movimento");
const morbida = (q) => (q < .5 ? 4 * q ** 3 : 1 - (-2 * q + 2) ** 3 / 2);

export function creaMappa(casa, { operaio, largo, vicino, vuoto = () => {}, zona = () => {}, spilloNuovo = () => {} }) {
    const strati = document.createElement("div");
    strati.className = "mv-strati";
    const linee = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    linee.setAttribute("class", "mv-linee");
    linee.setAttribute("aria-hidden", "true");
    const spilli = document.createElement("div");
    spilli.className = "mv-spilli";
    casa.prepend(strati, linee, spilli);

    let x = mx(9), y = my(43.5), z = 9000, w = 0, h = 0, d = 1;
    let margini = [0, 0, 0, 0], voci = [], sopra = null, tinte = null;
    let lastre = [], vasta = null, corso = null, meta = null, numero = 0;
    let volo = 0, inVolo = false, passo = 0, calma = 0, mosso = 0, scegliZona = false;
    let ultima = [0, 0, 0];
    const fatte = new Set();
    const vivi = new Map();

    const centroX = () => margini[3] + (w - margini[1] - margini[3]) / 2;
    const centroY = () => margini[0] + (h - margini[0] - margini[2]) / 2;
    const zMinima = () => Math.max(w, 900);
    const mezzoX = () => x + (w / 2 - centroX()) / z;
    const mezzoY = () => y + (h / 2 - centroY()) / z;
    const punto = (lat, lon) => {
        let dx = mx(lon) - x;
        dx -= Math.round(dx);
        return [dx * z + centroX(), (my(lat) - y) * z + centroY()];
    };
    const terra = (sx, sy) => [latDi((sy - centroY()) / z + y), lonDi((sx - centroX()) / z + x)];
    const frena = () => {
        z = Math.max(zMinima(), Math.min(Z_MASSIMA, z));
        x = (x % 1 + 1) % 1;
        y = Math.max(.12, Math.min(.8, y));
    };

    const lavora = new Worker(operaio, { type: "module" });
    lavora.postMessage({ contorni: { largo, vicino } });
    lavora.onmessage = ({ data }) => {
        if (data.guasto) { casa.dispatchEvent(new CustomEvent("mappa-guasta")); return; }
        if (data.arrivati) {
            for (const lastra of lastre.filter((l) => l.z >= 9000)) lastra.vecchia = true;
            fatte.clear();
            prepara();
            return;
        }
        arriva(data);
    };

    function leggiLeTinte() {
        const stile = getComputedStyle(casa);
        const di = (nome) => stile.getPropertyValue(nome).trim();
        const nuove = { mare: di("--mv-mare"), terra: di("--mv-terra"), costa: di("--mv-costa"), confine: di("--mv-confine") };
        const prova = document.createElement("i");
        casa.append(prova);
        for (const nome of Object.keys(nuove)) {
            prova.style.color = nuove[nome];
            nuove[nome] = getComputedStyle(prova).color;
        }
        prova.remove();
        if (JSON.stringify(nuove) === JSON.stringify(tinte)) return;
        tinte = nuove;
        butta();
    }

    function butta() {
        for (const lastra of lastre) lastra.tela.remove();
        vasta?.tela.remove();
        lastre = [];
        vasta = null;
        corso = null;
        fatte.clear();
        numero++;
    }

    function chiedi(quale) {
        if (corso) return;
        corso = { ...quale, numero: ++numero };
        const { w: lw, h: lh } = quale;
        lavora.postMessage({
            numero, x0: quale.x - lw / 2 / quale.z, y0: quale.y - lh / 2 / quale.z,
            z: quale.z, w: lw, h: lh, d: quale.d, tinte,
        });
    }

    function unaVolta(quale) {
        const quella = `${Math.round(quale.z)}|${quale.d}`;
        if (fatte.has(quella)) return false;
        fatte.add(quella);
        chiedi(quale);
        return true;
    }

    function arriva({ numero: di, foto, fine }) {
        if (!corso || corso.numero !== di) { foto.close(); return; }
        const quale = corso;
        corso = null;
        const tela = document.createElement("canvas");
        tela.width = foto.width;
        tela.height = foto.height;
        tela.getContext("bitmaprenderer").transferFromImageBitmap(foto);
        tela.style.width = `${quale.w}px`;
        tela.style.height = `${quale.h}px`;
        const lastra = {
            tela, z: quale.z, d: quale.d, x: quale.x, y: quale.y, vecchia: !fine,
            x0: quale.x - quale.w / 2 / quale.z, x1: quale.x + quale.w / 2 / quale.z,
            y0: quale.y - quale.h / 2 / quale.z, y1: quale.y + quale.h / 2 / quale.z,
        };
        if (quale.vasta) {
            vasta?.tela.remove();
            vasta = lastra;
            strati.prepend(tela);
        } else {
            const dopo = lastre.find((l) => l.z > lastra.z * 1.001);
            strati.insertBefore(tela, dopo?.tela || null);
            for (const l of lastre.filter((a) => a.vecchia && a.z === lastra.z && a.x === lastra.x && a.y === lastra.y)) {
                l.tela.remove();
                lastre.splice(lastre.indexOf(l), 1);
            }
            lastre.push(lastra);
            lastre.sort((a, b) => a.z - b.z);
            while (lastre.length > 9) {
                const gemella = (l) => lastre.some((a) => a !== l && Math.abs(Math.log(a.z / l.z)) < .4
                    && Math.abs(Math.log(a.z / z)) <= Math.abs(Math.log(l.z / z)) && copre(a, mezzoX(), mezzoY(), z, true));
                const peso = (l) => (l === lastra ? -1 : Math.abs(Math.log(l.z / z))
                    + (copre(l, mezzoX(), mezzoY(), z, true) ? 0 : 99) + (gemella(l) ? 50 : 0));
                const via = lastre.reduce((a, b) => (peso(b) > peso(a) ? b : a));
                via.tela.remove();
                lastre.splice(lastre.indexOf(via), 1);
            }
            if (!fermo() && quale.fina) tela.animate([{ opacity: 0 }, { opacity: 1 }], 140);
        }
        if (w && casa.isConnected) { posa(); prepara(); }
    }

    const giroDi = (lastra, X) => Math.round(X - lastra.x);
    const copre = (l, X, Y, Z, centro = false) => {
        const giro = giroDi(l, X), mw = centro ? 0 : w / 2 / Z, mh = centro ? 0 : h / 2 / Z;
        return X - mw >= l.x0 + giro - 1e-9 && X + mw <= l.x1 + giro + 1e-9
            && (Y - mh >= l.y0 - 1e-9 || l.y0 <= 0) && (Y + mh <= l.y1 + 1e-9 || l.y1 >= 1);
    };
    const buona = (X, Y, Z, da, a, densa = 0, fresca = false) => lastre.find((l) => l.z / Z > da && l.z / Z < a
        && l.d >= densa && !(fresca && l.vecchia) && copre(l, X, Y, Z));
    const larga = (X, Y, Z, densa, fina = false) => ({ x: X, y: Y, z: Z, w: Math.round(w * 1.44), h: Math.round(h * 1.5), d: densa, fina });

    function prepara() {
        if (corso || !w || !casa.isConnected || !tinte) return;
        const X = mezzoX(), Y = mezzoY(), densa = Math.min(d, 2);
        if (!vasta || Math.abs(X - vasta.x - giroDi(vasta, X)) > .2) { chiedi({ ...VASTA, x: X, d: 1, vasta: true }); return; }
        if (meta) {
            const m = meta;
            meta = null;
            if (!buona(m.x, m.y, m.z, .985, 1.015, densa)) { chiedi(larga(m.x, m.y, m.z, densa, true)); return; }
        }
        if (inVolo) return;
        if (performance.now() - mosso <= 100) {
            if (z > 3600 && !buona(X, Y, z, .36, 2.6)) chiedi(larga(X, Y, z / 1.35, 1));
            return;
        }
        if (!buona(X, Y, z, .985, 1.015, densa, true)) {
            if (unaVolta(larga(X, Y, z, densa, true))) return;
        }
        for (let Z = z / 2.1; Z > 3400; Z /= 2.1) {
            if (!buona(X, Y, Z, .62, 1.6) && unaVolta(larga(X, Y, Z, 1))) return;
        }
        if (z < 120000 && !buona(X, Y, z * 2, .7, 1.5)) unaVolta(larga(X, Y, z * 2, 1));
    }

    function posa() {
        const X = mezzoX(), Y = mezzoY();
        for (const l of vasta ? [vasta, ...lastre] : lastre) {
            const k = z / l.z, via = l !== vasta && (k < .3 || k > 9);
            if (l.via !== via) {
                l.via = via;
                l.tela.style.visibility = via ? "hidden" : "";
            }
            if (!via) l.tela.style.transform = `translate(${(l.x0 + giroDi(l, X) - X) * z + w / 2}px,${(l.y0 - Y) * z + h / 2}px) scale(${k})`;
        }
    }

    function raccolti() {
        const fuori = [];
        const tutti = voci.map((voce) => ({ ...voce, p: punto(voce.lat, voce.lon) }))
            .sort((a, b) => (b.su ? 1 : 0) - (a.su ? 1 : 0) || b.scatti - a.scatti);
        for (const voce of tutti) {
            const sotto = !voce.su && !voce.piccolo && fuori.find((g) => !g.su && !g.piccolo && Boolean(g.ignoto) === Boolean(voce.ignoto)
                && Math.hypot(g.p[0] - voce.p[0], g.p[1] - voce.p[1]) < 62);
            if (sotto) {
                sotto.scatti += voce.scatti;
                sotto.dentro.push(voce);
            } else fuori.push({ ...voce, dentro: [voce] });
        }
        return fuori;
    }

    function spillo(chiave) {
        const tasto = document.createElement("button");
        tasto.type = "button";
        tasto.className = "mv-spillo";
        tasto.innerHTML = '<span><img alt=""><em></em></span><b></b>';
        vivi.set(chiave, tasto);
        spilli.append(tasto);
        spilloNuovo(tasto);
        return tasto;
    }

    function mettiGliSpilli() {
        const visti = new Set();
        for (const g of raccolti()) {
            const chiave = g.dentro.map((v) => v.chiave).sort().join();
            visti.add(chiave);
            const tasto = vivi.get(chiave) || spillo(chiave);
            if (tasto.foto !== g.foto) {
                tasto.foto = g.foto;
                const foto = tasto.querySelector("img");
                if (g.foto) foto.src = g.foto;
                else foto.removeAttribute("src");
            }
            const nome = g.ignoto ? "" : g.dentro.length > 1 ? `${g.nome} e altri ${g.dentro.length - 1}` : g.nome;
            const firma = `${g.su}|${g.ignoto}|${g.piccolo}|${g.scatti}|${nome}`;
            if (tasto.firma !== firma) {
                tasto.firma = firma;
                tasto.classList.toggle("su", Boolean(g.su));
                tasto.classList.toggle("ignoto", Boolean(g.ignoto));
                tasto.classList.toggle("piccolo", Boolean(g.piccolo));
                tasto.querySelector("em").textContent = g.ignoto ? "?" : g.scatti.toLocaleString("it-IT");
                tasto.querySelector("b").textContent = nome;
                tasto.setAttribute("aria-label", `${nome || "Scatti senza luogo"}, ${g.scatti.toLocaleString("it-IT")} ${g.scatti === 1 ? "scatto" : "scatti"}`);
                tasto.largo = nome.length * (g.piccolo ? 3.8 : 4.2) + 5;
            }
            tasto.gruppo = g;
            tasto.style.transform = `translate(${g.p[0]}px,${g.p[1]}px)`;
            const fuori = g.p[0] < -LONTANO_DAL_BORDO || g.p[1] < -LONTANO_DAL_BORDO || g.p[0] > w + LONTANO_DAL_BORDO || g.p[1] > h + LONTANO_DAL_BORDO;
            if (tasto.hidden !== fuori) tasto.hidden = fuori;
        }
        for (const [chiave, tasto] of vivi) {
            if (visti.has(chiave)) continue;
            vivi.delete(chiave);
            tasto.remove();
        }
        nomiSenzaIncroci();
    }

    function nomiSenzaIncroci() {
        const acceso = [...vivi.values()].find((t) => t.gruppo.su && !t.gruppo.piccolo);
        const scritta = (t) => [t.gruppo.p[0], t.gruppo.p[1] + (t.gruppo.su ? 50 : t.gruppo.piccolo ? 17 : 43), t.largo];
        const presi = acceso ? [scritta(acceso)] : [];
        for (const t of vivi.values()) {
            if (t === acceso || t.hidden) { t.classList.remove("muto", "coperto"); continue; }
            const { p } = t.gruppo, mia = scritta(t);
            const coperto = Boolean(acceso) && Boolean(t.gruppo.piccolo) && Math.hypot(p[0] - acceso.gruppo.p[0], p[1] - acceso.gruppo.p[1]) < 48;
            const muto = coperto || presi.some((q) => Math.abs(q[0] - mia[0]) < q[2] + mia[2] && Math.abs(q[1] - mia[1]) < 17)
                || Boolean(acceso) && Math.abs(mia[0] - acceso.gruppo.p[0]) < 36 + mia[2] && Math.abs(mia[1] - acceso.gruppo.p[1]) < 42;
            t.classList.toggle("muto", muto);
            t.classList.toggle("coperto", coperto);
            if (!muto) presi.push(mia);
        }
    }

    function disegna() {
        passo = 0;
        if (!w || !casa.isConnected) return;
        if (ultima[0] !== x || ultima[1] !== y || ultima[2] !== z) {
            ultima = [x, y, z];
            fatte.clear();
            mosso = performance.now();
        }
        posa();
        prepara();
        clearTimeout(calma);
        calma = setTimeout(prepara, 120);
        sopra?.(linee, punto);
        mettiGliSpilli();
    }
    const ridisegna = () => { passo ||= requestAnimationFrame(disegna); };
    const basta = () => {
        cancelAnimationFrame(volo);
        inVolo = false;
        meta = null;
    };

    function vola(lat, lon, quanto, durata = 760) {
        basta();
        const da = [x, y, z], z1 = Math.max(zMinima(), Math.min(Z_MASSIMA, quanto));
        let x1 = mx(lon);
        x1 -= Math.round(x1 - x);
        const y1 = my(lat);
        if (fermo() || !w || durata <= 0) {
            [x, y, z] = [x1, y1, z1];
            frena();
            ridisegna();
            return;
        }
        const giu = Math.min(.62, Math.hypot(x1 - da[0], y1 - da[1]) * Math.min(da[2], z1) / w * .32);
        meta = { x: x1 + (w / 2 - centroX()) / z1, y: y1 + (h / 2 - centroY()) / z1, z: z1 };
        inVolo = true;
        let inizio = 0;
        const avanti = (ora) => {
            inizio ||= ora;
            const q = Math.min(1, Math.max(0, ora - inizio) / durata), e = morbida(q);
            const base = da[2] * (z1 / da[2]) ** e;
            const k = Math.abs(z1 / da[2] - 1) < .02 ? e : (1 / base - 1 / da[2]) / (1 / z1 - 1 / da[2]);
            x = da[0] + (x1 - da[0]) * k;
            y = da[1] + (y1 - da[1]) * k;
            z = Math.max(zMinima(), base * (1 - giu * Math.sin(Math.PI * e)));
            if (q >= 1) {
                inVolo = false;
                frena();
            }
            disegna();
            if (q < 1) volo = requestAnimationFrame(avanti);
        };
        volo = requestAnimationFrame(avanti);
    }

    function inquadra(punti, durata = 700, tetto = 26000) {
        if (!punti.length || !w) return;
        const X = punti.map((p) => mx(p[1])), Y = punti.map((p) => my(p[0]));
        const x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y);
        const quanto = Math.min(tetto, (w - margini[1] - margini[3] - 150) / Math.max(x1 - x0, 1e-7),
            (h - margini[0] - margini[2] - 150) / Math.max(y1 - y0, 1e-7));
        vola(latDi((y0 + y1) / 2), lonDi((x0 + x1) / 2), quanto, durata);
    }

    function zoom(quanto, sx = centroX(), sy = centroY(), durata = 240) {
        basta();
        const z0 = z, z1 = Math.max(zMinima(), Math.min(Z_MASSIMA, z * quanto));
        const X = (sx - centroX()) / z + x, Y = (sy - centroY()) / z + y;
        const inizio = performance.now();
        const avanti = (ora) => {
            const q = fermo() ? 1 : Math.min(1, Math.max(0, ora - inizio) / durata);
            z = z0 * (z1 / z0) ** (1 - (1 - q) ** 3);
            x = X - (sx - centroX()) / z;
            y = Y - (sy - centroY()) / z;
            frena();
            disegna();
            if (q < 1) volo = requestAnimationFrame(avanti);
        };
        volo = requestAnimationFrame(avanti);
    }

    let presa = null, riquadro = null;
    casa.addEventListener("pointerdown", (evento) => {
        if (evento.button || evento.target.closest("button, a, form, [data-sulla-mappa]")) return;
        const r = casa.getBoundingClientRect();
        basta();
        casa.setPointerCapture(evento.pointerId);
        presa = {
            x: evento.clientX, y: evento.clientY, da: [x, y], sx: evento.clientX - r.left, sy: evento.clientY - r.top,
            mossa: false, zona: scegliZona || evento.shiftKey, vx: 0, vy: 0, quando: performance.now(), ux: evento.clientX, uy: evento.clientY,
        };
    });
    casa.addEventListener("pointermove", (evento) => {
        if (!presa) return;
        const dx = evento.clientX - presa.x, dy = evento.clientY - presa.y;
        if (!presa.mossa && Math.hypot(dx, dy) < 4) return;
        presa.mossa = true;
        if (presa.zona) {
            if (!riquadro) {
                riquadro = document.createElement("div");
                riquadro.className = "mv-riquadro";
                casa.append(riquadro);
            }
            riquadro.style.cssText = `left:${Math.min(presa.sx, presa.sx + dx)}px;top:${Math.min(presa.sy, presa.sy + dy)}px;width:${Math.abs(dx)}px;height:${Math.abs(dy)}px`;
            return;
        }
        casa.classList.add("mv-tira");
        const ora = performance.now(), tempo = Math.max(8, ora - presa.quando);
        presa.vx = .6 * presa.vx + .4 * (evento.clientX - presa.ux) / tempo;
        presa.vy = .6 * presa.vy + .4 * (evento.clientY - presa.uy) / tempo;
        presa.quando = ora;
        presa.ux = evento.clientX;
        presa.uy = evento.clientY;
        x = presa.da[0] - dx / z;
        y = presa.da[1] - dy / z;
        frena();
        ridisegna();
    });
    const lascia = (evento) => {
        if (!presa) return;
        const p = presa;
        presa = null;
        casa.classList.remove("mv-tira");
        if (riquadro) {
            const fx = p.sx + evento.clientX - p.x, fy = p.sy + evento.clientY - p.y;
            const [nord, ovest] = terra(Math.min(p.sx, fx), Math.min(p.sy, fy));
            const [sud, est] = terra(Math.max(p.sx, fx), Math.max(p.sy, fy));
            riquadro.remove();
            riquadro = null;
            if (evento.type === "pointerup") zona([sud, ovest, nord, est]);
            return;
        }
        if (evento.type !== "pointerup") return;
        if (!p.mossa) { vuoto(...terra(p.sx, p.sy)); return; }
        if (performance.now() - p.quando > 60 || fermo()) return;
        let { vx, vy } = p, prima = performance.now();
        const scivola = (ora) => {
            const tempo = Math.min(40, Math.max(0, ora - prima));
            prima = ora;
            x -= vx * tempo / z;
            y -= vy * tempo / z;
            vx *= .994 ** tempo;
            vy *= .994 ** tempo;
            frena();
            disegna();
            if (Math.hypot(vx, vy) > .03) volo = requestAnimationFrame(scivola);
        };
        volo = requestAnimationFrame(scivola);
    };
    casa.addEventListener("pointerup", lascia);
    casa.addEventListener("pointercancel", lascia);
    casa.addEventListener("wheel", (evento) => {
        if (evento.target.closest("[data-sulla-mappa]")) return;
        evento.preventDefault();
        const r = casa.getBoundingClientRect();
        const riga = evento.deltaMode === 1 ? 33 : 1;
        zoom(Math.exp(-Math.max(-160, Math.min(160, evento.deltaY * riga)) * .0042), evento.clientX - r.left, evento.clientY - r.top, 180);
    }, { passive: false });
    casa.addEventListener("dblclick", (evento) => {
        if (evento.target.closest("button, a, form, [data-sulla-mappa]")) return;
        const r = casa.getBoundingClientRect();
        zoom(evento.shiftKey ? 1 / 2.4 : 2.4, evento.clientX - r.left, evento.clientY - r.top);
    });

    const misura = () => {
        const r = casa.getBoundingClientRect(), densa = devicePixelRatio || 1;
        if (!r.width) return;
        if (r.width !== w || r.height !== h || densa !== d) {
            [w, h, d] = [r.width, r.height, densa];
            butta();
            leggiLeTinte();
            frena();
        }
        ridisegna();
    };
    new ResizeObserver(misura).observe(casa);
    const ricolora = () => { leggiLeTinte(); ridisegna(); };
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", ricolora);
    new MutationObserver(ricolora).observe(document.documentElement, { attributes: true, attributeFilter: ["data-tema", "data-theme", "class"] });
    leggiLeTinte();

    return {
        spilli, punto, vola, inquadra, zoom, ridisegna, misura,
        quanto: () => z,
        poni(lat, lon, quanto) { basta(); x = mx(lon); y = my(lat); z = quanto; frena(); ridisegna(); },
        mostra(nuove, bordi, disegno = null) {
            voci = nuove;
            margini = bordi;
            sopra = disegno;
            linee.replaceChildren();
            misura();
        },
        voci(nuove) { voci = nuove; ridisegna(); },
        zone(accese) { scegliZona = accese; casa.classList.toggle("mv-sceglie", accese); },
        chiudi() { lavora.terminate(); },
    };
}
