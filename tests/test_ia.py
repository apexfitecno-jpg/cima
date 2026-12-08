import base64
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import Image  # noqa: E402

from cima import ia  # noqa: E402


def test_interpretar_json_valido_y_con_texto_alrededor():
    r = ia.interpretar('Aquí va: {"grasa_estimada_pct": 18.26, "comentario": "Buena postura."} fin')
    assert r == {"grasa_estimada_pct": 18.3, "comentario": "Buena postura."}


def test_interpretar_descarta_valores_absurdos_o_rotos():
    assert ia.interpretar('{"grasa_estimada_pct": 95, "comentario": "x"}')["grasa_estimada_pct"] is None
    assert ia.interpretar('{"grasa_estimada_pct": "mucho", "comentario": "x"}')["grasa_estimada_pct"] is None
    r = ia.interpretar("lo siento, no puedo")
    assert r["grasa_estimada_pct"] is None and "No se pudo generar" in r["comentario"]
    assert len(ia.interpretar('{"comentario": "' + "a" * 5000 + '"}')["comentario"]) == 1500


def test_preparar_foto_reduce_y_convierte_a_jpeg():
    buf = io.BytesIO()
    Image.new("RGBA", (4000, 3000), (200, 100, 50, 255)).save(buf, format="PNG")
    b64, tipo = ia.preparar_foto(buf.getvalue())
    img = Image.open(io.BytesIO(base64.standard_b64decode(b64)))
    assert tipo == "image/jpeg" and img.format == "JPEG" and max(img.size) == ia.LADO_MAX
    assert len(base64.standard_b64decode(b64)) < 5 * 1024 * 1024     # bajo el límite de la API


def test_sin_clave_no_llama_a_la_ia():
    try:
        ia.analizar(b"", b"", "", None)
    except ia.IANoConfigurada:
        return
    raise AssertionError("debía avisar de que la IA no está configurada")


def test_demostracion_siempre_marcada_y_valida():
    r = ia.resultado_demostracion()
    assert r["comentario"].startswith("🧪 DEMOSTRACIÓN") and "no un análisis real" in r["comentario"]
    assert ia.interpretar('{"grasa_estimada_pct": %s, "comentario": "x"}' % r["grasa_estimada_pct"])["grasa_estimada_pct"] == 18.0
    r["comentario"] = "cambiado"
    assert ia.resultado_demostracion()["comentario"].startswith("🧪")   # devuelve copias, no se altera


def test_gemini_sin_clave_no_llama():
    try:
        ia.analizar_gemini(b"", b"", "", None)
    except ia.IANoConfigurada:
        return
    raise AssertionError("debía avisar de que la IA no está configurada")


def test_clasificacion_de_errores():
    assert ia._es("429 RESOURCE_EXHAUSTED quota", "quota") and not ia._es("ok", "quota")


def test_registrar_error_no_filtra_la_clave(caplog):
    import logging
    with caplog.at_level(logging.ERROR):
        codigo = ia.registrar_error(ValueError("fallo con clave AIzaSECRETA123"), "AIzaSECRETA123")
    assert codigo == "ValueError" and "AIzaSECRETA123" not in caplog.text and "***" in caplog.text
