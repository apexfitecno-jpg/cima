"""Importación de sesiones desde CSV: lectura, validación y agrupación.

Una fila = una serie. Las filas con la misma fecha + hora + nombre de sesión
forman una sesión. Reimportar el mismo archivo no duplica nada (la base tiene
restricciones únicas y se usa ON CONFLICT).
"""
from __future__ import annotations

import difflib
import io
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .reglas import SerieNueva, SesionNueva, errores_serie, errores_sesion, normalizar, vacio

COLUMNAS = ["fecha", "hora_inicio", "nombre_sesion", "ejercicio", "serie",
            "repeticiones", "kg", "rpe", "duracion_min", "notas"]
OBLIGATORIAS = ["fecha", "ejercicio", "repeticiones"]
SINONIMOS = {"hora": "hora_inicio", "sesion": "nombre_sesion", "nombre": "nombre_sesion",
             "reps": "repeticiones", "peso": "kg", "peso_kg": "kg", "n_serie": "serie",
             "numero_serie": "serie", "duracion": "duracion_min", "nota": "notas"}

PLANTILLA = (
    "fecha,hora_inicio,nombre_sesion,ejercicio,serie,repeticiones,kg,rpe,duracion_min,notas\n"
    "2026-12-01,18:00,Pecho,Press banca,1,8,60,7,60,\n"
    "2026-12-01,18:00,Pecho,Press banca,2,8,62.5,8,60,\n"
    "2026-12-01,18:00,Pecho,Fondos en paralelas,1,12,,8,60,peso corporal\n"
)


@dataclass
class Problema:
    fila: int          # número de fila tal como se ve en Excel (cabecera = 1)
    problema: str
    solucion: str


@dataclass
class SesionImportada:
    sesion: SesionNueva
    series: list[SerieNueva] = field(default_factory=list)
    filas: list[int] = field(default_factory=list)


@dataclass
class ResultadoValidacion:
    sesiones: list[SesionImportada]
    problemas: list[Problema]
    filas_validas: int
    filas_totales: int


def leer_csv(contenido: bytes) -> pd.DataFrame:
    texto = None
    for cod in ("utf-8-sig", "latin-1"):
        try:
            texto = contenido.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    sep = ";" if texto.splitlines()[0].count(";") > texto.splitlines()[0].count(",") else ","
    df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False)
    df.columns = [SINONIMOS.get(normalizar(c).replace(" ", "_"), normalizar(c).replace(" ", "_"))
                  for c in df.columns]
    return df


def _num(valor, entero=False):
    if vacio(valor):
        return None
    v = float(str(valor).strip().replace(",", "."))
    if entero:
        if v != int(v):
            raise ValueError
        return int(v)
    return v


def validar(df: pd.DataFrame, catalogo: dict[str, int], hoy: date | None = None) -> ResultadoValidacion:
    """catalogo: {nombre de ejercicio tal cual: id}."""
    problemas: list[Problema] = []
    faltan = [c for c in OBLIGATORIAS if c not in df.columns]
    if faltan:
        return ResultadoValidacion([], [Problema(1, "Faltan columnas: " + ", ".join(faltan),
                                    "Descarga la plantilla y usa sus nombres de columna.")], 0, len(df))

    por_norm = {normalizar(n): (n, i) for n, i in catalogo.items()}
    grupos: dict[tuple, SesionImportada] = {}
    validas = 0

    for idx, r in df.iterrows():
        fila = int(idx) + 2
        errs: list[tuple[str, str]] = []

        try:
            fecha = pd.to_datetime(r.get("fecha"), dayfirst=False, format="mixed").date()
        except (ValueError, TypeError):
            fecha = None
            errs.append((f"Fecha no válida: «{r.get('fecha')}»", "Usa el formato AAAA-MM-DD, p. ej. 2026-12-01."))

        hora = None
        if not vacio(r.get("hora_inicio")):
            try:
                hora = pd.to_datetime(str(r.get("hora_inicio")), format="mixed").time()
            except (ValueError, TypeError):
                errs.append((f"Hora no válida: «{r.get('hora_inicio')}»", "Usa HH:MM, p. ej. 18:30, o déjala vacía."))

        nombre_ej = str(r.get("ejercicio", "")).strip()
        id_ej = None
        if not nombre_ej:
            errs.append(("Falta el ejercicio", "Escribe el nombre tal como aparece en el catálogo."))
        elif normalizar(nombre_ej) in por_norm:
            id_ej = por_norm[normalizar(nombre_ej)][1]
        else:
            parecido = difflib.get_close_matches(normalizar(nombre_ej), list(por_norm), n=1, cutoff=0.6)
            sug = f"¿Querías decir «{por_norm[parecido[0]][0]}»? Corrígelo en el archivo." if parecido \
                else "Pide a un administrador que lo añada al catálogo."
            errs.append((f"Ejercicio desconocido: «{nombre_ej}»", sug))

        try:
            reps = _num(r.get("repeticiones"), entero=True)
            if reps is None:
                errs.append(("Faltan las repeticiones", "Indica cuántas repeticiones hiciste."))
        except ValueError:
            reps = None
            errs.append((f"Repeticiones no válidas: «{r.get('repeticiones')}»", "Debe ser un número entero."))

        valores = {}
        for col, entero in (("kg", False), ("rpe", False), ("serie", True), ("duracion_min", True)):
            try:
                valores[col] = _num(r.get(col), entero=entero)
            except ValueError:
                valores[col] = None
                errs.append((f"{col} no válido: «{r.get(col)}»", "Debe ser un número (o vacío si no lo sabes)."))

        if not errs:
            nombre_ses = None if vacio(r.get("nombre_sesion")) else str(r.get("nombre_sesion")).strip()
            ses = SesionNueva(fecha, hora, valores["duracion_min"], nombre_ses,
                              None if vacio(r.get("notas")) else str(r.get("notas")).strip())
            serie = SerieNueva(id_ej, valores["serie"] or 0, reps, valores["kg"], valores["rpe"])
            errs += [(m, "Corrige el valor en el archivo.") for m in errores_sesion(ses, hoy)]
            # Si no trae número de serie se numerará después; el resto se valida igual
            a_validar = serie if serie.numero_serie else SerieNueva(id_ej, 1, reps, valores["kg"], valores["rpe"])
            errs += [(m, "Corrige el valor en el archivo.") for m in errores_serie(a_validar)]

        if errs:
            problemas += [Problema(fila, p, s) for p, s in errs]
            continue

        clave = (fecha, hora, normalizar(nombre_ses or ""))
        g = grupos.setdefault(clave, SesionImportada(ses))
        g.series.append(serie)
        g.filas.append(fila)
        validas += 1

    # Numeración automática donde falte, y detección de series repetidas en el archivo
    for g in grupos.values():
        usados: dict[int, set[int]] = {}
        for s in g.series:
            if s.numero_serie:
                usados.setdefault(s.id_ejercicio, set()).add(s.numero_serie)
        series, filas, vistos = [], [], {}
        for s, fila in zip(g.series, g.filas):
            if not s.numero_serie:   # sin número: el siguiente libre de ese ejercicio
                ocupados = usados.setdefault(s.id_ejercicio, set())
                s.numero_serie = next(n for n in range(1, len(ocupados) + 2) if n not in ocupados)
                ocupados.add(s.numero_serie)
            k = (s.id_ejercicio, s.numero_serie)
            if k in vistos:
                problemas.append(Problema(fila, f"Serie {s.numero_serie} repetida (ya está en la fila {vistos[k]})",
                                          "Cambia el número de serie o borra la fila duplicada."))
                validas -= 1
                continue
            vistos[k] = fila
            series.append(s)
            filas.append(fila)
        g.series, g.filas = series, filas

    problemas.sort(key=lambda p: p.fila)
    return ResultadoValidacion(list(grupos.values()), problemas, validas, len(df))
