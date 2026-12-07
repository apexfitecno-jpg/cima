"""Pruebas de reglas e importación (no necesitan base de datos ni Streamlit)."""
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cima import importar  # noqa: E402
from cima.reglas import SerieNueva, SesionNueva, errores_serie, errores_sesion, normalizar, numerar_series  # noqa: E402

CAT = {"Press banca": 1, "Sentadilla": 2, "Fondos en paralelas": 7, "Extensión de tríceps": 9}
HOY = date(2026, 12, 7)


def validar(csv: str):
    return importar.validar(importar.leer_csv(csv.encode()), CAT, hoy=HOY)


def test_plantilla_es_valida():
    v = validar(importar.PLANTILLA)
    assert v.problemas == []
    assert v.filas_validas == 3 and len(v.sesiones) == 1
    s = v.sesiones[0]
    assert s.sesion.fecha == date(2026, 12, 1) and s.sesion.hora_inicio == time(18, 0)
    assert [x.kg for x in s.series] == [60.0, 62.5, None]   # kg vacío NO se inventa


def test_nombres_sin_tildes_ni_mayusculas():
    v = validar("fecha,ejercicio,repeticiones\n2026-12-01,  EXTENSION de triceps ,10\n")
    assert v.problemas == [] and v.sesiones[0].series[0].id_ejercicio == 9


def test_ejercicio_parecido_se_sugiere_pero_no_se_aplica():
    v = validar("fecha,ejercicio,repeticiones\n2026-12-01,Pres banca,10\n")
    assert v.filas_validas == 0
    assert "Press banca" in v.problemas[0].solucion and v.problemas[0].fila == 2


def test_errores_identifican_fila_y_explican():
    csv = ("fecha,ejercicio,repeticiones,kg,rpe\n"
           "2026-12-01,Press banca,8,60,7\n"
           "fecha mala,Press banca,8,60,7\n"
           "2026-12-01,Press banca,,60,7\n"
           "2026-12-01,Press banca,8,-5,7\n"
           "2026-12-01,Press banca,8,60,15\n"
           "2027-01-01,Press banca,8,60,7\n")
    v = validar(csv)
    assert v.filas_validas == 1
    assert [p.fila for p in v.problemas] == [3, 4, 5, 6, 7]
    assert all(p.solucion for p in v.problemas)


def test_series_sin_numero_se_numeran_y_duplicadas_se_detectan():
    csv = ("fecha,hora_inicio,ejercicio,serie,repeticiones\n"
           "2026-12-01,18:00,Press banca,,8\n"
           "2026-12-01,18:00,Press banca,,8\n"
           "2026-12-01,18:00,Sentadilla,1,5\n"
           "2026-12-01,18:00,Sentadilla,1,5\n")
    v = validar(csv)
    nums = [(s.id_ejercicio, s.numero_serie) for s in v.sesiones[0].series]
    assert nums == [(1, 1), (1, 2), (2, 1)]
    assert v.filas_validas == 3 and v.problemas[0].fila == 5


def test_agrupa_sesiones_por_fecha_hora_nombre():
    csv = ("fecha,hora_inicio,nombre_sesion,ejercicio,repeticiones\n"
           "2026-12-01,18:00,Pecho,Press banca,8\n"
           "2026-12-01,18:00,pecho,Press banca,8\n"
           "2026-12-01,19:00,Pierna,Sentadilla,5\n")
    assert len(validar(csv).sesiones) == 2


def test_punto_y_coma_y_coma_decimal_estilo_excel_espanol():
    v = validar("fecha;ejercicio;repeticiones;kg\n2026-12-01;Press banca;8;62,5\n")
    assert v.problemas == [] and v.sesiones[0].series[0].kg == 62.5


def test_faltan_columnas():
    v = validar("dia,ejercicio\n2026-12-01,Press banca\n")
    assert v.filas_validas == 0 and "Faltan columnas" in v.problemas[0].problema


def test_reglas_basicas():
    assert normalizar("  Press  BANCA ") == "press banca"
    assert errores_sesion(SesionNueva(date(2030, 1, 1)), hoy=HOY)
    assert errores_serie(SerieNueva(1, 1, 8, kg=-1))
    assert not errores_serie(SerieNueva(1, 1, 8, kg=None, rpe=8))
    s = numerar_series([SerieNueva(1, 0, 8), SerieNueva(2, 0, 5), SerieNueva(1, 0, 8)])
    assert [x.numero_serie for x in s] == [1, 1, 2]
