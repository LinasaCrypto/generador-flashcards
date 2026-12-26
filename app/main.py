"""Rutas del generador de material de estudio."""

from typing import Annotated

from fastapi import Depends, Form, Query, UploadFile
from pydantic import BaseModel, Field

from app.estudio import Cuestionario, Flashcards, crear_cuestionario, crear_flashcards
from app.lectura import MAX_BYTES, leer_paginas
from app.limite import limitar_consultas
from app.prompt import Dificultad, Tipo, crear_prompt
from app.servidor import EntradaInvalida, crear_app

MIN_TEXTO, MAX_TEXTO = 200, 100_000

app = crear_app("Generador de flashcards", "Crea material de estudio con un prompt CRISPE.")


class Opciones(BaseModel):
    dificultad: Dificultad = "intermedia"
    cantidad: int = Field(default=8, ge=3, le=20)


class Peticion(Opciones):
    texto: str = ""
    archivo: UploadFile | None = None


class OpcionesPrompt(Opciones):
    tipo: Tipo = "flashcards"


@app.get("/api/prompt")
def ver_prompt(opciones: Annotated[OpcionesPrompt, Query()]) -> dict:
    return crear_prompt(opciones.tipo, opciones.dificultad, opciones.cantidad).como_json()


@app.post("/api/flashcards", dependencies=[Depends(limitar_consultas)])
def generar_flashcards(peticion: Annotated[Peticion, Form()]) -> Flashcards:
    return crear_flashcards(_leer(peticion), peticion.dificultad, peticion.cantidad)


@app.post("/api/cuestionario", dependencies=[Depends(limitar_consultas)])
def generar_cuestionario(peticion: Annotated[Peticion, Form()]) -> Cuestionario:
    return crear_cuestionario(_leer(peticion), peticion.dificultad, peticion.cantidad)


def _leer(peticion: Peticion) -> str:
    """Usa el archivo si hay uno. Si no, el texto pegado. No guarda nada."""
    texto = peticion.texto
    if peticion.archivo and peticion.archivo.filename:
        contenido = peticion.archivo.file.read(MAX_BYTES + 1)
        texto = "\n\n".join(leer_paginas(peticion.archivo.filename, contenido))
    texto = texto.strip()
    if len(texto) < MIN_TEXTO:
        raise EntradaInvalida(f"El material es muy corto: usa al menos {MIN_TEXTO} caracteres.")
    if len(texto) > MAX_TEXTO:
        raise EntradaInvalida(f"El material supera los {MAX_TEXTO} caracteres. Usa un capítulo.")
    return texto
