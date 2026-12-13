"""Pruebas de los planes de entrenamiento y de la evaluación (lógica pura, sin base de datos)."""
import re
from datetime import date
from pathlib import Path

import pytest

from cima import planes as P

RAIZ = Path(__file__).resolve().parents[1]


def _catalogo() -> set[str]:
    sql = (RAIZ / "db/seed/catalogo_ejercicios.sql").read_text(encoding="utf-8")
    return set(re.findall(r"\('([^']+)'\s*,", sql))


def test_todos_los_ejercicios_existen_en_el_catalogo():
    faltan = P.nombres_ejercicios() - _catalogo()
    assert not faltan, f"Ejercicios del plan que no están en el catálogo: {faltan}"


def test_la_migracion_anade_los_mismos_ejercicios_que_el_catalogo():
    mig = (RAIZ / "db/migrations/011_plan_entreno.sql").read_text(encoding="utf-8")
    nuevos = set(re.findall(r"^\s+\('([^']+)',", mig, re.M))
    assert nuevos and nuevos <= _catalogo()


@pytest.mark.parametrize("obj", P.OBJETIVOS.values(), ids=lambda o: o.codigo)
def test_cada_objetivo_esta_completo(obj):
    assert len(obj.sesiones) == 3
    assert obj.parametros and obj.progresion and obj.ajustes
    assert [t for t in obj.tests if t.mejor != "info"], "hace falta al menos un test que mida progreso"
    assert all(r in P.REFERENCIAS for r in obj.referencias)
    cubiertas = {s for f in obj.fases for s in range(f.semanas[0], f.semanas[1] + 1)}
    assert cubiertas == set(range(1, 9)), "las fases deben cubrir las 8 semanas sin huecos"
    assert obj.fases[-1].descarga, "el mesociclo termina con una descarga"


@pytest.mark.parametrize("obj", P.OBJETIVOS.values(), ids=lambda o: o.codigo)
def test_todas_las_prescripciones_son_validas(obj):
    for semana in range(1, 9):
        for s in obj.sesiones:
            for p in P.prescripcion(obj, s, semana):
                assert p.series >= 1
                assert 0 <= p.rir <= 5
                assert p.descanso_s >= 20
                assert p.ejercicio.reps[0] <= p.reps_plan <= p.ejercicio.reps[1]


def test_hipertrofia_al_menos_10_series_semanales_por_grupo_principal():
    # Schoenfeld et al. (2017): ≥10 series por músculo y semana
    for semana in range(1, 8):
        v = P.series_semanales_por_grupo(P.HIPERTROFIA, semana, 3)
        for g in ("Pecho", "Espalda", "Pierna", "Hombro"):
            assert v[g] >= 10, (semana, g, v[g])
            assert v[g] <= 20 or g == "Pierna", (semana, g, v[g])   # la pierna agrupa cuádriceps, glúteo e isquios


def test_hipertrofia_cada_grupo_dos_veces_por_semana():
    # Schoenfeld, Ogborn y Krieger (2016): al menos 2 veces por semana
    for g in ("Pecho", "Espalda", "Pierna", "Hombro", "Brazo"):
        sesiones = sum(any(e.grupo == g for e in s.ejercicios) for s in P.HIPERTROFIA.sesiones)
        assert sesiones >= 2, g


def test_hipertrofia_rir_y_descansos():
    for semana in range(1, 8):
        for s in P.HIPERTROFIA.sesiones:
            for p in P.prescripcion(P.HIPERTROFIA, s, semana):
                assert 1 <= p.rir <= 3          # cerca del fallo sin ir siempre al fallo
                if p.ejercicio.tipo == "principal":
                    assert p.descanso_s >= 120   # básicos: 2–3 min
                else:
                    assert p.descanso_s >= 60    # > 60 s (Singer et al., 2024)


def test_resistencia_muchas_repeticiones_y_descansos_cortos():
    # ACSM 2009: >15 reps con descansos < 90 s; Hackett: ≥15 reps mejor que 7–13
    for s in P.RESISTENCIA.sesiones:
        for e in s.ejercicios:
            if e.unidad == "reps":
                assert e.reps[1] >= 15, e.nombre
            for semana in range(1, 9):
                assert all(p.descanso_s < 90 for p in P.prescripcion(P.RESISTENCIA, s, semana))


def test_resistencia_progresa_subiendo_repeticiones_y_bajando_descanso():
    s = P.RESISTENCIA.sesiones[0]
    sem1, sem5 = P.prescripcion(P.RESISTENCIA, s, 1), P.prescripcion(P.RESISTENCIA, s, 5)
    assert sum(p.reps_plan for p in sem5) > sum(p.reps_plan for p in sem1)
    assert sum(p.descanso_s for p in sem5) < sum(p.descanso_s for p in sem1)


def test_explosividad_volumen_bajo_y_lejos_del_fallo():
    # ACSM 2026: series × repeticiones < 24 en potencia; Potach y Chu: ≤ 80–100 contactos/sesión
    for semana in range(1, 9):
        for s in P.EXPLOSIVIDAD.sesiones:
            assert P.contactos_pliometricos(P.EXPLOSIVIDAD, s, semana) <= 80
            for p in P.prescripcion(P.EXPLOSIVIDAD, s, semana):
                if p.ejercicio.tipo in ("potencia", "pliometria"):
                    assert p.rir >= 4
                    assert p.descanso_s >= 120
                    if p.ejercicio.unidad == "reps":
                        assert p.series * p.reps_plan < 24, (semana, p.ejercicio.nombre)
                if p.ejercicio.tipo == "fuerza":
                    assert p.ejercicio.reps[1] <= 6 and p.descanso_s >= 150


def test_explosividad_la_potencia_va_al_principio():
    for s in P.EXPLOSIVIDAD.sesiones:
        assert s.ejercicios[0].tipo == "pliometria"


def test_la_descarga_reduce_series_a_la_mitad():
    for obj in P.OBJETIVOS.values():
        for s in obj.sesiones:
            normal = sum(p.series for p in P.prescripcion(obj, s, 3))
            descarga = sum(p.series for p in P.prescripcion(obj, s, 8))
            assert descarga <= normal * 0.6 + len(s.ejercicios)


def test_semana_del_plan():
    ini = date(2026, 12, 14)
    assert P.semana_del_plan(ini, date(2026, 12, 10)) == 1
    assert P.semana_del_plan(ini, ini) == 1
    assert P.semana_del_plan(ini, date(2026, 12, 21)) == 2
    assert P.semana_del_plan(ini, date(2027, 6, 1)) == 8


def test_fases_con_otra_duracion():
    assert P.fase_de_semana(P.HIPERTROFIA, 12, semanas=12).descarga
    assert not P.fase_de_semana(P.HIPERTROFIA, 1, semanas=12).descarga


def test_calendario_rota_las_sesiones():
    lun = date(2026, 12, 14)
    tres = P.calendario_sesiones([0, 2, 4], lun, lun, 2)
    assert [k for _, k in tres] == [0, 1, 2, 0, 1, 2]
    assert [d.weekday() for d, _ in tres] == [0, 2, 4, 0, 2, 4]
    # Con 2 días por semana las sesiones siguen rotando entre semanas: A-B, C-A, B-C
    dos = P.calendario_sesiones([1, 3], lun, lun, 3)
    assert [k for _, k in dos] == [0, 1, 2, 0, 1, 2]
    # Programar desde la semana siguiente continúa la rotación, no vuelve a la A
    sig = P.calendario_sesiones([1, 3], lun, date(2026, 12, 21), 1)
    assert [k for _, k in sig] == [2, 0]


def test_rir_y_rpe():
    assert P.rir_a_rpe(0) == 10 and P.rir_a_rpe(2) == 8 and P.rir_a_rpe(12) == 1
    assert P.rpe_a_rir(8) == 2 and P.rpe_a_rir(None) is None


def test_e1rm():
    assert P.e1rm(100, 5, 2) == pytest.approx(123.3, abs=0.1)
    assert P.e1rm(100, 1, 0) == pytest.approx(103.3, abs=0.1)
    assert P.e1rm(80, 15, 0) is None        # demasiadas repeticiones: no es fiable
    assert P.e1rm(None, 5) is None


# --------------------------------------------------------------------------- evaluación
def _ev(fecha, tests=None, **kw):
    base = {"mejora": 3, "comodidad": 4, "fatiga": 2, "recuperacion": 4}
    base.update(kw)
    return {"fecha": fecha, "tests": tests or {}, **base}


def test_primera_evaluacion_es_el_punto_de_partida():
    r = P.recomendar(P.HIPERTROFIA, [_ev(date(2026, 1, 1), {"perimetro_brazo": 35})], None, 1)
    assert r.decision == "mantener" and "punto de partida" in r.motivos[0]
    assert len(r.respuestas) == 4


def test_mejora_real_mantener():
    evs = [_ev(date(2026, 1, 1), {"perimetro_brazo": 35, "e1rm_sentadilla": 100}),
           _ev(date(2026, 1, 29), {"perimetro_brazo": 36, "e1rm_sentadilla": 106})]
    r = P.recomendar(P.HIPERTROFIA, evs, 0.9, 5)
    assert r.decision == "mantener"
    assert {c.test.codigo: c.estado for c in r.cambios} == {"perimetro_brazo": "mejora", "e1rm_sentadilla": "mejora"}


def test_cambio_menor_que_el_error_de_medida_es_estable():
    evs = [_ev(date(2026, 1, 1), {"salto_vertical": 40}), _ev(date(2026, 1, 15), {"salto_vertical": 40.8})]
    (c,) = P.cambios_en_tests(P.EXPLOSIVIDAD, evs)
    assert c.estado == "estable"        # +2 % < umbral 3 %


def test_en_el_sprint_menos_es_mejor():
    evs = [_ev(date(2026, 1, 1), {"sprint_20m": 3.20}), _ev(date(2026, 1, 15), {"sprint_20m": 3.08})]
    (c,) = P.cambios_en_tests(P.EXPLOSIVIDAD, evs)
    assert c.estado == "mejora" and c.pct > 0


def test_los_tests_informativos_no_cuentan():
    evs = [_ev(date(2026, 1, 1), {"peso": 70}), _ev(date(2026, 1, 15), {"peso": 75})]
    assert P.cambios_en_tests(P.HIPERTROFIA, evs) == []


def test_poca_adherencia_no_permite_juzgar_el_metodo():
    evs = [_ev(date(2026, 1, 1), {"flexiones_max": 20}), _ev(date(2026, 1, 15), {"flexiones_max": 20})]
    r = P.recomendar(P.RESISTENCIA, evs, 0.5, 4)
    assert r.decision == "mantener" and "50" in r.motivos[0]


def test_fatiga_alta_pide_descarga():
    evs = [_ev(date(2026, 1, 1), {"flexiones_max": 25}),
           _ev(date(2026, 1, 29), {"flexiones_max": 22}, fatiga=5, recuperacion=2)]
    assert P.recomendar(P.RESISTENCIA, evs, 0.9, 5).decision == "descargar"


def test_estancamiento_pide_ajustar_con_ajustes_del_objetivo():
    evs = [_ev(date(2026, 1, 1), {"perimetro_brazo": 35}), _ev(date(2026, 1, 29), {"perimetro_brazo": 35.1})]
    r = P.recomendar(P.HIPERTROFIA, evs, 0.9, 5)
    assert r.decision == "ajustar" and r.acciones == list(P.HIPERTROFIA.ajustes)


def test_incomodo_y_sin_progreso_pide_cambiar():
    evs = [_ev(date(2026, 1, 1), {"salto_vertical": 40}),
           _ev(date(2026, 1, 29), {"salto_vertical": 40}, comodidad=1)]
    assert P.recomendar(P.EXPLOSIVIDAD, evs, 0.9, 5).decision == "cambiar"


def test_incomodo_pero_mejorando_solo_ajusta_ejercicios():
    evs = [_ev(date(2026, 1, 1), {"salto_vertical": 40}),
           _ev(date(2026, 1, 29), {"salto_vertical": 43}, comodidad=2)]
    assert P.recomendar(P.EXPLOSIVIDAD, evs, 0.9, 5).decision == "ajustar"


def test_demasiado_pronto_para_juzgar():
    evs = [_ev(date(2026, 1, 1), {"perimetro_brazo": 35}), _ev(date(2026, 1, 15), {"perimetro_brazo": 35})]
    r = P.recomendar(P.HIPERTROFIA, evs, 0.9, 3)
    assert r.decision == "mantener" and "pronto" in r.motivos[0]


def test_errores_evaluacion():
    assert P.errores_evaluacion_plan({}, None, None, None, None)
    assert P.errores_evaluacion_plan({"x": 5}, None, 6, None, None)
    assert not P.errores_evaluacion_plan({"x": 5}, 3, 4, 2, 4)
