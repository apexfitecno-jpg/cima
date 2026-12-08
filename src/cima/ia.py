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
# Se prueban en orden; el primero disponible en la cuenta se usa. GEMINI_MODEL (Secrets) lo fuerza.
MODELOS_GEMINI = ["gemini-flash-latest", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-2.5-flash"]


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
    cliente = genai.Client(api_key=api_key)
    partes = []
    for nombre, datos in (("frontal", frontal), ("lateral", lateral)):
        b64, tipo = preparar_foto(datos)
        partes.append(f"Foto {nombre}:")
        partes.append(types.Part.from_bytes(data=base64.standard_b64decode(b64), mime_type=tipo))
    partes.append(f"Datos de la persona: {contexto}")
    config = types.GenerateContentConfig(system_instruction=INSTRUCCIONES, max_output_tokens=2048,
                                         response_mime_type="application/json", temperature=0.3)
    import time
    ultimo_error: Exception | None = None
    for m in ([modelo] if modelo else MODELOS_GEMINI):
        for intento in range(2):       # un reintento corto si el modelo está saturado
            try:
                r = cliente.models.generate_content(model=m, contents=partes, config=config)
                return interpretar(r.text or "")
            except Exception as e:  # noqa: BLE001 — se clasifica sin mostrar detalles ni la clave
                txt = str(e)
                if _es(txt, "location", "region", "country", "not supported in your"):
                    raise IARegion from None
                if _es(txt, "api key not valid", "api_key_invalid", "permission_denied", "invalid api key",
                       "unauthenticated", "401", "403"):
                    raise IAClaveInvalida from None
                if _es(txt, "not found", "404", "is not supported for generatecontent", "unknown model"):
                    ultimo_error = e
                    break               # ese modelo no existe en esta cuenta: siguiente modelo
                if _es(txt, "503", "unavailable", "overloaded", "high demand", "500", "internal"):
                    ultimo_error = IASaturada()
                    if intento == 0:
                        time.sleep(2)
                        continue        # reintentar el mismo modelo una vez
                    break               # sigue saturado: probar otro modelo
                if _es(txt, "429", "quota", "resource_exhausted", "rate"):
                    ultimo_error = IALimite()
                    break               # puede que otro modelo tenga cuota libre
                raise
    if isinstance(ultimo_error, (IALimite, IASaturada)):
        raise ultimo_error
    raise RuntimeError("Ningún modelo de Gemini disponible")
