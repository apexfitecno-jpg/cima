"""Lecturas y escrituras en la base. Todo pasa por db.como_usuario / db.solo_lectura,
así que las políticas RLS se aplican siempre. Consultas siempre parametrizadas."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .db import como_usuario, solo_lectura
from .tablas import a_tabla as _df
from .reglas import SerieNueva, SesionNueva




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


# ---------------------------------------------------------------- calendario: objetivos
def objetivos(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select id_objetivo, descripcion, valor_meta, fecha_limite, progreso from objetivo
            order by (coalesce(progreso, 0) >= 100), fecha_limite nulls last, id_objetivo""")).mappings().all())


def guardar_objetivo(uid, o, id_objetivo: int | None = None) -> None:
    p = {"u": str(uid), "d": o.descripcion.strip(), "v": o.valor_meta, "f": o.fecha_limite, "p": o.progreso}
    with como_usuario(uid) as c:
        if id_objetivo is None:
            c.execute(text("""insert into objetivo (id_usuario, descripcion, valor_meta, fecha_limite, progreso)
                              values (:u, :d, :v, :f, :p)"""), p)
        else:
            c.execute(text("""update objetivo set descripcion = :d, valor_meta = :v, fecha_limite = :f, progreso = :p
                              where id_objetivo = :id"""), {**p, "id": id_objetivo})


def borrar_objetivo(uid, id_objetivo: int) -> None:
    with como_usuario(uid) as c:
        c.execute(text("delete from objetivo where id_objetivo = :id"), {"id": id_objetivo})


# ---------------------------------------------------------------- calendario: eventos
def eventos(uid, desde, hasta) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select e.id_evento, e.titulo, e.tipo, e.fecha, e.hora, e.estado, e.id_sesion,
                   (select count(*) from evento_serie es where es.id_evento = e.id_evento) as series_plan
            from evento e
            where e.fecha between :d and :h order by e.fecha, e.hora nulls first, e.id_evento"""),
            {"d": desde, "h": hasta}).mappings().all())


def _guardar_plan(c, id_evento: int, series: list[SerieNueva]) -> None:
    c.execute(text("delete from evento_serie where id_evento = :e"), {"e": id_evento})
    for s in series:
        c.execute(text("""insert into evento_serie (id_evento, id_ejercicio, numero_serie, repeticiones, kg, rpe)
                          values (:e, :ej, :n, :r, :kg, :rpe)"""),
                  {"e": id_evento, "ej": s.id_ejercicio, "n": s.numero_serie, "r": s.repeticiones,
                   "kg": s.kg, "rpe": s.rpe})


def crear_evento(uid, ev, series: list[SerieNueva] | None = None) -> int:
    """Evento + series planificadas en una sola transacción."""
    with como_usuario(uid) as c:
        eid = c.execute(text("""insert into evento (id_usuario, titulo, tipo, fecha, hora, estado)
                                values (:u, :t, :ti, :f, :h, :e) returning id_evento"""),
                        {"u": str(uid), "t": ev.titulo.strip(), "ti": ev.tipo, "f": ev.fecha,
                         "h": ev.hora, "e": ev.estado}).scalar_one()
        if series:
            _guardar_plan(c, eid, series)
        return eid


def series_planificadas(uid, id_evento: int) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select ej.nombre as ejercicio, es.repeticiones, es.kg, es.rpe
            from evento_serie es join ejercicio ej using (id_ejercicio)
            where es.id_evento = :e order by es.id_evento_serie"""), {"e": id_evento}).mappings().all())


def guardar_series_planificadas(uid, id_evento: int, series: list[SerieNueva]) -> None:
    """Sustituye el plan completo (borrar + insertar en la misma transacción)."""
    with como_usuario(uid) as c:
        _guardar_plan(c, id_evento, series)


@dataclass
class ResultadoHecho:
    marcado: bool
    series_registradas: int = 0
    motivo: str | None = None    # None | "futuro" | "sin_plan" | "ya_registrada" | "no_es_entreno"


def marcar_hecho(uid, id_evento: int, hoy) -> ResultadoHecho:
    """Marca el evento como hecho y, si es un entreno con series planificadas, las registra
    como sesión real. Todo en una transacción: o se guarda todo o nada."""
    with como_usuario(uid) as c:
        ev = c.execute(text("""select tipo, titulo, fecha, hora, id_sesion from evento
                               where id_evento = :e for update"""), {"e": id_evento}).mappings().first()
        if ev is None:
            return ResultadoHecho(False, motivo="no_existe")
        if ev["fecha"] > hoy:
            return ResultadoHecho(False, motivo="futuro")
        c.execute(text("update evento set estado = 'hecho' where id_evento = :e"), {"e": id_evento})
        if ev["tipo"] != "entreno":
            return ResultadoHecho(True, motivo="no_es_entreno")
        if ev["id_sesion"] is not None:
            return ResultadoHecho(True, motivo="ya_registrada")
        if not c.execute(text("select count(*) from evento_serie where id_evento = :e"), {"e": id_evento}).scalar():
            return ResultadoHecho(True, motivo="sin_plan")
        sid = c.execute(text("""
            insert into sesion (id_usuario, fecha, hora_inicio, nombre_objetivo, notas)
            values (:u, :f, :h, :t, 'Registrada desde el calendario')
            on conflict on constraint sesion_unica do update set id_usuario = excluded.id_usuario
            returning id_sesion"""),
            {"u": str(uid), "f": ev["fecha"], "h": ev["hora"], "t": ev["titulo"]}).scalar_one()
        n = c.execute(text("""
            insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg, rpe)
            select :s, id_ejercicio, numero_serie, repeticiones, kg, rpe from evento_serie where id_evento = :e
            on conflict on constraint serie_unica do nothing"""), {"s": sid, "e": id_evento}).rowcount
        c.execute(text("update evento set id_sesion = :s where id_evento = :e"), {"s": sid, "e": id_evento})
        return ResultadoHecho(True, series_registradas=n)


def cambiar_estado_evento(uid, id_evento: int, estado: str) -> None:
    with como_usuario(uid) as c:
        c.execute(text("update evento set estado = :e where id_evento = :id"), {"e": estado, "id": id_evento})


def borrar_evento(uid, id_evento: int) -> None:
    with como_usuario(uid) as c:
        c.execute(text("delete from evento where id_evento = :id"), {"id": id_evento})


def sesiones_por_dia(uid, desde, hasta) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select fecha, count(*) as sesiones, string_agg(coalesce(nombre_objetivo, 'Sesión'), ', ') as nombres
            from sesion where fecha between :d and :h group by fecha"""),
            {"d": desde, "h": hasta}).mappings().all())
