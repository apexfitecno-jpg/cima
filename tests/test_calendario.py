import sys
from datetime import date, time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cima import vista_calendario as vc  # noqa: E402
from cima.reglas import EventoNuevo, ObjetivoNuevo, errores_evento, errores_objetivo, estado_objetivo  # noqa: E402
from cima.tablas import a_tabla  # noqa: E402

HOY = date(2026, 12, 7)


def test_cuadricula_diciembre_2026_empieza_lunes():
    desde, hasta = vc.limites_cuadricula(2026, 12)
    assert desde == date(2026, 11, 30) and hasta == date(2027, 1, 3)   # semanas completas L-D
    html = vc.html_mes(2026, 12, {date(2026, 12, 7): ["sesion", "<script>"]}, hoy=HOY)
    assert html.count("<tr>") == 6 and 'class="hoy"' in html
    assert "<script>" not in html and "&lt;script&gt;" in html            # texto escapado
    assert 'title="Entreno hecho"' in html                                 # punto de color con su texto


def test_cambio_de_mes_cruza_anios():
    assert vc.mes_siguiente(2026, 12, 1) == (2027, 1)
    assert vc.mes_siguiente(2026, 1, -1) == (2025, 12)


def test_reglas_evento_y_objetivo():
    assert errores_evento(EventoNuevo("  ", "entreno", HOY))
    assert errores_evento(EventoNuevo("x", "fiesta", HOY))
    assert not errores_evento(EventoNuevo("Pierna", "entreno", HOY, time(18, 0)))
    assert errores_objetivo(ObjetivoNuevo(""))
    assert errores_objetivo(ObjetivoNuevo("Banca 100", progreso=120))
    assert not errores_objetivo(ObjetivoNuevo("Banca 100"))     # todo lo demás puede quedar sin saber


def test_estado_objetivo():
    assert estado_objetivo(None, None, HOY) == "Sin fecha límite"
    assert estado_objetivo(date(2026, 12, 1), 50, HOY).startswith("Venció")
    assert estado_objetivo(HOY, None, HOY) == "Vence hoy"
    assert estado_objetivo(date(2026, 12, 17), 10, HOY) == "Quedan 10 días"
    assert estado_objetivo(date(2026, 12, 1), 100, HOY) == "Conseguido"


def test_tabla_vacios_son_none_y_decimales_numeros():
    df = a_tabla([{"nombre": "Pecho", "hora": time(18), "kg": Decimal("62.5"), "fecha": HOY},
                  {"nombre": None, "hora": None, "kg": None, "fecha": None}])
    fila = list(df.itertuples())[1]
    assert fila.nombre is None and fila.hora is None and fila.fecha is None
    assert (fila.nombre or "Sesión") == "Sesión"
    assert df["kg"].dtype.kind == "f" and df["kg"].iloc[0] == 62.5
