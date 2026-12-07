import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cima.reglas import calcular_plan, edad_en, errores_evaluacion, montana  # noqa: E402

HOY = date(2026, 12, 7)


def test_montana_altitud_niveles_y_campamento():
    m = montana(4800, set(), HOY)                     # 4800 kg → 480 m
    assert m.altitud == 480 and m.nivel == 1 and m.nombre_nivel == "Valle"
    assert round(m.faltan) == 20 and round(m.progreso, 2) == 0.96
    m = montana(12000, set(), HOY)                    # 1200 m → nivel 3
    assert m.nivel == 3 and m.nombre_nivel == "Ladera"
    assert montana(10 ** 7, set(), HOY).nombre_nivel == "Cima"   # no pasa del último nombre


def test_racha_cuenta_hasta_hoy_o_ayer():
    d = lambda n: HOY - timedelta(days=n)  # noqa: E731
    assert montana(0, {d(0), d(1), d(2), d(4)}, HOY).racha == 3
    assert montana(0, {d(1), d(2)}, HOY).racha == 2       # hoy aún no entrenó: no rompe la racha
    assert montana(0, {d(2), d(3)}, HOY).racha == 0       # ayer no entrenó: racha rota
    assert montana(None, set(), HOY).altitud == 0


def test_plan_mifflin_st_jeor():
    p = calcular_plan(30, "hombre", 80, 180, "moderado", "mantener")
    # BMR = 10·80 + 6,25·180 − 5·30 + 5 = 1780 ; × 1,55 = 2759
    assert p.calorias == 2759 and p.proteinas_g == 144 and p.grasas_g == 72 and p.carbohidratos_g == 383.8
    q = calcular_plan(30, "mujer", 60, 165, "ligero", "perder grasa")
    # BMR = 600 + 1031,25 − 150 − 161 = 1320,25 ; × 1,375 − 400 = 1415,3
    assert q.calorias == 1415 and q.proteinas_g == 132.0


def test_carbohidratos_nunca_negativos():
    assert calcular_plan(80, "mujer", 300, 120, "sedentario", "perder grasa").carbohidratos_g >= 0


def test_validacion_evaluacion_y_edad():
    assert errores_evaluacion(None, None, None, None, "x", "y") and len(errores_evaluacion(None, None, None, None, "x", "y")) == 6
    assert not errores_evaluacion(30, "mujer", 60, 165, "ligero", "mantener")
    assert edad_en(date(1990, 12, 8), HOY) == 35 and edad_en(date(1990, 12, 7), HOY) == 36 and edad_en(None) is None
