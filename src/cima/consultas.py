"""Lecturas y escrituras en la base. Todo pasa por db.como_usuario / db.solo_lectura,
así que las políticas RLS se aplican siempre. Consultas siempre parametrizadas."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .db import como_usuario, solo_lectura
from .reglas import SerieNueva, SesionNueva


def _df(filas) -> pd.DataFrame:
    """Tabla para la interfaz: los numéricos de PostgreSQL (Decimal) pasan a float."""
    df = pd.DataFrame(filas)
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = pd.to_numeric(df[col].map(lambda v: float(v) if isinstance(v, Decimal) else v))
    return df


# ---------------------------------------------------------------- perfil
def obtener_perfil(uid) -> dict | None:
    with solo_lectura(uid) as c:
        r = c.execute(text("select * from usuario where id_usuario = :u"), {"u": str(uid)}).mappings().first()
        return dict(r) if r else None


def guardar_perfil(uid, nombre, email, fecha_nacimiento, nivel, foto=None) -> None:
    with como_usuario(uid) as c:
        c.execute(text("""
            insert into usuario (id_usuario, nombre, email, fecha_nacimiento, nivel_experiencia, foto)
            values (:u, :n, :e, :f, :nv, :foto)
            on conflict (id_usuario) do update set
                nombre = excluded.nombre, fecha_nacimiento = excluded.fecha_nacimiento,
                nivel_experiencia = excluded.nivel_experiencia,
                foto = coalesce(excluded.foto, usuario.foto)"""),
            {"u": str(uid), "n": nombre.strip(), "e": email, "f": fecha_nacimiento, "nv": nivel, "foto": foto})


# ---------------------------------------------------------------- catálogo
def catalogo_ejercicios(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text(
            "select id_ejercicio, nombre, grupo_muscular, material from ejercicio order by grupo_muscular, nombre"
        )).mappings().all())


# ---------------------------------------------------------------- sesiones
class SesionDuplicada(Exception):
    pass


def crear_sesion(uid, s: SesionNueva, series: list[SerieNueva]) -> int:
    """Guarda sesión + series en UNA transacción: o se guarda todo o nada."""
    try:
        with como_usuario(uid) as c:
            sid = c.execute(text("""
                insert into sesion (id_usuario, fecha, hora_inicio, duracion_min, nombre_objetivo, notas)
                values (:u, :f, :h, :d, :n, :notas) returning id_sesion"""),
                {"u": str(uid), "f": s.fecha, "h": s.hora_inicio, "d": s.duracion_min,
                 "n": s.nombre_objetivo, "notas": s.notas}).scalar_one()
            _insertar_series(c, sid, series)
            return sid
    except IntegrityError as e:
        if "sesion_unica" in str(e.orig):
            raise SesionDuplicada from None
        raise


def _insertar_series(c, sid: int, series: list[SerieNueva]) -> int:
    nuevas = 0
    for se in series:
        nuevas += c.execute(text("""
            insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg, rpe)
            values (:s, :e, :n, :r, :kg, :rpe)
            on conflict on constraint serie_unica do nothing"""),
            {"s": sid, "e": se.id_ejercicio, "n": se.numero_serie, "r": se.repeticiones,
             "kg": se.kg, "rpe": se.rpe}).rowcount
    return nuevas


@dataclass
class ResumenImportacion:
    sesiones_nuevas: int = 0
    sesiones_existentes: int = 0
    series_nuevas: int = 0
    series_existentes: int = 0


def importar_sesiones(uid, sesiones, al_avanzar=None) -> ResumenImportacion:
    """Idempotente: reimportar el mismo archivo no duplica sesiones ni series.
    Todo en una transacción: si falla a mitad, no queda nada a medias."""
    res = ResumenImportacion()
    with como_usuario(uid) as c:
        for i, g in enumerate(sesiones, 1):
            s = g.sesion
            fila = c.execute(text("""
                insert into sesion (id_usuario, fecha, hora_inicio, duracion_min, nombre_objetivo, notas)
                values (:u, :f, :h, :d, :n, :notas)
                on conflict on constraint sesion_unica do update set id_usuario = excluded.id_usuario
                returning id_sesion, (xmax = 0) as nueva"""),
                {"u": str(uid), "f": s.fecha, "h": s.hora_inicio, "d": s.duracion_min,
                 "n": s.nombre_objetivo, "notas": s.notas}).one()
            if fila.nueva:
                res.sesiones_nuevas += 1
            else:
                res.sesiones_existentes += 1
            n = _insertar_series(c, fila.id_sesion, g.series)
            res.series_nuevas += n
            res.series_existentes += len(g.series) - n
            if al_avanzar:
                al_avanzar(i, len(sesiones))
    return res


def borrar_sesion(uid, id_sesion: int) -> bool:
    with como_usuario(uid) as c:
        return c.execute(text("delete from sesion where id_sesion = :s"), {"s": id_sesion}).rowcount == 1


def historial(uid, desde=None, hasta=None) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select se.id_sesion, se.fecha, se.hora_inicio, se.nombre_objetivo, se.duracion_min, se.notas,
                   count(v.id_serie) as series,
                   coalesce(sum(v.repeticiones * v.kg), 0) as volumen_kg,
                   count(*) filter (where v.es_record) as records
            from sesion se left join v_serie v using (id_sesion)
            where (cast(:d as date) is null or se.fecha >= :d) and (cast(:h as date) is null or se.fecha <= :h)
            group by se.id_sesion order by se.fecha desc, se.hora_inicio desc nulls last"""),
            {"d": desde, "h": hasta}).mappings().all())


def series_de_sesion(uid, id_sesion: int) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select ejercicio, numero_serie, repeticiones, kg, rpe, es_record
            from v_serie where id_sesion = :s order by ejercicio, numero_serie"""),
            {"s": id_sesion}).mappings().all())


def progreso_ejercicio(uid, id_ejercicio: int) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select fecha, max(kg) as kg_max, sum(repeticiones * coalesce(kg,0)) as volumen_kg,
                   bool_or(es_record) as record
            from v_serie where id_ejercicio = :e group by fecha order by fecha"""),
            {"e": id_ejercicio}).mappings().all())


def ejercicios_usados(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select id_ejercicio, ejercicio as nombre, count(*) as series
            from v_serie group by 1, 2 order by 3 desc""")).mappings().all())
