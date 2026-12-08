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


class _ClienteFalso:
    """Simula Google: el primer modelo saturado, el segundo responde."""
    def __init__(self, fallos):
        self.fallos, self.llamadas = fallos, []
        self.models = self

    def generate_content(self, model, contents, config):
        self.llamadas.append(model)
        if model in self.fallos:
            raise RuntimeError(self.fallos[model])
        class R:
            text = '{"grasa_estimada_pct": 14.5, "comentario": "ok"}'
        return R()


def _con_cliente(monkeypatch, fallos):
    import sys
    import types as t
    falso = _ClienteFalso(fallos)
    genai = t.ModuleType("google.genai")
    genai.Client = lambda api_key: falso
    tipos = t.ModuleType("google.genai.types")
    tipos.Part = type("Part", (), {"from_bytes": staticmethod(lambda data, mime_type: b"")})
    tipos.GenerateContentConfig = lambda **kw: kw
    genai.types = tipos
    google = t.ModuleType("google")
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", tipos)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return falso


def _foto():
    buf = io.BytesIO()
    Image.new("RGB", (50, 50)).save(buf, format="JPEG")
    return buf.getvalue()


def test_gemini_saturado_pasa_al_siguiente_modelo(monkeypatch):
    falso = _con_cliente(monkeypatch, {"gemini-flash-latest": "503 UNAVAILABLE high demand"})
    r = ia.analizar_gemini(_foto(), _foto(), "", "clave")
    assert r["grasa_estimada_pct"] == 14.5
    assert falso.llamadas[:3] == ["gemini-flash-latest", "gemini-flash-latest", "gemini-3.8-flash"]


def test_gemini_todos_saturados_avisa(monkeypatch):
    _con_cliente(monkeypatch, {m: "503 UNAVAILABLE" for m in ia.MODELOS_GEMINI})
    try:
        ia.analizar_gemini(_foto(), _foto(), "", "clave")
    except ia.IASaturada:
        return
    raise AssertionError("debía avisar de saturación")


def test_gemini_modelo_inexistente_se_salta(monkeypatch):
    falso = _con_cliente(monkeypatch, {"gemini-flash-latest": "404 NOT_FOUND", "gemini-3.8-flash": "404 not found"})
    assert ia.analizar_gemini(_foto(), _foto(), "", "clave")["comentario"] == "ok"
    assert falso.llamadas == ["gemini-flash-latest", "gemini-3.8-flash", "gemini-3.7-flash"]
