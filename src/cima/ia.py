"""Análisis corporal con la API de Claude. La clave (ANTHROPIC_API_KEY) solo vive en el servidor."""
from __future__ import annotations

import base64
import io
import json
import re

MODELO = "claude-sonnet-5-5"
LADO_MAX = 1024          # px: suficiente para el análisis y abarata el coste (~1.000 tokens por foto)

INSTRUCCIONES = """Eres el asistente de seguimiento físico de una app de entrenamiento.
Recibes dos fotos de la misma persona (frontal y lateral) y algunos datos que ella ha dado.
Responde SOLO con un objeto JSON, sin texto alrededor, con esta forma:
{"grasa_estimada_pct": número o null, "comentario": "texto en español"}

Reglas:
- "grasa_estimada_pct" es una estimación visual aproximada del porcentaje de grasa corporal.
  Si las fotos no permiten estimarlo (ropa holgada, mala luz, no se ve el cuerpo), pon null y explica por qué.
- "comentario": 3-5 frases, tono neutro y motivador. Describe lo que se observa (postura, simetría,
  desarrollo muscular por zonas) y una o dos sugerencias de entrenamiento.
- Sin juicios estéticos, sin comentarios sobre el atractivo, sin consejos médicos ni de dieta extrema.
  Deja claro que es una estimación orientativa, no una medición.
- Si las fotos no muestran a una persona, pon null y dilo en el comentario."""


class IANoConfigurada(RuntimeError):
    pass


def preparar_foto(datos: bytes) -> tuple[str, str]:
    """Reduce la foto a LADO_MAX px como JPEG y la devuelve en base64 (sin metadatos EXIF)."""
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(datos))).convert("RGB")
    img.thumbnail((LADO_MAX, LADO_MAX))
    salida = io.BytesIO()
    img.save(salida, format="JPEG", quality=85)
    return base64.standard_b64encode(salida.getvalue()).decode(), "image/jpeg"


def interpretar(texto: str) -> dict:
    """Extrae el JSON de la respuesta y valida los valores (nunca se guarda algo absurdo)."""
    m = re.search(r"\{.*\}", texto or "", re.S)
    try:
        datos = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        datos = {}
    grasa = datos.get("grasa_estimada_pct")
    try:
        grasa = round(float(grasa), 1) if grasa is not None else None
    except (TypeError, ValueError):
        grasa = None
    if grasa is not None and not (3 <= grasa <= 60):
        grasa = None
    comentario = str(datos.get("comentario") or "").strip()[:1500]
    if not comentario:
        comentario = "No se pudo generar el análisis de estas fotos. Prueba con otras, con buena luz y ropa ajustada."
    return {"grasa_estimada_pct": grasa, "comentario": comentario}


def analizar(frontal: bytes, lateral: bytes, contexto: str, api_key: str | None) -> dict:
    if not api_key:
        raise IANoConfigurada
    from anthropic import Anthropic
    cliente = Anthropic(api_key=api_key, timeout=60, max_retries=2)
    contenido = []
    for nombre, datos in (("frontal", frontal), ("lateral", lateral)):
        b64, tipo = preparar_foto(datos)
        contenido.append({"type": "text", "text": f"Foto {nombre}:"})
        contenido.append({"type": "image", "source": {"type": "base64", "media_type": tipo, "data": b64}})
    contenido.append({"type": "text", "text": f"Datos de la persona: {contexto}"})
    respuesta = cliente.messages.create(model=MODELO, max_tokens=700, system=INSTRUCCIONES,
                                        messages=[{"role": "user", "content": contenido}])
    return interpretar("".join(b.text for b in respuesta.content if getattr(b, "type", "") == "text"))


# ------------------------------------------------------------------ modo demostración
# Sin ANTHROPIC_API_KEY la app enseña el recorrido completo con un resultado de EJEMPLO,
# siempre marcado como demostración: no llama a ninguna IA, no cuesta nada y no se
# presenta como un análisis real de la persona.
EJEMPLO_DEMO = {
    "grasa_estimada_pct": 18.0,
    "comentario": ("🧪 DEMOSTRACIÓN: este es un resultado de ejemplo, no un análisis real de tus fotos. "
                   "Con la IA activada, aquí verías una estimación orientativa de tu porcentaje de grasa y "
                   "comentarios sobre postura, simetría y desarrollo muscular por zonas, con una o dos "
                   "sugerencias de entrenamiento. Por ejemplo: «Postura erguida y hombros nivelados; "
                   "buen desarrollo de piernas. Para equilibrar, añade trabajo de espalda alta (remos y "
                   "face pull) dos veces por semana.»"),
}


def resultado_demostracion() -> dict:
    return dict(EJEMPLO_DEMO)


# ------------------------------------------------------------------ Gemini (nivel gratuito de Google)
# Nombres de reserva por si no se puede pedir la lista a Google. GEMINI_MODEL (Secrets) fuerza uno.
TIEMPO_MAXIMO_S = 80   # tiempo total para probar modelos antes de rendirse

MODELOS_GEMINI = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
_EXCLUIR = ("image", "tts", "audio", "live", "embedding", "vision-", "thinking-exp", "learnlm", "veo", "imagen")


def _version(nombre: str) -> tuple:
    import re as _re
    n = _re.search(r"(\d+(?:\.\d+)?)", nombre)
    return (float(n.group(1)) if n else 0.0,)


def ordenar_modelos(nombres: list[str]) -> list[str]:
    """De los modelos de la cuenta, se queda con los «flash» de texto+imagen y los ordena:
    primero los estables más nuevos, luego los «lite» (más disponibles) y al final los preview."""
    limpios = []
    for n in nombres:
        n = n.split("/")[-1]
        if "flash" not in n or any(x in n for x in _EXCLUIR):
            continue
        limpios.append(n)
    def clave(n):
        return ("preview" in n or "exp" in n, "lite" in n, "latest" not in n, tuple(-v for v in _version(n)), n)
    return sorted(dict.fromkeys(limpios), key=clave)


def modelos_disponibles(cliente) -> list[str]:
    try:
        nombres = []
        for m in cliente.models.list():
            acciones = getattr(m, "supported_actions", None) or []
            if acciones and "generateContent" not in acciones:
                continue
            nombres.append(m.name)
        return ordenar_modelos(nombres) or MODELOS_GEMINI
    except Exception:  # noqa: BLE001 — si no se puede listar, se usan los de reserva
        return MODELOS_GEMINI


class IALimite(RuntimeError):
    """Se ha agotado la cuota gratuita (o hay demasiadas peticiones seguidas)."""


class IARegion(RuntimeError):
    """El proveedor no permite el uso gratuito desde esta región."""


class IASaturada(RuntimeError):
    """Los modelos están saturados en este momento (error 503 de Google)."""


class IAClaveInvalida(RuntimeError):
    """La clave de la IA no es válida o no tiene permiso."""


def registrar_error(e: Exception, *secretos: str | None) -> str:
    """Escribe el motivo técnico en el registro del servidor (sin claves) y devuelve un código corto."""
    import logging
    texto = f"{type(e).__name__}: {e}"
    for sec in secretos:
        if sec:
            texto = texto.replace(sec, "***")
    logging.getLogger("apexfit.ia").error("Fallo de la IA -> %s", texto[:800])
    return type(e).__name__


def _es(texto: str, *claves: str) -> bool:
    t = texto.lower()
    return any(c in t for c in claves)


def analizar_gemini(frontal: bytes, lateral: bytes, contexto: str, api_key: str | None,
                    modelo: str | None = None) -> dict:
    if not api_key:
        raise IANoConfigurada
    from google import genai
    from google.genai import types
    # Límite de 40 s por petición: sin él, una llamada colgada deja la página cargando sin fin.
    cliente = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=40_000))
    partes = []
    for nombre, datos in (("frontal", frontal), ("lateral", lateral)):
        b64, tipo = preparar_foto(datos)
        partes.append(f"Foto {nombre}:")
        partes.append(types.Part.from_bytes(data=base64.standard_b64decode(b64), mime_type=tipo))
    partes.append(f"Datos de la persona: {contexto}")
    config = types.GenerateContentConfig(system_instruction=INSTRUCCIONES, max_output_tokens=2048,
                                         response_mime_type="application/json", temperature=0.3)
    import logging
    import time
    log = logging.getLogger("apexfit.ia")
    candidatos = [modelo] if modelo else modelos_disponibles(cliente)[:4]
    hubo_saturacion = hubo_limite = False
    inicio = time.monotonic()
    for m in candidatos:
        for intento in range(2):       # un reintento corto si el modelo está saturado
            if time.monotonic() - inicio > TIEMPO_MAXIMO_S:   # no dejar al usuario esperando más de ~1,5 min
                log.warning("Gemini: tiempo máximo agotado")
                raise IASaturada
            try:
                r = cliente.models.generate_content(model=m, contents=partes, config=config)
                log.warning("Gemini: análisis hecho con %s", m)
                return interpretar(r.text or "")
            except Exception as e:  # noqa: BLE001 — se clasifica sin mostrar detalles ni la clave
                txt = str(e)
                if _es(txt, "location", "region", "country", "not supported in your"):
                    raise IARegion from None
                if _es(txt, "api key not valid", "api_key_invalid", "permission_denied", "invalid api key",
                       "unauthenticated", "401", "403"):
                    raise IAClaveInvalida from None
                if _es(txt, "503", "unavailable", "overloaded", "high demand", "500", "internal",
                       "timeout", "timed out", "deadline", "504"):
                    hubo_saturacion = True
                    log.warning("Gemini: %s saturado (intento %d)", m, intento + 1)
                    if intento == 0:
                        time.sleep(2)
                        continue
                    break
                if _es(txt, "429", "quota", "resource_exhausted", "rate limit", "rate_limit"):
                    hubo_limite = True
                    log.warning("Gemini: %s sin cuota gratuita", m)
                    break
                if _es(txt, "not found", "404", "is not supported", "unknown model", "invalid_argument"):
                    log.warning("Gemini: %s no disponible (%s)", m, type(e).__name__)
                    break
                raise
    if hubo_saturacion:
        raise IASaturada
    if hubo_limite:
        raise IALimite
    raise RuntimeError(f"Ningún modelo de Gemini disponible (probados: {', '.join(candidatos)})")
