const VISTE = ["satelliti", "rami", "originale"];
let fabbrica = null;

export function vista() {
    if (!fabbrica) return "originale";
    let scritta = null;
    try { scritta = localStorage.getItem("albero.vista"); } catch (errore) {  }
    return VISTE.includes(scritta) ? scritta : VISTE[0];
}

export const usa = (nuova) => { fabbrica = nuova; };
export const collega = (albero) => (fabbrica ? fabbrica(albero, vista()) : null);
