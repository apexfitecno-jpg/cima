"""Reglas de negocio sin dependencias de interfaz ni de base de datos (fáciles de probar)."""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from datetime import date, time


def normalizar(texto: str) -> str:
    """'  Press Banca ' -> 'press banca' ; quita tildes para comparar nombres."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def vacio(valor) -> bool:
    return valor is None or (isinstance(valor, float) and math.isnan(valor)) or str(valor).strip() == ""


@dataclass
class SerieNueva:
    id_ejercicio: int
    numero_serie: int
    repeticiones: int
    kg: float | None = None     # None = peso corporal / desconocido (nunca se inventa)
    rpe: float | None = None


@dataclass
class SesionNueva:
    fecha: date
    hora_inicio: time | None = None
    duracion_min: int | None = None
    nombre_objetivo: str | None = None
    notas: str | None = None


def errores_sesion(s: SesionNueva, hoy: date | None = None) -> list[str]:
    hoy = hoy or date.today()
    e = []
    if s.fecha > hoy:
        e.append("La fecha es futura: una sesión registrada debe haberse hecho ya. "
                 "Para planificar usa el calendario.")
    if s.duracion_min is not None and not (0 < s.duracion_min <= 24 * 60):
        e.append("La duración debe estar entre 1 y 1440 minutos.")
    return e


def errores_serie(s: SerieNueva) -> list[str]:
    e = []
    if s.numero_serie < 1:
        e.append("El número de serie debe ser 1 o mayor.")
    if s.repeticiones < 0:
        e.append("Las repeticiones no pueden ser negativas.")
    if s.kg is not None and s.kg < 0:
        e.append("Los kg no pueden ser negativos (déjalo vacío si es peso corporal).")
    if s.kg is not None and s.kg > 1000:
        e.append("Más de 1000 kg: revisa si sobra un cero.")
    if s.rpe is not None and not (1 <= s.rpe <= 10):
        e.append("El RPE va de 1 a 10.")
    return e


def numerar_series(series: list[SerieNueva]) -> list[SerieNueva]:
    """Numera 1, 2, 3… las series de cada ejercicio en el orden introducido."""
    cont: dict[int, int] = {}
    for s in series:
        cont[s.id_ejercicio] = cont.get(s.id_ejercicio, 0) + 1
        s.numero_serie = cont[s.id_ejercicio]
    return series
