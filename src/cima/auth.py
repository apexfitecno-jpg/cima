"""Inicio de sesión con Supabase Auth (proveedor mantenido, no un sistema propio).

Registro libre: cualquiera puede crearse una cuenta desde la pantalla de entrada
(decisión del usuario, 08/12/2026). También se puede iniciar/cerrar sesión y cambiar la contraseña.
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


def registrar(email: str, contrasena: str) -> tuple[str | None, bool]:
    """Crea una cuenta nueva. Devuelve (error, hay_que_confirmar_email).
    Si Supabase no exige confirmar el email, la sesión queda iniciada directamente."""
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return "Escribe un email válido.", False
    if len(contrasena) < 8:
        return "La contraseña debe tener al menos 8 caracteres.", False
    try:
        r = cliente().auth.sign_up({"email": email, "password": contrasena})
    except Exception as e:  # noqa: BLE001 — nunca mostramos el detalle técnico
        txt = str(e).lower()
        if "already" in txt or "registered" in txt or "exists" in txt:
            return "Ya existe una cuenta con ese email. Entra desde la pestaña «Entrar».", False
        if "rate" in txt or "limit" in txt or "too many" in txt:
            return "Se han creado muchas cuentas en poco tiempo. Prueba de nuevo en unos minutos.", False
        if "weak" in txt or "password" in txt:
            return "Esa contraseña es demasiado débil. Usa al menos 8 caracteres combinando letras y números.", False
        if "signup" in txt and ("disabled" in txt or "not allowed" in txt):
            return "El registro de cuentas nuevas está desactivado ahora mismo.", False
        return "No se pudo crear la cuenta. Prueba de nuevo en unos segundos.", False
    if r.session is None or r.user is None:
        return None, True            # Supabase exige confirmar el email
    st.session_state.uid = r.user.id
    st.session_state.email = r.user.email
    return None, False
