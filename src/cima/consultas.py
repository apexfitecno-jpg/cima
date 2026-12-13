"""Lecturas y escrituras en la base. Todo pasa por db.como_usuario / db.solo_lectura,
así que las políticas RLS se aplican siempre. Consultas siempre parametrizadas."""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal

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
    """Sesiones propias. Las de más de 3 meses están resumidas: sin series, pero con kg y récords."""
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select se.id_sesion, se.fecha, se.hora_inicio, se.nombre_objetivo, se.duracion_min, se.notas,
                   (se.resumida_en is not null) as resumida,
                   (select count(*) from serie s where s.id_sesion = se.id_sesion) as series,
                   coalesce((select sum(v.volumen_kg) from v_ejercicio_sesion v where v.id_sesion = se.id_sesion), 0)
                       as volumen_kg,
                   case when se.resumida_en is null
                        then (select count(*) from v_serie v where v.id_sesion = se.id_sesion and v.es_record)
                        else (select count(*) from v_ejercicio_sesion v where v.id_sesion = se.id_sesion and v.es_record)
                   end as records,
                   (select string_agg(distinct v.grupo_muscular, ', ') from v_ejercicio_sesion v
                     where v.id_sesion = se.id_sesion) as grupos
            from sesion se
            where se.id_usuario = :u
              and (cast(:d as date) is null or se.fecha >= :d) and (cast(:h as date) is null or se.fecha <= :h)
            order by se.fecha desc, se.hora_inicio desc nulls last"""),
            {"u": str(uid), "d": desde, "h": hasta}).mappings().all())


def series_de_sesion(uid, id_sesion: int) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select ejercicio, numero_serie, repeticiones, kg, rpe, es_record
            from v_serie where id_sesion = :s and id_usuario = :u order by ejercicio, numero_serie"""),
            {"s": id_sesion, "u": str(uid)}).mappings().all())


def resumen_de_sesion(uid, id_sesion: int) -> pd.DataFrame:
    """Lo que queda de una sesión resumida: por ejercicio, peso máximo y kg movidos."""
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select ejercicio, grupo_muscular, kg_max, volumen_kg, es_record from v_ejercicio_sesion
            where id_sesion = :s and id_usuario = :u order by ejercicio"""),
            {"s": id_sesion, "u": str(uid)}).mappings().all())


def progreso_ejercicio(uid, id_ejercicio: int) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select fecha, max(kg_max) as kg_max, sum(volumen_kg) as volumen_kg, bool_or(es_record) as record
            from v_ejercicio_sesion where id_ejercicio = :e and id_usuario = :u group by fecha order by fecha"""),
            {"e": id_ejercicio, "u": str(uid)}).mappings().all())


def ejercicios_usados(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select id_ejercicio, ejercicio as nombre, count(*) as sesiones
            from v_ejercicio_sesion where id_usuario = :u group by 1, 2 order by 3 desc"""),
            {"u": str(uid)}).mappings().all())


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
            from sesion where id_usuario = :u and fecha between :d and :h group by fecha"""),
            {"u": str(uid), "d": desde, "h": hasta}).mappings().all())


# ================================================================ social
def es_admin(uid) -> bool:
    with solo_lectura(uid) as c:
        return bool(c.execute(text("select interno.es_admin()")).scalar())


def buscar_usuarios(uid, texto: str = "") -> pd.DataFrame:
    """Perfiles públicos (nombre y nivel; nunca email) y si ya los sigues."""
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select p.id_usuario, p.nombre, p.nivel_experiencia,
                   exists (select 1 from seguimiento s where s.id_usuario_seguidor = :u
                           and s.id_usuario_seguido = p.id_usuario) as lo_sigo
            from interno.perfiles_publicos() p
            where p.id_usuario <> :u and (:t = '' or p.nombre ilike '%' || :t || '%')
            order by p.nombre limit 50"""), {"u": str(uid), "t": texto.strip()}).mappings().all())


def contadores_seguimiento(uid) -> tuple[int, int]:
    with solo_lectura(uid) as c:
        r = c.execute(text("""
            select (select count(*) from seguimiento where id_usuario_seguido = :u),
                   (select count(*) from seguimiento where id_usuario_seguidor = :u)"""), {"u": str(uid)}).one()
        return int(r[0]), int(r[1])


def seguir(uid, otro: str, si: bool) -> None:
    with como_usuario(uid) as c:
        if si:
            c.execute(text("""insert into seguimiento (id_usuario_seguidor, id_usuario_seguido) values (:u, :o)
                              on conflict do nothing"""), {"u": str(uid), "o": str(otro)})
        else:
            c.execute(text("delete from seguimiento where id_usuario_seguidor = :u and id_usuario_seguido = :o"),
                      {"u": str(uid), "o": str(otro)})


def feed(uid, limite: int = 30) -> pd.DataFrame:
    """Tus publicaciones y las de quien sigues, de la más reciente a la más antigua."""
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select pb.id_publicacion, pb.id_usuario, pf.nombre as autor, pb.texto, pb.foto, pb.fecha_hora,
                   (pb.id_usuario = :u) as mia,
                   (select count(*) from me_gusta m where m.id_publicacion = pb.id_publicacion) as me_gustas,
                   exists (select 1 from me_gusta m where m.id_publicacion = pb.id_publicacion
                           and m.id_usuario = :u) as me_gusta,
                   ps.id_sesion, se.fecha as sesion_fecha, se.nombre_objetivo as sesion_nombre,
                   (select count(*) from serie sr where sr.id_sesion = ps.id_sesion) as sesion_series
            from publicacion pb
            join interno.perfiles_publicos() pf on pf.id_usuario = pb.id_usuario
            left join publicacion_sesion ps using (id_publicacion)
            left join sesion se on se.id_sesion = ps.id_sesion
            where pb.id_usuario = :u
               or pb.id_usuario in (select id_usuario_seguido from seguimiento where id_usuario_seguidor = :u)
            order by pb.fecha_hora desc limit :l"""), {"u": str(uid), "l": limite}).mappings().all())


def series_compartidas(uid, id_sesion: int) -> pd.DataFrame:
    """Series de una sesión compartida; si está resumida, su resumen por ejercicio."""
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select e.nombre as ejercicio, s.numero_serie, s.repeticiones, s.kg
            from serie s join ejercicio e using (id_ejercicio) where s.id_sesion = :s
            union all
            select e.nombre, null, null, r.kg_max
            from sesion_ejercicio_resumen r join ejercicio e using (id_ejercicio) where r.id_sesion = :s
            order by 1, 2 nulls last"""), {"s": id_sesion}).mappings().all())


def publicar(uid, texto: str | None, foto: str | None, id_sesion: int | None) -> int:
    with como_usuario(uid) as c:
        pid = c.execute(text("""insert into publicacion (id_usuario, texto, foto) values (:u, :t, :f)
                                returning id_publicacion"""),
                        {"u": str(uid), "t": texto, "f": foto}).scalar_one()
        if id_sesion is not None:
            c.execute(text("insert into publicacion_sesion (id_publicacion, id_sesion) values (:p, :s)"),
                      {"p": pid, "s": id_sesion})
        return pid


def borrar_publicacion(uid, id_publicacion: int) -> str | None:
    """Devuelve la ruta de la foto (para borrarla del almacenamiento) o None."""
    with como_usuario(uid) as c:
        return c.execute(text("delete from publicacion where id_publicacion = :p returning foto"),
                         {"p": id_publicacion}).scalar()


def me_gusta(uid, id_publicacion: int, si: bool) -> None:
    with como_usuario(uid) as c:
        if si:
            c.execute(text("insert into me_gusta (id_usuario, id_publicacion) values (:u, :p) on conflict do nothing"),
                      {"u": str(uid), "p": id_publicacion})
        else:
            c.execute(text("delete from me_gusta where id_usuario = :u and id_publicacion = :p"),
                      {"u": str(uid), "p": id_publicacion})


# ---------------------------------------------------------------- quedadas y gimnasios
def gimnasios(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""select id_gimnasio, nombre, direccion, latitud, longitud, horario
                                     from gimnasio order by nombre""")).mappings().all())


def guardar_gimnasio(uid, nombre, direccion, latitud, longitud, horario, id_gimnasio: int | None = None) -> None:
    p = {"n": nombre.strip(), "d": direccion, "la": latitud, "lo": longitud, "h": horario, "id": id_gimnasio}
    with como_usuario(uid) as c:
        if id_gimnasio is None:
            c.execute(text("""insert into gimnasio (nombre, direccion, latitud, longitud, horario)
                              values (:n, :d, :la, :lo, :h)"""), p)
        else:
            c.execute(text("""update gimnasio set nombre = :n, direccion = :d, latitud = :la, longitud = :lo,
                              horario = :h where id_gimnasio = :id"""), p)


class SinPlazas(Exception):
    pass


def quedadas(uid, desde) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select q.id_quedada, q.fecha, q.hora, q.tipo_entreno, q.plazas, q.id_usuario as id_organizador,
                   pf.nombre as organizador, g.nombre as gimnasio, g.direccion, g.latitud, g.longitud,
                   (select count(*) from participacion p where p.id_quedada = q.id_quedada
                    and p.estado <> 'cancelado') as ocupadas,
                   (select p.estado from participacion p where p.id_quedada = q.id_quedada
                    and p.id_usuario = :u) as mi_estado
            from quedada q join gimnasio g using (id_gimnasio)
            join interno.perfiles_publicos() pf on pf.id_usuario = q.id_usuario
            where q.fecha >= :d order by q.fecha, q.hora"""), {"u": str(uid), "d": desde}).mappings().all())


def participantes(uid, id_quedada: int) -> list[str]:
    with solo_lectura(uid) as c:
        return list(c.execute(text("""
            select pf.nombre from participacion p join interno.perfiles_publicos() pf using (id_usuario)
            where p.id_quedada = :q and p.estado <> 'cancelado' order by pf.nombre"""), {"q": id_quedada}).scalars())


def crear_quedada(uid, id_gimnasio: int, fecha, hora, tipo: str | None, plazas: int) -> int:
    """El organizador queda apuntado automáticamente (ocupa una plaza)."""
    with como_usuario(uid) as c:
        qid = c.execute(text("""insert into quedada (id_usuario, id_gimnasio, fecha, hora, tipo_entreno, plazas)
                                values (:u, :g, :f, :h, :t, :p) returning id_quedada"""),
                        {"u": str(uid), "g": id_gimnasio, "f": fecha, "h": hora, "t": tipo, "p": plazas}).scalar_one()
        c.execute(text("insert into participacion (id_usuario, id_quedada, estado) values (:u, :q, 'confirmado')"),
                  {"u": str(uid), "q": qid})
        return qid


def apuntarse(uid, id_quedada: int, si: bool) -> None:
    try:
        with como_usuario(uid) as c:
            if si:
                c.execute(text("""insert into participacion (id_usuario, id_quedada, estado) values (:u, :q, 'apuntado')
                                  on conflict (id_usuario, id_quedada) do update set estado = 'apuntado'"""),
                          {"u": str(uid), "q": id_quedada})
            else:
                c.execute(text("update participacion set estado = 'cancelado' where id_usuario = :u and id_quedada = :q"),
                          {"u": str(uid), "q": id_quedada})
    except IntegrityError as e:
        if "plazas libres" in str(e.orig):
            raise SinPlazas from None
        raise


def borrar_quedada(uid, id_quedada: int) -> None:
    with como_usuario(uid) as c:
        c.execute(text("delete from quedada where id_quedada = :q"), {"q": id_quedada})


def mis_quedadas(uid, desde, hasta) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select q.fecha, q.hora, g.nombre as gimnasio from participacion p
            join quedada q using (id_quedada) join gimnasio g using (id_gimnasio)
            where p.id_usuario = :u and p.estado <> 'cancelado' and q.fecha between :d and :h"""),
            {"u": str(uid), "d": desde, "h": hasta}).mappings().all())


# ================================================================ entreno rápido (del prototipo)
NOMBRE_SESION_RAPIDA = "Entreno de hoy"


def datos_montana(uid) -> tuple[float, set]:
    """Volumen total (reps × kg) y días entrenados, contando también las sesiones resumidas."""
    with solo_lectura(uid) as c:
        vol = c.execute(text("select coalesce(sum(volumen_kg), 0) from v_ejercicio_sesion where id_usuario = :u"),
                        {"u": str(uid)}).scalar()
        dias = set(c.execute(text("select distinct fecha from v_ejercicio_sesion where id_usuario = :u"),
                             {"u": str(uid)}).scalars())
        return float(vol or 0), dias


def ultima_y_record(uid, id_ejercicio: int) -> dict:
    with solo_lectura(uid) as c:
        r = c.execute(text("""
            select (select s.repeticiones from serie s join sesion se using (id_sesion)
                    where se.id_usuario = :u and s.id_ejercicio = :e
                    order by se.fecha desc, s.id_serie desc limit 1) as ult_reps,
                   (select s.kg from serie s join sesion se using (id_sesion)
                    where se.id_usuario = :u and s.id_ejercicio = :e
                    order by se.fecha desc, s.id_serie desc limit 1) as ult_kg,
                   (select max(kg_max) from v_ejercicio_sesion
                    where id_usuario = :u and id_ejercicio = :e) as record"""),
            {"u": str(uid), "e": id_ejercicio}).mappings().one()
        return {k: (float(v) if v is not None and k != "ult_reps" else v) for k, v in r.items()}


def registrar_serie_rapida(uid, id_ejercicio: int, reps: int, kg: float | None, rpe: float | None, hoy) -> bool:
    """Añade una serie a la sesión «Entreno de hoy» (la crea si no existe). Devuelve True si es récord."""
    with como_usuario(uid) as c:
        record_previo = c.execute(text("""select max(kg_max) from v_ejercicio_sesion
                                          where id_usuario = :u and id_ejercicio = :e"""),
                                  {"u": str(uid), "e": id_ejercicio}).scalar()
        sid = c.execute(text("""
            insert into sesion (id_usuario, fecha, hora_inicio, nombre_objetivo)
            values (:u, :f, null, :n)
            on conflict on constraint sesion_unica do update set id_usuario = excluded.id_usuario
            returning id_sesion"""), {"u": str(uid), "f": hoy, "n": NOMBRE_SESION_RAPIDA}).scalar_one()
        c.execute(text("""
            insert into serie (id_sesion, id_ejercicio, numero_serie, repeticiones, kg, rpe)
            values (:s, :e, (select coalesce(max(numero_serie), 0) + 1 from serie
                             where id_sesion = :s and id_ejercicio = :e), :r, :kg, :rpe)"""),
                  {"s": sid, "e": id_ejercicio, "r": reps, "kg": kg, "rpe": rpe})
        return kg is not None and record_previo is not None and kg > float(record_previo)


def series_de_hoy(uid, hoy) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select s.id_serie, e.nombre as ejercicio, s.numero_serie, s.repeticiones, s.kg, s.rpe,
                   se.nombre_objetivo as sesion, (se.nombre_objetivo = :n) as rapida
            from serie s join sesion se using (id_sesion) join ejercicio e using (id_ejercicio)
            where se.id_usuario = :u and se.fecha = :f order by s.id_serie"""),
            {"u": str(uid), "f": hoy, "n": NOMBRE_SESION_RAPIDA}).mappings().all())


def borrar_serie(uid, id_serie: int) -> None:
    """Borra la serie; si la sesión «Entreno de hoy» queda vacía, la borra también."""
    with como_usuario(uid) as c:
        sid = c.execute(text("delete from serie where id_serie = :s returning id_sesion"), {"s": id_serie}).scalar()
        if sid is not None:
            c.execute(text("""delete from sesion where id_sesion = :s and nombre_objetivo = :n
                              and not exists (select 1 from serie where id_sesion = :s)"""),
                      {"s": sid, "n": NOMBRE_SESION_RAPIDA})


# ================================================================ salud
def ultima_evaluacion(uid) -> dict | None:
    with solo_lectura(uid) as c:
        r = c.execute(text("""
            select e.id_evaluacion, e.fecha, e.peso_kg, e.altura_cm, e.nivel_actividad, e.objetivo, e.sexo, e.edad,
                   p.calorias, p.proteinas_g, p.carbohidratos_g, p.grasas_g
            from evaluacion e left join lateral (
                select * from plan_nutricional pn where pn.id_evaluacion = e.id_evaluacion
                order by pn.id_plan desc limit 1) p on true
            where e.id_usuario = :u order by e.fecha desc, e.id_evaluacion desc limit 1"""),
            {"u": str(uid)}).mappings().first()
        if r is None:
            return None
        return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in r.items()}


def evolucion_peso(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""select fecha, peso_kg from evaluacion where id_usuario = :u
                                     and peso_kg is not null order by fecha"""), {"u": str(uid)}).mappings().all())


def guardar_evaluacion(uid, hoy, edad, sexo, peso_kg, altura_cm, actividad, objetivo, plan) -> None:
    """Evaluación + plan nutricional calculado, en una transacción."""
    with como_usuario(uid) as c:
        eid = c.execute(text("""
            insert into evaluacion (id_usuario, fecha, peso_kg, altura_cm, nivel_actividad, objetivo, sexo, edad)
            values (:u, :f, :p, :a, :ac, :o, :s, :e) returning id_evaluacion"""),
            {"u": str(uid), "f": hoy, "p": peso_kg, "a": altura_cm, "ac": actividad, "o": objetivo,
             "s": sexo, "e": edad}).scalar_one()
        c.execute(text("""insert into plan_nutricional (id_evaluacion, fecha, calorias, proteinas_g, carbohidratos_g, grasas_g)
                          values (:e, :f, :k, :p, :c, :g)"""),
                  {"e": eid, "f": hoy, "k": plan.calorias, "p": plan.proteinas_g, "c": plan.carbohidratos_g,
                   "g": plan.grasas_g})


def comidas_del_dia(uid, dia) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""select id_comida, hora, alimento, calorias, proteinas_g, carbohidratos_g, grasas_g
                                     from comida where id_usuario = :u and fecha = :f order by hora nulls last, id_comida"""),
                             {"u": str(uid), "f": dia}).mappings().all())


def anadir_comida(uid, dia, hora, alimento, kcal, prot, carbs, grasa) -> None:
    with como_usuario(uid) as c:
        c.execute(text("""insert into comida (id_usuario, fecha, hora, alimento, calorias, proteinas_g, carbohidratos_g, grasas_g)
                          values (:u, :f, :h, :a, :k, :p, :c, :g)"""),
                  {"u": str(uid), "f": dia, "h": hora, "a": alimento, "k": kcal, "p": prot, "c": carbs, "g": grasa})


def borrar_comida(uid, id_comida: int) -> None:
    with como_usuario(uid) as c:
        c.execute(text("delete from comida where id_comida = :c"), {"c": id_comida})


# ================================================================ logros
def comprobar_logros(uid) -> list[tuple[str, str]]:
    """Concede los logros que ya cumples y devuelve los nuevos (nombre, icono)."""
    with como_usuario(uid) as c:
        return [(r.nombre, r.icono) for r in c.execute(text("select * from interno.comprobar_logros()"))]


def logros(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select l.id_logro, l.nombre, l.descripcion, l.condicion, l.icono, ul.conseguido_en
            from logro l left join usuario_logro ul on ul.id_logro = l.id_logro and ul.id_usuario = :u
            order by ul.conseguido_en is null, ul.conseguido_en, l.id_logro"""), {"u": str(uid)}).mappings().all())


# ================================================================ modo Pro
def estado_pro(uid) -> dict:
    with solo_lectura(uid) as c:
        es = bool(c.execute(text("select interno.es_pro(:u)"), {"u": str(uid)}).scalar())
        sub = c.execute(text("""select estado, fecha_inicio, fecha_fin, precio from suscripcion
                                where id_usuario = :u order by (estado = 'activa') desc, fecha_inicio desc limit 1"""),
                        {"u": str(uid)}).mappings().first()
        return {"es_pro": es, "suscripcion": dict(sub) if sub else None}


class LimiteAnalisis(Exception):
    pass


class NoEsPro(Exception):
    pass


def guardar_analisis(uid, hoy, foto_frontal, foto_lateral, grasa, comentario, medidas: dict | None) -> None:
    try:
        with como_usuario(uid) as c:
            c.execute(text("""insert into analisis_corporal (id_usuario, fecha, foto_frontal, foto_lateral,
                                     grasa_estimada_pct, medidas, comentario_ia)
                              values (:u, :f, :ff, :fl, :g, cast(:m as jsonb), :c)"""),
                      {"u": str(uid), "f": hoy, "ff": foto_frontal, "fl": foto_lateral, "g": grasa,
                       "m": None if not medidas else json.dumps(medidas), "c": comentario})
    except IntegrityError as e:
        if "máximo de 20" in str(e.orig):
            raise LimiteAnalisis from None
        raise
    except Exception as e:  # la política restrictiva rechaza la escritura si no eres Pro
        if "row-level security" in str(getattr(e, "orig", e)):
            raise NoEsPro from None
        raise


def analisis_del_mes(uid, hoy) -> int:
    with solo_lectura(uid) as c:
        return int(c.execute(text("""select count(*) from analisis_corporal where id_usuario = :u
                                     and date_trunc('month', fecha) = date_trunc('month', cast(:f as date))"""),
                             {"u": str(uid), "f": hoy}).scalar())


def historial_analisis(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""select id_analisis, fecha, foto_frontal, foto_lateral, grasa_estimada_pct,
                                     medidas, comentario_ia from analisis_corporal where id_usuario = :u
                                     order by fecha desc, id_analisis desc"""), {"u": str(uid)}).mappings().all())


def borrar_analisis(uid, id_analisis: int) -> list[str]:
    """Borra un análisis propio y devuelve las rutas de sus fotos (para borrarlas del almacenamiento)."""
    with como_usuario(uid) as c:
        r = c.execute(text("""delete from analisis_corporal where id_analisis = :a and id_usuario = :u
                              returning foto_frontal, foto_lateral"""),
                      {"a": id_analisis, "u": str(uid)}).first()
        return [x for x in (r or []) if x]


# ---------------------------------------------------------------- objetivos y plan de entrenamiento
def plan_activo(uid) -> dict | None:
    with solo_lectura(uid) as c:
        r = c.execute(text("""select id_plan, objetivo, nivel, dias_semana, fecha_inicio, semanas, creado
                              from plan_entreno where id_usuario = :u and activo"""),
                      {"u": str(uid)}).mappings().first()
        return dict(r) if r else None


def planes_anteriores(uid) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select id_plan, objetivo, fecha_inicio, fecha_fin, motivo_fin,
                   (select count(*) from evaluacion_plan ev where ev.id_plan = p.id_plan) as evaluaciones
            from plan_entreno p where id_usuario = :u and not activo
            order by fecha_inicio desc, id_plan desc"""), {"u": str(uid)}).mappings().all())


def empezar_plan(uid, objetivo: str, nivel: str, dias: list[int], fecha_inicio, semanas: int, hoy) -> int:
    """Termina el plan activo (si lo hay) y empieza otro, en una sola transacción."""
    with como_usuario(uid) as c:
        c.execute(text("""update plan_entreno set activo = false, fecha_fin = greatest(fecha_inicio, :h),
                                 motivo_fin = coalesce(motivo_fin, 'Cambio a otro plan')
                          where id_usuario = :u and activo"""), {"u": str(uid), "h": hoy})
        return c.execute(text("""
            insert into plan_entreno (id_usuario, objetivo, nivel, dias_semana, fecha_inicio, semanas)
            values (:u, :o, :n, cast(:d as smallint[]), :f, :s) returning id_plan"""),
            {"u": str(uid), "o": objetivo, "n": nivel, "d": sorted(set(dias)), "f": fecha_inicio,
             "s": semanas}).scalar_one()


def cambiar_dias_plan(uid, id_plan: int, dias: list[int]) -> None:
    with como_usuario(uid) as c:
        c.execute(text("update plan_entreno set dias_semana = cast(:d as smallint[]) where id_plan = :p"),
                  {"d": sorted(set(dias)), "p": id_plan})


def terminar_plan(uid, id_plan: int, motivo: str, hoy) -> None:
    """Cierra el plan y cancela sus entrenos futuros aún pendientes (los hechos se conservan)."""
    with como_usuario(uid) as c:
        c.execute(text("""update plan_entreno set activo = false, fecha_fin = greatest(fecha_inicio, :h),
                                 motivo_fin = :m where id_plan = :p"""),
                  {"p": id_plan, "h": hoy, "m": (motivo or "").strip() or None})
        c.execute(text("""update evento set estado = 'cancelado'
                          where id_plan = :p and estado = 'pendiente' and fecha > :h"""), {"p": id_plan, "h": hoy})


def fechas_programadas(uid, id_plan: int) -> set:
    with solo_lectura(uid) as c:
        return {r[0] for r in c.execute(text("select fecha from evento where id_plan = :p"), {"p": id_plan})}


def programar_entrenos(uid, id_plan: int, entrenos: list[tuple]) -> int:
    """entrenos: (fecha, titulo, [SerieNueva]). No duplica fechas ya programadas desde este plan.
    Todo en una transacción. Devuelve cuántos entrenos se han creado."""
    n = 0
    with como_usuario(uid) as c:
        ya = {r[0] for r in c.execute(text("select fecha from evento where id_plan = :p"), {"p": id_plan})}
        for fecha, titulo, series in entrenos:
            if fecha in ya:
                continue
            eid = c.execute(text("""insert into evento (id_usuario, titulo, tipo, fecha, estado, id_plan)
                                    values (:u, :t, 'entreno', :f, 'pendiente', :p) returning id_evento"""),
                            {"u": str(uid), "t": titulo, "f": fecha, "p": id_plan}).scalar_one()
            _guardar_plan(c, eid, series)
            ya.add(fecha)
            n += 1
    return n


def adherencia_plan(uid, id_plan: int, hoy) -> tuple[int, int]:
    """(entrenos hechos, entrenos programados) hasta hoy incluido."""
    with solo_lectura(uid) as c:
        r = c.execute(text("""select count(*) filter (where estado = 'hecho'), count(*)
                              from evento where id_plan = :p and fecha <= :h"""),
                      {"p": id_plan, "h": hoy}).one()
        return int(r[0]), int(r[1])


def proximos_entrenos_plan(uid, id_plan: int, hoy, limite: int = 7) -> pd.DataFrame:
    with solo_lectura(uid) as c:
        return _df(c.execute(text("""
            select id_evento, fecha, titulo, estado from evento
            where id_plan = :p and fecha >= :h order by fecha limit :l"""),
            {"p": id_plan, "h": hoy, "l": limite}).mappings().all())


def ultimos_kg(uid, nombres: list[str]) -> dict[str, float]:
    """Carga de la serie más pesada de la última sesión de cada ejercicio (para precargar el plan con
    cargas reales, nunca inventadas)."""
    if not nombres:
        return {}
    with solo_lectura(uid) as c:
        filas = c.execute(text("""
            select distinct on (ej.nombre) ej.nombre, s.kg
            from serie s join sesion se using (id_sesion) join ejercicio ej using (id_ejercicio)
            where se.id_usuario = :u and s.kg is not null and ej.nombre = any(:n)
            order by ej.nombre, se.fecha desc, se.hora_inicio desc nulls last, s.kg desc"""),
            {"u": str(uid), "n": list(nombres)}).all()
        return {r[0]: float(r[1]) for r in filas}


def mejor_e1rm(uid, nombre_ejercicio: str, desde, hasta) -> float | None:
    """Mejor 1RM estimado (Epley contando el RIR) en series de hasta 12 repeticiones totales."""
    with solo_lectura(uid) as c:
        v = c.execute(text("""
            select max(s.kg * (1 + (s.repeticiones + coalesce(10 - s.rpe, 0)) / 30.0))
            from serie s join sesion se using (id_sesion) join ejercicio ej using (id_ejercicio)
            where se.id_usuario = :u and ej.nombre = :n and se.fecha between :d and :h
              and s.kg > 0 and s.repeticiones >= 1
              and s.repeticiones + coalesce(10 - s.rpe, 0) <= 12"""),
            {"u": str(uid), "n": nombre_ejercicio, "d": desde, "h": hasta}).scalar()
        return round(float(v), 1) if v is not None else None


def series_por_grupo(uid, desde, hasta) -> dict[str, int]:
    """Series registradas por grupo muscular en un periodo (volumen real)."""
    with solo_lectura(uid) as c:
        filas = c.execute(text("""
            select coalesce(ej.grupo_muscular, 'Otro'), count(*)
            from serie s join sesion se using (id_sesion) join ejercicio ej using (id_ejercicio)
            where se.id_usuario = :u and se.fecha between :d and :h group by 1 order by 2 desc"""),
            {"u": str(uid), "d": desde, "h": hasta}).all()
        return {r[0]: int(r[1]) for r in filas}


def evaluaciones_plan(uid, id_plan: int) -> list[dict]:
    with solo_lectura(uid) as c:
        filas = c.execute(text("""
            select id_evaluacion_plan, fecha, tests, mejora, comodidad, fatiga, recuperacion, decision, comentario
            from evaluacion_plan where id_plan = :p order by fecha"""), {"p": id_plan}).mappings().all()
        out = []
        for r in filas:
            d = dict(r)
            d["tests"] = {k: float(v) for k, v in (d["tests"] or {}).items() if v is not None}
            out.append(d)
        return out


def guardar_evaluacion_plan(uid, id_plan: int, fecha, tests: dict, mejora, comodidad, fatiga,
                            recuperacion, decision, comentario) -> None:
    """Una evaluación por plan y día: si ya existe la de ese día, se sustituye."""
    limpios = {k: float(v) for k, v in tests.items() if v is not None}
    with como_usuario(uid) as c:
        c.execute(text("""
            insert into evaluacion_plan (id_plan, fecha, tests, mejora, comodidad, fatiga, recuperacion,
                                         decision, comentario)
            values (:p, :f, cast(:t as jsonb), :me, :co, :fa, :re, :de, :cm)
            on conflict on constraint evaluacion_plan_unica do update set
                tests = excluded.tests, mejora = excluded.mejora, comodidad = excluded.comodidad,
                fatiga = excluded.fatiga, recuperacion = excluded.recuperacion,
                decision = excluded.decision, comentario = excluded.comentario"""),
            {"p": id_plan, "f": fecha, "t": json.dumps(limpios), "me": mejora, "co": comodidad,
             "fa": fatiga, "re": recuperacion, "de": decision, "cm": (comentario or "").strip() or None})


def borrar_evaluacion_plan(uid, id_evaluacion_plan: int) -> None:
    with como_usuario(uid) as c:
        c.execute(text("delete from evaluacion_plan where id_evaluacion_plan = :e"), {"e": id_evaluacion_plan})
