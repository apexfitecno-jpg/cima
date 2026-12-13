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
    assert r["comentario"].startswith("DEMOSTRACIÓN") and "no un análisis real" in r["comentario"]
    assert ia.interpretar('{"grasa_estimada_pct": %s, "comentario": "x"}' % r["grasa_estimada_pct"])["grasa_estimada_pct"] == 18.0
    r["comentario"] = "cambiado"
    assert ia.resultado_demostracion()["comentario"].startswith("DEMOSTRACIÓN")   # devuelve copias, no se altera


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


class _Modelo:
    def __init__(self, name, acciones=("generateContent",)):
        self.name, self.supported_actions = name, list(acciones)


class _ClienteFalso:
    """Simula Google: lista de modelos de la cuenta y errores por modelo."""
    def __init__(self, fallos, disponibles):
        self.fallos, self.disponibles, self.llamadas = fallos, disponibles, []
        self.models = self

    def list(self):
        return [_Modelo(n) for n in self.disponibles]

    def generate_content(self, model, contents, config):
        self.llamadas.append(model)
        if model in self.fallos:
            raise RuntimeError(self.fallos[model])
        class R:
            text = '{"grasa_estimada_pct": 14.5, "comentario": "ok"}'
        return R()


CUENTA = ["models/gemini-4.0-flash", "models/gemini-4.0-flash-lite", "models/gemini-4.1-flash-preview",
          "models/gemini-4.0-pro", "models/gemini-4.0-flash-image", "models/text-embedding-005"]


def _con_cliente(monkeypatch, fallos, disponibles=CUENTA):
    import sys
    import types as t
    falso = _ClienteFalso(fallos, disponibles)
    genai = t.ModuleType("google.genai")
    genai.Client = lambda api_key, http_options=None: falso
    tipos = t.ModuleType("google.genai.types")
    tipos.Part = type("Part", (), {"from_bytes": staticmethod(lambda data, mime_type: b"")})
    tipos.GenerateContentConfig = lambda **kw: kw
    tipos.HttpOptions = lambda **kw: kw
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


def test_ordenar_modelos_de_la_cuenta():
    assert ia.ordenar_modelos(CUENTA) == ["gemini-4.0-flash", "gemini-4.0-flash-lite", "gemini-4.1-flash-preview"]


def test_gemini_usa_los_modelos_reales_de_la_cuenta(monkeypatch):
    falso = _con_cliente(monkeypatch, {})
    assert ia.analizar_gemini(_foto(), _foto(), "", "clave")["grasa_estimada_pct"] == 14.5
    assert falso.llamadas == ["gemini-4.0-flash"]


def test_gemini_saturado_pasa_al_siguiente_modelo(monkeypatch):
    falso = _con_cliente(monkeypatch, {"gemini-4.0-flash": "503 UNAVAILABLE high demand"})
    assert ia.analizar_gemini(_foto(), _foto(), "", "clave")["comentario"] == "ok"
    assert falso.llamadas == ["gemini-4.0-flash", "gemini-4.0-flash", "gemini-4.0-flash-lite"]


def test_saturado_y_luego_inexistentes_avisa_de_saturacion(monkeypatch):
    _con_cliente(monkeypatch, {"gemini-4.0-flash": "503 UNAVAILABLE", "gemini-4.0-flash-lite": "404 NOT_FOUND",
                               "gemini-4.1-flash-preview": "404 not found"})
    try:
        ia.analizar_gemini(_foto(), _foto(), "", "clave")
    except ia.IASaturada:
        return
    raise AssertionError("debía avisar de saturación, no de «ningún modelo»")


def test_si_no_se_puede_listar_usa_los_de_reserva(monkeypatch):
    falso = _con_cliente(monkeypatch, {})
    falso.list = lambda: (_ for _ in ()).throw(RuntimeError("sin permiso"))
    ia.analizar_gemini(_foto(), _foto(), "", "clave")
    assert falso.llamadas == [ia.MODELOS_GEMINI[0]]


def test_tiempo_de_espera_cuenta_como_saturacion(monkeypatch):
    falso = _con_cliente(monkeypatch, {"gemini-4.0-flash": "ReadTimeout: timed out"})
    assert ia.analizar_gemini(_foto(), _foto(), "", "clave")["comentario"] == "ok"
    assert falso.llamadas[-1] == "gemini-4.0-flash-lite"


def test_no_espera_mas_del_tiempo_maximo(monkeypatch):
    import itertools
    reloj = itertools.count(0, 50)          # cada consulta del reloj avanza 50 s
    monkeypatch.setattr("time.monotonic", lambda: next(reloj))
    falso = _con_cliente(monkeypatch, {m: "503 UNAVAILABLE" for m in ia.ordenar_modelos(CUENTA)})
    try:
        ia.analizar_gemini(_foto(), _foto(), "", "clave")
    except ia.IASaturada:
        assert len(falso.llamadas) < 4     # se rinde pronto en vez de probar todos los modelos
        return
    raise AssertionError("debía rendirse al pasar el tiempo máximo")


def test_un_404_de_generateContent_no_se_confunde_con_limite(monkeypatch):
    msg = "404 models/x is not found for API version v1beta, or is not supported for generateContent"
    _con_cliente(monkeypatch, {m: msg for m in ia.ordenar_modelos(CUENTA)})
    try:
        ia.analizar_gemini(_foto(), _foto(), "", "clave")
    except ia.IALimite:
        raise AssertionError("un modelo inexistente no es falta de cuota") from None
    except RuntimeError:
        return
