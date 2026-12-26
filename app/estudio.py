"""Genera flashcards y cuestionarios a partir de un material."""

import random
import re
from typing import Annotated

from pydantic import BaseModel, Field

from app import cliente_ia, config
from app.errores_ia import ErrorIA
from app.prompt import Dificultad, crear_prompt
from app.servidor import EntradaInvalida


class Flashcard(BaseModel):
    frente: str
    reverso: str


class Flashcards(BaseModel):
    titulo: str
    tarjetas: list[Flashcard]


class PreguntaIA(BaseModel):
    enunciado: str
    correcta: str
    incorrectas: Annotated[list[str], Field(min_length=3, max_length=3)]
    explicacion: str


class CuestionarioIA(BaseModel):
    titulo: str
    preguntas: list[PreguntaIA]


class Pregunta(BaseModel):
    enunciado: str
    opciones: list[str]
    correcta: int  # posición dentro de `opciones`
    explicacion: str


class Cuestionario(BaseModel):
    titulo: str
    preguntas: list[Pregunta]


def crear_flashcards(material: str, dificultad: Dificultad, cantidad: int) -> Flashcards:
    if config.MODO_DEMO:
        tarjetas = [
            Flashcard(frente=frase, reverso=palabra)
            for frase, palabra in _frases_con_hueco(material)[:cantidad]
        ]
        return Flashcards(titulo="Flashcards de demostración", tarjetas=tarjetas)

    prompt = crear_prompt("flashcards", dificultad, cantidad)
    datos = cliente_ia.generar(prompt.texto(), _etiquetar(material), Flashcards)
    if not datos.tarjetas:
        raise ErrorIA("La IA no encontró ideas para preguntar. Prueba con otro material.")
    return Flashcards(titulo=datos.titulo, tarjetas=datos.tarjetas[:cantidad])


def crear_cuestionario(material: str, dificultad: Dificultad, cantidad: int) -> Cuestionario:
    if config.MODO_DEMO:
        datos = _cuestionario_demo(material, cantidad)
    else:
        prompt = crear_prompt("cuestionario", dificultad, cantidad)
        datos = cliente_ia.generar(prompt.texto(), _etiquetar(material), CuestionarioIA)
    preguntas = [
        _mezclar(p) for p in datos.preguntas[:cantidad]
        if len({p.correcta, *p.incorrectas}) == 4  # descarta preguntas con opciones repetidas
    ]
    if not preguntas:
        raise ErrorIA("No se pudieron crear preguntas válidas. Intenta de nuevo.")
    return Cuestionario(titulo=datos.titulo, preguntas=preguntas)


def _mezclar(pregunta: PreguntaIA) -> Pregunta:
    """Ordena las opciones al azar aquí: la IA tiende a repetir la misma posición."""
    opciones = [pregunta.correcta, *pregunta.incorrectas]
    random.shuffle(opciones)
    return Pregunta(
        enunciado=pregunta.enunciado,
        opciones=opciones,
        correcta=opciones.index(pregunta.correcta),
        explicacion=pregunta.explicacion,
    )


def _etiquetar(material: str) -> str:
    return f"<material>\n{material}\n</material>"


# --- Modo demo: ejercicios de completar, sin IA ---


def _frases_con_hueco(material: str) -> list[tuple[str, str]]:
    """Oculta la palabra más larga de cada frase."""
    ejercicios = []
    for frase in re.split(r"(?<=[.!?])\s+", " ".join(material.split())):
        palabra = max(re.findall(r"[^\W\d_]+", frase), key=len, default="")
        if len(frase) >= 30 and len(palabra) >= 5:
            hueco = re.sub(rf"\b{palabra}\b", "_____", frase, count=1)
            ejercicios.append((f"Completa: {hueco}", palabra))
    if not ejercicios:
        raise EntradaInvalida("El material no tiene frases completas para preguntar.")
    return ejercicios


def _cuestionario_demo(material: str, cantidad: int) -> CuestionarioIA:
    ejercicios = _frases_con_hueco(material)
    palabras = {p.lower(): p for p in re.findall(r"[^\W\d_]{5,}", material)}
    preguntas = []
    for frase, correcta in ejercicios[:cantidad]:
        otras = [p for clave, p in palabras.items() if clave != correcta.lower()]
        if len(otras) < 3:
            raise EntradaInvalida("El material es muy corto para crear un cuestionario.")
        preguntas.append(PreguntaIA(
            enunciado=frase,
            correcta=correcta,
            incorrectas=random.sample(otras, 3),
            explicacion="Es la palabra que aparece en el texto original.",
        ))
    return CuestionarioIA(titulo="Cuestionario de demostración", preguntas=preguntas)
