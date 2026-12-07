"""Fotos en el bucket PRIVADO de Supabase Storage (nunca en el disco del servidor).
Se suben con la sesión del usuario, así que las políticas del bucket impiden
leer o escribir en la carpeta de otra persona."""
from __future__ import annotations

from .auth import cliente

BUCKET = "privado"
TIPOS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_BYTES = 10 * 1024 * 1024


def subir_foto_perfil(uid: str, nombre: str, tipo: str, datos: bytes) -> str:
    if tipo not in TIPOS:
        raise ValueError("Formato no admitido: usa JPG, PNG o WEBP.")
    if len(datos) > MAX_BYTES:
        raise ValueError("La foto pesa más de 10 MB.")
    ruta = f"{uid}/perfil/foto.{TIPOS[tipo]}"
    cliente().storage.from_(BUCKET).upload(ruta, datos, {"content-type": tipo, "upsert": "true"})
    return ruta


def url_temporal(ruta: str | None, segundos: int = 3600) -> str | None:
    """Enlace firmado que caduca: la foto nunca es pública."""
    if not ruta:
        return None
    try:
        r = cliente().storage.from_(BUCKET).create_signed_url(ruta, segundos)
        return r.get("signedURL") or r.get("signedUrl")
    except Exception:  # noqa: BLE001
        return None


def subir_foto_publicacion(uid: str, tipo: str, datos: bytes) -> str:
    """Las fotos de publicaciones también van a tu carpeta; las ven los usuarios con sesión
    solo mientras la publicación exista (política del bucket)."""
    import uuid
    if tipo not in TIPOS:
        raise ValueError("Formato no admitido: usa JPG, PNG o WEBP.")
    if len(datos) > MAX_BYTES:
        raise ValueError("La foto pesa más de 10 MB.")
    ruta = f"{uid}/publicaciones/{uuid.uuid4().hex}.{TIPOS[tipo]}"
    cliente().storage.from_(BUCKET).upload(ruta, datos, {"content-type": tipo})
    return ruta


def borrar(ruta: str | None) -> None:
    if not ruta:
        return
    try:
        cliente().storage.from_(BUCKET).remove([ruta])
    except Exception:  # noqa: BLE001 — si falla, queda un archivo huérfano en tu carpeta privada
        pass


def subir_foto_analisis(uid: str, datos: bytes) -> str:
    """Guarda la foto del análisis en tu carpeta privada (reducida y sin metadatos)."""
    import base64
    import uuid
    from .ia import preparar_foto
    b64, _ = preparar_foto(datos)
    ruta = f"{uid}/analisis/{uuid.uuid4().hex}.jpg"
    cliente().storage.from_(BUCKET).upload(ruta, base64.standard_b64decode(b64), {"content-type": "image/jpeg"})
    return ruta
