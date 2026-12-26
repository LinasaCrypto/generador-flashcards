import { $, conEspera, conectarPrompt, crear, descargar, leerFormulario, pedir } from "./comun.js";

let tarjetas = [];
let indice = 0;
let reverso = false;
let preguntas = [];
let corregido = false;

const actualizarPrompt = conectarPrompt(() => pedir(`/api/prompt?${new URLSearchParams({
  tipo: $("tipo").value, dificultad: $("dificultad").value, cantidad: $("cantidad").value,
})}`));
for (const id of ["tipo", "dificultad", "cantidad"]) $(id).addEventListener("change", actualizarPrompt);

// --- Flashcards ---

function pintarTarjeta() {
  const tarjeta = tarjetas[indice];
  $("cara").textContent = reverso ? "Respuesta" : "Pregunta (pulsa para ver la respuesta)";
  $("contenido").textContent = reverso ? tarjeta.reverso : tarjeta.frente;
  $("posicion").textContent = `${indice + 1} de ${tarjetas.length}`;
  $("anterior").disabled = indice === 0;
  $("siguiente").disabled = indice === tarjetas.length - 1;
}

function mover(paso) {
  indice += paso;
  reverso = false;
  pintarTarjeta();
}

$("tarjeta").addEventListener("click", () => { reverso = !reverso; pintarTarjeta(); });
$("anterior").addEventListener("click", () => mover(-1));
$("siguiente").addEventListener("click", () => mover(1));
$("exportar").addEventListener("click", () => {
  const celda = (texto) => `"${texto.replaceAll('"', '""')}"`;
  const filas = tarjetas.map((t) => `${celda(t.frente)},${celda(t.reverso)}`);
  descargar("flashcards.csv", filas.join("\n") + "\n", "text/csv;charset=utf-8");
});

// --- Cuestionario ---

function pintarPregunta(pregunta, numero) {
  const grupo = crear("fieldset", "", "pregunta");
  grupo.append(crear("legend", `${numero + 1}. ${pregunta.enunciado}`));
  pregunta.opciones.forEach((opcion, i) => {
    const etiqueta = crear("label");
    const radio = crear("input");
    radio.type = "radio";
    radio.name = `p${numero}`;
    radio.value = i;
    radio.required = true;
    etiqueta.append(radio, crear("span", opcion));
    grupo.append(etiqueta);
  });
  return grupo;
}

function empezarCuestionario() {
  corregido = false;
  $("preguntas").replaceChildren(...preguntas.map(pintarPregunta));
  $("nota").textContent = "";
  $("corregir").textContent = "Corregir";
}

$("cuestionario").addEventListener("submit", (evento) => {
  evento.preventDefault();
  if (corregido) {
    empezarCuestionario();
    return;
  }
  let aciertos = 0;
  [...$("preguntas").children].forEach((grupo, n) => {
    const { correcta, explicacion } = preguntas[n];
    const elegida = Number(grupo.querySelector(":checked").value);
    if (elegida === correcta) aciertos += 1;
    grupo.querySelectorAll("label").forEach((etiqueta, i) => {
      if (i === correcta) etiqueta.classList.add("bien");
      else if (i === elegida) etiqueta.classList.add("mal");
      etiqueta.firstChild.disabled = true;
    });
    grupo.append(crear("p", `${elegida === correcta ? "✓ Correcto." : "✗ Incorrecto."} ${explicacion}`, "suave"));
  });
  corregido = true;
  $("nota").textContent = `Acertaste ${aciertos} de ${preguntas.length}`;
  $("corregir").textContent = "Intentar de nuevo";
});

// --- Creación ---

$("formulario").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const datos = leerFormulario(evento.target);
  const tipo = $("tipo").value;
  conEspera($("enviar"), "Creando…", async () => {
    if (!datos.has("archivo") && !$("texto").value.trim()) {
      throw new Error("Pega tus apuntes o sube un archivo.");
    }
    const material = await pedir(`/api/${tipo}`, { method: "POST", body: datos });
    $("vacio").hidden = true;
    $("flashcards").hidden = tipo !== "flashcards";
    $("cuestionario").hidden = tipo !== "cuestionario";
    if (tipo === "flashcards") {
      tarjetas = material.tarjetas;
      $("titulo-tarjetas").textContent = material.titulo;
      indice = 0;
      mover(0);
    } else {
      preguntas = material.preguntas;
      $("titulo-cuestionario").textContent = material.titulo;
      empezarCuestionario();
    }
    $("resultado").scrollIntoView({ block: "nearest" });
  });
});
