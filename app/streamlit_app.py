"""CIMA · App web para medir tus entrenos. Archivo de entrada para Streamlit."""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from cima import archivos, auth, consultas, importar, vista_calendario as vc  # noqa: E402
from cima.config import ConfiguracionIncompleta  # noqa: E402
from cima.reglas import (ESTADOS_EVENTO, TIPOS_EVENTO, EventoNuevo, ObjetivoNuevo, SerieNueva,  # noqa: E402
                         SesionNueva, errores_evento, errores_objetivo, errores_serie, errores_sesion,
                         estado_objetivo, numerar_series, vacio)

st.set_page_config(page_title="CIMA", page_icon="⛰️", layout="centered")

NIVELES = ["principiante", "intermedio", "avanzado"]


def uid() -> str:
    return auth.usuario_actual()


# =============================================================== acceso
def pantalla_login():
    st.title("⛰️ CIMA")
    st.caption("Mide tus entrenos y mejora hasta llegar a la cima.")
    with st.form("form_login"):
        email = st.text_input("Email", autocomplete="email")
        pw = st.text_input("Contraseña", type="password", autocomplete="current-password")
        if st.form_submit_button("Entrar", type="primary", width="stretch"):
            if not email or not pw:
                st.error("Escribe tu email y tu contraseña.")
            elif err := auth.iniciar_sesion(email, pw):
                st.error(err)
            else:
                st.rerun()
    st.info("El acceso es por invitación. Si no tienes cuenta, pídesela al administrador.")


def pantalla_crear_perfil():
    st.title("Bienvenido/a 👋")
    st.write("Antes de empezar, completa tu perfil. Solo el nombre es obligatorio.")
    with st.form("form_perfil_nuevo"):
        nombre = st.text_input("Nombre *")
        st.text_input("Email", value=st.session_state.email, disabled=True)
        fnac = st.date_input("Fecha de nacimiento (opcional)", value=None,
                             min_value=date(1920, 1, 1), max_value=date.today())
        nivel = st.selectbox("Nivel de experiencia (opcional)", NIVELES, index=None, placeholder="Sin indicar")
        if st.form_submit_button("Guardar perfil", type="primary"):
            if not nombre.strip():
                st.error("El nombre es obligatorio.")
            else:
                consultas.guardar_perfil(uid(), nombre, st.session_state.email, fnac, nivel)
                st.session_state.pop("perfil", None)
                st.rerun()


# =============================================================== páginas
def pagina_inicio():
    p = st.session_state.perfil
    st.title(f"Hola, {p['nombre'].split()[0]} 💪")
    h = consultas.historial(uid(), desde=date.today() - timedelta(days=30))
    c1, c2, c3 = st.columns(3)
    c1.metric("Sesiones (30 días)", len(h))
    c2.metric("Series", int(h["series"].sum()) if len(h) else 0)
    c3.metric("Récords 🏆", int(h["records"].sum()) if len(h) else 0)
    if len(h):
        st.subheader("Últimas sesiones")
        st.dataframe(h[["fecha", "nombre_objetivo", "series", "volumen_kg", "records"]].head(5),
                     hide_index=True, width="stretch",
                     column_config={"fecha": "Fecha", "nombre_objetivo": "Sesión", "series": "Series",
                                    "volumen_kg": st.column_config.NumberColumn("Volumen (kg)", format="%.0f"),
                                    "records": "Récords"})
    else:
        st.info("Aún no tienes sesiones este mes. Empieza en **Registrar sesión** o **Importar CSV**.")

    hoy = date.today()
    proximos = consultas.eventos(uid(), hoy, hoy + timedelta(days=7))
    proximos = proximos[proximos["estado"] == "pendiente"] if len(proximos) else proximos
    if len(proximos):
        st.subheader("Próximos 7 días")
        for r in proximos.itertuples():
            cuando = "Hoy" if r.fecha == hoy else f"{r.fecha:%d/%m}"
            st.write(f"{TIPOS_EVENTO[r.tipo]} · **{cuando}**" + (f" {r.hora:%H:%M}" if r.hora else "") + f" — {r.titulo}")


def _series_vacias() -> pd.DataFrame:
    return pd.DataFrame({"ejercicio": pd.Series(dtype=str), "repeticiones": pd.Series(dtype="Int64"),
                         "kg": pd.Series(dtype=float), "rpe": pd.Series(dtype=float)})


def _plantilla_series(copiar: bool) -> pd.DataFrame:
    """Precarga: los ejercicios de tu última sesión (con kg y reps), si lo pides y existe."""
    if not copiar:
        return _series_vacias()
    h = consultas.historial(uid())
    if not len(h):
        return _series_vacias()
    s = consultas.series_de_sesion(uid(), int(h.iloc[0]["id_sesion"]))
    return s[["ejercicio", "repeticiones", "kg", "rpe"]] if len(s) else _series_vacias()


def _editor_series(datos: pd.DataFrame, key: str, nombres: list[str]) -> pd.DataFrame:
    return st.data_editor(
        datos, num_rows="dynamic", width="stretch", hide_index=True, key=key,
        column_config={
            "ejercicio": st.column_config.SelectboxColumn("Ejercicio", options=nombres, required=True, width="medium"),
            "repeticiones": st.column_config.NumberColumn("Reps", min_value=0, max_value=1000, step=1, required=True),
            "kg": st.column_config.NumberColumn("Kg", min_value=0.0, max_value=1000.0, step=0.5),
            "rpe": st.column_config.NumberColumn("RPE", min_value=1.0, max_value=10.0, step=0.5),
        })


def _leer_series(tabla: pd.DataFrame, ids: dict) -> tuple[list[SerieNueva], list[str]]:
    """Convierte la tabla editada en series numeradas, con errores que indican la fila."""
    series, errores = [], []
    for i, r in enumerate(tabla.dropna(how="all").itertuples(index=False), 1):
        if vacio(r.ejercicio) or vacio(r.repeticiones):
            errores.append(f"Fila {i}: faltan el ejercicio o las repeticiones.")
            continue
        s = SerieNueva(int(ids[r.ejercicio]), 1, int(r.repeticiones),
                       None if vacio(r.kg) else float(r.kg), None if vacio(r.rpe) else float(r.rpe))
        errores += [f"Fila {i}: {e}" for e in errores_serie(s)]
        series.append(s)
    return numerar_series(series), errores


def pagina_registrar():
    st.title("Registrar sesión")
    cat = consultas.catalogo_ejercicios(uid())
    nombres = cat["nombre"].tolist()
    ids = dict(zip(cat["nombre"], cat["id_ejercicio"]))

    st.toggle("Copiar los ejercicios de mi última sesión", key="repetir")
    c1, c2 = st.columns(2)
    fecha = c1.date_input("Fecha", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
    if "hora_def" not in st.session_state:   # se fija una vez para no borrar lo que escribas
        ahora = datetime.now().replace(second=0, microsecond=0)
        st.session_state.hora_def = ahora.replace(minute=ahora.minute - ahora.minute % 15).time()
    hora = c2.time_input("Hora de inicio", value=st.session_state.hora_def, step=900)
    c3, c4 = st.columns(2)
    nombre = c3.text_input("Nombre / objetivo", placeholder="p. ej. Pecho y tríceps")
    duracion = c4.number_input("Duración (min)", min_value=1, max_value=1440, value=None, placeholder="Opcional")
    notas = st.text_area("Notas", placeholder="Opcional", height=68)

    st.markdown("**Series** — una fila por serie; se numeran solas. Deja *kg* vacío si es peso corporal.")
    tabla = _editor_series(_plantilla_series(st.session_state.get("repetir", False)),
                           f"series_{st.session_state.get('repetir', False)}", nombres)

    if st.button("Guardar sesión", type="primary", width="stretch"):
        sesion = SesionNueva(fecha, hora, duracion, nombre.strip() or None, notas.strip() or None)
        errores = [f"Sesión: {e}" for e in errores_sesion(sesion)]
        series, errs = _leer_series(tabla, ids)
        errores += errs
        if not series and not errs:
            errores.append("Añade al menos una serie.")
        if errores:
            for e in errores:
                st.error(e)
            return
        try:
            consultas.crear_sesion(uid(), sesion, series)
        except consultas.SesionDuplicada:
            st.error("Ya tienes una sesión con la misma fecha, hora y nombre. Cambia la hora o el nombre, "
                     "o búscala en **Historial**.")
            return
        st.success(f"✅ Sesión guardada con {len(series)} series.")
        st.balloons()


def pagina_historial():
    st.title("Historial")
    c1, c2 = st.columns(2)
    desde = c1.date_input("Desde", value=date.today() - timedelta(days=90), format="DD/MM/YYYY")
    hasta = c2.date_input("Hasta", value=date.today(), format="DD/MM/YYYY")
    h = consultas.historial(uid(), desde, hasta)
    if not len(h):
        st.info("No hay sesiones en estas fechas.")
        return
    st.caption(f"{len(h)} sesiones · toca una para ver sus series")
    for r in h.itertuples():
        titulo = f"{r.fecha:%d/%m/%Y} · {r.nombre_objetivo or 'Sesión'} · {r.series} series" + \
                 (f" · 🏆 {r.records}" if r.records else "")
        with st.expander(titulo):
            if r.notas:
                st.caption(r.notas)
            s = consultas.series_de_sesion(uid(), r.id_sesion)
            st.dataframe(s, hide_index=True, width="stretch", column_config={
                "ejercicio": "Ejercicio", "numero_serie": "Nº", "repeticiones": "Reps", "kg": "Kg",
                "rpe": "RPE", "es_record": st.column_config.CheckboxColumn("Récord")})
            if st.checkbox("Quiero borrar esta sesión", key=f"conf_{r.id_sesion}"):
                if st.button("Borrar definitivamente", key=f"del_{r.id_sesion}", type="secondary"):
                    consultas.borrar_sesion(uid(), r.id_sesion)
                    st.rerun()


def pagina_progreso():
    st.title("Progreso")
    usados = consultas.ejercicios_usados(uid())
    if not len(usados):
        st.info("Cuando registres series aparecerá aquí tu evolución por ejercicio.")
        return
    cat = consultas.catalogo_ejercicios(uid())
    usados = usados.merge(cat[["id_ejercicio", "grupo_muscular"]], on="id_ejercicio", how="left")
    grupos = sorted(usados["grupo_muscular"].dropna().unique())
    grupo = st.segmented_control("Grupo muscular", ["Todos"] + grupos, default="Todos")
    opciones = usados if grupo in (None, "Todos") else usados[usados["grupo_muscular"] == grupo]
    nombre = st.selectbox("Ejercicio", opciones["nombre"].tolist())
    eid = int(opciones.loc[opciones["nombre"] == nombre, "id_ejercicio"].iloc[0])
    p = consultas.progreso_ejercicio(uid(), eid)
    if p["kg_max"].notna().any():
        c1, c2 = st.columns(2)
        c1.metric("Mejor marca", f"{p['kg_max'].max():g} kg")
        if len(p) > 1 and pd.notna(p["kg_max"].iloc[0]):
            c2.metric("Desde el inicio", f"{p['kg_max'].iloc[-1]:g} kg",
                      f"{p['kg_max'].iloc[-1] - p['kg_max'].iloc[0]:+g} kg")
        st.line_chart(p.set_index("fecha")[["kg_max"]].rename(columns={"kg_max": "Kg máximo"}))
    st.dataframe(p, hide_index=True, width="stretch", column_config={
        "fecha": "Fecha", "kg_max": "Kg máx.", "volumen_kg": st.column_config.NumberColumn("Volumen", format="%.0f"),
        "record": st.column_config.CheckboxColumn("Récord")})


def pagina_importar():
    st.title("Importar sesiones (CSV)")
    st.write("Una fila por serie. Puedes reimportar el mismo archivo: **no se duplica nada**.")
    st.download_button("Descargar plantilla", importar.PLANTILLA, "plantilla_cima.csv", "text/csv")
    f = st.file_uploader("Archivo CSV", type=["csv"])
    if not f:
        return
    try:
        df = importar.leer_csv(f.getvalue())
    except Exception:  # noqa: BLE001
        st.error("No se pudo leer el archivo. Guárdalo como CSV (separado por comas o punto y coma).")
        return
    cat = consultas.catalogo_ejercicios(uid())
    v = importar.validar(df, dict(zip(cat["nombre"], cat["id_ejercicio"])))

    st.subheader("Vista previa")
    c1, c2, c3 = st.columns(3)
    c1.metric("Filas", v.filas_totales)
    c2.metric("Listas para importar", v.filas_validas)
    c3.metric("Con problemas", v.filas_totales - v.filas_validas)
    st.dataframe(df.head(50), hide_index=True, width="stretch")
    if v.problemas:
        st.warning("Estas filas **no** se importarán. Corrígelas en el archivo y vuelve a subirlo "
                   "(lo ya importado no se duplicará).")
        st.dataframe(pd.DataFrame([p.__dict__ for p in v.problemas]), hide_index=True, width="stretch",
                     column_config={"fila": "Fila", "problema": "Problema", "solucion": "Cómo resolverlo"})
    if not v.sesiones:
        return
    if st.button(f"Importar {v.filas_validas} series en {len(v.sesiones)} sesiones", type="primary"):
        barra = st.progress(0.0, "Importando…")
        r = consultas.importar_sesiones(uid(), v.sesiones, lambda i, n: barra.progress(i / n, f"Sesión {i} de {n}"))
        barra.empty()
        st.success(f"✅ Sesiones nuevas: {r.sesiones_nuevas} · ya existentes: {r.sesiones_existentes}  \n"
                   f"Series nuevas: {r.series_nuevas} · ya existentes (omitidas): {r.series_existentes}")


# --------------------------------------------------------------- calendario
def aviso(texto: str) -> None:
    """Mensaje que sobrevive al st.rerun() y se muestra una vez arriba de la página."""
    st.session_state.aviso_pendiente = texto


ICONO_PENDIENTE = {"entreno": "🏋️", "evento": "📌", "meta": "🎯"}


def _marcas(desde, hasta) -> dict:
    marcas: dict = {}
    for r in consultas.sesiones_por_dia(uid(), desde, hasta).itertuples():
        marcas.setdefault(r.fecha, []).append("💪" * min(int(r.sesiones), 3))
    for r in consultas.eventos(uid(), desde, hasta).itertuples():
        icono = {"hecho": "✅", "cancelado": "❌"}.get(r.estado, ICONO_PENDIENTE[r.tipo])
        marcas.setdefault(r.fecha, []).append(icono)
    for r in consultas.mis_quedadas(uid(), desde, hasta).itertuples():
        marcas.setdefault(r.fecha, []).append("🤝")
    obj = consultas.objetivos(uid())
    for r in obj.itertuples() if len(obj) else []:
        if r.fecha_limite is not None and desde <= r.fecha_limite <= hasta:
            marcas.setdefault(r.fecha_limite, []).append("🏁")
    return marcas


def _mensaje_hecho(r, res) -> None:
    if res.motivo == "futuro":
        st.error(f"Este entreno es para el {r.fecha:%d/%m/%Y}: podrás marcarlo como hecho ese día.")
        return
    if res.series_registradas:
        aviso(f"Entreno hecho: {res.series_registradas} series registradas en la sesión «{r.titulo}».")
    elif res.motivo == "sin_plan":
        aviso("Marcado como hecho. No tenía series planificadas, así que no se ha registrado ninguna: "
              "añádelas en «Series planificadas» y pulsa «Registrar series».")
    elif res.motivo is None:
        aviso("Entreno hecho: sus series ya estaban registradas.")
    else:
        aviso("Marcado como hecho.")
    st.rerun()


def _plan_de_entreno(r, nombres, ids) -> None:
    if pd.notna(r.id_sesion):
        st.caption("💪 Ya registrado como sesión. Para corregir sus series, borra la sesión en "
                   "**Historial** y vuelve a pulsar «Registrar series».")
        return
    plan = consultas.series_planificadas(uid(), r.id_evento)
    with st.expander(f"📋 Series planificadas ({len(plan)})"):
        with st.form(f"form_plan_{r.id_evento}"):
            tabla = _editor_series(plan if len(plan) else _series_vacias(), f"plan_{r.id_evento}", nombres)
            if st.form_submit_button("Guardar plan"):
                series, errs = _leer_series(tabla, ids)
                for e in errs:
                    st.error(e)
                if not errs:
                    consultas.guardar_series_planificadas(uid(), r.id_evento, series)
                    aviso(f"Plan guardado: {len(series)} series en «{r.titulo}».")
                    st.rerun()


def _detalle_dia(dia):
    st.subheader(f"{dia:%d/%m/%Y}")
    hoy = date.today()
    ses = consultas.historial(uid(), dia, dia)
    for r in ses.itertuples():
        st.write(f"💪 **{r.nombre_objetivo or 'Sesión'}** — {r.series} series" + (f" · 🏆 {r.records}" if r.records else ""))
    evs = consultas.eventos(uid(), dia, dia)
    if len(evs):
        cat = consultas.catalogo_ejercicios(uid())
        nombres, ids = cat["nombre"].tolist(), dict(zip(cat["nombre"], cat["id_ejercicio"]))
    for r in evs.itertuples():
        hora = f"{r.hora:%H:%M} · " if r.hora else ""
        plan = f" · 📋 {r.series_plan} series" if r.tipo == "entreno" and r.series_plan else ""
        st.write(f"{TIPOS_EVENTO[r.tipo]} — {hora}**{r.titulo}** · {ESTADOS_EVENTO[r.estado]}{plan}")
        futuro = r.fecha > hoy
        ayuda = f"Podrás marcarlo el {r.fecha:%d/%m}." if futuro else None
        c1, c2, c3 = st.columns(3)
        registrar = (r.estado == "hecho" and r.tipo == "entreno" and pd.isna(r.id_sesion) and r.series_plan)
        if r.estado != "hecho" or registrar:
            etiqueta = "💪 Registrar series" if registrar else "✅ Hecho"
            if c1.button(etiqueta, key=f"ev_ok_{r.id_evento}", width="stretch", disabled=futuro, help=ayuda):
                _mensaje_hecho(r, consultas.marcar_hecho(uid(), r.id_evento, hoy))
        if r.estado != "cancelado" and c2.button("❌ Cancelar", key=f"ev_no_{r.id_evento}", width="stretch"):
            consultas.cambiar_estado_evento(uid(), r.id_evento, "cancelado")
            st.rerun()
        if r.estado != "pendiente" and c3.button("↩️ Pendiente", key=f"ev_pe_{r.id_evento}", width="stretch"):
            consultas.cambiar_estado_evento(uid(), r.id_evento, "pendiente")
            st.rerun()
        if r.tipo == "entreno":
            _plan_de_entreno(r, nombres, ids)
        if st.checkbox("Quiero borrar este evento", key=f"ev_conf_{r.id_evento}"):
            if st.button("Borrar definitivamente", key=f"ev_del_{r.id_evento}"):
                consultas.borrar_evento(uid(), r.id_evento)
                st.rerun()
        st.divider()
    if not len(ses) and not len(evs):
        st.caption("Nada este día.")


def _form_evento(dia):
    cat = consultas.catalogo_ejercicios(uid())
    nombres, ids = cat["nombre"].tolist(), dict(zip(cat["nombre"], cat["id_ejercicio"]))
    copiar = st.toggle("Copiar los ejercicios de mi última sesión", key="repetir_plan")
    with st.form("form_evento", clear_on_submit=True):
        titulo = st.text_input("Título *", placeholder="p. ej. Pierna pesada, Carrera 10K…")
        c1, c2 = st.columns(2)
        tipo = c1.selectbox("Tipo", list(TIPOS_EVENTO), format_func=TIPOS_EVENTO.get)
        fecha = c2.date_input("Fecha", value=dia, format="DD/MM/YYYY")
        hora = st.time_input("Hora (opcional)", value=None, step=900)
        st.markdown("**Series planificadas** (solo para *Entreno*). Al marcarlo como hecho se registrarán solas.")
        tabla = _editor_series(_plantilla_series(copiar), f"plan_nuevo_{copiar}", nombres)
        if st.form_submit_button("Añadir al calendario", type="primary"):
            ev = EventoNuevo(titulo, tipo, fecha, hora)
            series, errs_series = _leer_series(tabla, ids)
            errs = errores_evento(ev) + errs_series
            if series and tipo != "entreno":
                errs.append("Las series solo se pueden planificar en eventos de tipo Entreno.")
            if errs:
                for e in errs:
                    st.error(e)
            else:
                consultas.crear_evento(uid(), ev, series)
                extra = f" con {len(series)} series planificadas" if series else ""
                aviso(f"Añadido al calendario: {titulo.strip()} ({fecha:%d/%m/%Y}){extra}.")
                st.rerun()


def _form_objetivo(o=None):
    """o = fila existente para editar, o None para crear."""
    clave = f"form_obj_{o.id_objetivo}" if o is not None else "form_obj_nuevo"
    with st.form(clave, clear_on_submit=o is None):
        desc = st.text_input("Objetivo *", value=o.descripcion if o is not None else "",
                             placeholder="p. ej. Press banca 100 kg")
        c1, c2 = st.columns(2)
        meta = c1.number_input("Valor meta (opcional)", value=None if o is None or pd.isna(o.valor_meta) else float(o.valor_meta),
                               min_value=0.0, step=1.0, placeholder="p. ej. 100")
        flim = c2.date_input("Fecha límite (opcional)", value=None if o is None else o.fecha_limite,
                             format="DD/MM/YYYY")
        prog = st.number_input("Progreso % (vacío = sin medir)", min_value=0.0, max_value=100.0, step=5.0,
                               value=None if o is None or pd.isna(o.progreso) else float(o.progreso))
        if st.form_submit_button("Guardar objetivo" if o is None else "Guardar cambios", type="primary"):
            nuevo = ObjetivoNuevo(desc, meta, flim, prog)
            if errs := errores_objetivo(nuevo):
                for e in errs:
                    st.error(e)
            else:
                consultas.guardar_objetivo(uid(), nuevo, None if o is None else int(o.id_objetivo))
                aviso(f"Objetivo guardado: {desc.strip()}.")
                st.rerun()


def pagina_calendario():
    st.title("Calendario")
    hoy = date.today()
    if "cal_mes" not in st.session_state:
        st.session_state.cal_mes = (hoy.year, hoy.month)
    anio, mes = st.session_state.cal_mes

    c1, c2, c3 = st.columns([1, 3, 1])
    if c1.button("◀", width="stretch"):
        st.session_state.cal_mes = vc.mes_siguiente(anio, mes, -1)
        st.rerun()
    c2.markdown(f"<h3 style='text-align:center;margin:0'>{vc.MESES[mes - 1].capitalize()} {anio}</h3>",
                unsafe_allow_html=True)
    if c3.button("▶", width="stretch"):
        st.session_state.cal_mes = vc.mes_siguiente(anio, mes, 1)
        st.rerun()

    desde, hasta = vc.limites_cuadricula(anio, mes)
    st.markdown(vc.html_mes(anio, mes, _marcas(desde, hasta), hoy), unsafe_allow_html=True)
    st.caption("💪 entreno hecho · 🏋️ entreno planificado · 📌 evento · 🎯 meta · ✅ hecho · ❌ cancelado · 🏁 fecha límite de un objetivo · 🤝 quedada")

    t1, t2, t3 = st.tabs(["Día", "Añadir evento", "Objetivos"])
    with t1:
        defecto = hoy if (hoy.year, hoy.month) == (anio, mes) else date(anio, mes, 1)
        dia = st.date_input("Ver día", value=defecto, format="DD/MM/YYYY", key=f"cal_dia_{anio}_{mes}")
        _detalle_dia(dia)
    with t2:
        _form_evento(dia)
    with t3:
        obj = consultas.objetivos(uid())
        for o in obj.itertuples() if len(obj) else []:
            extra = f" · meta {o.valor_meta:g}" if pd.notna(o.valor_meta) else ""
            st.write(f"**{o.descripcion}**{extra} — {estado_objetivo(o.fecha_limite, None if pd.isna(o.progreso) else o.progreso)}")
            if pd.notna(o.progreso):
                st.progress(min(float(o.progreso), 100.0) / 100, f"{o.progreso:g} %")
            else:
                st.caption("Progreso sin medir")
            with st.expander("Editar"):
                _form_objetivo(o)
                if st.checkbox("Quiero borrar este objetivo", key=f"obj_conf_{o.id_objetivo}"):
                    if st.button("Borrar definitivamente", key=f"obj_del_{o.id_objetivo}"):
                        consultas.borrar_objetivo(uid(), int(o.id_objetivo))
                        st.rerun()
        st.markdown("**Nuevo objetivo**")
        _form_objetivo()


# --------------------------------------------------------------- social
ZONA = ZoneInfo("Europe/Madrid")


def _cuando(ts) -> str:
    return pd.Timestamp(ts).tz_convert(ZONA).strftime("%d/%m %H:%M") if ts is not None else ""


def _muro():
    pubs = consultas.feed(uid())
    if not len(pubs):
        st.info("Aún no hay publicaciones. Publica algo o sigue a otras personas en la pestaña **Personas**.")
        return
    for r in pubs.itertuples():
        with st.container(border=True):
            st.markdown(f"**{r.autor}** · <span style='color:#888'>{_cuando(r.fecha_hora)}</span>",
                        unsafe_allow_html=True)
            if r.texto:
                st.write(r.texto)
            if r.foto and (url := archivos.url_temporal(r.foto)):
                st.image(url, width="stretch")
            if pd.notna(r.id_sesion):
                nombre = r.sesion_nombre or "Sesión"
                with st.expander(f"💪 {nombre} · {r.sesion_fecha:%d/%m/%Y} · {r.sesion_series} series"):
                    st.dataframe(consultas.series_compartidas(uid(), int(r.id_sesion)), hide_index=True,
                                 width="stretch", column_config={"ejercicio": "Ejercicio", "numero_serie": "Nº",
                                                                 "repeticiones": "Reps", "kg": "Kg"})
            c1, c2 = st.columns([1, 3])
            corazon = "❤️" if r.me_gusta else "🤍"
            if c1.button(f"{corazon} {r.me_gustas}", key=f"mg_{r.id_publicacion}"):
                consultas.me_gusta(uid(), int(r.id_publicacion), not r.me_gusta)
                st.rerun()
            if r.mia and c2.checkbox("Borrar", key=f"pub_conf_{r.id_publicacion}"):
                if c2.button("Borrar definitivamente", key=f"pub_del_{r.id_publicacion}"):
                    archivos.borrar(consultas.borrar_publicacion(uid(), int(r.id_publicacion)))
                    aviso("Publicación borrada.")
                    st.rerun()


def _publicar():
    mias = consultas.historial(uid())
    opciones = {None: "No compartir ninguna sesión"}
    for r in mias.head(20).itertuples():
        opciones[int(r.id_sesion)] = f"{r.fecha:%d/%m/%Y} · {r.nombre_objetivo or 'Sesión'} · {r.series} series"
    with st.form("form_publicar", clear_on_submit=True):
        texto = st.text_area("¿Qué quieres contar?", max_chars=1000)
        foto = st.file_uploader("Foto (opcional)", type=["jpg", "jpeg", "png", "webp"])
        sesion = st.selectbox("Compartir una sesión (opcional)", list(opciones), format_func=opciones.get)
        st.caption("Lo que publicas lo ven todos los usuarios de CIMA con sesión iniciada.")
        if st.form_submit_button("Publicar", type="primary"):
            if not texto.strip() and not foto:
                st.error("Escribe algo o añade una foto (si solo quieres compartir la sesión, añade unas palabras).")
                return
            ruta = None
            if foto:
                try:
                    ruta = archivos.subir_foto_publicacion(uid(), foto.type, foto.getvalue())
                except ValueError as e:
                    st.error(str(e))
                    return
                except Exception:  # noqa: BLE001
                    st.error("No se pudo subir la foto. No se ha publicado nada; inténtalo de nuevo.")
                    return
            try:
                consultas.publicar(uid(), texto.strip() or None, ruta, sesion)
            except Exception:
                archivos.borrar(ruta)   # no dejar fotos sueltas si la publicación falla
                raise
            aviso("Publicado.")
            st.rerun()


def _personas():
    texto = st.text_input("Buscar por nombre", placeholder="Escribe un nombre…")
    gente = consultas.buscar_usuarios(uid(), texto)
    if not len(gente):
        st.caption("No hay nadie con ese nombre." if texto else "Todavía no hay más usuarios en CIMA.")
    for r in gente.itertuples():
        c1, c2 = st.columns([3, 1])
        c1.write(f"**{r.nombre}**" + (f" · {r.nivel_experiencia}" if r.nivel_experiencia else ""))
        if c2.button("Dejar de seguir" if r.lo_sigo else "Seguir", key=f"seg_{r.id_usuario}", width="stretch",
                     type="secondary" if r.lo_sigo else "primary"):
            consultas.seguir(uid(), r.id_usuario, not r.lo_sigo)
            st.rerun()


def pagina_comunidad():
    st.title("Comunidad")
    seguidores, siguiendo = consultas.contadores_seguimiento(uid())
    c1, c2 = st.columns(2)
    c1.metric("Seguidores", seguidores)
    c2.metric("Siguiendo", siguiendo)
    t1, t2, t3 = st.tabs(["Muro", "Publicar", "Personas"])
    with t1:
        _muro()
    with t2:
        _publicar()
    with t3:
        _personas()


def pagina_quedadas():
    st.title("Quedadas")
    hoy = date.today()
    t1, t2 = st.tabs(["Próximas", "Organizar"])
    with t1:
        qs = consultas.quedadas(uid(), hoy)
        if not len(qs):
            st.info("No hay quedadas próximas. ¡Organiza una en la pestaña **Organizar**!")
        for r in qs.itertuples():
            with st.container(border=True):
                libres = int(r.plazas) - int(r.ocupadas)
                st.markdown(f"**{r.fecha:%d/%m/%Y} · {r.hora:%H:%M}** — {r.gimnasio}")
                detalles = [r.tipo_entreno or "Entreno", f"organiza {r.organizador}",
                            f"{r.ocupadas}/{r.plazas} plazas"]
                st.caption(" · ".join(detalles))
                if r.direccion:
                    if pd.notna(r.latitud) and pd.notna(r.longitud):
                        st.markdown(f"📍 [{r.direccion}](https://www.google.com/maps?q={r.latitud},{r.longitud})")
                    else:
                        st.caption(f"📍 {r.direccion}")
                with st.expander("¿Quién va?"):
                    st.write(", ".join(consultas.participantes(uid(), int(r.id_quedada))) or "Nadie todavía.")
                voy = r.mi_estado in ("apuntado", "confirmado")
                if voy:
                    if st.button("Cancelar mi plaza", key=f"qd_no_{r.id_quedada}"):
                        consultas.apuntarse(uid(), int(r.id_quedada), False)
                        aviso("Has dejado libre tu plaza.")
                        st.rerun()
                elif libres > 0:
                    if st.button("Apuntarme", key=f"qd_si_{r.id_quedada}", type="primary"):
                        try:
                            consultas.apuntarse(uid(), int(r.id_quedada), True)
                            aviso(f"Apuntado/a a la quedada del {r.fecha:%d/%m} en {r.gimnasio}.")
                        except consultas.SinPlazas:
                            aviso("Justo se ha llenado: ya no quedan plazas.")
                        st.rerun()
                else:
                    st.caption("Completa: no quedan plazas.")
                if str(r.id_organizador) == str(uid()) and st.checkbox("Borrar esta quedada", key=f"qd_conf_{r.id_quedada}"):
                    if st.button("Borrar definitivamente", key=f"qd_del_{r.id_quedada}"):
                        consultas.borrar_quedada(uid(), int(r.id_quedada))
                        aviso("Quedada borrada.")
                        st.rerun()
    with t2:
        gyms = consultas.gimnasios(uid())
        if not len(gyms):
            st.info("Aún no hay gimnasios dados de alta. Un administrador puede añadirlos en **Administración**.")
            return
        nombres = dict(zip(gyms["id_gimnasio"], gyms["nombre"]))
        with st.form("form_quedada", clear_on_submit=True):
            gym = st.selectbox("Gimnasio", list(nombres), format_func=nombres.get)
            c1, c2 = st.columns(2)
            fecha = c1.date_input("Fecha", value=hoy, min_value=hoy, format="DD/MM/YYYY")
            hora = c2.time_input("Hora", value=None, step=900)
            tipo = st.text_input("Tipo de entreno (opcional)", placeholder="p. ej. Pierna, Cardio…")
            plazas = st.number_input("Plazas (contándote a ti)", min_value=2, max_value=50, value=4, step=1)
            if st.form_submit_button("Crear quedada", type="primary"):
                if hora is None:
                    st.error("Indica la hora de la quedada.")
                else:
                    consultas.crear_quedada(uid(), int(gym), fecha, hora, tipo.strip() or None, int(plazas))
                    aviso(f"Quedada creada para el {fecha:%d/%m/%Y} en {nombres[gym]}. Ya estás apuntado/a.")
                    st.rerun()


def pagina_admin():
    st.title("Administración")
    st.subheader("Gimnasios")
    gyms = consultas.gimnasios(uid())
    if len(gyms):
        st.dataframe(gyms.drop(columns=["id_gimnasio"]), hide_index=True, width="stretch")
    opciones = {None: "➕ Nuevo gimnasio", **dict(zip(gyms["id_gimnasio"], gyms["nombre"]))} if len(gyms) \
        else {None: "➕ Nuevo gimnasio"}
    elegido = st.selectbox("Añadir o editar", list(opciones), format_func=opciones.get)
    g = gyms[gyms["id_gimnasio"] == elegido].iloc[0] if elegido is not None else None
    with st.form("form_gimnasio", clear_on_submit=elegido is None):
        nombre = st.text_input("Nombre *", value="" if g is None else g["nombre"])
        direccion = st.text_input("Dirección", value="" if g is None or g["direccion"] is None else g["direccion"])
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitud (opcional)", value=None if g is None or pd.isna(g["latitud"]) else float(g["latitud"]),
                              min_value=-90.0, max_value=90.0, format="%.6f")
        lon = c2.number_input("Longitud (opcional)", value=None if g is None or pd.isna(g["longitud"]) else float(g["longitud"]),
                              min_value=-180.0, max_value=180.0, format="%.6f")
        horario = st.text_input("Horario", value="" if g is None or g["horario"] is None else g["horario"],
                                placeholder="p. ej. L-V 7:00-23:00")
        if st.form_submit_button("Guardar gimnasio", type="primary"):
            if not nombre.strip():
                st.error("El nombre es obligatorio.")
            else:
                consultas.guardar_gimnasio(uid(), nombre, direccion.strip() or None, lat, lon, horario.strip() or None,
                                           None if elegido is None else int(elegido))
                aviso(f"Gimnasio guardado: {nombre.strip()}.")
                st.rerun()
    st.caption("Los ejercicios del catálogo se gestionan, de momento, desde Supabase → Table Editor → ejercicio.")


def pagina_perfil():
    st.title("Mi perfil")
    p = st.session_state.perfil
    if url := archivos.url_temporal(p.get("foto")):
        st.image(url, width=120)
    with st.form("form_perfil"):
        nombre = st.text_input("Nombre *", value=p["nombre"])
        st.text_input("Email", value=p["email"], disabled=True)
        fnac = st.date_input("Fecha de nacimiento", value=p.get("fecha_nacimiento"),
                             min_value=date(1920, 1, 1), max_value=date.today(), format="DD/MM/YYYY")
        nivel = st.selectbox("Nivel de experiencia", NIVELES, placeholder="Sin indicar",
                             index=NIVELES.index(p["nivel_experiencia"]) if p.get("nivel_experiencia") else None)
        foto = st.file_uploader("Cambiar foto (JPG, PNG o WEBP, máx. 10 MB)", type=["jpg", "jpeg", "png", "webp"])
        if st.form_submit_button("Guardar cambios", type="primary"):
            ruta = None
            if foto:
                try:
                    ruta = archivos.subir_foto_perfil(uid(), foto.name, foto.type, foto.getvalue())
                except ValueError as e:
                    st.error(str(e))
                    return
                except Exception:  # noqa: BLE001
                    st.error("No se pudo subir la foto. Los demás datos no se han guardado; inténtalo de nuevo.")
                    return
            if not nombre.strip():
                st.error("El nombre es obligatorio.")
                return
            consultas.guardar_perfil(uid(), nombre, p["email"], fnac, nivel, ruta)
            st.session_state.pop("perfil", None)
            st.success("Perfil actualizado.")
            st.rerun()

    with st.expander("Cambiar contraseña"):
        with st.form("form_pw"):
            n1 = st.text_input("Nueva contraseña", type="password", autocomplete="new-password")
            n2 = st.text_input("Repítela", type="password", autocomplete="new-password")
            if st.form_submit_button("Cambiar"):
                if n1 != n2:
                    st.error("Las contraseñas no coinciden.")
                elif err := auth.cambiar_contrasena(n1):
                    st.error(err)
                else:
                    st.success("Contraseña cambiada.")


# =============================================================== arranque
def main():
    if not auth.usuario_actual():
        pantalla_login()
        return
    if "perfil" not in st.session_state:
        st.session_state.perfil = consultas.obtener_perfil(uid())
    if not st.session_state.perfil:
        pantalla_crear_perfil()
        return

    with st.sidebar:
        st.write(f"**{st.session_state.perfil['nombre']}**")
        st.caption(st.session_state.email)
        if st.button("Cerrar sesión", width="stretch"):
            auth.cerrar_sesion()
            st.rerun()

    if msg := st.session_state.pop("aviso_pendiente", None):
        st.success(f"✅ {msg}")

    if "es_admin" not in st.session_state:
        st.session_state.es_admin = consultas.es_admin(uid())
    paginas = [
        st.Page(pagina_inicio, title="Inicio", icon="🏠", default=True),
        st.Page(pagina_calendario, title="Calendario", icon="🗓️"),
        st.Page(pagina_registrar, title="Registrar sesión", icon="➕"),
        st.Page(pagina_historial, title="Historial", icon="📅"),
        st.Page(pagina_progreso, title="Progreso", icon="📈"),
        st.Page(pagina_comunidad, title="Comunidad", icon="👥"),
        st.Page(pagina_quedadas, title="Quedadas", icon="🤝"),
        st.Page(pagina_importar, title="Importar CSV", icon="📥"),
        st.Page(pagina_perfil, title="Mi perfil", icon="👤"),
    ]
    if st.session_state.es_admin:
        paginas.append(st.Page(pagina_admin, title="Administración", icon="⚙️"))
    st.navigation(paginas).run()


try:
    main()
except ConfiguracionIncompleta as e:
    st.error(f"⚙️ Configuración incompleta. {e}")
except OperationalError:
    st.error("No se pudo conectar con la base de datos. Espera unos segundos y recarga la página. "
             "Si persiste, revisa DATABASE_URL en los secretos.")
