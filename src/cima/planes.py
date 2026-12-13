"""Objetivos de entrenamiento, planes semanales y evaluación del plan.

Tres objetivos: hipertrofia, resistencia (muscular local) y explosividad (potencia).
Cada uno define:
  - qué se entrena y con qué parámetros (carga, repeticiones, series, RIR, descansos, frecuencia),
  - un plan semanal de 3 sesiones con ejercicios del catálogo,
  - un mesociclo de 8 semanas con fases (cómo cambian series y RIR cada semana),
  - los tests para evaluar si el método funciona y las reglas para decidir qué hacer.

Todo es lógica pura (sin base de datos) para poder probarlo. Las fuentes están en REFERENCIAS.

RIR = repeticiones en reserva: cuántas repeticiones más podrías haber hecho al terminar la serie.
Se guarda en la base como RPE con la escala de Zourdos et al. (2016): RPE = 10 − RIR.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
SEMANAS_MESOCICLO = 8
DIAS_ENTRE_EVALUACIONES = 14


# --------------------------------------------------------------------------- RIR
def rir_a_rpe(rir: float | None) -> float | None:
    """RIR 0 = RPE 10 (fallo), RIR 1 = RPE 9 … (escala de Zourdos et al., 2016)."""
    if rir is None:
        return None
    return float(min(10.0, max(1.0, 10.0 - float(rir))))


def rpe_a_rir(rpe: float | None) -> float | None:
    if rpe is None:
        return None
    return float(max(0.0, 10.0 - float(rpe)))


def e1rm(kg: float | None, reps: int | None, rir: float | None = 0) -> float | None:
    """1RM estimado (Epley) contando las repeticiones que quedaban en reserva.
    Solo es fiable hasta ~12 repeticiones totales; por encima devuelve None."""
    if kg is None or reps is None or kg <= 0 or reps < 1:
        return None
    total = reps + (rir or 0)
    if total > 12:
        return None
    return round(kg * (1 + total / 30), 1)


# --------------------------------------------------------------------------- estructuras
@dataclass(frozen=True)
class Ejercicio:
    nombre: str                 # debe existir en el catálogo (tabla ejercicio)
    series: int
    reps: tuple[int, int]       # rango objetivo (mín, máx)
    tipo: str                   # define RIR y cambios por fase (ver FASES)
    grupo: str                  # grupo muscular principal, para contar series semanales
    descanso_s: int
    nota: str = ""
    unidad: str = "reps"        # "reps", "s" (isométricos) o "m" (sprints)


@dataclass(frozen=True)
class Sesion:
    letra: str
    nombre: str
    enfoque: str
    calentamiento: str
    ejercicios: tuple[Ejercicio, ...]


@dataclass(frozen=True)
class Fase:
    semanas: tuple[int, int]            # rango dentro del mesociclo de 8 semanas
    nombre: str
    explicacion: str
    rir: dict                           # tipo -> RIR objetivo esa semana
    series_delta: dict = field(default_factory=dict)    # tipo -> +/- series
    descanso_delta: dict = field(default_factory=dict)  # tipo -> +/- segundos
    reps: str = "rango"                 # "rango" | "bajo" | "medio" | "alto"
    descarga: bool = False              # series a la mitad


@dataclass(frozen=True)
class Test:
    codigo: str
    nombre: str
    unidad: str
    mejor: str                  # "mas" | "menos" | "info" (solo informativo)
    umbral_pct: float           # cambio mínimo para considerarlo real (≈ error de medida)
    protocolo: str
    auto: bool = False          # se calcula solo con tus series registradas


@dataclass(frozen=True)
class Objetivo:
    codigo: str
    nombre: str
    icono: str
    que_es: str
    para_quien: str
    parametros: tuple[tuple[str, str], ...]
    progresion: tuple[str, ...]
    fases: tuple[Fase, ...]
    sesiones: tuple[Sesion, ...]
    tests: tuple[Test, ...]
    ajustes: tuple[str, ...]            # qué cambiar si se estanca
    referencias: tuple[str, ...]


# --------------------------------------------------------------------------- referencias
REFERENCIAS = {
    "schoenfeld_volumen": ("Schoenfeld, Ogborn y Krieger (2017). Relación dosis-respuesta entre el volumen "
                           "semanal y la hipertrofia. Journal of Sports Sciences.",
                           "https://doi.org/10.1080/02640414.2016.1210197"),
    "schoenfeld_frecuencia": ("Schoenfeld, Ogborn y Krieger (2016). Frecuencia de entrenamiento e hipertrofia: "
                              "revisión sistemática y metaanálisis. Sports Medicine.",
                              "https://pubmed.ncbi.nlm.nih.gov/27102172/"),
    "schoenfeld_cargas": ("Schoenfeld, Grgic, Ogborn y Krieger (2017). Cargas bajas vs. altas: fuerza e "
                          "hipertrofia. Journal of Strength and Conditioning Research.",
                          "https://pubmed.ncbi.nlm.nih.gov/28834797/"),
    "robinson_rir": ("Robinson et al. (2024). Dosis-respuesta entre la proximidad al fallo (RIR), la fuerza "
                     "y la hipertrofia: meta-regresiones. Sports Medicine.",
                     "https://rke.abertay.ac.uk/en/publications/exploring-the-dose-response-relationship-between-estimated-resist/"),
    "refalo_fallo": ("Refalo et al. (2024). Hipertrofia similar entrenando al fallo o con 1–2 RIR en "
                     "personas entrenadas. Journal of Sports Sciences.",
                     "https://doi.org/10.1080/02640414.2024.2321021"),
    "refalo_meta": ("Refalo et al. (2023). Influencia de la proximidad al fallo en la hipertrofia: "
                    "revisión sistemática y metaanálisis. Sports Medicine.",
                    "https://pubmed.ncbi.nlm.nih.gov/36334240/"),
    "singer_descanso": ("Singer et al. (2024). Descanso entre series e hipertrofia: metaanálisis bayesiano. "
                        "Frontiers in Sports and Active Living.",
                        "https://doi.org/10.3389/fspor.2024.1429789"),
    "schoenfeld_descanso": ("Schoenfeld et al. (2016). Descansos más largos (3 min vs. 1 min) mejoran fuerza "
                            "e hipertrofia en hombres entrenados. JSCR.",
                            "https://pubmed.ncbi.nlm.nih.gov/26605807/"),
    "zourdos_rir": ("Zourdos et al. (2016). Escala de esfuerzo percibido basada en repeticiones en reserva "
                    "(RIR). Journal of Strength and Conditioning Research.",
                    "https://doi.org/10.1519/JSC.0000000000001049"),
    "lovegrove_rir": ("Lovegrove et al. (2022). El RIR es una herramienta fiable para prescribir la carga. JSCR.",
                      "https://pubmed.ncbi.nlm.nih.gov/36135029/"),
    "acsm_2009": ("American College of Sports Medicine (2009). Position stand: modelos de progresión en el "
                  "entrenamiento de fuerza para adultos sanos. Med Sci Sports Exerc.",
                  "https://pubmed.ncbi.nlm.nih.gov/19204579/"),
    "acsm_2026": ("American College of Sports Medicine (2026). Position stand: prescripción del entrenamiento "
                  "de fuerza para función muscular, hipertrofia y rendimiento. Med Sci Sports Exerc.",
                  "https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823"),
    "hackett_resistencia": ("Hackett et al. Repeticiones por serie y resistencia muscular local: revisión "
                            "sistemática con metaanálisis y meta-regresión.",
                            "https://researchers.westernsydney.edu.au/en/publications/influence-of-total-repetitions-per-set-on-local-muscular-enduranc/"),
    "haff_potencia": ("Haff y Nimphius (2012). Principios de entrenamiento para la potencia. Strength and "
                      "Conditioning Journal.",
                      "https://ro.ecu.edu.au/ecuworks2012/537/"),
    "cormie_potencia": ("Cormie, McGuigan y Newton (2011). Desarrollo de la potencia neuromuscular máxima, "
                        "parte 2: consideraciones de entrenamiento. Sports Medicine.",
                        "https://pubmed.ncbi.nlm.nih.gov/21244105/"),
    "potach_pliometria": ("Potach y Chu (NSCA). Entrenamiento pliométrico: 80–100 contactos por sesión en "
                          "principiantes y 48–72 h entre sesiones.",
                          "https://ojs.ub.uni-konstanz.de/cpa/article/view/6015/5496"),
    "gathercole_cmj": ("Gathercole et al. (2015). El salto con contramovimiento como test para detectar la "
                       "fatiga neuromuscular. IJSPP.",
                       "https://pubmed.ncbi.nlm.nih.gov/24912201/"),
    "bell_descarga": ("Bell et al. (2023). Cómo integrar las descargas en el entrenamiento de fuerza y "
                      "físico: consenso Delphi internacional. Sports Medicine – Open.",
                      "https://pmc.ncbi.nlm.nih.gov/articles/PMC10511399/"),
}


# --------------------------------------------------------------------------- HIPERTROFIA
_E = Ejercicio
_CAL_FUERZA = ("5 min de bici o remo suave + movilidad de cadera y hombro + 2–3 series de aproximación "
               "del primer ejercicio (p. ej. 50 % × 8, 70 % × 4).")

HIPERTROFIA = Objetivo(
    codigo="hipertrofia",
    nombre="Hipertrofia",
    icono="💪",
    que_es=("Aumentar el tamaño del músculo. El estímulo clave es la tensión mecánica: series exigentes, "
            "cerca del fallo, con suficiente volumen semanal por músculo."),
    para_quien="Quien quiere ganar masa muscular y mejorar su composición corporal.",
    parametros=(
        ("Volumen", "10–20 series efectivas por grupo muscular y semana (más series → más crecimiento, "
                    "con rendimientos decrecientes)."),
        ("Frecuencia", "Cada músculo al menos 2 veces por semana (plan de 3 días de cuerpo completo)."),
        ("Repeticiones y carga", "6–12 reps en básicos (~65–85 % del 1RM) y 10–20 en aislamiento. "
                                 "Con cargas de 30–85 % del 1RM se crece igual si se llega cerca del fallo."),
        ("RIR", "1–3 en casi todas las series; RIR 0–1 solo en la última serie de ejercicios de aislamiento. "
                "Ir siempre al fallo no da más músculo y aumenta la fatiga."),
        ("Descanso", "2–3 min en básicos y 1–2 min en aislamiento. Descansar menos de 60 s reduce las "
                     "repeticiones y el crecimiento."),
        ("Técnica y ritmo", "Recorrido completo, bajada controlada (2–3 s) y subida sin pausas."),
        ("Orden", "Primero los multiarticulares pesados, luego el aislamiento."),
    ),
    progresion=(
        "Doble progresión: empieza en el mínimo del rango de repeticiones. Cuando hagas el máximo del rango "
        "en todas las series con el RIR indicado, sube la carga un 2,5–5 % y vuelve al mínimo.",
        "Si una semana no puedes mantener las repeticiones con el RIR indicado, repite la carga: no la subas.",
        "Las semanas 5–7 añaden una serie a los básicos y acercan las series al fallo (más estímulo).",
        "Semana 8 de descarga: mitad de series y RIR 4, misma carga. Después, repite el ciclo con cargas nuevas.",
    ),
    fases=(
        Fase((1, 2), "Adaptación", "Aprender la técnica y encontrar las cargas. Lejos del fallo.",
             rir={"principal": 3, "accesorio": 3}),
        Fase((3, 4), "Acumulación", "Volumen base y esfuerzo moderado-alto.",
             rir={"principal": 2, "accesorio": 2}),
        Fase((5, 6), "Sobrecarga", "Una serie más en los básicos y más cerca del fallo.",
             rir={"principal": 2, "accesorio": 1}, series_delta={"principal": 1}),
        Fase((7, 7), "Pico", "Máximo estímulo: última serie de aislamiento al fallo (RIR 0).",
             rir={"principal": 1, "accesorio": 1}, series_delta={"principal": 1}),
        Fase((8, 8), "Descarga", "Recuperar la fatiga acumulada sin perder lo ganado: mitad de series.",
             rir={"principal": 4, "accesorio": 4}, descarga=True),
    ),
    sesiones=(
        Sesion("A", "Cuerpo completo A", "Sentadilla y empujes horizontales", _CAL_FUERZA, (
            _E("Sentadilla", 3, (6, 10), "principal", "Pierna", 180, "Profundidad: cadera por debajo de la rodilla si la movilidad lo permite."),
            _E("Press banca", 3, (6, 10), "principal", "Pecho", 180, "Escápulas juntas y pies firmes en el suelo."),
            _E("Remo con barra", 3, (8, 12), "principal", "Espalda", 150, "Torso a ~45°, sin impulso."),
            _E("Aperturas con mancuernas", 2, (10, 15), "accesorio", "Pecho", 90),
            _E("Elevaciones laterales", 3, (12, 15), "accesorio", "Hombro", 90),
            _E("Curl de bíceps", 2, (10, 15), "accesorio", "Brazo", 90),
            _E("Extensión de tríceps", 2, (10, 15), "accesorio", "Brazo", 90),
        )),
        Sesion("B", "Cuerpo completo B", "Bisagra de cadera y empujes verticales", _CAL_FUERZA, (
            _E("Peso muerto rumano", 3, (8, 10), "principal", "Pierna", 180, "Espalda neutra; baja hasta notar estiramiento en el isquio."),
            _E("Press militar", 3, (6, 10), "principal", "Hombro", 150),
            _E("Jalón al pecho", 3, (8, 12), "principal", "Espalda", 120),
            _E("Prensa", 3, (10, 15), "principal", "Pierna", 150),
            _E("Fondos en paralelas", 2, (8, 12), "accesorio", "Pecho", 120, "Torso algo inclinado hacia delante. Si no llegas a 8, usa banda o máquina."),
            _E("Remo en polea", 2, (10, 12), "accesorio", "Espalda", 90),
            _E("Face pull", 2, (12, 15), "accesorio", "Hombro", 90),
            _E("Curl femoral", 2, (10, 15), "accesorio", "Pierna", 90),
        )),
        Sesion("C", "Cuerpo completo C", "Glúteo, empuje inclinado y tracción vertical", _CAL_FUERZA, (
            _E("Hip thrust", 3, (8, 12), "principal", "Pierna", 150, "Pausa de 1 s arriba."),
            _E("Press inclinado", 3, (8, 12), "principal", "Pecho", 150),
            _E("Dominadas", 3, (6, 10), "principal", "Espalda", 150, "Si no llegas a 6, usa banda o jalón."),
            _E("Zancadas", 2, (10, 12), "accesorio", "Pierna", 120, "Repeticiones por pierna."),
            _E("Elevaciones laterales", 2, (12, 20), "accesorio", "Hombro", 60),
            _E("Curl martillo", 2, (10, 15), "accesorio", "Brazo", 90),
            _E("Press francés", 2, (10, 15), "accesorio", "Brazo", 90),
        )),
    ),
    tests=(
        Test("perimetro_brazo", "Perímetro del brazo contraído", "cm", "mas", 1.0,
             "Cinta métrica en la parte más ancha del bíceps, brazo flexionado y contraído, siempre el mismo "
             "brazo, por la mañana y antes de entrenar."),
        Test("perimetro_muslo", "Perímetro del muslo", "cm", "mas", 1.0,
             "De pie y relajado, a mitad de camino entre la ingle y la rótula, siempre la misma pierna."),
        Test("e1rm_sentadilla", "1RM estimado en sentadilla", "kg", "mas", 2.5,
             "Se calcula solo con tus series de las últimas 2 semanas (Epley contando el RIR).", auto=True),
        Test("e1rm_press_banca", "1RM estimado en press banca", "kg", "mas", 2.5,
             "Se calcula solo con tus series de las últimas 2 semanas (Epley contando el RIR).", auto=True),
        Test("cintura", "Perímetro de cintura", "cm", "info", 1.5,
             "A la altura del ombligo, tras espirar. Sirve para vigilar que lo que sube es músculo y no grasa."),
        Test("peso", "Peso corporal", "kg", "info", 1.0,
             "En ayunas, tras ir al baño, misma báscula."),
    ),
    ajustes=(
        "Añade 2 series semanales a los grupos que no progresan (sin pasar de ~20 por grupo).",
        "Lleva la última serie de cada ejercicio de aislamiento a RIR 0–1.",
        "Revisa la recuperación: dormir 7–9 h y tomar ~1,6 g de proteína por kg de peso al día.",
        "Comprueba que aplicas la doble progresión: si la carga no sube en 3–4 semanas, el estímulo no crece.",
        "Cambia 1–2 ejercicios por variantes que te resulten más cómodas, manteniendo series y RIR.",
    ),
    referencias=("schoenfeld_volumen", "schoenfeld_frecuencia", "schoenfeld_cargas", "robinson_rir",
                 "refalo_fallo", "refalo_meta", "singer_descanso", "schoenfeld_descanso", "acsm_2026",
                 "zourdos_rir", "bell_descarga"),
)


# --------------------------------------------------------------------------- RESISTENCIA
_CAL_RES = "5–8 min de cardio suave subiendo el ritmo + 1 vuelta del circuito con poca carga."

RESISTENCIA = Objetivo(
    codigo="resistencia",
    nombre="Resistencia muscular",
    icono="🔋",
    que_es=("Aguantar más repeticiones y más tiempo antes de fatigarse (fuerza-resistencia o resistencia "
            "muscular local). Se mejora con muchas repeticiones, cargas ligeras-moderadas y descansos cortos."),
    para_quien="Deportes de duración media, oposiciones y pruebas físicas (flexiones, plancha), salud general.",
    parametros=(
        ("Repeticiones y carga", "15–25 repeticiones o más por serie con un 40–60 % del 1RM. Las series de "
                                 "15 o más repeticiones mejoran la resistencia más que las de 7–13."),
        ("Descanso", "30–90 s entre ejercicios. Los ejercicios se encadenan en circuito o superseries."),
        ("Volumen", "3 vueltas de cada circuito (2–4 según la fase) y 3 sesiones por semana."),
        ("RIR", "2–3: series duras pero sin llegar al fallo en cada serie, para mantener la calidad del circuito."),
        ("Ritmo", "Controlado y constante, sin perder la técnica al final de la serie."),
        ("Orden", "Se alternan zonas (pierna, empuje, tracción, core) para que unas descansen mientras trabajan otras."),
    ),
    progresion=(
        "Primero sube las repeticiones (del mínimo al máximo del rango).",
        "Después reduce el descanso 10–15 s (densidad: el mismo trabajo en menos tiempo).",
        "Por último añade una vuelta al circuito o sube la carga un 5 % y vuelve al mínimo de repeticiones.",
        "Semana 8 de descarga: la mitad de vueltas y RIR 4.",
    ),
    fases=(
        Fase((1, 2), "Base", "Repeticiones en la parte baja del rango y descansos algo más largos.",
             rir={"circuito": 3, "core": 3, "condicion": 3}, reps="bajo",
             descanso_delta={"circuito": 15, "core": 15}),
        Fase((3, 4), "Volumen", "Más repeticiones con el mismo descanso.",
             rir={"circuito": 2, "core": 2, "condicion": 2}, reps="medio"),
        Fase((5, 6), "Densidad", "Repeticiones altas y 15 s menos de descanso.",
             rir={"circuito": 2, "core": 2, "condicion": 2}, reps="alto",
             descanso_delta={"circuito": -15, "core": -15}),
        Fase((7, 7), "Pico", "Una vuelta más con descansos mínimos.",
             rir={"circuito": 1, "core": 1, "condicion": 1}, reps="alto",
             series_delta={"circuito": 1}, descanso_delta={"circuito": -30, "core": -30}),
        Fase((8, 8), "Descarga", "Mitad de vueltas para recuperar antes de repetir los tests.",
             rir={"circuito": 4, "core": 4, "condicion": 4}, reps="bajo", descarga=True),
    ),
    sesiones=(
        Sesion("A", "Circuito A", "Pierna, empuje horizontal y tracción", _CAL_RES, (
            _E("Sentadilla goblet", 3, (15, 25), "circuito", "Pierna", 60),
            _E("Press banca", 3, (15, 20), "circuito", "Pecho", 60, "≈50 % de tu 1RM."),
            _E("Remo en polea", 3, (15, 20), "circuito", "Espalda", 60),
            _E("Zancadas", 3, (12, 20), "circuito", "Pierna", 60, "Repeticiones por pierna."),
            _E("Plancha", 3, (30, 60), "core", "Core", 45, "Segundos.", unidad="s"),
        )),
        Sesion("B", "Circuito B", "Bisagra, empuje con peso corporal y tracción vertical", _CAL_RES, (
            _E("Peso muerto rumano", 3, (15, 20), "circuito", "Pierna", 60, "Carga ligera, espalda neutra."),
            _E("Flexiones", 3, (10, 25), "circuito", "Pecho", 60, "Para 2 repeticiones antes del fallo."),
            _E("Jalón al pecho", 3, (15, 20), "circuito", "Espalda", 60),
            _E("Elevaciones laterales", 3, (15, 25), "circuito", "Hombro", 45),
            _E("Kettlebell swing", 3, (15, 25), "condicion", "Pierna", 60),
            _E("Crunch en polea", 3, (15, 25), "core", "Core", 45),
        )),
        Sesion("C", "Circuito C", "Glúteo, empuje vertical y acondicionamiento", _CAL_RES, (
            _E("Hip thrust", 3, (15, 25), "circuito", "Pierna", 60),
            _E("Press con mancuernas", 3, (15, 20), "circuito", "Hombro", 60, "Press de hombro sentado."),
            _E("Remo con barra", 3, (15, 20), "circuito", "Espalda", 60, "Carga ligera."),
            _E("Gemelos de pie", 3, (20, 30), "circuito", "Pierna", 45),
            _E("Burpees", 3, (10, 15), "condicion", "Cardio", 60),
            _E("Russian twist", 3, (20, 30), "core", "Core", 45, "Repeticiones totales."),
        )),
    ),
    tests=(
        Test("flexiones_max", "Flexiones máximas", "reps", "mas", 5.0,
             "Sin pausas, pecho a un puño del suelo y cuerpo recto. Se para al romper la técnica."),
        Test("plancha_s", "Plancha frontal máxima", "s", "mas", 5.0,
             "Antebrazos en el suelo y cuerpo recto. Se para cuando la cadera cae o sube."),
        Test("sentadilla_reps", "Sentadillas goblet con la carga del primer test", "reps", "mas", 5.0,
             "Usa siempre los mismos kg que el primer día (apúntalos en el comentario). Hasta 1–2 RIR."),
        Test("peso", "Peso corporal", "kg", "info", 1.0, "En ayunas, misma báscula."),
    ),
    ajustes=(
        "Sube 2–5 repeticiones por serie antes de tocar la carga.",
        "Reduce el descanso entre ejercicios 10–15 s.",
        "Añade una vuelta al circuito más fácil para ti.",
        "Si los tests no suben pero estás muy cansado, haz una semana de descarga antes de cambiar nada.",
    ),
    referencias=("acsm_2009", "hackett_resistencia", "acsm_2026", "zourdos_rir", "bell_descarga"),
)


# --------------------------------------------------------------------------- EXPLOSIVIDAD
_CAL_POT = ("8–10 min: trote suave, movilidad dinámica, skipping, 3 saltos submáximos y 2 aceleraciones "
            "progresivas. La potencia se entrena SIN fatiga: siempre al principio de la sesión.")

EXPLOSIVIDAD = Objetivo(
    codigo="explosividad",
    nombre="Explosividad (potencia)",
    icono="⚡",
    que_es=("Producir mucha fuerza en muy poco tiempo (potencia y tasa de desarrollo de la fuerza): saltar más, "
            "acelerar antes, lanzar más lejos. Necesita una base de fuerza y moverse a la máxima velocidad posible."),
    para_quien="Deportes con saltos, sprints, cambios de dirección o lanzamientos.",
    parametros=(
        ("Ejercicios", "Pliometría (saltos), ejercicios balísticos (lanzamientos, sentadilla con salto), "
                       "levantamientos olímpicos y fuerza máxima en básicos."),
        ("Carga", "Balísticos con 0–50 % del 1RM y cargadas al 50–90 %; potencia al 30–70 % del 1RM; "
                  "fuerza con ≥80 % del 1RM (3–5 repeticiones)."),
        ("Volumen", "Pocas repeticiones de máxima calidad: series × repeticiones por debajo de 24 por "
                    "ejercicio de potencia. 80–100 contactos de pies por sesión como máximo en principiantes."),
        ("RIR", "Potencia y saltos: muy lejos del fallo (RIR 4 o más); se para la serie si la velocidad cae. "
                "Fuerza: RIR 2–3."),
        ("Descanso", "2–5 min entre series: la recuperación completa permite moverse rápido."),
        ("Velocidad", "Intención máxima en cada repetición: la fase de subida, lo más rápido posible."),
        ("Frecuencia", "2–3 sesiones por semana con 48–72 h entre sesiones de pliometría."),
        ("Requisito", "Cuanta más fuerza, más se aprovecha el trabajo de potencia: se recomienda una sentadilla "
                      "de al menos 1,5–2 veces el peso corporal para la pliometría más intensa."),
    ),
    progresion=(
        "Saltos: de baja a alta intensidad (salto vertical → salto al cajón → saltos horizontales), "
        "subiendo primero los contactos y después la intensidad.",
        "Fuerza: sube 2,5–5 % cuando completes todas las series con RIR 3.",
        "Balísticos: sube la carga solo si la velocidad (altura del salto, distancia del lanzamiento) se mantiene.",
        "Semana 7 de pico (menos volumen, máxima intención) y semana 8 de descarga y retest.",
    ),
    fases=(
        Fase((1, 2), "Técnica", "Aprender a aterrizar y a lanzar. Menos saltos y fuerza a RIR 3.",
             rir={"pliometria": 5, "potencia": 5, "fuerza": 3, "accesorio": 3},
             series_delta={"pliometria": -1, "potencia": -1}),
        Fase((3, 4), "Fuerza-potencia", "Volumen completo de saltos y fuerza a RIR 2–3.",
             rir={"pliometria": 4, "potencia": 4, "fuerza": 2, "accesorio": 2}),
        Fase((5, 6), "Potencia", "Más series de potencia; fuerza en la parte baja del rango de repeticiones.",
             rir={"pliometria": 4, "potencia": 4, "fuerza": 2, "accesorio": 2}, reps="bajo",
             series_delta={"potencia": 1}),
        Fase((7, 7), "Pico", "Menos volumen y máxima intención para rendir al máximo.",
             rir={"pliometria": 4, "potencia": 4, "fuerza": 3, "accesorio": 3}, reps="bajo",
             series_delta={"fuerza": -1, "accesorio": -1}),
        Fase((8, 8), "Descarga y retest", "Mitad de series. Repite los tests al final de la semana.",
             rir={"pliometria": 5, "potencia": 5, "fuerza": 4, "accesorio": 4}, descarga=True),
    ),
    sesiones=(
        Sesion("A", "Potencia de piernas y empuje", "Salto vertical + fuerza de sentadilla", _CAL_POT, (
            _E("Salto con contramovimiento", 4, (5, 5), "pliometria", "Pierna", 120, "Máxima altura; aterriza suave."),
            _E("Sentadilla con salto", 4, (4, 4), "potencia", "Pierna", 150, "Peso corporal o hasta 30 % del 1RM."),
            _E("Sentadilla", 4, (3, 5), "fuerza", "Pierna", 210, "≈80–87 % del 1RM; sube rápido."),
            _E("Lanzamiento de balón medicinal", 3, (5, 5), "potencia", "Pecho", 120, "De pecho, contra la pared, 3–5 kg."),
            _E("Press banca", 3, (3, 5), "fuerza", "Pecho", 180, "Bajada controlada, subida explosiva."),
            _E("Plancha", 3, (30, 45), "accesorio", "Core", 60, "Segundos.", unidad="s"),
        )),
        Sesion("B", "Potencia total", "Salto al cajón + cargada + tracción", _CAL_POT, (
            _E("Salto al cajón", 5, (3, 3), "pliometria", "Pierna", 120, "Baja del cajón andando, no saltando."),
            _E("Cargada de potencia", 5, (3, 3), "potencia", "Espalda", 180, "50–70 % del 1RM. Alternativa: Kettlebell swing explosivo."),
            _E("Peso muerto", 3, (3, 5), "fuerza", "Espalda", 240),
            _E("Dominadas", 3, (4, 6), "fuerza", "Espalda", 150),
            _E("Flexiones pliométricas", 3, (5, 5), "potencia", "Pecho", 120, "Despega las manos del suelo."),
            _E("Sprint", 6, (20, 20), "pliometria", "Cardio", 120, "Metros. Salida parada, máxima velocidad.", unidad="m"),
        )),
        Sesion("C", "Potencia horizontal y cadera", "Salto horizontal + hip thrust explosivo", _CAL_POT, (
            _E("Salto horizontal", 5, (3, 3), "pliometria", "Pierna", 120, "A pies juntos; aguanta el aterrizaje 2 s."),
            _E("Kettlebell swing", 3, (5, 5), "potencia", "Pierna", 120, "Extensión de cadera explosiva."),
            _E("Hip thrust", 4, (4, 6), "fuerza", "Pierna", 180, "Subida explosiva."),
            _E("Press militar", 4, (3, 5), "fuerza", "Hombro", 180),
            _E("Lanzamiento de balón medicinal", 3, (5, 5), "potencia", "Pecho", 120, "Por encima de la cabeza, hacia delante."),
            _E("Sprint", 6, (20, 20), "pliometria", "Cardio", 120, "Metros.", unidad="m"),
        )),
    ),
    tests=(
        Test("salto_vertical", "Salto con contramovimiento", "cm", "mas", 3.0,
             "3 intentos con manos en la cadera y 1 min de descanso; apunta el mejor. Mide siempre igual "
             "(app de vídeo como My Jump o marca en la pared)."),
        Test("salto_horizontal", "Salto horizontal a pies juntos", "cm", "mas", 3.0,
             "3 intentos; desde la línea hasta el talón más atrasado. Apunta el mejor."),
        Test("sprint_20m", "Sprint de 20 m", "s", "menos", 2.0,
             "Salida parada, 2 intentos con 3 min de descanso; mejor tiempo. Mismo suelo y calzado."),
        Test("lanzamiento", "Lanzamiento de balón medicinal sentado", "m", "mas", 4.0,
             "Sentado con la espalda en la pared, balón de 3 kg desde el pecho. 3 intentos; el mejor."),
        Test("e1rm_sentadilla", "1RM estimado en sentadilla", "kg", "mas", 2.5,
             "Se calcula solo con tus series de las últimas 2 semanas.", auto=True),
        Test("peso", "Peso corporal", "kg", "info", 1.0,
             "En ayunas. Sirve para calcular tu fuerza relativa (sentadilla / peso)."),
    ),
    ajustes=(
        "Si tu sentadilla estimada es menor que 1,5 veces tu peso corporal, prioriza la fuerza: "
        "un bloque de 4–6 semanas con más series de fuerza y menos pliometría.",
        "Asegura descansos completos (2–5 min): la fatiga convierte la potencia en resistencia.",
        "Reduce los saltos un 20–30 % si notas las rodillas o los tendones cargados.",
        "Cambia el tipo de salto (vertical ↔ horizontal) según lo que pida tu deporte.",
    ),
    referencias=("haff_potencia", "cormie_potencia", "acsm_2026", "acsm_2009", "potach_pliometria",
                 "gathercole_cmj", "zourdos_rir", "bell_descarga"),
)

OBJETIVOS: dict[str, Objetivo] = {o.codigo: o for o in (HIPERTROFIA, RESISTENCIA, EXPLOSIVIDAD)}


# --------------------------------------------------------------------------- fases y semanas
def semana_del_plan(fecha_inicio: date, hoy: date, semanas: int = SEMANAS_MESOCICLO) -> int:
    """Semana del mesociclo en la que estás (1 … semanas). Antes de empezar, 1; al acabar, la última."""
    if hoy < fecha_inicio:
        return 1
    return min(semanas, (hoy - fecha_inicio).days // 7 + 1)


def fase_de_semana(obj: Objetivo, semana: int, semanas: int = SEMANAS_MESOCICLO) -> Fase:
    """Las fases están escritas para 8 semanas; con otra duración se reparten en proporción."""
    s8 = min(SEMANAS_MESOCICLO, max(1, math.ceil(semana * SEMANAS_MESOCICLO / semanas)))
    for f in obj.fases:
        if f.semanas[0] <= s8 <= f.semanas[1]:
            return f
    return obj.fases[-1]


def _reps_objetivo(rango: tuple[int, int], modo: str) -> int:
    lo, hi = rango
    return {"bajo": lo, "medio": (lo + hi + 1) // 2, "alto": hi}.get(modo, lo)


@dataclass(frozen=True)
class Prescripcion:
    ejercicio: Ejercicio
    series: int
    reps_texto: str
    reps_plan: int          # repeticiones que se precargan al programarlo en el calendario
    rir: int
    descanso_s: int


def prescripcion(obj: Objetivo, sesion: Sesion, semana: int, semanas: int = SEMANAS_MESOCICLO) -> list[Prescripcion]:
    """Ejercicios de una sesión con las series, reps, RIR y descanso de esa semana."""
    f = fase_de_semana(obj, semana, semanas)
    out = []
    for e in sesion.ejercicios:
        series = e.series + f.series_delta.get(e.tipo, 0)
        if f.descarga:
            series = math.ceil(e.series / 2)
        series = max(1, series)
        descanso = max(20, e.descanso_s + f.descanso_delta.get(e.tipo, 0))
        lo, hi = e.reps
        if lo == hi:
            texto, plan = str(lo), lo
        elif f.reps == "rango":
            texto, plan = f"{lo}–{hi}", lo           # doble progresión: se empieza por el mínimo
        else:
            plan = _reps_objetivo(e.reps, f.reps)
            texto = str(plan)
        out.append(Prescripcion(e, series, texto, plan, f.rir.get(e.tipo, 2), descanso))
    return out


def series_semanales_por_grupo(obj: Objetivo, semana: int, n_dias: int,
                               semanas: int = SEMANAS_MESOCICLO) -> dict[str, float]:
    """Series por grupo muscular en una semana media: con n_dias de entreno se hacen n_dias sesiones
    de las 3 del plan (rotando), así que cada sesión cuenta n_dias/3 veces por semana."""
    peso = n_dias / len(obj.sesiones)
    tot: dict[str, float] = {}
    for s in obj.sesiones:
        for p in prescripcion(obj, s, semana, semanas):
            tot[p.ejercicio.grupo] = tot.get(p.ejercicio.grupo, 0) + p.series * peso
    return {g: round(v, 1) for g, v in sorted(tot.items(), key=lambda kv: -kv[1])}


SALTOS = {"Salto con contramovimiento", "Sentadilla con salto", "Salto al cajón", "Salto horizontal"}


def contactos_pliometricos(obj: Objetivo, sesion: Sesion, semana: int) -> int:
    """Contactos de pies (aterrizajes) de los saltos de una sesión; los sprints no cuentan."""
    return sum(p.series * p.reps_plan for p in prescripcion(obj, sesion, semana) if p.ejercicio.nombre in SALTOS)


def calendario_sesiones(dias_semana: list[int], fecha_inicio: date, desde: date, n_semanas: int,
                        n_sesiones: int = 3) -> list[tuple[date, int]]:
    """Fechas de entreno entre «desde» y «desde + n_semanas» y qué sesión toca (0 = A, 1 = B, 2 = C).
    Las sesiones rotan sin reiniciarse cada semana: con 2 días/semana se hace A-B, C-A, B-C…"""
    dias = sorted(set(dias_semana))
    if not dias:
        return []
    fin = desde + timedelta(days=7 * n_semanas)
    out, k, d = [], 0, fecha_inicio
    while d < fin:
        if d.weekday() in dias:
            if d >= desde:
                out.append((d, k % n_sesiones))
            k += 1
        d += timedelta(days=1)
    return out


# --------------------------------------------------------------------------- evaluación
DECISIONES = {
    "mantener": ("✅", "Mantén el plan"),
    "ajustar": ("🔧", "Ajusta el plan"),
    "descargar": ("🛌", "Haz una semana de descarga"),
    "cambiar": ("🔄", "Cambia de método"),
}


@dataclass
class CambioTest:
    test: Test
    inicial: float
    actual: float
    pct: float              # positivo = mejora (ya tiene en cuenta si «menos es mejor»)
    estado: str             # "mejora" | "estable" | "empeora"


@dataclass
class Recomendacion:
    decision: str
    titulo: str
    motivos: list[str]
    acciones: list[str]
    cambios: list[CambioTest]
    respuestas: list[tuple[str, str]]   # las 4 preguntas de la evaluación y su respuesta


def cambios_en_tests(obj: Objetivo, evaluaciones: list[dict]) -> list[CambioTest]:
    """Compara el primer valor de cada test con el último (las evaluaciones van por fecha)."""
    out = []
    for t in obj.tests:
        if t.mejor == "info":
            continue
        vals = [float(e["tests"][t.codigo]) for e in evaluaciones
                if e.get("tests") and e["tests"].get(t.codigo) not in (None, "")]
        vals = [v for v in vals if v > 0]
        if len(vals) < 2:
            continue
        ini, act = vals[0], vals[-1]
        pct = (act - ini) / ini * 100 * (1 if t.mejor == "mas" else -1)
        estado = "mejora" if pct >= t.umbral_pct else "empeora" if pct <= -t.umbral_pct else "estable"
        out.append(CambioTest(t, ini, act, round(pct, 1), estado))
    return out


def recomendar(obj: Objetivo, evaluaciones: list[dict], adherencia: float | None, semana: int) -> Recomendacion:
    """Decide qué hacer con el plan a partir de los tests, las sensaciones y la adherencia.

    evaluaciones: dicts con fecha, tests (código → valor), mejora, comodidad, fatiga, recuperacion (1–5),
    ordenadas de la más antigua a la más reciente. adherencia: fracción de entrenos hechos (0–1) o None.
    """
    ult = evaluaciones[-1] if evaluaciones else {}
    cambios = cambios_en_tests(obj, evaluaciones)
    n_mej = sum(c.estado == "mejora" for c in cambios)
    n_emp = sum(c.estado == "empeora" for c in cambios)
    fatiga, recup = ult.get("fatiga"), ult.get("recuperacion")
    comodo, percibida = ult.get("comodidad"), ult.get("mejora")
    cansado = (fatiga or 0) >= 4 and ((recup or 5) <= 2 or n_emp > 0)
    progresa = n_mej > 0 and n_mej >= n_emp
    motivos: list[str] = []

    # Respuestas a las cuatro preguntas que guían la evaluación
    if not cambios:
        r1 = "Aún no se puede saber: hacen falta al menos dos evaluaciones con los mismos tests."
    else:
        r1 = (f"{n_mej} de {len(cambios)} tests mejoran por encima del error de medida"
              + (f" y {n_emp} empeoran." if n_emp else "."))
    if adherencia is None:
        r2 = "Programa tus entrenos desde el plan para medir cuántos cumples."
    else:
        r2 = f"Has hecho el {adherencia:.0%} de los entrenos programados" + (
            " (suficiente para juzgar el método)." if adherencia >= 0.8 else
            " (por debajo del 80 %: el método todavía no ha tenido una oportunidad justa).")
    r3 = ("Sin respuesta." if comodo is None else
          f"Comodidad {comodo}/5" + (": te encaja." if comodo >= 4 else ": aceptable." if comodo == 3 else
                                     ": no te encaja; conviene adaptarlo."))

    if len(evaluaciones) < 2:
        decision = "mantener"
        motivos.append("Es tu primera evaluación: estos valores son tu punto de partida.")
        acciones = [f"Repite exactamente los mismos tests dentro de {DIAS_ENTRE_EVALUACIONES} días, "
                    "a la misma hora y tras el mismo calentamiento.",
                    "Sigue el plan y registra cada serie con su RIR."]
    elif adherencia is not None and adherencia < 0.7:
        decision = "mantener"
        motivos.append(f"Solo has hecho el {adherencia:.0%} de los entrenos: con menos del 70 % no se puede "
                       "saber si el método funciona.")
        acciones = ["Antes de cambiar el plan, cúmplelo: elige días que puedas mantener (puedes bajar a 2 días).",
                    "Vuelve a evaluar dentro de 2 semanas."]
    elif cansado:
        decision = "descargar"
        motivos.append(f"Fatiga alta ({fatiga}/5)" + (f" y recuperación baja ({recup}/5)" if (recup or 5) <= 2 else "")
                       + (f", y {n_emp} test(s) empeoran." if n_emp else "."))
        acciones = ["Una semana con la mitad de series y RIR 4, manteniendo las cargas.",
                    "Duerme 7–9 h y revisa que comes suficiente.",
                    "Después de la descarga, repite los tests."]
    elif comodo is not None and comodo <= 2:
        if progresa:
            decision = "ajustar"
            motivos.append("Estás mejorando, pero el método no te resulta cómodo.")
            acciones = ["Mantén los parámetros (series, RIR, descansos) y cambia los ejercicios que no te gusten "
                        "por otros del mismo grupo muscular.",
                        "Si el problema es el horario, cambia los días de entreno."]
        else:
            decision = "cambiar"
            motivos.append("No estás mejorando y el método no te resulta cómodo: para ti no es el mejor ahora mismo.")
            acciones = ["Termina este plan y elige otro objetivo, o empieza de nuevo con otros días o nivel.",
                        "Un método que se mantiene en el tiempo da mejores resultados que uno «óptimo» que se abandona."]
    elif progresa:
        decision = "mantener"
        motivos.append(f"{n_mej} test(s) mejoran de forma real: el método está funcionando.")
        acciones = ["Sigue con la progresión del plan (sube carga o repeticiones según indica).",
                    f"Próxima evaluación en {DIAS_ENTRE_EVALUACIONES} días."]
    elif semana >= 4 and cambios:
        decision = "ajustar"
        motivos.append(f"Llevas {semana} semanas y ningún test mejora más que el error de medida: hay estancamiento.")
        acciones = list(obj.ajustes)
    else:
        decision = "mantener"
        motivos.append("Todavía es pronto para ver cambios medibles (normalmente hacen falta 4–6 semanas).")
        acciones = ["Sigue el plan y vuelve a evaluar en 2 semanas."]

    if percibida is not None and percibida <= 2 and decision == "mantener" and progresa:
        motivos.append("Tus tests mejoran aunque no lo notes: fíate de los datos.")

    icono, titulo = DECISIONES[decision]
    r4 = f"{icono} {titulo}."
    respuestas = [("¿Estoy mejorando?", r1), ("¿Está funcionando el método?", r2),
                  ("¿Estoy cómodo con él?", r3), ("¿Debería cambiarlo?", r4)]
    return Recomendacion(decision, titulo, motivos, acciones, cambios, respuestas)


def errores_evaluacion_plan(tests: dict, mejora, comodidad, fatiga, recuperacion) -> list[str]:
    e = []
    for k, v in (tests or {}).items():
        if v is not None and (v < 0 or v > 10000):
            e.append(f"Valor fuera de rango en «{k}».")
    for nombre, v in (("¿Notas que mejoras?", mejora), ("Comodidad", comodidad),
                      ("Fatiga", fatiga), ("Recuperación", recuperacion)):
        if v is not None and not 1 <= v <= 5:
            e.append(f"{nombre} va de 1 a 5.")
    if not any(v is not None for v in (tests or {}).values()) and comodidad is None:
        e.append("Rellena al menos un test o las preguntas de sensaciones.")
    return e


def nombres_ejercicios() -> set[str]:
    return {e.nombre for o in OBJETIVOS.values() for s in o.sesiones for e in s.ejercicios}

