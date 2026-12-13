"""Ilustraciones animadas de los ejercicios (SVG propio, sin imágenes de terceros).

Cada patrón de movimiento se define con dos posturas (inicio y final) mediante ángulos de los
segmentos del cuerpo. La animación interpola los ángulos (no las posiciones), así los brazos y
las piernas conservan su longitud durante todo el movimiento.

Ángulos en grados medidos desde la vertical hacia arriba, en sentido horario (vista lateral,
la persona mira a la derecha): 0 = hacia arriba, 90 = hacia delante, 180 = hacia abajo, -90 = hacia atrás.
"""
from __future__ import annotations

import base64
import math
from dataclasses import dataclass

# Longitudes de los segmentos (unidades del dibujo; viewBox 240 × 200)
SHIN, THIGH, TORSO, NECK, HEAD_R, UPPER, FORE, FOOT = 36, 38, 46, 7, 10, 27, 25, 12
SUELO = 184

COLOR_CUERPO = "#22314A"
COLOR_LEJOS = "#A7B1C2"
COLOR_MATERIAL = "#1F4FFF"
COLOR_MUEBLE = "#C9D1DD"
FONDO = "#F3F5F9"


def _dir(ang: float) -> tuple[float, float]:
    r = math.radians(ang)
    return math.sin(r), -math.cos(r)


def _mas(p, ang, largo):
    dx, dy = _dir(ang)
    return (p[0] + dx * largo, p[1] + dy * largo)


@dataclass(frozen=True)
class Postura:
    tobillo: tuple[float, float] = (120, SUELO - 4)
    tibia: float = 0          # tobillo → rodilla
    muslo: float = 0          # rodilla → cadera
    tronco: float = 0         # cadera → hombro
    brazo: float = 180        # hombro → codo
    antebrazo: float = 180    # codo → mano
    pie: float = 90           # tobillo → punta del pie
    cabeza: float | None = None   # dirección del cuello (por defecto, la del tronco)
    # Pierna y brazo del otro lado (se dibujan más claros). None = igual que los de delante.
    muslo2: float | None = None   # cadera → rodilla
    tibia2: float | None = None   # rodilla → tobillo
    pie2: float | None = None
    brazo2: float | None = None
    antebrazo2: float | None = None

    def puntos(self) -> dict:
        p = {"tobillo": self.tobillo}
        p["rodilla"] = _mas(p["tobillo"], self.tibia, SHIN)
        p["cadera"] = _mas(p["rodilla"], self.muslo, THIGH)
        p["hombro"] = _mas(p["cadera"], self.tronco, TORSO)
        p["cuello"] = _mas(p["hombro"], self.cabeza if self.cabeza is not None else self.tronco, NECK)
        p["cabeza"] = _mas(p["hombro"], self.cabeza if self.cabeza is not None else self.tronco, NECK + HEAD_R)
        p["codo"] = _mas(p["hombro"], self.brazo, UPPER)
        p["mano"] = _mas(p["codo"], self.antebrazo, FORE)
        p["punta"] = _mas(p["tobillo"], self.pie, FOOT)
        if self.muslo2 is not None:
            p["rodilla2"] = _mas(p["cadera"], self.muslo2, THIGH)
            p["tobillo2"] = _mas(p["rodilla2"], self.tibia2 if self.tibia2 is not None else 180, SHIN)
            p["punta2"] = _mas(p["tobillo2"], self.pie2 if self.pie2 is not None else 90, FOOT)
        if self.brazo2 is not None:
            p["codo2"] = _mas(p["hombro"], self.brazo2, UPPER)
            p["mano2"] = _mas(p["codo2"], self.antebrazo2 if self.antebrazo2 is not None else self.brazo2, FORE)
        return p


def _interp(a: Postura, b: Postura, t: float) -> Postura:
    def mix(x, y):
        if x is None or y is None:
            return x if y is None else y
        return x + (y - x) * t
    campos = {}
    for f in a.__dataclass_fields__:
        va, vb = getattr(a, f), getattr(b, f)
        if f == "tobillo":
            campos[f] = (va[0] + (vb[0] - va[0]) * t, va[1] + (vb[1] - va[1]) * t)
        else:
            campos[f] = mix(va, vb)
    return Postura(**campos)


@dataclass(frozen=True)
class Material:
    """Material que acompaña al cuerpo.
    tipo: barra | mancuerna | kettlebell | balon | cable | disco
    en: punto del cuerpo al que va unido (mano, hombro, cadera…)."""
    tipo: str
    en: str = "mano"
    dx: float = 0
    dy: float = 0
    anclaje: tuple[float, float] | None = None   # para el cable: punto fijo de la polea


@dataclass(frozen=True)
class Patron:
    inicio: Postura
    fin: Postura
    material: tuple[Material, ...] = ()
    muebles: tuple[tuple, ...] = ()       # ("banco", x, y, ancho, alto) | ("barra_fija", x1, x2, y) | ("cajon", …)
    duracion: float = 2.6
    pausa_arriba: bool = False            # el movimiento se mantiene un instante en la postura final
    nota: str = ""


def _ang(a, b) -> float:
    """Ángulo (convención del módulo) del vector a → b."""
    return math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))


def pierna(cadera, tobillo, rodilla_delante: bool = True) -> dict:
    """Ángulos de tibia y muslo para que la pierna una cadera y tobillo dados (cinemática inversa)."""
    d = min(math.dist(cadera, tobillo), SHIN + THIGH - 0.01)
    # ángulo en el tobillo entre la línea tobillo→cadera y la tibia (ley del coseno)
    a = math.degrees(math.acos((SHIN ** 2 + d ** 2 - THIGH ** 2) / (2 * SHIN * d)))
    base = _ang(tobillo, cadera)
    tibia = base + (a if rodilla_delante else -a)
    rodilla = _mas(tobillo, tibia, SHIN)
    return {"tobillo": tobillo, "tibia": tibia, "muslo": _ang(rodilla, cadera)}


# --------------------------------------------------------------------------- dibujo
def _linea(p1, p2, color, ancho):
    return (f'<line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" '
            f'stroke="{color}" stroke-width="{ancho}" stroke-linecap="round"/>')


def _material(m: Material, p: dict) -> str:
    x, y = p.get(m.en, p["mano"])
    x, y = x + m.dx, y + m.dy
    c = COLOR_MATERIAL
    if m.tipo == "barra":
        return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="none" stroke="{c}" stroke-width="5"/>'
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{c}"/>')
    if m.tipo == "disco":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="none" stroke="{c}" stroke-width="4"/>'
    if m.tipo == "mancuerna":
        return (f'<rect x="{x - 9:.1f}" y="{y - 4:.1f}" width="18" height="8" rx="3" fill="{c}"/>'
                f'<rect x="{x - 11:.1f}" y="{y - 6:.1f}" width="5" height="12" rx="2" fill="{c}"/>'
                f'<rect x="{x + 6:.1f}" y="{y - 6:.1f}" width="5" height="12" rx="2" fill="{c}"/>')
    if m.tipo == "kettlebell":
        return (f'<circle cx="{x:.1f}" cy="{y + 11:.1f}" r="9" fill="{c}"/>'
                f'<path d="M{x - 6:.1f},{y + 5:.1f} Q{x:.1f},{y - 6:.1f} {x + 6:.1f},{y + 5:.1f}" '
                f'fill="none" stroke="{c}" stroke-width="3"/>')
    if m.tipo == "balon":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="{c}" opacity="0.9"/>'
    if m.tipo == "cable":
        ax, ay = m.anclaje or (x, 20)
        return (f'<line x1="{ax}" y1="{ay}" x2="{x:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="2" '
                f'stroke-dasharray="4 3"/><circle cx="{ax}" cy="{ay}" r="5" fill="{COLOR_MUEBLE}"/>'
                f'<rect x="{x - 6:.1f}" y="{y - 2:.1f}" width="12" height="4" rx="2" fill="{c}"/>')
    return ""


def _mueble(m: tuple) -> str:
    tipo = m[0]
    if tipo in ("banco", "cajon", "asiento"):
        _, x, y, w, h = m
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{COLOR_MUEBLE}"/>'
    if tipo == "barra_fija":
        _, x1, x2, y = m
        return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{COLOR_MUEBLE}" stroke-width="5" '
                f'stroke-linecap="round"/>')
    if tipo == "paralelas":
        _, x1, x2, y = m
        return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{COLOR_MUEBLE}" stroke-width="6" '
                f'stroke-linecap="round"/><line x1="{(x1 + x2) / 2}" y1="{y}" x2="{(x1 + x2) / 2}" y2="{SUELO}" '
                f'stroke="{COLOR_MUEBLE}" stroke-width="4"/>')
    if tipo == "bici":
        _, cx, cy = m       # centro de los pedales
        c = COLOR_MUEBLE
        return (f'<circle cx="{cx - 58}" cy="{cy + 14}" r="20" fill="none" stroke="{c}" stroke-width="4"/>'
                f'<circle cx="{cx + 52}" cy="{cy + 14}" r="20" fill="none" stroke="{c}" stroke-width="4"/>'
                f'<path d="M{cx - 58},{cy + 14} L{cx - 25},{cy - 48} L{cx},{cy} L{cx - 58},{cy + 14} '
                f'M{cx},{cy} L{cx + 22},{cy - 62} L{cx + 52},{cy + 14} M{cx - 34},{cy - 50} L{cx - 16},{cy - 50}" '
                f'fill="none" stroke="{c}" stroke-width="4" stroke-linejoin="round"/>'
                f'<circle cx="{cx}" cy="{cy}" r="12" fill="none" stroke="{c}" stroke-width="2"/>')
    if tipo == "rampa":
        _, x1, y1, x2, y2 = m
        return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{COLOR_MUEBLE}" stroke-width="9" '
                f'stroke-linecap="round"/>')
    return ""


def _cuerpo(p: dict, pose: Postura) -> str:
    s = []
    lejos, cerca = COLOR_LEJOS, COLOR_CUERPO
    if "rodilla2" in p:
        s += [_linea(p["cadera"], p["rodilla2"], lejos, 9), _linea(p["rodilla2"], p["tobillo2"], lejos, 8),
              _linea(p["tobillo2"], p["punta2"], lejos, 6)]
    if "codo2" in p:
        s += [_linea(p["hombro"], p["codo2"], lejos, 7), _linea(p["codo2"], p["mano2"], lejos, 6)]
    s += [_linea(p["tobillo"], p["punta"], cerca, 6), _linea(p["tobillo"], p["rodilla"], cerca, 8),
          _linea(p["rodilla"], p["cadera"], cerca, 10), _linea(p["cadera"], p["hombro"], cerca, 13),
          _linea(p["hombro"], p["cuello"], cerca, 6),
          f'<circle cx="{p["cabeza"][0]:.1f}" cy="{p["cabeza"][1]:.1f}" r="{HEAD_R}" fill="{cerca}"/>',
          _linea(p["hombro"], p["codo"], cerca, 8), _linea(p["codo"], p["mano"], cerca, 7)]
    return "".join(s)


def _fotograma(pat: Patron, t: float) -> str:
    pose = _interp(pat.inicio, pat.fin, t)
    p = pose.puntos()
    detras = [m for m in pat.material if m.tipo == "cable"]
    delante = [m for m in pat.material if m.tipo != "cable"]
    return ("".join(_material(m, p) for m in detras) + _cuerpo(p, pose)
            + "".join(_material(m, p) for m in delante))


def _suave(t: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * t)


def svg_animado(pat: Patron, ancho: int = 240, alto: int = 200, n: int = 14) -> str:
    """SVG con la animación ida y vuelta. Cada fotograma es un grupo que se muestra por turnos
    (animación SMIL de la visibilidad), así funciona dentro de una etiqueta <img>."""
    ts = [_suave(i / (n - 1)) for i in range(n)]
    secuencia = ts + ([1.0] * 3 if pat.pausa_arriba else []) + ts[::-1][1:-1]
    k = len(secuencia)
    dur = pat.duracion * (1.25 if pat.pausa_arriba else 1)
    grupos = []
    for i, t in enumerate(secuencia):
        vals = ";".join("inline" if j == i else "none" for j in range(k))
        grupos.append(f'<g display="{"inline" if i == 0 else "none"}">{_fotograma(pat, t)}'
                      f'<animate attributeName="display" values="{vals}" dur="{dur}s" '
                      f'repeatCount="indefinite" calcMode="discrete"/></g>')
    return _svg(pat, "".join(grupos), ancho, alto)


def svg_estatico(pat: Patron, t: float, ancho: int = 240, alto: int = 200) -> str:
    return _svg(pat, _fotograma(pat, t), ancho, alto)


ARRIBA = 30   # margen extra por encima (saltos y brazos estirados)


def _svg(pat: Patron, contenido: str, ancho: int, alto: int) -> str:
    alto_total = alto + ARRIBA
    fondo = (f'<rect x="0" y="{-ARRIBA}" width="{ancho}" height="{alto_total}" rx="14" fill="{FONDO}"/>'
             f'<line x1="14" y1="{SUELO}" x2="{ancho - 14}" y2="{SUELO}" stroke="{COLOR_MUEBLE}" stroke-width="3" '
             f'stroke-linecap="round"/>' + "".join(_mueble(m) for m in pat.muebles))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {-ARRIBA} {ancho} {alto_total}" '
            f'width="{ancho}" height="{alto_total}">{fondo}{contenido}</svg>')


def como_img(svg: str, ancho_css: str = "100%", alt: str = "") -> str:
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<img src="data:image/svg+xml;base64,{b64}" alt="{alt}" '
            f'style="width:{ancho_css};max-width:420px;height:auto;display:block;margin:auto"/>')


# --------------------------------------------------------------------------- patrones
P = Postura
DE_PIE = P()
_BRAZOS_HOMBRO = dict(brazo=200, antebrazo=10)            # manos junto a los hombros (barra en la espalda)
_BARRA_ESPALDA = Material("barra", "hombro", -4, -2)

PATRONES: dict[str, Patron] = {
    "sentadilla": Patron(
        P(**_BRAZOS_HOMBRO),
        P(tibia=38, muslo=-88, tronco=42, brazo=245, antebrazo=40),
        (_BARRA_ESPALDA,)),
    "sentadilla_goblet": Patron(
        P(brazo=165, antebrazo=10),
        P(tibia=38, muslo=-92, tronco=30, brazo=195, antebrazo=40),
        (Material("kettlebell", "mano", 4, -6),)),
    "sentadilla_salto": Patron(
        P(tibia=30, muslo=-75, tronco=38, brazo=-40, antebrazo=-30),
        P(tobillo=(120, SUELO - 30), pie=150, brazo=20, antebrazo=10)),
    "salto_vertical": Patron(
        P(tibia=30, muslo=-75, tronco=40, brazo=-50, antebrazo=-40),
        P(tobillo=(120, SUELO - 34), pie=150, brazo=10, antebrazo=5)),
    "salto_cajon": Patron(
        P(tobillo=(80, SUELO - 4), tibia=30, muslo=-75, tronco=40, brazo=-50, antebrazo=-40),
        P(tobillo=(150, SUELO - 48), tibia=25, muslo=-55, tronco=25, brazo=60, antebrazo=70),
        muebles=(("cajon", 128, SUELO - 44, 64, 44),)),
    "salto_horizontal": Patron(
        P(tobillo=(60, SUELO - 4), tibia=30, muslo=-75, tronco=42, brazo=-55, antebrazo=-45),
        P(tobillo=(160, SUELO - 4), tibia=30, muslo=-70, tronco=35, brazo=70, antebrazo=80)),
    "peso_muerto": Patron(
        P(tibia=22, muslo=-65, tronco=62),
        P(),
        (Material("barra", "mano", 2, 2),)),
    "peso_muerto_rumano": Patron(
        P(tibia=4, muslo=-4),
        P(tibia=8, muslo=-30, tronco=78),
        (Material("barra", "mano", 0, 2),)),
    "zancada": Patron(
        P(tobillo=(140, SUELO - 4), muslo2=196, tibia2=196, pie2=110, brazo=180),
        P(tobillo=(140, SUELO - 4), tibia=15, muslo=-75, tronco=0, muslo2=200, tibia2=270, pie2=100),
        (Material("mancuerna", "mano"),)),
    "hip_thrust": Patron(
        P(tobillo=(150, SUELO - 4), tibia=-15, muslo=-120, tronco=-70, cabeza=-75, brazo=160, antebrazo=100),
        P(tobillo=(150, SUELO - 4), tibia=-2, muslo=-95, tronco=-92, cabeza=-75, brazo=170, antebrazo=100),
        (Material("barra", "cadera", 0, -13),), muebles=(("banco", 20, 154, 52, 30),), pausa_arriba=True),
    "press_banca": Patron(
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=150, antebrazo=0),
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=0, antebrazo=0),
        (Material("barra", "mano"),), muebles=(("banco", 40, 142, 110, 12), ("banco", 88, 154, 14, 30))),
    "press_inclinado": Patron(
        P(tobillo=(184, SUELO - 4), tibia=-20, muslo=-75, tronco=-55, cabeza=-55, brazo=170, antebrazo=15),
        P(tobillo=(184, SUELO - 4), tibia=-20, muslo=-75, tronco=-55, cabeza=-55, brazo=30, antebrazo=30),
        (Material("barra", "mano"),), muebles=(("rampa", 80, 160, 52, 108), ("banco", 100, 158, 50, 10))),
    "aperturas": Patron(
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=0, antebrazo=0),
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=95, antebrazo=70),
        (Material("mancuerna", "mano"),), muebles=(("banco", 40, 142, 110, 12), ("banco", 88, 154, 14, 30))),
    "press_militar": Patron(
        P(brazo=150, antebrazo=10),
        P(brazo=5, antebrazo=2),
        (Material("barra", "mano"),)),
    "press_mancuernas": Patron(
        P(tobillo=(150, SUELO - 4), tibia=0, muslo=-90, brazo=160, antebrazo=10),
        P(tobillo=(150, SUELO - 4), tibia=0, muslo=-90, brazo=5, antebrazo=2),
        (Material("mancuerna", "mano"),), muebles=(("asiento", 70, 140, 44, 44),)),
    "remo_barra": Patron(
        P(tibia=12, muslo=-38, tronco=62, brazo=180, antebrazo=180),
        P(tibia=12, muslo=-38, tronco=62, brazo=245, antebrazo=160),
        (Material("barra", "mano"),)),
    "remo_polea": Patron(
        P(tobillo=(186, SUELO - 22), tibia=-80, muslo=-105, tronco=10, brazo=100, antebrazo=95),
        P(tobillo=(186, SUELO - 22), tibia=-80, muslo=-105, tronco=-5, brazo=210, antebrazo=95),
        (Material("cable", "mano", anclaje=(226, 150)),), muebles=(("asiento", 70, 152, 60, 32),)),
    "jalon": Patron(
        P(tobillo=(160, SUELO - 4), tibia=0, muslo=-90, tronco=-6, brazo=15, antebrazo=10),
        P(tobillo=(160, SUELO - 4), tibia=0, muslo=-90, tronco=-12, brazo=200, antebrazo=20),
        (Material("cable", "mano", anclaje=(110, 14)),), muebles=(("asiento", 92, 140, 44, 44),)),
    "dominada": Patron(
        P(tobillo=(120, 152), tibia=-6, muslo=4, brazo=0, antebrazo=0),
        P(tobillo=(120, 110), tibia=-10, muslo=5, brazo=200, antebrazo=10),
        muebles=(("barra_fija", 70, 170, -10),)),
    "curl": Patron(
        P(antebrazo=180),
        P(antebrazo=20),
        (Material("mancuerna", "mano"),)),
    "curl_barra": Patron(
        P(antebrazo=180), P(antebrazo=20), (Material("barra", "mano"),)),
    "curl_predicador": Patron(
        P(tobillo=(150, SUELO - 4), tibia=0, muslo=-90, tronco=15, brazo=140, antebrazo=140),
        P(tobillo=(150, SUELO - 4), tibia=0, muslo=-90, tronco=15, brazo=140, antebrazo=20),
        (Material("barra", "mano"),), muebles=(("asiento", 80, 140, 40, 44), ("rampa", 124, 104, 144, 124))),
    "extension_triceps": Patron(
        P(tronco=8, brazo=172, antebrazo=40),
        P(tronco=8, brazo=172, antebrazo=175),
        (Material("cable", "mano", anclaje=(150, 18)),)),
    "press_frances": Patron(
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=-20, antebrazo=-120),
        P(tobillo=(178, SUELO - 4), tibia=-20, muslo=-70, tronco=-90, cabeza=-90, brazo=-20, antebrazo=-10),
        (Material("barra", "mano"),), muebles=(("banco", 40, 142, 110, 12), ("banco", 88, 154, 14, 30))),
    "elevaciones_laterales": Patron(
        P(brazo=175, antebrazo=175, brazo2=185, antebrazo2=185),
        P(brazo=95, antebrazo=95, brazo2=265, antebrazo2=265),
        (Material("mancuerna", "mano"),), nota="Vista de frente: los brazos suben hacia los lados."),
    "pajaros": Patron(
        P(tibia=10, muslo=-30, tronco=75, brazo=180, antebrazo=180),
        P(tibia=10, muslo=-30, tronco=75, brazo=255, antebrazo=255),
        (Material("mancuerna", "mano"),)),
    "face_pull": Patron(
        P(tronco=-5, brazo=90, antebrazo=90),
        P(tronco=-5, brazo=100, antebrazo=10),
        (Material("cable", "mano", anclaje=(220, 70)),)),
    "encogimientos": Patron(
        P(), P(brazo=180, cabeza=-5), (Material("mancuerna", "mano"),),
        nota="Sube los hombros hacia las orejas y baja despacio."),
    "fondos_paralelas": Patron(
        P(tobillo=(93, 111), tibia=80, muslo=0, tronco=10, brazo=180, antebrazo=180, pie=200),
        P(tobillo=(93, 136), tibia=80, muslo=0, tronco=28, brazo=235, antebrazo=150, pie=200),
        muebles=(("paralelas", 112, 160, 76),)),
    "fondos_banco": Patron(
        P(tobillo=(190, SUELO - 4), tibia=-80, muslo=-90, tronco=-5, brazo=200, antebrazo=180),
        P(tobillo=(190, SUELO - 4), tibia=-75, muslo=-100, tronco=-5, brazo=250, antebrazo=170),
        muebles=(("banco", 40, 124, 56, 60),)),
    "prensa": Patron(
        P(tobillo=(143.6, 125.6), tibia=-70, muslo=195, tronco=-60, cabeza=-60, brazo=150, antebrazo=110, pie=20),
        P(tobillo=(156.7, 102.5), tibia=230, muslo=230, tronco=-60, cabeza=-60, brazo=150, antebrazo=110, pie=20),
        muebles=(("rampa", 104, 160, 50, 128), ("asiento", 90, 156, 40, 28))),
    "extension_cuadriceps": Patron(
        P(tobillo=(138, 172), tibia=0, muslo=-90, tronco=0, brazo=170, antebrazo=120),
        P(tobillo=(174, 136), tibia=-90, muslo=-90, tronco=0, brazo=170, antebrazo=120, pie=0),
        muebles=(("asiento", 70, 140, 50, 44),)),
    "curl_femoral": Patron(
        P(tobillo=(190, 118), tibia=-90, muslo=-90, tronco=-90, cabeza=-80, brazo=-90, antebrazo=-90, pie=180),
        P(tobillo=(148, 83), tibia=170, muslo=-90, tronco=-90, cabeza=-80, brazo=-90, antebrazo=-90, pie=90),
        muebles=(("banco", 30, 124, 140, 10),)),
    "gemelos": Patron(
        P(), P(tobillo=(120, SUELO - 14), pie=150), (Material("mancuerna", "mano"),), pausa_arriba=True),
    "plancha": Patron(
        P(tobillo=(200, SUELO - 6), tibia=-75, muslo=-75, tronco=-76, cabeza=-70, brazo=180, antebrazo=-90, pie=180),
        P(tobillo=(200, SUELO - 6), tibia=-75, muslo=-75, tronco=-74, cabeza=-70, brazo=180, antebrazo=-90, pie=180),
        duracion=3, nota="Postura estática: cuerpo en línea recta de la cabeza a los talones."),
    "flexiones": Patron(
        P(tobillo=(200, SUELO - 6), tibia=-64, muslo=-64, tronco=-64, cabeza=-60, brazo=180, antebrazo=180, pie=180),
        P(tobillo=(200, SUELO - 6), tibia=-80, muslo=-80, tronco=-80, cabeza=-76, brazo=118, antebrazo=241, pie=180)),
    "rueda": Patron(
        P(tobillo=(200, SUELO - 6), tibia=-90, muslo=0, tronco=-55, cabeza=-60, brazo=180, antebrazo=180, pie=180),
        P(tobillo=(200, SUELO - 6), tibia=-90, muslo=-35, tronco=-80, cabeza=-80, brazo=-100, antebrazo=-100, pie=180),
        (Material("disco", "mano"),)),
    "crunch_polea": Patron(
        P(tobillo=(160, SUELO - 4), tibia=-90, muslo=0, tronco=10, cabeza=20, brazo=40, antebrazo=160),
        P(tobillo=(160, SUELO - 4), tibia=-90, muslo=0, tronco=80, cabeza=100, brazo=110, antebrazo=230),
        (Material("cable", "mano", anclaje=(150, 14)),)),
    "elevacion_piernas": Patron(
        P(tobillo=(120, 162), tibia=0, muslo=0, brazo=0, antebrazo=0),
        P(tobillo=(194, 90), tibia=-90, muslo=-90, tronco=0, pie=0, brazo=0, antebrazo=0),
        muebles=(("barra_fija", 70, 170, -10),)),
    "russian_twist": Patron(
        P(tobillo=(170, SUELO - 14), tibia=-40, muslo=-110, tronco=-25, brazo=120, antebrazo=100, pie=120),
        P(tobillo=(170, SUELO - 14), tibia=-40, muslo=-110, tronco=-25, brazo=70, antebrazo=50, pie=120),
        (Material("balon", "mano"),), duracion=1.8),
    "kettlebell_swing": Patron(
        P(tibia=18, muslo=-55, tronco=70, brazo=200, antebrazo=200),
        P(brazo=95, antebrazo=95),
        (Material("kettlebell", "mano", 0, -10),)),
    "cargada": Patron(
        P(tibia=22, muslo=-65, tronco=62),
        P(tibia=15, muslo=-25, tronco=5, brazo=150, antebrazo=10),
        (Material("barra", "mano"),)),
    "lanzamiento": Patron(
        P(tibia=10, muslo=-20, tronco=10, brazo=200, antebrazo=40),
        P(tibia=-5, tronco=15, brazo=80, antebrazo=80),
        (Material("balon", "mano", 6, 0),), duracion=1.8),
    "sprint": Patron(
        P(tobillo=(110, SUELO - 4), tibia=20, muslo=-20, tronco=18, muslo2=50, tibia2=150, brazo=210, antebrazo=120,
          brazo2=140, antebrazo2=60),
        P(tobillo=(150, SUELO - 40), tibia=-60, muslo=60, tronco=18, muslo2=-20, tibia2=200, brazo=140,
          antebrazo=60, brazo2=210, antebrazo2=120),
        duracion=1.0),
    "burpee": Patron(
        P(tobillo=(196, SUELO - 6), tibia=-64, muslo=-64, tronco=-64, cabeza=-60, brazo=180, antebrazo=180, pie=180),
        P(tobillo=(120, SUELO - 30), pie=150, brazo=15, antebrazo=10)),
    "bicicleta": Patron(
        P(**pierna((100, 104), (125, 162)), tronco=40, brazo=118, antebrazo=118),
        P(**pierna((100, 104), (137, 142)), tronco=40, brazo=118, antebrazo=118),
        muebles=(("bici", 125, 150),), duracion=1.2),
    "cinta": Patron(
        P(tobillo=(110, SUELO - 4), tibia=15, muslo=-15, tronco=10, muslo2=30, tibia2=170, brazo=200, antebrazo=120,
          brazo2=160, antebrazo2=70),
        P(tobillo=(140, SUELO - 20), tibia=-40, muslo=30, tronco=10, muslo2=-15, tibia2=195, brazo=160,
          antebrazo=70, brazo2=200, antebrazo2=120),
        muebles=(("rampa", 40, SUELO - 6, 210, SUELO - 6),), duracion=1.1),
    "remo_maquina": Patron(
        P(tobillo=(150, 158), tibia=-30, muslo=-140, tronco=30, brazo=100, antebrazo=95),
        P(tobillo=(150, 158), tibia=-85, muslo=-95, tronco=-20, brazo=215, antebrazo=95),
        (Material("cable", "mano", anclaje=(200, 150)),), muebles=(("rampa", 30, 172, 200, 172),)),
}


def ilustracion(patron: str) -> str:
    """SVG animado del patrón. Si no existe, la postura de pie."""
    pat = PATRONES.get(patron) or Patron(DE_PIE, DE_PIE)
    return svg_animado(pat)

