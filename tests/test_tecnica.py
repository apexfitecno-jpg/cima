"""Fichas de técnica e ilustraciones animadas de los ejercicios."""
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from cima import figuras as F
from cima import planes, tecnica

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO = set(re.findall(r"\('([^']+)'\s*,", (RAIZ / "db/seed/catalogo_ejercicios.sql").read_text(encoding="utf-8")))


def test_todos_los_ejercicios_del_catalogo_tienen_ficha():
    assert CATALOGO - set(tecnica.FICHAS) == set()
    assert set(tecnica.FICHAS) - CATALOGO == set()
    assert planes.nombres_ejercicios() <= set(tecnica.FICHAS)


@pytest.mark.parametrize("nombre", sorted(tecnica.FICHAS))
def test_ficha_completa(nombre):
    f = tecnica.FICHAS[nombre]
    assert f.patron in F.PATRONES
    assert len(f.pasos) >= 2 and f.errores and f.facil and f.musculos


@pytest.mark.parametrize("patron", sorted(F.PATRONES))
def test_ilustracion_es_svg_valido(patron):
    svg = F.ilustracion(patron)
    raiz = ET.fromstring(svg)
    assert raiz.tag.endswith("svg")
    assert "<animate" in svg                       # tiene animación
    assert "<script" not in svg                    # sin código: funciona dentro de una <img>


@pytest.mark.parametrize("patron", sorted(F.PATRONES))
def test_las_extremidades_no_cambian_de_longitud(patron):
    pat = F.PATRONES[patron]
    for t in (0, 0.25, 0.5, 0.75, 1):
        p = F._interp(pat.inicio, pat.fin, t).puntos()
        assert math.dist(p["tobillo"], p["rodilla"]) == pytest.approx(F.SHIN)
        assert math.dist(p["rodilla"], p["cadera"]) == pytest.approx(F.THIGH)
        assert math.dist(p["cadera"], p["hombro"]) == pytest.approx(F.TORSO)
        assert math.dist(p["hombro"], p["codo"]) == pytest.approx(F.UPPER)
        assert math.dist(p["codo"], p["mano"]) == pytest.approx(F.FORE)


def test_pierna_cinematica_inversa():
    ang = F.pierna((100, 104), (125, 162))
    p = F.Postura(**ang).puntos()
    assert math.dist(p["cadera"], (100, 104)) < 0.01


def test_enlace_video_es_una_busqueda():
    assert tecnica.enlace_video("Press banca").startswith("https://www.youtube.com/results?search_query=")
