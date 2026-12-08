"""Lectura de la configuración.

Orden: secretos de Streamlit (.streamlit/secrets.toml en local, o "Secrets"
en Streamlit Community Cloud) y, si no existen, variables de entorno / .env.
Nunca se imprime el valor de un secreto.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


class ConfiguracionIncompleta(RuntimeError):
    pass


def _leer(nombre: str) -> str | None:
    try:
        import streamlit as st
        if nombre in st.secrets:
            return str(st.secrets[nombre])
    except Exception:
        pass
    return os.environ.get(nombre)


@dataclass(frozen=True)
class Ajustes:
    database_url: str = field(repr=False)
    supabase_url: str
    supabase_publishable_key: str = field(repr=False)


@lru_cache(maxsize=1)
def ajustes() -> Ajustes:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    nombres = ["DATABASE_URL", "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"]
    valores = {n: _leer(n) for n in nombres}
    faltan = [n for n, v in valores.items() if not v or "TU-" in v or "xxxx" in v]
    if faltan:
        raise ConfiguracionIncompleta(
            "Faltan estos valores de configuración: " + ", ".join(faltan)
            + ". Revisa .streamlit/secrets.toml (local) o Settings → Secrets (Streamlit Cloud)."
        )
    url = valores["DATABASE_URL"]
    if url.startswith("postgresql://") or url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    return Ajustes(url, valores["SUPABASE_URL"], valores["SUPABASE_PUBLISHABLE_KEY"])


# Enlaces PÚBLICOS de Stripe (no son secretos; cualquiera los ve al pagar). Se pueden
# sustituir desde los Secrets de Streamlit, por ejemplo al pasar del modo prueba al real.
PUBLICOS = {
    "STRIPE_PAYMENT_LINK": "https://buy.stripe.com/test_bJebJ3ek0aw216m9TNdjO00",
    "STRIPE_PORTAL_LINK": "https://billing.stripe.com/p/login/test_bJebJ3ek0aw216m9TNdjO00",
}


def opcional(nombre: str) -> str | None:
    """Ajustes que pueden faltar sin romper la app (pagos e IA): devuelve None si no están."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    v = _leer(nombre)
    if v and v.strip() and "xxxx" not in v:
        return v.strip()
    return PUBLICOS.get(nombre)
