"""CIMA · App web para medir tus entrenos. Archivo de entrada para Streamlit."""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from cima import archivos, auth, consultas, importar  # noqa: E402
from cima.config import ConfiguracionIncompleta  # noqa: E402
from cima.reglas import SerieNueva, SesionNueva, errores_serie, errores_sesion, numerar_series, vacio  # noqa: E402

st.set_page_config(page_title="CIMA", page_icon="⛰️", layout="centered")

NIVELES = ["principiante", "intermedio", "avanzado"]


def uid() -> str:
    return auth.usuario_actual()


# =============================================================== acceso
def pantalla_login():
    st.title("⛰️ CIMA")
    st.caption("Mide tus entrenos y mejora hasta llegar a la cima.")
    with st.form("login"):
        email = st.text_input("Email", autocomplete="email")
        pw = st.text_input("Contraseña", type="password", autocomplete="current-password")
        if st.form_submit_button("Entrar", type="primary", use_container_width=True):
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
    with st.form("perfil_nuevo"):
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
                     hide_index=True, use_container_width=True,
                     column_config={"fecha": "Fecha", "nombre_objetivo": "Sesión", "series": "Series",
                                    "volumen_kg": st.column_config.NumberColumn("Volumen (kg)", format="%.0f"),
                                    "records": "Récords"})
    else:
        st.info("Aún no tienes sesiones este mes. Empieza en **Registrar sesión** o **Importar CSV**.")


def _plantilla_series(cat: pd.DataFrame) -> pd.DataFrame:
    """Precarga: los ejercicios de tu última sesión (con kg y reps), si existe."""
    vacia = pd.DataFrame({"ejercicio": pd.Series(dtype=str), "repeticiones": pd.Series(dtype="Int64"),
                          "kg": pd.Series(dtype=float), "rpe": pd.Series(dtype=float)})
    if not st.session_state.get("repetir"):
        return vacia
    h = consultas.historial(uid())
    if not len(h):
        return vacia
    s = consultas.series_de_sesion(uid(), int(h.iloc[0]["id_sesion"]))
    return s[["ejercicio", "repeticiones", "kg", "rpe"]] if len(s) else vacia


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
    tabla = st.data_editor(
        _plantilla_series(cat), num_rows="dynamic", use_container_width=True, hide_index=True,
        key=f"series_{st.session_state.get('repetir', False)}",
        column_config={
            "ejercicio": st.column_config.SelectboxColumn("Ejercicio", options=nombres, required=True, width="medium"),
            "repeticiones": st.column_config.NumberColumn("Reps", min_value=0, max_value=1000, step=1, required=True),
            "kg": st.column_config.NumberColumn("Kg", min_value=0.0, max_value=1000.0, step=0.5),
            "rpe": st.column_config.NumberColumn("RPE", min_value=1.0, max_value=10.0, step=0.5),
        })

    if st.button("Guardar sesión", type="primary", use_container_width=True):
        sesion = SesionNueva(fecha, hora, duracion, nombre.strip() or None, notas.strip() or None)
        errores = [f"Sesión: {e}" for e in errores_sesion(sesion)]
        series = []
        filas = tabla.dropna(how="all")
        if filas.empty:
            errores.append("Añade al menos una serie.")
        for i, r in enumerate(filas.itertuples(index=False), 1):
            if vacio(r.ejercicio) or vacio(r.repeticiones):
                errores.append(f"Fila {i}: faltan el ejercicio o las repeticiones.")
                continue
            s = SerieNueva(int(ids[r.ejercicio]), 1, int(r.repeticiones),
                           None if vacio(r.kg) else float(r.kg), None if vacio(r.rpe) else float(r.rpe))
            errores += [f"Fila {i}: {e}" for e in errores_serie(s)]
            series.append(s)
        if errores:
            for e in errores:
                st.error(e)
            return
        try:
            consultas.crear_sesion(uid(), sesion, numerar_series(series))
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
            st.dataframe(s, hide_index=True, use_container_width=True, column_config={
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
    st.dataframe(p, hide_index=True, use_container_width=True, column_config={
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
    st.dataframe(df.head(50), hide_index=True, use_container_width=True)
    if v.problemas:
        st.warning("Estas filas **no** se importarán. Corrígelas en el archivo y vuelve a subirlo "
                   "(lo ya importado no se duplicará).")
        st.dataframe(pd.DataFrame([p.__dict__ for p in v.problemas]), hide_index=True, use_container_width=True,
                     column_config={"fila": "Fila", "problema": "Problema", "solucion": "Cómo resolverlo"})
    if not v.sesiones:
        return
    if st.button(f"Importar {v.filas_validas} series en {len(v.sesiones)} sesiones", type="primary"):
        barra = st.progress(0.0, "Importando…")
        r = consultas.importar_sesiones(uid(), v.sesiones, lambda i, n: barra.progress(i / n, f"Sesión {i} de {n}"))
        barra.empty()
        st.success(f"✅ Sesiones nuevas: {r.sesiones_nuevas} · ya existentes: {r.sesiones_existentes}  \n"
                   f"Series nuevas: {r.series_nuevas} · ya existentes (omitidas): {r.series_existentes}")


def pagina_perfil():
    st.title("Mi perfil")
    p = st.session_state.perfil
    if url := archivos.url_temporal(p.get("foto")):
        st.image(url, width=120)
    with st.form("perfil"):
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
        with st.form("pw"):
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
        if st.button("Cerrar sesión", use_container_width=True):
            auth.cerrar_sesion()
            st.rerun()

    st.navigation([
        st.Page(pagina_inicio, title="Inicio", icon="🏠", default=True),
        st.Page(pagina_registrar, title="Registrar sesión", icon="➕"),
        st.Page(pagina_historial, title="Historial", icon="📅"),
        st.Page(pagina_progreso, title="Progreso", icon="📈"),
        st.Page(pagina_importar, title="Importar CSV", icon="📥"),
        st.Page(pagina_perfil, title="Mi perfil", icon="👤"),
    ]).run()


try:
    main()
except ConfiguracionIncompleta as e:
    st.error(f"⚙️ Configuración incompleta. {e}")
except OperationalError:
    st.error("No se pudo conectar con la base de datos. Espera unos segundos y recarga la página. "
             "Si persiste, revisa DATABASE_URL en los secretos.")
