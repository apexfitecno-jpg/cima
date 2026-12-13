"""ApexFit · App web para medir tus entrenos. Archivo de entrada para Streamlit."""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from cima import alimentos, archivos, auth, consultas, figuras, ia, importar, planes, tecnica  # noqa: E402
from cima import vista_calendario as vc  # noqa: E402
from cima.config import opcional  # noqa: E402
from cima.config import ConfiguracionIncompleta  # noqa: E402
from cima.reglas import (ESTADOS_EVENTO, TIPOS_EVENTO, EventoNuevo, ObjetivoNuevo, SerieNueva,  # noqa: E402
                         SesionNueva, errores_evento, errores_objetivo, errores_serie, errores_sesion,
                         estado_objetivo, numerar_series, vacio)
from cima.reglas import (ACTIVIDAD, OBJETIVOS, calcular_plan, edad_en, errores_evaluacion,  # noqa: E402
                         normalizar)

NOMBRE_APP = "ApexFit"   # nombre visible de la app (cámbialo solo aquí)
st.set_page_config(page_title=NOMBRE_APP, page_icon=":material/fitness_center:", layout="centered")

NIVELES = ["principiante", "intermedio", "avanzado"]


def uid() -> str:
    return auth.usuario_actual()


# =============================================================== acceso
def pantalla_login():
    st.title(NOMBRE_APP)
    st.caption("Planifica tus entrenos, registra cada serie y comprueba si estás mejorando.")
    entrar, crear = st.tabs(["Entrar", "Crear cuenta"])
    with entrar:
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
    with crear:
        with st.form("form_registro"):
            nombre = st.text_input("Nombre *", autocomplete="given-name")
            email_n = st.text_input("Email *", autocomplete="email")
            pw1 = st.text_input("Contraseña * (mínimo 8 caracteres)", type="password", autocomplete="new-password")
            pw2 = st.text_input("Repite la contraseña *", type="password", autocomplete="new-password")
            if st.form_submit_button("Crear cuenta", type="primary", width="stretch"):
                if not nombre.strip():
                    st.error("Escribe tu nombre.")
                elif pw1 != pw2:
                    st.error("Las contraseñas no coinciden.")
                else:
                    err, confirmar = auth.registrar(email_n, pw1)
                    if err:
                        st.error(err)
                    elif confirmar:
                        st.success("Cuenta creada. Te hemos enviado un email: abre el enlace para confirmarla "
                                   "y después entra desde la pestaña «Entrar».")
                    else:
                        consultas.guardar_perfil(uid(), nombre, st.session_state.email, None, None)
                        st.session_state.pop("perfil", None)
                        st.rerun()

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Plan**  \nHipertrofia, resistencia o explosividad, con sesiones semanales y evaluación.")
    c2.markdown("**Registro**  \nSeries, kilos y RIR desde el móvil, con tu historial y tus marcas.")
    c3.markdown("**Técnica**  \nCada ejercicio explicado paso a paso, con ilustración animada.")


def pantalla_crear_perfil():
    st.title("Tu perfil")
    st.write("Antes de empezar, dinos cómo te llamas. El resto es opcional.")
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
    hoy = date.today()
    st.title("Hola de nuevo")
    st.write("Mucho ánimo con el entreno de hoy.")
    plan = consultas.plan_activo(uid())
    with st.container(border=True):
        if plan:
            obj = planes.OBJETIVOS[plan["objetivo"]]
            sem = planes.semana_del_plan(plan["fecha_inicio"], hoy, plan["semanas"])
            fase = planes.fase_de_semana(obj, sem, plan["semanas"])
            prox = consultas.proximos_entrenos_plan(uid(), plan["id_plan"], hoy, 1)
            st.markdown(f"**Plan de {obj.nombre.lower()}**  \nSemana {sem} de {plan['semanas']}, fase de "
                        f"{fase.nombre.lower()}.")
            if len(prox):
                f = prox.iloc[0]
                cuando = "hoy" if f["fecha"] == hoy else f"el {planes.DIAS[f['fecha'].weekday()].lower()} {f['fecha']:%d/%m}"
                st.caption(f"Próximo entreno {cuando}: {f['titulo']}")
            st.page_link(PAG["plan"], label="Ver el plan", icon=":material/arrow_forward:")
        else:
            st.markdown("**Todavía no sigues ningún plan**  \nElige qué quieres mejorar y te preparamos las "
                        "sesiones de cada semana.")
            st.page_link(PAG["plan"], label="Elegir objetivo", icon=":material/arrow_forward:")
    h = consultas.historial(uid(), desde=hoy - timedelta(days=30))
    c1, c2, c3 = st.columns(3)
    c1.metric("Sesiones (30 días)", len(h))
    c2.metric("Series", int(h["series"].sum()) if len(h) else 0)
    c3.metric("Récords", int(h["records"].sum()) if len(h) else 0)
    if len(h):
        st.subheader("Últimas sesiones")
        st.dataframe(h[["fecha", "nombre_objetivo", "series", "volumen_kg", "records"]].head(5),
                     hide_index=True, width="stretch",
                     column_config={"fecha": "Fecha", "nombre_objetivo": "Sesión", "series": "Series",
                                    "volumen_kg": st.column_config.NumberColumn("Volumen (kg)", format="%.0f"),
                                    "records": "Récords"})
    else:
        st.caption("Aún no hay sesiones este mes.")

    proximos = consultas.eventos(uid(), hoy, hoy + timedelta(days=7))
    proximos = proximos[proximos["estado"] == "pendiente"] if len(proximos) else proximos
    if len(proximos):
        st.subheader("Próximos 7 días")
        for r in proximos.itertuples():
            cuando = "Hoy" if r.fecha == hoy else f"{r.fecha:%d/%m}"
            st.write(f"**{cuando}**" + (f" {r.hora:%H:%M}" if r.hora else "") + f" · {r.titulo}")


def _series_vacias() -> pd.DataFrame:
    return pd.DataFrame({"ejercicio": pd.Series(dtype=str), "repeticiones": pd.Series(dtype="Int64"),
                         "kg": pd.Series(dtype=float), "rir": pd.Series(dtype=float)})


def _con_rir(s: pd.DataFrame) -> pd.DataFrame:
    """Las series se guardan con RPE (escala de Zourdos: RPE = 10 − RIR) y se muestran con RIR."""
    s = s.copy()
    s["rir"] = (10 - pd.to_numeric(s["rpe"], errors="coerce").astype(float)).clip(lower=0)
    return s.drop(columns=["rpe"])


def _plantilla_series(copiar: bool) -> pd.DataFrame:
    """Precarga: los ejercicios de tu última sesión (con kg y reps), si lo pides y existe."""
    if not copiar:
        return _series_vacias()
    h = consultas.historial(uid())
    if not len(h):
        return _series_vacias()
    s = consultas.series_de_sesion(uid(), int(h.iloc[0]["id_sesion"]))
    return _con_rir(s[["ejercicio", "repeticiones", "kg", "rpe"]]) if len(s) else _series_vacias()


def _editor_series(datos: pd.DataFrame, key: str, nombres: list[str]) -> pd.DataFrame:
    return st.data_editor(
        datos, num_rows="dynamic", width="stretch", hide_index=True, key=key,
        column_config={
            "ejercicio": st.column_config.SelectboxColumn("Ejercicio", options=nombres, required=True, width="medium"),
            "repeticiones": st.column_config.NumberColumn("Reps", min_value=0, max_value=1000, step=1, required=True),
            "kg": st.column_config.NumberColumn("Kg", min_value=0.0, max_value=1000.0, step=0.5),
            "rir": st.column_config.NumberColumn("RIR", min_value=0.0, max_value=9.0, step=0.5,
                                                 help="Repeticiones en reserva: las que te quedaban antes del fallo "
                                                      "(0 = fallo). Opcional."),
        })


def _leer_series(tabla: pd.DataFrame, ids: dict) -> tuple[list[SerieNueva], list[str]]:
    """Convierte la tabla editada en series numeradas, con errores que indican la fila."""
    series, errores = [], []
    for i, r in enumerate(tabla.dropna(how="all").itertuples(index=False), 1):
        if vacio(r.ejercicio) or vacio(r.repeticiones):
            errores.append(f"Fila {i}: faltan el ejercicio o las repeticiones.")
            continue
        s = SerieNueva(int(ids[r.ejercicio]), 1, int(r.repeticiones),
                       None if vacio(r.kg) else float(r.kg), None if vacio(r.rir) else planes.rir_a_rpe(float(r.rir)))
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

    st.markdown("**Series**")
    st.caption("Una fila por serie. Deja los kg vacíos si es con tu peso corporal.")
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
        aviso(f"Sesión guardada con {len(series)} series.")
        st.rerun()


def pagina_historial():
    st.title("Historial")
    c1, c2 = st.columns(2)
    desde = c1.date_input("Desde", value=date.today() - timedelta(days=90), format="DD/MM/YYYY")
    hasta = c2.date_input("Hasta", value=date.today(), format="DD/MM/YYYY")
    h = consultas.historial(uid(), desde, hasta)
    if not len(h):
        st.info("No hay sesiones en estas fechas.")
        return
    st.caption(f"{len(h)} sesiones. Pasados 3 meses, cada sesión se guarda resumida (ejercicios, peso máximo "
               "y kg movidos).")
    for r in h.itertuples():
        detalle = "resumida" if r.resumida else f"{r.series} series"
        records = f" · {r.records} récord" + ("s" if r.records > 1 else "") if r.records else ""
        titulo = f"{r.fecha:%d/%m/%Y} · {r.nombre_objetivo or 'Sesión'} · {detalle}{records}"
        with st.expander(titulo):
            if r.grupos:
                st.caption(f"Grupos: {r.grupos} · {_miles(r.volumen_kg)} kg movidos")
            if r.notas:
                st.caption(r.notas)
            if r.resumida:
                s = consultas.resumen_de_sesion(uid(), r.id_sesion)
                st.dataframe(s, hide_index=True, width="stretch", column_config={
                    "ejercicio": "Ejercicio", "grupo_muscular": "Grupo", "kg_max": "Kg máx.",
                    "volumen_kg": st.column_config.NumberColumn("Kg movidos", format="%.0f"),
                    "es_record": st.column_config.CheckboxColumn("Récord")})
            else:
                s = consultas.series_de_sesion(uid(), r.id_sesion)
                if "rpe" in s.columns:
                    s = _con_rir(s)
                st.dataframe(s, hide_index=True, width="stretch", column_config={
                    "ejercicio": "Ejercicio", "numero_serie": "Nº", "repeticiones": "Reps", "kg": "Kg",
                    "rir": "RIR", "es_record": st.column_config.CheckboxColumn("Récord")})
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
        st.success(f"Sesiones nuevas: {r.sesiones_nuevas} · ya existentes: {r.sesiones_existentes}  \n"
                   f"Series nuevas: {r.series_nuevas} · ya existentes (omitidas): {r.series_existentes}")
        for nombre, _ in consultas.comprobar_logros(uid()):
            st.success(f"Logro conseguido: {nombre}")


# --------------------------------------------------------------- calendario
def aviso(texto: str, logros: bool = True) -> None:
    """Mensaje que sobrevive al st.rerun() y se muestra una vez arriba de la página.
    Tras guardar algo, comprueba también si se ha desbloqueado algún logro."""
    st.session_state.setdefault("avisos", []).append(texto)
    if logros:
        for nombre, _ in consultas.comprobar_logros(uid()):
            st.session_state.avisos.append(f"Logro conseguido: {nombre}")


def _marcas(desde, hasta) -> dict:
    """Puntos de color de cada día (ver vista_calendario.MARCAS)."""
    marcas: dict = {}
    for r in consultas.sesiones_por_dia(uid(), desde, hasta).itertuples():
        marcas.setdefault(r.fecha, []).extend(["sesion"] * min(int(r.sesiones), 3))
    for r in consultas.eventos(uid(), desde, hasta).itertuples():
        if r.estado == "cancelado":
            marcas.setdefault(r.fecha, []).append("cancelado")
        elif not (r.tipo == "entreno" and r.estado == "hecho"):   # un entreno hecho ya sale como sesión
            marcas.setdefault(r.fecha, []).append(r.tipo)
    for r in consultas.mis_quedadas(uid(), desde, hasta).itertuples():
        marcas.setdefault(r.fecha, []).append("quedada")
    obj = consultas.objetivos(uid())
    for r in obj.itertuples() if len(obj) else []:
        if r.fecha_limite is not None and desde <= r.fecha_limite <= hasta:
            marcas.setdefault(r.fecha_limite, []).append("meta")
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
        st.caption("Ya está registrado como sesión. Para corregir sus series, borra la sesión en "
                   "Historial y vuelve a pulsar «Registrar series».")
        return
    plan = consultas.series_planificadas(uid(), r.id_evento)
    with st.expander(f"Series planificadas ({len(plan)})"):
        with st.form(f"form_plan_{r.id_evento}"):
            tabla = _editor_series(_con_rir(plan) if len(plan) else _series_vacias(), f"plan_{r.id_evento}", nombres)
            if st.form_submit_button("Guardar plan"):
                series, errs = _leer_series(tabla, ids)
                for e in errs:
                    st.error(e)
                if not errs:
                    consultas.guardar_series_planificadas(uid(), r.id_evento, series)
                    aviso(f"Plan guardado: {len(series)} series en «{r.titulo}».", logros=False)
                    st.rerun()


def _detalle_dia(dia):
    st.subheader(f"{dia:%d/%m/%Y}")
    hoy = date.today()
    ses = consultas.historial(uid(), dia, dia)
    for r in ses.itertuples():
        st.write(f"**{r.nombre_objetivo or 'Sesión'}** · {r.series} series" + (f" · {r.records} récords" if r.records else ""))
    evs = consultas.eventos(uid(), dia, dia)
    if len(evs):
        cat = consultas.catalogo_ejercicios(uid())
        nombres, ids = cat["nombre"].tolist(), dict(zip(cat["nombre"], cat["id_ejercicio"]))
    for r in evs.itertuples():
        hora = f"{r.hora:%H:%M} · " if r.hora else ""
        plan = f" · {r.series_plan} series planificadas" if r.tipo == "entreno" and r.series_plan else ""
        st.write(f"{hora}**{r.titulo}**")
        st.caption(f"{TIPOS_EVENTO[r.tipo]} · {ESTADOS_EVENTO[r.estado]}{plan}")
        futuro = r.fecha > hoy
        ayuda = f"Podrás marcarlo el {r.fecha:%d/%m}." if futuro else None
        c1, c2, c3 = st.columns(3)
        registrar = (r.estado == "hecho" and r.tipo == "entreno" and pd.isna(r.id_sesion) and r.series_plan)
        if r.estado != "hecho" or registrar:
            etiqueta = "Registrar series" if registrar else "Hecho"
            if c1.button(etiqueta, key=f"ev_ok_{r.id_evento}", width="stretch", disabled=futuro, help=ayuda):
                _mensaje_hecho(r, consultas.marcar_hecho(uid(), r.id_evento, hoy))
        if r.estado != "cancelado" and c2.button("Cancelar", key=f"ev_no_{r.id_evento}", width="stretch"):
            consultas.cambiar_estado_evento(uid(), r.id_evento, "cancelado")
            st.rerun()
        if r.estado != "pendiente" and c3.button("Volver a pendiente", key=f"ev_pe_{r.id_evento}", width="stretch"):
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
        st.markdown("**Series planificadas**")
        st.caption("Solo para entrenos. Cuando lo marques como hecho, se guardarán como sesión.")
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
    if c1.button("", icon=":material/chevron_left:", width="stretch", help="Mes anterior"):
        st.session_state.cal_mes = vc.mes_siguiente(anio, mes, -1)
        st.rerun()
    c2.markdown(f"<h3 style='text-align:center;margin:0'>{vc.MESES[mes - 1].capitalize()} {anio}</h3>",
                unsafe_allow_html=True)
    if c3.button("", icon=":material/chevron_right:", width="stretch", help="Mes siguiente"):
        st.session_state.cal_mes = vc.mes_siguiente(anio, mes, 1)
        st.rerun()

    desde, hasta = vc.limites_cuadricula(anio, mes)
    st.markdown(vc.html_mes(anio, mes, _marcas(desde, hasta), hoy), unsafe_allow_html=True)
    st.markdown(vc.leyenda(), unsafe_allow_html=True)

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
            st.write(f"**{o.descripcion}**{extra} · {estado_objetivo(o.fecha_limite, None if pd.isna(o.progreso) else o.progreso)}")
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


# --------------------------------------------------------------- entreno rápido
DORADO = "#C98A00"


def _miles(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def _resumen_semana(hoy) -> None:
    """Esta semana frente a la anterior: días entrenados, series y kg movidos."""
    lunes = hoy - timedelta(days=hoy.weekday())
    esta = consultas.historial(uid(), lunes, hoy)
    antes = consultas.historial(uid(), lunes - timedelta(days=7), hoy - timedelta(days=7))

    def datos(h):
        if not len(h):
            return 0, 0, 0.0
        return h["fecha"].nunique(), int(h["series"].sum()), float(h["volumen_kg"].fillna(0).sum())
    d1, s1, v1 = datos(esta)
    d0, s0, v0 = datos(antes)
    c1, c2, c3 = st.columns(3)
    c1.metric("Días esta semana", d1, d1 - d0 if d0 or d1 else None)
    c2.metric("Series", s1, s1 - s0 if s0 or s1 else None)
    c3.metric("Kg movidos", _miles(v1), f"{v1 - v0:+,.0f}".replace(",", ".") if v0 or v1 else None)
    st.caption("Comparado con los mismos días de la semana pasada.")


def pagina_entreno():
    st.title("Entreno")
    hoy = date.today()
    _resumen_semana(hoy)

    with st.container(border=True):
        st.subheader("Nueva serie")
        cat = consultas.catalogo_ejercicios(uid())
        # Dos menús desplegables: primero el grupo muscular (opcional) y luego el ejercicio.
        # El desplegable de ejercicios permite escribir para buscar.
        grupos = ["Todos los grupos"] + sorted(cat["grupo_muscular"].dropna().unique())
        c_grupo, c_ej = st.columns([2, 3])
        grupo = c_grupo.selectbox("Grupo muscular", grupos, key="ej_grupo")
        lista = cat if grupo == "Todos los grupos" else cat[cat["grupo_muscular"] == grupo]
        if grupo == "Todos los grupos":
            etiqueta = {r.nombre: f"{r.nombre} · {r.grupo_muscular}" if pd.notna(r.grupo_muscular) else r.nombre
                        for r in lista.itertuples()}
        else:
            etiqueta = {}
        ej = c_ej.selectbox(f"Ejercicio ({len(lista)})", lista["nombre"].tolist(), index=None,
                            format_func=lambda n: etiqueta.get(n, n), key=f"ej_{grupo}",
                            placeholder="Elige o escribe para buscar…")
        if ej:
            eid = int(cat.loc[cat["nombre"] == ej, "id_ejercicio"].iloc[0])
            ur = consultas.ultima_y_record(uid(), eid)
            c_info, c_boton = st.columns([3, 1], vertical_alignment="center")
            if ur["ult_reps"] is not None:
                ult_kg = f"{ur['ult_kg']:g} kg" if ur["ult_kg"] is not None else "peso corporal"
                rec = f" · récord {ur['record']:g} kg" if ur["record"] else ""
                c_info.caption(f"Última vez: {ur['ult_reps']} × {ult_kg}{rec}")
            else:
                c_info.caption("Primera vez con este ejercicio.")
            if c_boton.button("Cómo se hace", key=f"tec_{eid}", width="stretch"):
                _dialogo_ejercicio(ej)
            with st.form("form_serie_rapida", clear_on_submit=False):
                c1, c2, c3 = st.columns(3)
                reps = c1.number_input("Repeticiones", min_value=1, max_value=1000, step=1,
                                       value=int(ur["ult_reps"]) if ur["ult_reps"] is not None else 8)
                kg = c2.number_input("Peso (kg)", min_value=0.0, max_value=1000.0, step=0.5,
                                     value=ur["ult_kg"], placeholder="Vacío = corporal")
                rir = c3.number_input("RIR (opcional)", min_value=0.0, max_value=9.0, step=0.5, value=None,
                                      help="Repeticiones en reserva: cuántas más podrías haber hecho (0 = fallo).")
                rpe = planes.rir_a_rpe(rir)
                if st.form_submit_button("Registrar serie", type="primary", width="stretch"):
                    errs = errores_serie(SerieNueva(eid, 1, int(reps), kg, rpe))
                    if errs:
                        for e in errs:
                            st.error(e)
                    else:
                        if consultas.registrar_serie_rapida(uid(), eid, int(reps), kg, rpe, hoy):
                            aviso(f"Nuevo récord en {ej}: {kg:g} kg.")
                        else:
                            aviso("Serie registrada.")
                        st.rerun()

    with st.container(border=True):
        st.subheader("Hoy")
        hoy_df = consultas.series_de_hoy(uid(), hoy)
        if not len(hoy_df):
            st.caption("Aún no has registrado series hoy.")
        for r in hoy_df.itertuples():
            c1, c2 = st.columns([6, 1])
            peso = f"{r.kg:g} kg" if pd.notna(r.kg) else "corporal"
            c1.write(f"{r.ejercicio} · {r.repeticiones} × {peso}" + ("" if r.rapida else f"  _({r.sesion})_"))
            if c2.button("", icon=":material/close:", key=f"del_serie_{r.id_serie}", help="Borrar esta serie"):
                consultas.borrar_serie(uid(), int(r.id_serie))
                st.rerun()
        if len(hoy_df):
            vol_hoy = (hoy_df["repeticiones"] * hoy_df["kg"].fillna(0)).sum()
            st.caption(f"Volumen de hoy: {_miles(vol_hoy)} kg")


# --------------------------------------------------------------- salud (prototipo)
ETIQUETAS_ACTIVIDAD = {"sedentario": "Sedentaria (sin ejercicio)", "ligero": "Ligera (1-2 días)",
                       "moderado": "Moderada (3-4 días)", "alto": "Alta (5-6 días)", "muy alto": "Muy alta (a diario, intensa)"}


def _form_evaluacion(prev: dict | None) -> None:
    perfil = st.session_state.perfil
    edad_def = edad_en(perfil.get("fecha_nacimiento")) or (prev or {}).get("edad")
    with st.form("form_evaluacion"):
        st.subheader("Evaluación")
        st.caption("Con estos datos calculamos tus calorías y macros diarios.")
        c1, c2 = st.columns(2)
        edad = c1.number_input("Edad", min_value=14, max_value=100, step=1, value=edad_def, placeholder="Años")
        sexos = ["hombre", "mujer"]
        sexo = c2.selectbox("Sexo (para la fórmula)", sexos, format_func=str.capitalize,
                            index=sexos.index(prev["sexo"]) if prev and prev.get("sexo") in sexos else None,
                            placeholder="Elige")
        c3, c4 = st.columns(2)
        peso = c3.number_input("Peso (kg)", min_value=30.0, max_value=300.0, step=0.1,
                               value=(prev or {}).get("peso_kg"), placeholder="p. ej. 72,5")
        altura = c4.number_input("Altura (cm)", min_value=120.0, max_value=230.0, step=1.0,
                                 value=(prev or {}).get("altura_cm"), placeholder="p. ej. 175")
        acts = list(ACTIVIDAD)
        act = st.selectbox("Actividad", acts, format_func=ETIQUETAS_ACTIVIDAD.get,
                           index=acts.index(prev["nivel_actividad"]) if prev and prev.get("nivel_actividad") in acts else 2)
        objs = list(OBJETIVOS)
        obj = st.selectbox("Objetivo", objs, format_func=str.capitalize,
                           index=objs.index(prev["objetivo"]) if prev and prev.get("objetivo") in objs else None,
                           placeholder="Elige")
        if st.form_submit_button("Calcular mi plan", type="primary", width="stretch"):
            errs = errores_evaluacion(edad, sexo, peso, altura, act, obj)
            if errs:
                for e in errs:
                    st.error(e)
                return
            plan = calcular_plan(int(edad), sexo, float(peso), float(altura), act, obj)
            consultas.guardar_evaluacion(uid(), date.today(), int(edad), sexo, peso, altura, act, obj, plan)
            st.session_state.pop("repetir_eval", None)
            aviso(f"Plan calculado: {plan.calorias} kcal al día.")
            st.rerun()


def _barra(etiqueta: str, valor: float, meta: float | None) -> None:
    if not meta:
        st.caption(f"{etiqueta}: {_miles(valor)}")
        return
    st.progress(min(1.0, valor / meta), f"{etiqueta}: {_miles(valor)} / {_miles(meta)}")


def pagina_salud():
    st.title("Nutrición y cuerpo")
    ev = consultas.ultima_evaluacion(uid())
    if ev is None or st.session_state.get("repetir_eval"):
        _form_evaluacion(ev)
        if ev is not None and st.button("Cancelar"):
            st.session_state.pop("repetir_eval", None)
            st.rerun()
        return

    with st.container(border=True):
        st.subheader("Tu objetivo diario")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("kcal", _miles(ev["calorias"] or 0))
        c2.metric("Proteína", f"{_miles(ev['proteinas_g'] or 0)} g")
        c3.metric("Carbos", f"{_miles(ev['carbohidratos_g'] or 0)} g")
        c4.metric("Grasas", f"{_miles(ev['grasas_g'] or 0)} g")
        st.caption(f"Evaluación del {ev['fecha']:%d/%m/%Y}: {ev['objetivo']}. Cálculo orientativo (fórmula de "
                   "Mifflin-St Jeor); no sustituye el consejo de un profesional de la salud.")
        if st.button("Repetir evaluación"):
            st.session_state.repetir_eval = True
            st.rerun()
        pesos = consultas.evolucion_peso(uid())
        if len(pesos) > 1:
            st.line_chart(pesos.set_index("fecha")["peso_kg"], height=160)

    hoy = date.today()
    with st.container(border=True):
        st.subheader("Comidas de hoy")
        com = consultas.comidas_del_dia(uid(), hoy)
        tot = {k: float(com[k].fillna(0).sum()) if len(com) else 0.0
               for k in ("calorias", "proteinas_g", "carbohidratos_g", "grasas_g")}
        _barra("Calorías", tot["calorias"], ev["calorias"])
        _barra("Proteína (g)", tot["proteinas_g"], ev["proteinas_g"])
        _barra("Carbohidratos (g)", tot["carbohidratos_g"], ev["carbohidratos_g"])
        _barra("Grasas (g)", tot["grasas_g"], ev["grasas_g"])
        if ev["proteinas_g"] and tot["proteinas_g"] < ev["proteinas_g"] * 0.5:
            consejo = "Vas corto de proteína. Prueba pollo, huevos o un batido."
        elif ev["calorias"] and tot["calorias"] > ev["calorias"]:
            consejo = "Has superado tu objetivo calórico de hoy."
        else:
            consejo = "Vas bien. Reparte el resto de macros en tus próximas comidas."
        st.caption(consejo)

        st.markdown("**Añadir comida**")
        st.caption("Valores aproximados por ración.")
        cols = st.columns(2)
        for i, (nombre, k, pr, ch, gr) in enumerate(alimentos.RAPIDOS):
            if cols[i % 2].button(f"+ {nombre}", key=f"food_{i}", width="stretch"):
                consultas.anadir_comida(uid(), hoy, datetime.now(ZONA).time().replace(second=0, microsecond=0),
                                        nombre, k, pr, ch, gr)
                st.rerun()
        with st.expander("Otro alimento"):
            with st.form("form_comida", clear_on_submit=True):
                nombre = st.text_input("Alimento *")
                c1, c2, c3, c4 = st.columns(4)
                k = c1.number_input("kcal", min_value=0, step=10, value=None)
                pr = c2.number_input("Prot. g", min_value=0.0, step=1.0, value=None)
                ch = c3.number_input("Carb. g", min_value=0.0, step=1.0, value=None)
                gr = c4.number_input("Grasa g", min_value=0.0, step=1.0, value=None)
                if st.form_submit_button("Añadir"):
                    if not nombre.strip():
                        st.error("Escribe el alimento.")
                    else:
                        consultas.anadir_comida(uid(), hoy, datetime.now(ZONA).time().replace(second=0, microsecond=0),
                                                nombre.strip(), k, pr, ch, gr)
                        st.rerun()
        for r in com.itertuples() if len(com) else []:
            c1, c2 = st.columns([6, 1])
            kcal = f"{_miles(r.calorias)} kcal" if pd.notna(r.calorias) else "kcal sin indicar"
            c1.write(f"{r.alimento} · {kcal}")
            if c2.button("", icon=":material/close:", key=f"del_com_{r.id_comida}", help="Quitar"):
                consultas.borrar_comida(uid(), int(r.id_comida))
                st.rerun()

    with st.container(border=True):
        st.markdown(f"**Análisis corporal** <span style='background:{DORADO};color:#fff;border-radius:6px;"
                    "padding:1px 7px;font-size:.75rem'>PRO</span>", unsafe_allow_html=True)
        st.caption("Seguimiento de tu físico a partir de fotos.")
        st.page_link(PAG["pro"], label=f"Ver {NOMBRE_APP} Pro", icon=":material/arrow_forward:")


# --------------------------------------------------------------- modo Pro
def _bloque_suscribirse():
    enlace = opcional("STRIPE_PAYMENT_LINK")
    st.markdown(f"**{NOMBRE_APP} Pro · 9,99 €/mes**")
    st.write("Análisis corporal con IA a partir de tus fotos, con seguimiento de tu evolución. "
             "El resto de la app sigue siendo gratis.")
    if not enlace:
        st.info("El pago todavía no está disponible.")
        return
    url = (f"{enlace}?client_reference_id={uid()}"
           f"&prefilled_email={quote(st.session_state.email or '')}&locale=es")
    st.link_button("Hazte Pro", url, type="primary", width="stretch")
    if "/test_" in enlace:
        st.caption("Modo de prueba: no se cobra dinero real. Usa la tarjeta 4242 4242 4242 4242, "
                   "cualquier fecha futura y cualquier CVC.")
    st.caption(f"El pago lo gestiona Stripe; {NOMBRE_APP} no ve ni guarda los datos de tu tarjeta. "
               "Si acabas de pagar, espera unos segundos y pulsa «Comprobar».")
    if st.button("Comprobar"):
        st.rerun()


def _bloque_analisis(hoy):
    usados = consultas.analisis_del_mes(uid(), hoy)
    clave = opcional("ANTHROPIC_API_KEY")
    clave_gemini = opcional("GEMINI_API_KEY")
    proveedor = "claude" if clave else ("gemini" if clave_gemini else None)
    demo = proveedor is None
    if proveedor == "gemini":
        st.caption("Análisis con la IA de Google (Gemini, nivel gratuito).")
    if demo:
        st.info("Modo demostración: la IA no está activada, así que el análisis devuelve un resultado "
                "de ejemplo y no analiza tus fotos de verdad. El resto funciona igual.")
    st.caption(f"Análisis este mes: {usados} de 20.")
    with st.form("form_analisis", clear_on_submit=True):
        c1, c2 = st.columns(2)
        frontal = c1.file_uploader("Foto frontal", type=["jpg", "jpeg", "png", "webp"])
        lateral = c2.file_uploader("Foto lateral", type=["jpg", "jpeg", "png", "webp"])
        peso = st.number_input("Peso hoy (kg, opcional)", min_value=30.0, max_value=300.0, step=0.1, value=None)
        texto_acepto = {
            None: "Acepto que estas fotos se guarden en mi carpeta privada.",
            "claude": "Acepto que estas fotos se guarden en mi carpeta privada y se envíen a la IA "
                      "(Anthropic) solo para hacer este análisis.",
            "gemini": "Acepto que estas fotos se guarden en mi carpeta privada y se envíen a la IA de Google "
                      "(Gemini, nivel gratuito). Sé que en ese nivel Google puede usar lo enviado para mejorar "
                      "sus productos y que personas revisoras pueden verlo.",
        }[proveedor]
        acepto = st.checkbox(texto_acepto)
        if st.form_submit_button("Analizar", type="primary", width="stretch"):
            if not (frontal and lateral):
                st.error("Sube las dos fotos: frontal y lateral.")
                return
            if not acepto:
                st.error("Para continuar necesitas aceptar el uso de las fotos.")
                return
            if usados >= 20:
                st.error("Has llegado al máximo de 20 análisis este mes.")
                return
            if demo:
                res = ia.resultado_demostracion()
            else:
                ev = consultas.ultima_evaluacion(uid()) or {}
                contexto = ", ".join(x for x in [
                    f"peso {peso:g} kg" if peso else (f"peso {ev['peso_kg']:g} kg" if ev.get("peso_kg") else ""),
                    f"altura {ev['altura_cm']:g} cm" if ev.get("altura_cm") else "",
                    f"edad {ev['edad']}" if ev.get("edad") else "", f"sexo {ev['sexo']}" if ev.get("sexo") else "",
                    f"objetivo: {ev['objetivo']}" if ev.get("objetivo") else ""] if x) or "sin datos adicionales"
                with st.spinner("Analizando tus fotos… suele tardar entre 15 y 60 segundos."):
                    try:
                        if proveedor == "claude":
                            res = ia.analizar(frontal.getvalue(), lateral.getvalue(), contexto, clave)
                        else:
                            res = ia.analizar_gemini(frontal.getvalue(), lateral.getvalue(), contexto,
                                                     clave_gemini, opcional("GEMINI_MODEL"))
                    except ia.IALimite:
                        st.error("Se ha alcanzado el límite gratuito de la IA. No se ha guardado nada; "
                                 "prueba de nuevo dentro de un rato.")
                        return
                    except ia.IARegion:
                        st.error("Google no permite usar su IA gratuita desde esta región. "
                                 "No se ha guardado nada.")
                        return
                    except ia.IASaturada:
                        st.error("La IA gratuita de Google está saturada ahora mismo (mucha demanda). "
                                 "No se ha guardado nada; vuelve a intentarlo en un minuto.")
                        return
                    except ia.IAClaveInvalida:
                        st.error("La clave de la IA no es válida. Revisa GEMINI_API_KEY en Streamlit → Secrets "
                                 "(debe estar completa y entre comillas). No se ha guardado nada.")
                        return
                    except Exception as e:  # noqa: BLE001 — el detalle va al registro, nunca la clave
                        codigo = ia.registrar_error(e, clave, clave_gemini)
                        st.error("La IA no ha podido analizar las fotos ahora mismo. No se ha guardado nada; "
                                 f"prueba de nuevo en unos minutos. (Código: {codigo})")
                        return
            medidas = {"peso_kg": peso} if peso else {}
            if demo:
                medidas["demo"] = True
            rutas = []
            try:
                rutas = [archivos.subir_foto_analisis(uid(), f.getvalue()) for f in (frontal, lateral)]
                consultas.guardar_analisis(uid(), hoy, rutas[0], rutas[1], res["grasa_estimada_pct"],
                                           res["comentario"], medidas or None)
            except consultas.NoEsPro:
                for r in rutas:
                    archivos.borrar(r)
                st.error("Tu suscripción Pro no está activa.")
                return
            except consultas.LimiteAnalisis:
                for r in rutas:
                    archivos.borrar(r)
                st.error("Has llegado al máximo de 20 análisis este mes.")
                return
            except Exception:
                for r in rutas:
                    archivos.borrar(r)
                raise
            aviso("Análisis de demostración guardado." if demo else "Análisis guardado.", logros=False)
            st.rerun()

    hist = consultas.historial_analisis(uid())
    if len(hist):
        hist["demo"] = hist["medidas"].map(lambda m: isinstance(m, dict) and bool(m.get("demo")))
        reales = hist[~hist["demo"]].dropna(subset=["grasa_estimada_pct"])
        if len(reales) > 1:   # la gráfica de evolución nunca incluye ejemplos de demostración
            st.line_chart(reales.set_index("fecha")["grasa_estimada_pct"], height=160)
        for r in hist.itertuples():
            etiqueta = f"{r.fecha:%d/%m/%Y}"
            if r.demo:
                etiqueta += " · demostración (ejemplo)"
            elif pd.notna(r.grasa_estimada_pct):
                etiqueta += f" · ~{r.grasa_estimada_pct:g} % grasa (estimado)"
            with st.expander(etiqueta):
                c1, c2 = st.columns(2)
                for col, ruta in ((c1, r.foto_frontal), (c2, r.foto_lateral)):
                    if url := archivos.url_temporal(ruta):
                        col.image(url, width="stretch")
                if r.demo and pd.notna(r.grasa_estimada_pct):
                    st.metric("Grasa estimada (ejemplo)", f"{r.grasa_estimada_pct:g} %")
                st.write(r.comentario_ia)
                if st.checkbox("Quiero borrar este análisis", key=f"an_conf_{r.id_analisis}"):
                    st.caption("Se borrarán el análisis y sus dos fotos. No se puede deshacer.")
                    if st.button("Borrar definitivamente", key=f"an_del_{r.id_analisis}"):
                        for ruta in consultas.borrar_analisis(uid(), int(r.id_analisis)):
                            archivos.borrar(ruta)
                        aviso("Análisis borrado.", logros=False)
                        st.rerun()
        st.caption("Estimación visual orientativa hecha por IA; no es una medición ni un consejo médico.")


def pagina_pro():
    st.title(f"{NOMBRE_APP} Pro")
    hoy = date.today()
    est = consultas.estado_pro(uid())
    sub = est["suscripcion"]
    if est["es_pro"]:
        fin = f" · renovación o fin: {sub['fecha_fin']:%d/%m/%Y}" if sub and sub.get("fecha_fin") else ""
        st.success(f"Tienes {NOMBRE_APP} Pro activo{fin}.")
        if portal := opcional("STRIPE_PORTAL_LINK"):
            st.link_button("Gestionar o cancelar mi suscripción",
                           f"{portal}?prefilled_email={quote(st.session_state.email or '')}")
        with st.container(border=True):
            st.subheader("Análisis corporal")
            _bloque_analisis(hoy)
    else:
        if sub and sub["estado"] != "activa":
            st.info(f"Tu suscripción Pro está {sub['estado']}.")
        with st.container(border=True):
            _bloque_suscribirse()


# --------------------------------------------------------------- logros
def pagina_logros():
    st.title("Logros")
    lg = consultas.logros(uid())
    if not len(lg):
        st.info("Todavía no hay logros definidos.")
        return
    hechos = int(lg["conseguido_en"].notna().sum())
    st.progress(hechos / len(lg), f"{hechos} de {len(lg)} conseguidos")
    lg = lg.assign(_hecho=lg["conseguido_en"].notna()).sort_values("_hecho", ascending=False, kind="stable")
    cols = st.columns(2)
    for i, r in enumerate(lg.itertuples()):
        with cols[i % 2].container(border=True):
            conseguido = r.conseguido_en is not None and pd.notna(r.conseguido_en)
            marca = ":material/check_circle:" if conseguido else ":material/radio_button_unchecked:"
            st.markdown(f"{marca} **{r.nombre}**")
            if conseguido:
                st.caption(f"{r.descripcion or ''} Conseguido el {_cuando(r.conseguido_en)}.")
            else:
                st.caption(r.condicion or r.descripcion or "Lo asigna un administrador.")



# --------------------------------------------------------------- social
ZONA = ZoneInfo("Europe/Madrid")
PAG: dict = {}   # páginas del menú (se crean en main()); sirven para enlazar entre páginas


def _cuando(ts) -> str:
    return pd.Timestamp(ts).tz_convert(ZONA).strftime("%d/%m %H:%M") if ts is not None else ""


def _muro():
    pubs = consultas.feed(uid())
    if not len(pubs):
        st.info("Aún no hay publicaciones. Publica algo o sigue a otras personas desde la pestaña Personas.")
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
                detalle = f"{r.sesion_series} series" if r.sesion_series else "resumen"
                with st.expander(f"Sesión: {nombre} · {r.sesion_fecha:%d/%m/%Y} · {detalle}"):
                    st.dataframe(consultas.series_compartidas(uid(), int(r.id_sesion)), hide_index=True,
                                 width="stretch", column_config={"ejercicio": "Ejercicio", "numero_serie": "Nº",
                                                                 "repeticiones": "Reps", "kg": "Kg"})
            c1, c2 = st.columns([1, 3])
            icono = ":material/favorite:" if r.me_gusta else ":material/favorite_border:"
            if c1.button(str(r.me_gustas), icon=icono, key=f"mg_{r.id_publicacion}",
                         help="Quitar me gusta" if r.me_gusta else "Me gusta"):
                consultas.me_gusta(uid(), int(r.id_publicacion), not r.me_gusta)
                st.rerun()
            if r.mia and c2.checkbox("Borrar", key=f"pub_conf_{r.id_publicacion}"):
                if c2.button("Borrar definitivamente", key=f"pub_del_{r.id_publicacion}"):
                    archivos.borrar(consultas.borrar_publicacion(uid(), int(r.id_publicacion)))
                    aviso("Publicación borrada.", logros=False)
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
        st.caption(f"Lo que publicas lo ven todos los usuarios de {NOMBRE_APP} con sesión iniciada.")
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
        st.caption("No hay nadie con ese nombre." if texto else f"Todavía no hay más usuarios en {NOMBRE_APP}.")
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
            st.info("No hay quedadas próximas. Puedes organizar una en la pestaña Organizar.")
        for r in qs.itertuples():
            with st.container(border=True):
                libres = int(r.plazas) - int(r.ocupadas)
                st.markdown(f"**{r.fecha:%d/%m/%Y} · {r.hora:%H:%M}** · {r.gimnasio}")
                detalles = [r.tipo_entreno or "Entreno", f"organiza {r.organizador}",
                            f"{r.ocupadas}/{r.plazas} plazas"]
                st.caption(" · ".join(detalles))
                if r.direccion:
                    if pd.notna(r.latitud) and pd.notna(r.longitud):
                        st.markdown(f"[{r.direccion}](https://www.google.com/maps?q={r.latitud},{r.longitud})")
                    else:
                        st.caption(r.direccion)
                with st.expander("¿Quién va?"):
                    st.write(", ".join(consultas.participantes(uid(), int(r.id_quedada))) or "Nadie todavía.")
                voy = r.mi_estado in ("apuntado", "confirmado")
                if voy:
                    if st.button("Cancelar mi plaza", key=f"qd_no_{r.id_quedada}"):
                        consultas.apuntarse(uid(), int(r.id_quedada), False)
                        aviso("Has dejado libre tu plaza.", logros=False)
                        st.rerun()
                elif libres > 0:
                    if st.button("Apuntarme", key=f"qd_si_{r.id_quedada}", type="primary"):
                        try:
                            consultas.apuntarse(uid(), int(r.id_quedada), True)
                            aviso(f"Apuntado/a a la quedada del {r.fecha:%d/%m} en {r.gimnasio}.")
                        except consultas.SinPlazas:
                            aviso("Justo se ha llenado: ya no quedan plazas.", logros=False)
                        st.rerun()
                else:
                    st.caption("Completa: no quedan plazas.")
                if str(r.id_organizador) == str(uid()) and st.checkbox("Borrar esta quedada", key=f"qd_conf_{r.id_quedada}"):
                    if st.button("Borrar definitivamente", key=f"qd_del_{r.id_quedada}"):
                        consultas.borrar_quedada(uid(), int(r.id_quedada))
                        aviso("Quedada borrada.", logros=False)
                        st.rerun()
    with t2:
        gyms = consultas.gimnasios(uid())
        if not len(gyms):
            st.info("Aún no hay gimnasios dados de alta. Un administrador puede añadirlos en Administración.")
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
    opciones = {None: "Nuevo gimnasio", **dict(zip(gyms["id_gimnasio"], gyms["nombre"]))} if len(gyms) \
        else {None: "Nuevo gimnasio"}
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
                aviso(f"Gimnasio guardado: {nombre.strip()}.", logros=False)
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


# =============================================================== técnica de los ejercicios
def _ficha_ejercicio(nombre: str) -> None:
    f = tecnica.ficha(nombre)
    if f is None:
        st.write("Todavía no hay una ficha para este ejercicio.")
        st.link_button("Buscar vídeos de este ejercicio", tecnica.enlace_video(nombre), icon=":material/play_circle:")
        return
    c1, c2 = st.columns([5, 6])
    with c1:
        st.markdown(figuras.como_img(figuras.ilustracion(f.patron), alt=f"Cómo se hace {nombre}"),
                    unsafe_allow_html=True)
        if nota := figuras.PATRONES[f.patron].nota:
            st.caption(nota)
        st.link_button("Ver vídeos", tecnica.enlace_video(nombre), icon=":material/play_circle:", width="stretch",
                       help="Abre una búsqueda en YouTube con vídeos de técnica de este ejercicio.")
    with c2:
        st.caption(f.musculos)
        st.markdown("\n".join(f"{i}. {p}" for i, p in enumerate(f.pasos, 1)))
    st.markdown("**Errores frecuentes**\n" + "\n".join(f"- {e}" for e in f.errores))
    st.markdown(f"**Si estás empezando:** {f.facil}")


@st.dialog("Cómo se hace", width="large")
def _dialogo_ejercicio(nombre: str) -> None:
    st.subheader(nombre)
    _ficha_ejercicio(nombre)


def pagina_ejercicios():
    st.title("Ejercicios")
    elegido = st.session_state.get("guia_sel")
    if elegido:
        if st.button("Todos los ejercicios", icon=":material/arrow_back:"):
            st.session_state.pop("guia_sel", None)
            st.rerun()
        st.subheader(elegido)
        _ficha_ejercicio(elegido)
        return
    cat = consultas.catalogo_ejercicios(uid())
    c1, c2 = st.columns([3, 2])
    texto = c1.text_input("Buscar", placeholder="Buscar ejercicio", label_visibility="collapsed")
    grupos = ["Todos"] + sorted(cat["grupo_muscular"].dropna().unique())
    grupo = c2.selectbox("Grupo", grupos, label_visibility="collapsed")
    lista = cat if grupo == "Todos" else cat[cat["grupo_muscular"] == grupo]
    if texto.strip():
        lista = lista[lista["nombre"].map(normalizar).str.contains(normalizar(texto), regex=False)]
    if not len(lista):
        st.caption("No hay ejercicios con ese nombre.")
    cols = st.columns(3)
    for i, r in enumerate(lista.itertuples()):
        f = tecnica.ficha(r.nombre)
        with cols[i % 3].container(border=True):
            if f:
                st.markdown(figuras.como_img(figuras.svg_estatico(figuras.PATRONES[f.patron], 0.55),
                                             alt=r.nombre), unsafe_allow_html=True)
            if st.button(r.nombre, key=f"guia_{r.id_ejercicio}", width="stretch", type="tertiary"):
                st.session_state.guia_sel = r.nombre
                st.rerun()


# =============================================================== objetivo y plan de entrenamiento
def _descanso(seg: int) -> str:
    m, s = divmod(int(seg), 60)
    return f"{m} min {s} s" if m and s else (f"{m} min" if m else f"{s} s")


def _tabla_sesion(obj, sesion, semana: int, semanas: int) -> pd.DataFrame:
    filas = []
    for p in planes.prescripcion(obj, sesion, semana, semanas):
        e = p.ejercicio
        unidad = {"s": " s", "m": " m"}.get(e.unidad, "")
        filas.append({"Ejercicio": e.nombre, "Series": p.series, "Reps": p.reps_texto + unidad,
                      "RIR": p.rir, "Descanso": _descanso(p.descanso_s), "Notas": e.nota})
    return pd.DataFrame(filas)


def _mostrar_sesion(obj, sesion, semana: int, semanas: int) -> None:
    st.caption(f"{sesion.enfoque}. Calentamiento: {sesion.calentamiento}")
    tabla = _tabla_sesion(obj, sesion, semana, semanas)
    clave = f"tabla_{obj.codigo}_{sesion.letra}_{semana}_{st.session_state.get('sel_ver', 0)}"
    ev = st.dataframe(tabla, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                      key=clave, column_config={
                          "Notas": st.column_config.TextColumn("Notas", width="large"),
                          "RIR": st.column_config.NumberColumn("RIR", help="Repeticiones en reserva al acabar la serie")})
    st.caption("Toca un ejercicio para ver cómo se hace.")
    filas = ev.selection.rows if ev is not None else []
    if filas:
        # Cambiar la clave hace que en la siguiente recarga la tabla aparezca sin selección
        st.session_state.sel_ver = st.session_state.get("sel_ver", 0) + 1
        _dialogo_ejercicio(tabla.iloc[filas[0]]["Ejercicio"])
    if obj.codigo == "explosividad":
        st.caption(f"Contactos de pies en saltos: **{planes.contactos_pliometricos(obj, sesion, semana)}** "
                   "(máximo recomendado para principiantes: 80–100 por sesión).")


def _entrenos_a_programar(plan: dict, obj, desde, n_semanas: int) -> list[tuple]:
    """(fecha, título, series planificadas) con las cargas reales que ya usas (nunca inventadas)."""
    cat = consultas.catalogo_ejercicios(uid())
    ids = dict(zip(cat["nombre"], cat["id_ejercicio"]))
    kg = consultas.ultimos_kg(uid(), sorted(planes.nombres_ejercicios()))
    out = []
    for fecha, k in planes.calendario_sesiones(list(plan["dias_semana"]), plan["fecha_inicio"], desde, n_semanas,
                                               len(obj.sesiones)):
        sesion = obj.sesiones[k]
        semana = planes.semana_del_plan(plan["fecha_inicio"], fecha, plan["semanas"])
        series = []
        for p in planes.prescripcion(obj, sesion, semana, plan["semanas"]):
            if p.ejercicio.nombre not in ids:
                continue
            carga = kg.get(p.ejercicio.nombre) if p.ejercicio.unidad == "reps" and p.ejercicio.tipo != "pliometria" else None
            for _ in range(p.series):
                series.append(SerieNueva(int(ids[p.ejercicio.nombre]), 1, p.reps_plan, carga, planes.rir_a_rpe(p.rir)))
        titulo = f"{obj.nombre} · Sesión {sesion.letra} (semana {semana})"
        out.append((fecha, titulo, numerar_series(series)))
    return out


def _elegir_objetivo(hoy, plan_actual: dict | None = None) -> None:
    st.markdown("**¿Qué quieres mejorar?**")
    nombres = {o.codigo: o.nombre for o in planes.OBJETIVOS.values()}
    objetivo = st.segmented_control("Objetivo", list(nombres), format_func=nombres.get, default="hipertrofia",
                                    key="obj_cambio" if plan_actual else "obj_nuevo",
                                    label_visibility="collapsed") or "hipertrofia"
    o = planes.OBJETIVOS[objetivo]
    with st.container(border=True):
        st.write(o.que_es)
        st.caption(o.para_quien)
        resumen = dict(o.parametros)
        for k in ("Repeticiones y carga", "Carga", "RIR", "Descanso"):
            if k in resumen:
                st.caption(f"{k}: {resumen[k]}")
    with st.form("form_plan_nuevo"):
        st.markdown(f"**Tu plan de {o.nombre.lower()}**")
        c1, c2 = st.columns(2)
        nivel = c1.selectbox("Tu nivel", ["principiante", "intermedio", "avanzado"], index=1,
                             help="Principiante: menos de 6 meses entrenando de forma constante.")
        lunes = hoy + timedelta(days=(7 - hoy.weekday()) % 7)
        inicio = c2.date_input("Empiezas el", value=lunes, format="DD/MM/YYYY",
                               help="Mejor un lunes: las semanas del plan cuentan desde este día.")
        dias = st.multiselect("Días de entreno (2 a 4)", list(range(7)), default=[0, 2, 4],
                              format_func=lambda d: planes.DIAS[d],
                              help="Lo ideal son 3 días no seguidos (p. ej. lunes, miércoles y viernes). "
                                   "Con 2 días las 3 sesiones rotan entre semanas.")
        programar = st.checkbox("Programar ya las 2 primeras semanas en mi calendario", value=True)
        if plan_actual:
            st.warning("Al empezar un plan nuevo se terminará el actual (sus entrenos hechos se conservan).")
        if st.form_submit_button("Empezar este plan", type="primary", width="stretch"):
            if not 2 <= len(dias) <= 4:
                st.error("Elige entre 2 y 4 días por semana.")
                return
            if plan_actual:
                consultas.terminar_plan(uid(), plan_actual["id_plan"], "Cambio a otro plan", hoy)
            pid = consultas.empezar_plan(uid(), objetivo, nivel, dias, inicio, planes.SEMANAS_MESOCICLO, hoy)
            n = 0
            if programar:
                nuevo = {"id_plan": pid, "dias_semana": sorted(set(dias)), "fecha_inicio": inicio,
                         "semanas": planes.SEMANAS_MESOCICLO}
                n = consultas.programar_entrenos(uid(), pid, _entrenos_a_programar(
                    nuevo, planes.OBJETIVOS[objetivo], max(hoy, inicio), 2))
            aviso(f"Plan de {planes.OBJETIVOS[objetivo].nombre.lower()} creado"
                  + (f": {n} entrenos programados en tu calendario." if n else "."), logros=False)
            st.rerun()


def _pestana_plan(plan: dict, obj, semana_actual: int, hoy) -> None:
    semanas = plan["semanas"]
    semana = st.select_slider("Ver la semana", options=list(range(1, semanas + 1)), value=semana_actual,
                              format_func=lambda s: f"Semana {s}" + (" (esta)" if s == semana_actual else ""))
    fase = planes.fase_de_semana(obj, semana, semanas)
    rirs = sorted(set(fase.rir.values()))
    st.info(f"**Fase: {fase.nombre}.** {fase.explicacion}  \n"
            f"RIR objetivo esta semana: **{', '.join(map(str, rirs))}** según el ejercicio "
            "(RIR = repeticiones que te quedarían antes del fallo).")
    letras = [f"Sesión {s.letra} · {s.nombre}" for s in obj.sesiones]
    for t, s in zip(st.tabs(letras), obj.sesiones):
        with t:
            _mostrar_sesion(obj, s, semana, semanas)

    st.markdown("##### Volumen semanal por grupo muscular")
    vol = planes.series_semanales_por_grupo(obj, semana, len(plan["dias_semana"]), semanas)
    st.bar_chart(pd.DataFrame({"Series por semana": vol}), horizontal=True, height=220)
    if obj.codigo == "hipertrofia":
        st.caption("Objetivo: 10–20 series por grupo y semana. Bíceps y tríceps reciben además trabajo "
                   "indirecto en remos, jalones y presses.")

    st.markdown("##### Programar en el calendario")
    dias_txt = ", ".join(planes.DIAS[d] for d in sorted(plan["dias_semana"]))
    st.caption(f"Entrenas los **{dias_txt}**. Cada entreno se crea con sus series planificadas "
               "(repeticiones, RIR y tus últimas cargas). Al marcarlo como hecho en el Calendario, "
               "se registra como sesión. Las fechas ya programadas no se duplican.")
    c1, c2 = st.columns([2, 1])
    n_sem = c1.select_slider("Semanas a programar", options=[1, 2, 3, 4], value=2)
    if c2.button("Programar", type="primary", width="stretch"):
        desde = max(hoy, plan["fecha_inicio"])
        n = consultas.programar_entrenos(uid(), plan["id_plan"], _entrenos_a_programar(plan, obj, desde, n_sem))
        aviso(f"{n} entrenos añadidos al calendario." if n else "Esas semanas ya estaban programadas.", logros=False)
        st.rerun()
    prox = consultas.proximos_entrenos_plan(uid(), plan["id_plan"], hoy)
    if len(prox):
        st.dataframe(prox.assign(fecha=prox["fecha"].map(lambda d: f"{planes.DIAS[d.weekday()]} {d:%d/%m}"),
                                 estado=prox["estado"].map(ESTADOS_EVENTO))[["fecha", "titulo", "estado"]],
                     hide_index=True, width="stretch",
                     column_config={"fecha": "Fecha", "titulo": "Entreno", "estado": "Estado"})
    with st.expander("Cambiar los días de entreno"):
        with st.form("form_dias_plan"):
            dias = st.multiselect("Días (2 a 4)", list(range(7)), default=sorted(plan["dias_semana"]),
                                  format_func=lambda d: planes.DIAS[d])
            if st.form_submit_button("Guardar días"):
                if 2 <= len(dias) <= 4:
                    consultas.cambiar_dias_plan(uid(), plan["id_plan"], dias)
                    aviso("Días actualizados. Los entrenos ya programados no cambian.", logros=False)
                    st.rerun()
                st.error("Elige entre 2 y 4 días.")


def _auto_tests(obj, hoy) -> dict:
    nombres = {"e1rm_sentadilla": "Sentadilla", "e1rm_press_banca": "Press banca"}
    out = {}
    for t in obj.tests:
        if t.auto and t.codigo in nombres:
            out[t.codigo] = consultas.mejor_e1rm(uid(), nombres[t.codigo], hoy - timedelta(days=14), hoy)
    return out


def _mostrar_recomendacion(r) -> None:
    titulo = planes.DECISIONES[r.decision][1]
    caja = {"mantener": st.success, "ajustar": st.warning, "descargar": st.info, "cambiar": st.error}[r.decision]
    caja(f"**{titulo}**\n\n" + "\n".join(f"- {m}" for m in r.motivos))
    for preg, resp in r.respuestas:
        st.markdown(f"**{preg}** {resp}")
    st.markdown("**Qué hacer ahora:**\n" + "\n".join(f"{i}. {a}" for i, a in enumerate(r.acciones, 1)))
    if r.cambios:
        st.dataframe(pd.DataFrame([{
            "Test": c.test.nombre, "Inicio": f"{c.inicial:g} {c.test.unidad}", "Ahora": f"{c.actual:g} {c.test.unidad}",
            "Cambio": f"{c.pct:+.1f} %", "Umbral": f"±{c.test.umbral_pct:g} %",
            "Resultado": {"mejora": "Mejora", "estable": "Sin cambios", "empeora": "Empeora"}[c.estado]}
            for c in r.cambios]), hide_index=True, width="stretch")
        st.caption("Un cambio solo cuenta si supera el umbral, que es aproximadamente el error de medida del test.")


def _pestana_evaluacion(plan: dict, obj, semana: int, hoy) -> None:
    evs = consultas.evaluaciones_plan(uid(), plan["id_plan"])
    hechos, programados = consultas.adherencia_plan(uid(), plan["id_plan"], hoy)
    adh = hechos / programados if programados else None
    st.caption("Evalúa cada **2 semanas**, el mismo día y hora, después del mismo calentamiento y antes de "
               "entrenar. La primera evaluación es tu punto de partida.")
    if evs:
        proxima = evs[-1]["fecha"] + timedelta(days=planes.DIAS_ENTRE_EVALUACIONES)
        st.caption(f"Última evaluación: {evs[-1]['fecha']:%d/%m/%Y} · próxima recomendada: **{proxima:%d/%m/%Y}**")
        _mostrar_recomendacion(planes.recomendar(obj, evs, adh, semana))

    auto = _auto_tests(obj, hoy)
    with st.form("form_eval_plan"):
        st.markdown("##### Nueva evaluación")
        fecha = st.date_input("Fecha", value=hoy, max_value=hoy, format="DD/MM/YYYY")
        st.markdown("**Tests**")
        tests = {}
        cols = st.columns(2)
        manuales = [t for t in obj.tests if not t.auto]
        for i, t in enumerate(manuales):
            tests[t.codigo] = cols[i % 2].number_input(
                f"{t.nombre} ({t.unidad})" + (" · informativo" if t.mejor == "info" else ""),
                min_value=0.0, max_value=10000.0, value=None, step=0.1 if t.unidad in ("cm", "kg", "m", "s") else 1.0,
                help=t.protocolo, key=f"t_{t.codigo}")
        for t in obj.tests:
            if t.auto:
                v = auto.get(t.codigo)
                st.caption(f"{t.nombre}: " + (f"{v:g} kg" if v else "sin series válidas en las últimas 2 semanas")
                           + " (calculado con tus series).")
        st.markdown("**Sensaciones** (1 = nada · 5 = mucho)")
        c1, c2 = st.columns(2)
        mejora = c1.select_slider("¿Notas que estás mejorando?", options=[1, 2, 3, 4, 5], value=3)
        comodidad = c2.select_slider("¿Te sientes cómodo con este método?", options=[1, 2, 3, 4, 5], value=3)
        fatiga = c1.select_slider("Fatiga general", options=[1, 2, 3, 4, 5], value=2,
                                  help="1 = fresco · 5 = agotado, con agujetas o rendimiento bajando.")
        recup = c2.select_slider("¿Te recuperas bien entre sesiones?", options=[1, 2, 3, 4, 5], value=4,
                                 help="Sueño, energía y ganas de entrenar.")
        comentario = st.text_input("Comentario (opcional)", placeholder="Ej.: sentadilla goblet del test con 16 kg")
        if st.form_submit_button("Guardar evaluación", type="primary", width="stretch"):
            tests.update({k: v for k, v in auto.items() if v})
            errs = planes.errores_evaluacion_plan(tests, mejora, comodidad, fatiga, recup)
            for e in errs:
                st.error(e)
            if not errs:
                nueva = {"fecha": fecha, "tests": {k: v for k, v in tests.items() if v is not None},
                         "mejora": mejora, "comodidad": comodidad, "fatiga": fatiga, "recuperacion": recup}
                todas = sorted([e for e in evs if e["fecha"] != fecha] + [nueva], key=lambda e: e["fecha"])
                r = planes.recomendar(obj, todas, adh, semana)
                consultas.guardar_evaluacion_plan(uid(), plan["id_plan"], fecha, tests, mejora, comodidad,
                                                  fatiga, recup, r.decision, comentario)
                aviso(f"Evaluación guardada. Recomendación: {planes.DECISIONES[r.decision][1].lower()}.", logros=False)
                st.rerun()

    if evs:
        st.markdown("##### Historial de evaluaciones")
        nombres = {t.codigo: f"{t.nombre} ({t.unidad})" for t in obj.tests}
        hist = pd.DataFrame([{"Fecha": e["fecha"], **{nombres.get(k, k): v for k, v in e["tests"].items()},
                              "Comodidad": e["comodidad"], "Fatiga": e["fatiga"],
                              "Decisión": planes.DECISIONES.get(e["decision"] or "", ("", "—"))[1]} for e in evs])
        st.dataframe(hist, hide_index=True, width="stretch")
        numericas = [c for c in hist.columns if c in nombres.values()]
        if len(evs) >= 2 and numericas:
            elegido = st.selectbox("Ver la evolución de", numericas)
            st.line_chart(hist.set_index("Fecha")[[elegido]].dropna(), height=220)
        with st.expander("Borrar una evaluación"):
            opciones = {e["id_evaluacion_plan"]: f"{e['fecha']:%d/%m/%Y}" for e in evs}
            borrar = st.selectbox("Evaluación", list(opciones), format_func=opciones.get)
            if st.button("Borrar esta evaluación"):
                consultas.borrar_evaluacion_plan(uid(), borrar)
                aviso("Evaluación borrada.", logros=False)
                st.rerun()


def _pestana_objetivo(plan: dict, obj, hoy) -> None:
    st.subheader(obj.nombre)
    st.write(obj.que_es)
    st.markdown("##### Cómo se entrena")
    st.dataframe(pd.DataFrame(obj.parametros, columns=["Variable", "Recomendación"]), hide_index=True,
                 width="stretch", column_config={"Recomendación": st.column_config.TextColumn(width="large")})
    st.markdown("##### Cómo se progresa")
    st.markdown("\n".join(f"- {p}" for p in obj.progresion))
    st.markdown(f"##### Las {plan['semanas']} semanas del plan")
    st.dataframe(pd.DataFrame([{
        "Semanas": f"{f.semanas[0]}" if f.semanas[0] == f.semanas[1] else f"{f.semanas[0]}–{f.semanas[1]}",
        "Fase": f.nombre, "Qué cambia": f.explicacion,
        "RIR": " / ".join(str(v) for v in sorted(set(f.rir.values())))} for f in obj.fases]),
        hide_index=True, width="stretch")
    st.markdown("##### Si no progresas")
    st.markdown("\n".join(f"- {a}" for a in obj.ajustes))
    st.divider()
    with st.expander("Cambiar de objetivo o empezar de nuevo"):
        _elegir_objetivo(hoy, plan)
    with st.expander("Terminar este plan"):
        with st.form("form_fin_plan"):
            motivo = st.text_input("¿Por qué lo terminas?", placeholder="Ej.: objetivo conseguido, lesión, cambio de deporte")
            if st.form_submit_button("Terminar plan"):
                consultas.terminar_plan(uid(), plan["id_plan"], motivo, hoy)
                aviso("Plan terminado. Sus entrenos futuros pendientes se han cancelado.", logros=False)
                st.rerun()


def _pestana_fundamentos(obj) -> None:
    st.markdown("##### ¿Qué es el RIR?")
    st.write("RIR (*repetitions in reserve*) son las repeticiones que podrías haber hecho al terminar una serie "
             "antes de llegar al fallo técnico. Sirve para ajustar la carga cada día según cómo estés "
             "(autorregulación). Equivale a la escala RPE de Zourdos: **RPE = 10 − RIR**.")
    st.dataframe(pd.DataFrame([
        {"RIR": 0, "RPE": 10, "Significado": "Fallo: no podrías hacer ni una repetición más."},
        {"RIR": 1, "RPE": 9, "Significado": "Te quedaba 1 repetición."},
        {"RIR": 2, "RPE": 8, "Significado": "Te quedaban 2. Serie dura, técnica intacta."},
        {"RIR": 3, "RPE": 7, "Significado": "Te quedaban 3. Exigente pero controlada."},
        {"RIR": "4+", "RPE": "≤6", "Significado": "Lejos del fallo: técnica, potencia o descarga."}]),
        hide_index=True, width="stretch")
    st.caption("Cómo estimarlo bien: las primeras semanas lleva alguna serie de aislamiento al fallo para "
               "calibrar tu percepción. Con práctica, el RIR es una herramienta fiable para elegir la carga. "
               "Anótalo en cada serie (columna RIR).")
    st.markdown("##### Fuentes de este plan")
    for clave in obj.referencias:
        texto, url = planes.REFERENCIAS[clave]
        st.markdown(f"- [{texto}]({url})")
    st.caption("Recomendaciones generales para adultos sanos. Si tienes una lesión, una enfermedad o "
               "dudas, consulta con un profesional de las ciencias del deporte o un médico.")


def pagina_plan():
    st.title("Objetivo y plan")
    hoy = date.today()
    plan = consultas.plan_activo(uid())
    if not plan:
        st.caption("Elige un objetivo y te preparamos 8 semanas de entrenamiento: sesiones, series, "
                   "repeticiones, RIR y descansos, con una evaluación cada dos semanas.")
        _elegir_objetivo(hoy)
        ant = consultas.planes_anteriores(uid())
        if len(ant):
            st.markdown("##### Planes anteriores")
            st.dataframe(ant.assign(objetivo=ant["objetivo"].map(lambda c: planes.OBJETIVOS[c].nombre))[
                ["objetivo", "fecha_inicio", "fecha_fin", "evaluaciones", "motivo_fin"]], hide_index=True,
                width="stretch", column_config={"objetivo": "Objetivo", "fecha_inicio": "Inicio", "fecha_fin": "Fin",
                                                "evaluaciones": "Evaluaciones", "motivo_fin": "Motivo"})
        return

    obj = planes.OBJETIVOS[plan["objetivo"]]
    semana = planes.semana_del_plan(plan["fecha_inicio"], hoy, plan["semanas"])
    fase = planes.fase_de_semana(obj, semana, plan["semanas"])
    hechos, programados = consultas.adherencia_plan(uid(), plan["id_plan"], hoy)
    st.subheader(obj.nombre)
    c1, c2, c3 = st.columns(3)
    if hoy < plan["fecha_inicio"]:
        c1.metric("Empieza el", f"{plan['fecha_inicio']:%d/%m}")
    else:
        c1.metric("Semana", f"{semana} de {plan['semanas']}")
    c2.metric("Fase", fase.nombre)
    c3.metric("Entrenos hechos", f"{hechos} de {programados}" if programados else "—",
              help="Entrenos del plan marcados como hechos en el calendario hasta hoy.")
    t1, t2, t3, t4 = st.tabs(["Plan semanal", "Evaluación", "Objetivo", "Fundamentos"])
    with t1:
        _pestana_plan(plan, obj, semana, hoy)
    with t2:
        _pestana_evaluacion(plan, obj, semana, hoy)
    with t3:
        _pestana_objetivo(plan, obj, hoy)
    with t4:
        _pestana_fundamentos(obj)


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

    for msg in st.session_state.pop("avisos", []):
        st.toast(msg)

    if "es_admin" not in st.session_state:
        st.session_state.es_admin = consultas.es_admin(uid())
    P = st.Page
    PAG.update({
        "inicio": P(pagina_inicio, title="Inicio", icon=":material/home:", default=True),
        "plan": P(pagina_plan, title="Objetivo y plan", icon=":material/flag:"),
        "entreno": P(pagina_entreno, title="Entreno", icon=":material/fitness_center:"),
        "sesion": P(pagina_registrar, title="Sesión completa", icon=":material/edit_note:"),
        "ejercicios": P(pagina_ejercicios, title="Ejercicios", icon=":material/menu_book:"),
        "historial": P(pagina_historial, title="Historial", icon=":material/history:"),
        "progreso": P(pagina_progreso, title="Progreso", icon=":material/trending_up:"),
        "calendario": P(pagina_calendario, title="Calendario", icon=":material/calendar_month:"),
        "logros": P(pagina_logros, title="Logros", icon=":material/military_tech:"),
        "comunidad": P(pagina_comunidad, title="Comunidad", icon=":material/forum:"),
        "quedadas": P(pagina_quedadas, title="Quedadas", icon=":material/group:"),
        "salud": P(pagina_salud, title="Nutrición y cuerpo", icon=":material/restaurant:"),
        "pro": P(pagina_pro, title=f"{NOMBRE_APP} Pro", icon=":material/workspace_premium:"),
        "importar": P(pagina_importar, title="Importar CSV", icon=":material/upload_file:"),
        "perfil": P(pagina_perfil, title="Mi perfil", icon=":material/person:"),
    })
    paginas = {
        "": [PAG["inicio"]],
        "Entrenamiento": [PAG[k] for k in ("plan", "entreno", "sesion", "ejercicios", "historial", "progreso")],
        "Agenda": [PAG["calendario"], PAG["logros"]],
        "Comunidad": [PAG["comunidad"], PAG["quedadas"]],
        "Salud": [PAG["salud"], PAG["pro"]],
        "Cuenta": [PAG["perfil"], PAG["importar"]],
    }
    if st.session_state.es_admin:
        paginas["Cuenta"].append(P(pagina_admin, title="Administración", icon=":material/settings:"))
    # expanded=True: el menú muestra todos los apartados, sin «Ver más»
    st.navigation(paginas, expanded=True).run()


try:
    main()
except ConfiguracionIncompleta as e:
    st.error(f"Configuración incompleta. {e}")
except OperationalError:
    st.error("No se pudo conectar con la base de datos. Espera unos segundos y recarga la página. "
             "Si persiste, revisa DATABASE_URL en los secretos.")
