"""Conexión a PostgreSQL (Supabase) con SQLAlchemy.

Clave de seguridad: la aplicación se conecta con el usuario de base de datos,
pero CADA operación se ejecuta dentro de una transacción en la que se adopta
el rol "authenticated" y la identidad del usuario que ha iniciado sesión.
Así las políticas RLS de db/schema.sql se aplican en el servidor: aunque la
interfaz tuviera un fallo, nadie puede leer ni modificar datos ajenos.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from .config import ajustes


@lru_cache(maxsize=1)
def motor() -> Engine:
    return create_engine(
        ajustes().database_url,
        pool_pre_ping=True,      # recupera conexiones cortadas
        pool_size=3,
        max_overflow=2,
        pool_recycle=300,
        hide_parameters=True,    # nunca mostrar valores (ni secretos) en errores
    )


@contextmanager
def como_usuario(id_usuario: UUID | str) -> Iterator[Connection]:
    """Transacción con los permisos del usuario. Si algo falla, no se guarda nada."""
    uid = str(UUID(str(id_usuario)))   # valida el formato
    claims = json.dumps({"sub": uid, "role": "authenticated"})
    with motor().begin() as con:
        con.execute(text("set local role authenticated"))
        con.execute(text("select set_config('request.jwt.claims', :c, true), "
                         "set_config('request.jwt.claim.sub', :u, true)"),
                    {"c": claims, "u": uid})
        yield con


@contextmanager
def solo_lectura(id_usuario: UUID | str) -> Iterator[Connection]:
    """Igual que como_usuario, pero la base rechaza cualquier escritura."""
    with como_usuario(id_usuario) as con:
        con.execute(text("set transaction read only"))
        yield con
