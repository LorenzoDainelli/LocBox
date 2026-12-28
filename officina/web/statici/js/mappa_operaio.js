const TELA = 4096;
const FONDO = 0.9666;
const DA_VICINO = 9000;
const GIRO = 360, MEZZO_GIRO = 180;
const contorni = { largo: null, vicino: null };

const mx = (lon) => (lon + 180) / 360;
const my = (lat) => (1 - Math.log(Math.tan(Math.PI / 4 + Math.max(-85.0511, Math.min(85.0511, lat)) * Math.PI / 360)) / Math.PI) / 2;

function linea(delta, q, chiusa) {
    const punti = new Float64Array(delta.length + (chiusa ? 2 : 0));
    let lon = 0, lat = 0, ovest = 9, est = -9, nord = 9, sud = -9;
    for (let i = 0; i < delta.length; i += 2) {
        lon += i && delta[i] > MEZZO_GIRO * q ? delta[i] - GIRO * q : i && delta[i] < -MEZZO_GIRO * q ? delta[i] + GIRO * q : delta[i];
        lat += delta[i + 1];
        const x = mx(lon / q), y = my(lat / q);
        punti[i] = x;
        punti[i + 1] = y;
        if (x < ovest) ovest = x;
        if (x > est) est = x;
        if (y < nord) nord = y;
        if (y > sud) sud = y;
    }
    if (chiusa) {
        punti[delta.length] = punti[0];
        punti[delta.length + 1] = punti[1];
    }
    return { punti, ovest, est, nord, sud };
}

async function leggi(quale, dove) {
    const risposta = await fetch(dove);
    if (!risposta.ok) throw new Error(String(risposta.status));
    const grezzo = await risposta.json();
    const q = grezzo.q || 100;
    contorni[quale] = {
        terra: (grezzo.terra || []).map((anello) => linea(anello, q, true)),
        confini: (grezzo.confini || []).map((tratto) => linea(tratto, q, false)),
    };
}

function taglia(strato, x0, y0, x1, y1, scala) {
    const terra = new Path2D(), costa = new Path2D(), confini = new Path2D();
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const vicini = (.6 / scala) ** 2;
    const lato = (x, y) => (x < x0 ? 1 : x > x1 ? 2 : 0) | (y < y0 ? 4 : y > y1 ? 8 : 0);
    const segui = (riga, giro, chiusa) => {
        if (riga.est + giro < x0 || riga.ovest + giro > x1 || riga.sud < y0 || riga.nord > y1) return;
        if (chiusa && Math.max(riga.est - riga.ovest, riga.sud - riga.nord) < .7 / scala) return;
        const { punti } = riga;
        const quanti = punti.length;
        const bordo = chiusa ? costa : confini;
        let ux = 0, uy = 0, fuori = 0, primo = true, saltato = null;
        const metti = (x, y) => {
            const X = (x - cx) * TELA, Y = (y - cy) * TELA;
            if (primo) {
                if (chiusa) terra.moveTo(X, Y);
                bordo.moveTo(X, Y);
                primo = false;
            } else {
                if (chiusa) terra.lineTo(X, Y);
                const qui = x - giro, prima = ux - giro;
                const sulTaglio = chiusa && (Math.abs(prima - qui) < 3e-5 && (Math.abs(qui) < 3e-5 || Math.abs(qui - 1) < 3e-5)
                    || y > FONDO && uy > FONDO);
                if (sulTaglio) bordo.moveTo(X, Y);
                else bordo.lineTo(X, Y);
            }
            ux = x;
            uy = y;
        };
        for (let i = 0; i < quanti; i += 2) {
            const x = punti[i] + giro, y = punti[i + 1], q = lato(x, y);
            if (!primo && i < quanti - 2) {
                if (q & fuori) {
                    saltato = [x, y];
                    fuori &= q;
                    continue;
                }
                if (!saltato && (x - ux) ** 2 + (y - uy) ** 2 < vicini) continue;
            }
            if (saltato) {
                metti(...saltato);
                saltato = null;
            }
            metti(x, y);
            fuori = q;
        }
    };
    for (let giro = Math.floor(x0) - 1; giro <= Math.floor(x1) + 1; giro++) {
        for (const riga of strato.terra) segui(riga, giro, true);
        for (const riga of strato.confini) segui(riga, giro, false);
    }
    return { terra, costa, confini, cx, cy };
}

function stampa({ numero, x0, y0, z, w, h, d, tinte }) {
    const strato = z >= DA_VICINO && contorni.vicino || contorni.largo || contorni.vicino;
    const tela = new OffscreenCanvas(Math.round(w * d), Math.round(h * d));
    const c = tela.getContext("2d", { alpha: false });
    c.fillStyle = tinte.mare;
    c.fillRect(0, 0, tela.width, tela.height);
    if (strato) {
        const via = taglia(strato, x0 - 8 / z, Math.max(0, y0 - 8 / z), x0 + (w + 8) / z, Math.min(1, y0 + (h + 8) / z), z);
        const k = z / TELA;
        c.setTransform(d * k, 0, 0, d * k, d * (via.cx - x0) * z, d * (via.cy - y0) * z);
        c.lineJoin = "round";
        c.fillStyle = tinte.terra;
        c.fill(via.terra, "evenodd");
        c.lineWidth = 1 / k;
        c.strokeStyle = tinte.confine;
        c.stroke(via.confini);
        c.strokeStyle = tinte.costa;
        c.stroke(via.costa);
    }
    const foto = tela.transferToImageBitmap();
    postMessage({ numero, foto, fine: Boolean(contorni.vicino) || z < DA_VICINO }, [foto]);
}

let pronti = null;

onmessage = async ({ data }) => {
    if (data.contorni) {
        pronti = leggi("largo", data.contorni.largo).catch(() => postMessage({ guasto: true }));
        await pronti;
        leggi("vicino", data.contorni.vicino).then(() => postMessage({ arrivati: true }), () => null);
        return;
    }
    await pronti;
    stampa(data);
};
