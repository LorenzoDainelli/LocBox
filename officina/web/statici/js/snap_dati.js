import { chiedi, manda } from "./comune.js";

export const FILTRI = { tutti: "Da scegliere", dubbi: "Da controllare", gia: "Già in LocBox", si: "Tenuti", no: "Scartati" };
export const CHI = ["Miei e ricevuti", "Solo miei", "Solo ricevuti"];

const ATTESA_FRA_DUE = 600;
const GIORNO = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "long", year: "numeric" });
const ORA = new Intl.DateTimeFormat("it-IT", { hour: "numeric", minute: "2-digit" });

export class Snap {
    constructor() {
        this.voci = [];
        this.per = new Map();
        this.fila = Promise.resolve();
        this.disfatti = [];
        this.guaio = () => {};
    }

    async leggi() {
        const dati = await chiedi("/api/snap/elenco");
        this.coppie = dati.coppie;
        this.tutte = dati.snap;
        this.per = new Map(dati.snap.map((x) => [x.id, x]));
        for (const x of dati.snap) {
            const quando = new Date(x.quando * 1000);
            x.giorno = GIORNO.format(quando);
            x.ora = ORA.format(quando);
        }
        this.ricomponi();
    }

    ricomponi() {
        this.dopo = new Map();
        for (const x of this.tutte) if (x.unito_a !== null && this.per.has(x.unito_a)) this.dopo.set(x.unito_a, x);
        this.voci = this.tutte.filter((x) => x.unito_a === null || !this.per.has(x.unito_a));
        const capo = new Map();
        for (const x of this.voci) {
            x.parti = [x];
            while (this.dopo.has(x.parti.at(-1).id)) x.parti.push(this.dopo.get(x.parti.at(-1).id));
            x.tempi = x.parti.flatMap((p) => p.durate);
            x.durata = x.tempi.reduce((a, b) => a + b, 0);
            x.scritte = [];
            let gia = 0;
            for (const p of x.parti) {
                x.scritte.push(...p.strati.map((n) => gia + n));
                gia += p.durate.length;
            }
            x.coppia = null;
            x.attende = false;
            capo.set(x.parti.at(-1).id, x);
        }
        for (const c of this.coppie) {
            if (c.risposta) continue;
            const prima = capo.get(c.prima);
            const dopo = this.per.get(c.dopo);
            if (!prima || prima.coppia || prima === dopo || !dopo.parti || dopo.unito_a !== null) continue;
            prima.coppia = { ...c, voce: dopo };
            dopo.attende = true;
        }
    }

    coppia(c) {
        return this.coppie.find((d) => d.prima === c.prima && d.dopo === c.dopo);
    }

    prossimo(x) {
        const ultimo = x.parti.at(-1);
        return this.voci.slice(this.voci.indexOf(x) + 1).find((v) => v.video && !v.rovinato && v.gia !== "sicuro"
            && v.quando - ultimo.quando <= ATTESA_FRA_DUE && Math.abs(v.forma - x.forma) < .02
            && (v.mio === null || x.mio === null || v.mio === x.mio));
    }

    async taglia(x, dopo) {
        await this.fila;
        let gia = 0;
        const parte = x.parti.find((p) => (gia += p.durate.length) >= dopo);
        if (gia > dopo) {
            const { pezzi } = await manda(`/api/snap/${parte.id}/pezzi`);
            for (const fatto of this.disfatti) for (const c of fatto.coppie) if (c.prima === parte.id) c.prima = pezzi.at(-1);
            await this.leggi();
        }
        let prima = this.per.get(x.id);
        for (let n = prima.durate.length; n < dopo; n += prima.durate.length) prima = this.dopo.get(prima.id);
        this.fai([], [{ prima: prima.id, dopo: this.dopo.get(prima.id).id, risposta: "no" }], x.id);
        await this.fila;
    }

    domanda(x) {
        if (x.scelta !== null) return "";
        if (x.scritta_dubbia && x.scritte.length) return "scritta";
        if (x.coppia) return "pezzi";
        return x.gia === "forse" ? "stesso" : "";
    }

    va(x, filtro) {
        if (x.attende && !x.coppia) return false;
        const gia = x.gia === "sicuro";
        if (filtro === "si" || filtro === "no") return x.scelta === filtro;
        if (x.scelta !== null) return false;
        const domanda = this.domanda(x);
        if (filtro === "dubbi") return Boolean(domanda);
        return !domanda && gia === (filtro === "gia");
    }

    lista(filtro, chi) {
        return this.voci.filter((x) => this.va(x, filtro) && (!chi || x.mio === (chi === 1)));
    }

    cambia(snap, coppie = []) {
        const prima = {
            snap: snap.map((v) => Object.fromEntries(Object.keys(v).map((k) => [k, this.per.get(v.id)[k]]))),
            coppie: coppie.map((c) => {
                const nota = this.coppia(c);
                return { ...c, risposta: nota ? nota.risposta : this.per.get(c.dopo).unito_a === c.prima ? "si" : "no" };
            }),
        };
        for (const c of coppie) {
            const dopo = this.per.get(c.dopo);
            if (c.risposta === "si") prima.snap.push({ id: c.dopo, scelta: dopo.scelta });
        }
        this.metti(snap, coppie);
        return prima;
    }

    metti(snap, coppie) {
        for (const c of coppie) {
            const nota = this.coppia(c);
            if (nota) nota.risposta = c.risposta;
            else this.coppie.push({ ...c });
            const dopo = this.per.get(c.dopo);
            if (c.risposta === "si") Object.assign(dopo, { unito_a: c.prima, scelta: null });
            else if (dopo.unito_a === c.prima) dopo.unito_a = null;
        }
        for (const v of snap) Object.assign(this.per.get(v.id), v);
        if (coppie.length) this.ricomponi();
        this.salva({ snap, coppie });
    }

    salva(corpo) {
        this.fila = this.fila.then(() => manda("/api/snap/scelte", corpo)).catch((errore) => this.guaio(errore));
    }

    fai(snap, coppie = [], cur = null) {
        this.disfatti.push({ ...this.cambia(snap, coppie), cur });
    }

    annulla() {
        const ultimo = this.disfatti.pop();
        if (!ultimo) return null;
        if (ultimo.coppie.length) this.metti([], ultimo.coppie);
        if (ultimo.snap.length) this.metti(ultimo.snap, []);
        return ultimo.cur ?? ultimo.snap[0]?.id ?? null;
    }
}
