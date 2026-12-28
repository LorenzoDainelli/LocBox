export const ARANCIO = "#FF8A66";
const ARANCIO_SCRITTO = "#A83A12";
const CROMA = 0.1515;
const STACCO = 0.0432;
const STACCO_CHIARO = 0.0378;
const RADIANTE = Math.PI / 180;

const fra = (a, b, x) => Math.max(a, Math.min(b, x));
const lineare = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const gamma = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);

export const rgb = (codice) => [1, 3, 5].map((i) => parseInt(codice.slice(i, i + 2), 16));
export const codiceDi = (valori) => `#${valori.map((v) => fra(0, 255, Math.round(v)).toString(16).padStart(2, "0")).join("").toUpperCase()}`;

function lab(codice) {
    const [r, g, b] = rgb(codice).map((v) => lineare(v / 255));
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [
        0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
    ];
}

function luci(L, a, b) {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    return [
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    ];
}

export const daLab = (L, a, b) => luci(L, a, b).map((v) => gamma(fra(0, 1, v)) * 255);

function lch(codice) {
    const [L, a, b] = lab(codice);
    return [L, Math.hypot(a, b), (Math.atan2(b, a) / RADIANTE + 360) % 360];
}

const daLch = (L, C, h) => codiceDi(daLab(L, C * Math.cos(h * RADIANTE), C * Math.sin(h * RADIANTE)));

function luce(codice) {
    const [r, g, b] = rgb(codice).map((v) => lineare(v / 255));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrasto(uno, altro) {
    const [alta, bassa] = [luce(uno), luce(altro)].sort((x, y) => y - x);
    return (alta + 0.05) / (bassa + 0.05);
}

function tetto(L, h) {
    const c = Math.cos(h * RADIANTE);
    const s = Math.sin(h * RADIANTE);
    const kl = 0.3963377774 * c + 0.2158037573 * s;
    const km = -0.1055613458 * c - 0.0638541728 * s;
    const ks = -0.0894841775 * c - 1.291485548 * s;
    const dentro = (v) => v >= -0.0004 && v <= 1.0004;
    const ciSta = (x) => {
        const l = (L + x * kl) ** 3;
        const m = (L + x * km) ** 3;
        const n = (L + x * ks) ** 3;
        return dentro(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * n)
            && dentro(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * n)
            && dentro(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * n);
    };
    if (ciSta(CROMA)) return CROMA;
    let basso = 0;
    let alto = CROMA;
    for (let i = 0; i < 12; i += 1) {
        const meta = (basso + alto) / 2;
        if (ciSta(meta)) basso = meta;
        else alto = meta;
    }
    return basso;
}

const GRADI = 361;
const tavola = new Float32Array(21 * GRADI).fill(-1);

function casella(i, j) {
    const quale = i * GRADI + j;
    if (tavola[quale] < 0) tavola[quale] = tetto(0.71 + i * 0.01, j);
    return tavola[quale];
}

function tettoVeloce(L, h) {
    const y = fra(0, 19.999, (L - 0.71) * 100);
    const x = fra(0, 359.999, ((h % 360) + 360) % 360);
    const i = Math.floor(y);
    const j = Math.floor(x);
    const p = y - i;
    const q = x - j;
    return (casella(i, j) * (1 - q) + casella(i, j + 1) * q) * (1 - p)
        + (casella(i + 1, j) * (1 - q) + casella(i + 1, j + 1) * q) * p;
}

const piuScuro = (C) => 0.72 + 0.14 * Math.max(0, 1 - C / 0.07) ** 2;
const piuChiaro = (C) => 0.84 + 0.06 * Math.max(0, 1 - C / 0.07) ** 2;

const GIRO = Array.from({ length: 120 }, (_, k) => [Math.cos(k * Math.PI / 60), Math.sin(k * Math.PI / 60)]);

function scosta(L, a, b, vietati, distanza, massimo) {
    let punto = [a, b];
    for (const [altra, va, vb] of vietati) {
        const resto = distanza ** 2 - (L - altra) ** 2;
        if (resto <= 0) continue;
        const raggio = Math.sqrt(resto);
        if (Math.hypot(punto[0] - va, punto[1] - vb) >= raggio) continue;
        let migliore = null;
        let vicina = Infinity;
        for (let k = 0; k < 120; k += 1) {
            const x = va + (raggio + 0.0016) * GIRO[k][0];
            const y = vb + (raggio + 0.0016) * GIRO[k][1];
            if (Math.hypot(x, y) > massimo(L, Math.atan2(y, x) / RADIANTE) + 0.0004) continue;
            const quanto = Math.hypot(x - punto[0], y - punto[1]);
            if (quanto < vicina) {
                vicina = quanto;
                migliore = [x, y];
            }
        }
        if (migliore) punto = migliore;
    }
    return punto;
}

const RISERVATI = [lab("#FF8A8A"), lab("#7CCB94")];
const RISERVATI_CHIARI = [lab("#B3261E"), lab("#2C7343")];

export function punto(tinta, forza, chiarezza) {
    let C = forza * CROMA;
    let L = 0.8;
    for (let i = 0; i < 5; i += 1) {
        L = piuScuro(C) + chiarezza * (piuChiaro(C) - piuScuro(C));
        C = forza * tettoVeloce(L, tinta);
    }
    return [L, ...scosta(L, C * Math.cos(tinta * RADIANTE), C * Math.sin(tinta * RADIANTE), RISERVATI, STACCO, tettoVeloce)];
}

export const colore = (tinta, forza, chiarezza) => codiceDi(daLab(...punto(tinta, forza, chiarezza)));

export function dove(codice) {
    const [L, C, h] = lch(codice);
    return {
        tinta: C < 0.004 ? null : h,
        forza: fra(0, 1, C / tettoVeloce(L, h)),
        chiarezza: fra(0, 1, (L - piuScuro(C)) / (piuChiaro(C) - piuScuro(C))),
    };
}

export function adatta(codice) {
    const [L0, C0, h] = lch(codice);
    const vicino = C0 <= tettoVeloce(L0, h) + 0.004 && C0 < CROMA + 0.001
        && L0 >= piuScuro(C0) - 0.003 && L0 <= piuChiaro(C0) + 0.003;
    let scelto = [L0, C0];
    if (!vicino) {
        let costo = Infinity;
        for (let L = 0.72; L <= 0.9001; L += 0.0025) {
            const minimo = 0.07 * (1 - Math.sqrt((L - 0.72) / 0.14));
            const massimo = L > 0.84 ? 0.07 * (1 - Math.sqrt((L - 0.84) / 0.06)) : Infinity;
            const C = Math.min(Math.max(Math.min(C0, tettoVeloce(L, h)), minimo || 0), Math.max(0, massimo));
            const quanto = (L - L0) ** 2 + ((C0 < 0.02 ? 60 : 10) * (C - C0)) ** 2;
            if (quanto < costo) {
                costo = quanto;
                scelto = [L, C];
            }
        }
    }
    const [L, C] = scelto;
    const da = [C * Math.cos(h * RADIANTE), C * Math.sin(h * RADIANTE)];
    const [a, b] = scosta(L, ...da, RISERVATI, STACCO, tettoVeloce);
    return vicino && a === da[0] && b === da[1] ? codice.toUpperCase() : codiceDi(daLab(L, a, b));
}

function scritto(codice) {
    if (codice === ARANCIO) return ARANCIO_SCRITTO;
    const [, C, h] = lch(codice);
    for (let L = 0.62 - 0.2 * Math.max(0, 1 - C / 0.05); L > 0.2; L -= 0.004) {
        const c = Math.min(C, tetto(L, h));
        const [a, b] = scosta(L, c * Math.cos(h * RADIANTE), c * Math.sin(h * RADIANTE), RISERVATI_CHIARI, STACCO_CHIARO, tetto);
        const prova = codiceDi(daLab(L, a, b));
        if (contrasto(prova, "#DFE3E3") >= 4.7) return prova;
    }
    return "#17191A";
}

function sulChiaro(codice) {
    if (codice === ARANCIO) return codice;
    const [L0, C, h] = lch(codice);
    let prova = codice;
    for (let L = L0; L > 0.4; L -= 0.003) {
        if (contrasto(prova, "#F5F6F6") >= 2.139) return prova;
        prova = daLch(L, Math.min(C, tetto(L, h)), h);
    }
    return codice;
}

export const treColori = (codice) => [sulChiaro(codice), codice, scritto(codice)];
