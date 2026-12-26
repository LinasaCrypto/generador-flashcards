"""Única puerta de salida hacia la API de IA."""

from functools import lru_cache
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from app import config
from app.errores_ia import ErrorIA, traducir_error

Estructura = TypeVar("Estructura", bound=BaseModel)


@lru_cache
def crear_cliente() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=config.API_KEY)


def generar(
    instrucciones: str,
    contenido: str | list[dict],
    estructura: type[Estructura],
    esfuerzo: str = "low",
) -> Estructura:
    """Pide una respuesta que cumpla exactamente la estructura indicada."""
    try:
        respuesta = crear_cliente().messages.parse(
            model=config.MODELO,
            max_tokens=16000,
            output_config={"effort": esfuerzo},
            system=instrucciones,
            messages=[{"role": "user", "content": contenido}],
            output_format=estructura,
        )
    except anthropic.APIError as error:
        raise traducir_error(error) from error
    except (ValidationError, ValueError) as error:
        raise ErrorIA("La IA devolvió una respuesta incompleta. Intenta de nuevo.") from error

    if respuesta.stop_reason == "refusal":
        raise ErrorIA("La IA no puede trabajar con ese contenido.")
    if respuesta.stop_reason != "end_turn" or respuesta.parsed_output is None:
        raise ErrorIA("La IA no pudo completar la respuesta. Intenta de nuevo.")
    return respuesta.parsed_output
