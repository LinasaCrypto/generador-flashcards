import pytest
from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)

MATERIAL = (
    "La fotosíntesis transforma energía luminosa en energía química. Los cloroplastos contienen "
    "clorofila, un pigmento verde. Las plantas absorben dióxido de carbono por los estomas. "
    "El proceso libera oxígeno hacia la atmósfera."
)


def pedir(ruta, texto=MATERIAL, files=None, **extra):
    return cliente.post(f"/api/{ruta}", data={"texto": texto, **extra}, files=files)


def pregunta(correcta="Clorofila", incorrectas=("Hierro", "Agua", "Sodio")):
    return {
        "enunciado": "¿Qué pigmento usan?", "correcta": correcta,
        "incorrectas": list(incorrectas), "explicacion": "Lo dice el texto.",
    }


def test_demo_de_flashcards():
    datos = pedir("flashcards", cantidad=3).json()
    assert len(datos["tarjetas"]) == 3
    for tarjeta in datos["tarjetas"]:
        assert "_____" in tarjeta["frente"]
        original = tarjeta["frente"].removeprefix("Completa: ").replace("_____", tarjeta["reverso"])
        assert original in MATERIAL


def test_demo_de_cuestionario():
    for item in pedir("cuestionario").json()["preguntas"]:
        assert len(set(item["opciones"])) == 4
        frase = item["enunciado"].removeprefix("Completa: ")
        assert frase.replace("_____", item["opciones"][item["correcta"]]) in MATERIAL


def test_envia_el_prompt_crispe(ia_simulada):
    recibidas = ia_simulada({"titulo": "Plantas", "tarjetas": [{"frente": "a", "reverso": "b"}]})
    datos = pedir("flashcards", cantidad=5, dificultad="avanzada").json()
    assert datos["titulo"] == "Plantas"
    sistema = recibidas[0]["system"]
    for parte in ("Capacidad y rol", "Insight (contexto)", "Statement (tarea)",
                  "Personalidad", "Experimentación"):
        assert f"# {parte}\n" in sistema
    assert "5 tarjetas" in sistema and "Nivel avanzado" in sistema


def test_mezcla_opciones_y_conserva_la_correcta(ia_simulada):
    ia_simulada({"titulo": "x", "preguntas": [pregunta()] * 20})
    preguntas = pedir("cuestionario", cantidad=20).json()["preguntas"]
    assert all(p["opciones"][p["correcta"]] == "Clorofila" for p in preguntas)
    assert len({p["correcta"] for p in preguntas}) > 1


def test_descarta_preguntas_con_opciones_repetidas(ia_simulada):
    repetida = pregunta(incorrectas=("Clorofila", "Agua", "Sodio"))
    ia_simulada({"titulo": "x", "preguntas": [repetida, pregunta()]})
    assert len(pedir("cuestionario").json()["preguntas"]) == 1


@pytest.mark.parametrize("respuesta", [
    {"titulo": "x", "preguntas": [pregunta(incorrectas=("Hierro",))]},
    {"titulo": "x", "preguntas": []},
])
def test_respuesta_incorrecta_de_la_ia(ia_simulada, respuesta):
    ia_simulada(respuesta)
    assert pedir("cuestionario").status_code == 502


def test_valida_la_entrada():
    assert pedir("flashcards", "corto").status_code == 422
    assert pedir("flashcards", cantidad=50).status_code == 422
    assert pedir("flashcards", "1234 " * 100).status_code == 422
    assert pedir("flashcards", "", files={"archivo": ("a.txt", MATERIAL.encode())}).is_success


def test_ver_prompt():
    prompt = cliente.get("/api/prompt?tipo=cuestionario&cantidad=4").json()
    assert prompt["marco"] == "CRISPE"
    assert "4 preguntas" in prompt["secciones"][2]["texto"]
