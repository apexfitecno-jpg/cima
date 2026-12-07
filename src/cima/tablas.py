"""Conversión de filas de la base a tablas de pandas para la interfaz."""
from __future__ import annotations

from decimal import Decimal

import pandas as pd


def a_tabla(filas) -> pd.DataFrame:
    """Tabla para la interfaz: los numéricos de PostgreSQL (Decimal) pasan a float."""
    df = pd.DataFrame(filas)
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = pd.to_numeric(df[col].map(lambda v: float(v) if isinstance(v, Decimal) else v))
        elif not pd.api.types.is_numeric_dtype(df[col]) and not pd.api.types.is_bool_dtype(df[col]):
            # textos, fechas y horas: un dato vacío es None (no "nan"), así `x or "…"` funciona
            df[col] = df[col].astype(object).where(df[col].notna(), None)
    return df
