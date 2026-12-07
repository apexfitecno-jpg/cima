"""Inicio de sesión con Supabase Auth (proveedor mantenido, no un sistema propio).

Las cuentas las crea un administrador en el panel de Supabase (registro solo por
invitación). La app solo inicia/cierra sesión y permite cambiar la contraseña.
"""
from __future__ import annotations

import streamlit as st
from supabase import Client, create_client

from .config import ajustes


def cliente() -> Client:
    """Un cliente por visitante (cada pestaña tiene su propia sesión)."""
    if "sb" not in st.session_state:
        a = ajustes()
        st.session_state.sb = create_client(a.supabase_url, a.supabase_publishable_key)
    return st.session_state.sb


def iniciar_sesion(email: str, contrasena: str) -> str | None:
    """Devuelve un mensaje de error, o None si ha ido bien."""
    try:
        r = cliente().auth.sign_in_with_password({"email": email.strip().lower(), "password": contrasena})
    except Exception as e:  # noqa: BLE001 — nunca mostramos el detalle técnico
        txt = str(e).lower()
        if "invalid" in txt or "credentials" in txt:
            return "Email o contraseña incorrectos."
        if "confirm" in txt:
            return "Tu cuenta aún no está confirmada. Pide al administrador que la confirme."
        return "No se pudo conectar con el servicio de acceso. Prueba de nuevo en unos segundos."
    st.session_state.uid = r.user.id
    st.session_state.email = r.user.email
    return None


def cerrar_sesion() -> None:
    try:
        cliente().auth.sign_out()
    except Exception:  # noqa: BLE001
        pass
    for k in list(st.session_state.keys()):
        del st.session_state[k]


def usuario_actual() -> str | None:
    return st.session_state.get("uid")


def cambiar_contrasena(nueva: str) -> str | None:
    if len(nueva) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    try:
        cliente().auth.update_user({"password": nueva})
    except Exception:  # noqa: BLE001
        return "No se pudo cambiar la contraseña. Cierra sesión, vuelve a entrar e inténtalo de nuevo."
    return None
