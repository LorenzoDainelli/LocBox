import { natale } from "./natale_scene.js";

let scena;

onmessage = ({ data }) => {
    if (data.tela) scena = natale(data.tela, (detto) => postMessage(detto));
    else scena.ordine(data);
};
