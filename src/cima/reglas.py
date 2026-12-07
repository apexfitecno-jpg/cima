"""Reglas de negocio sin dependencias de interfaz ni de base de datos (fáciles de probar)."""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from datetime import date, time


def normalizar(texto: str) -> str:
    """'  Press Banca ' -> 'press banca' ; quita tildes para comparar nombres."""
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def vacio(valor) -> bool:
    return valor is None or (isinstance(valor, float) and math.isnan(valor)) or str(valor).strip() == ""


@dataclass
class SerieNueva:
    id_ejercicio: int
    numero_serie: int
    repeticiones: int
    kg: float | None = None     # None = peso corporal / desconocido (nunca se inventa)
    rpe: float | None = None


@dataclass
class SesionNueva:
    fecha: date
    hora_inicio: time | None = None
    duracion_min: int | None = None
    nombre_objetivo: str | None = None
    notas: str | None = None


def errores_sesion(s: SesionNueva, hoy: date | None = None) -> list[str]:
    hoy = hoy or date.today()
    e = []
    if s.fecha > hoy:
        e.append("La fecha es futura: una sesión registrada debe haberse hecho ya. "
                 "Para planificar usa el calendario.")
    if s.duracion_min is not None and not (0 < s.duracion_min <= 24 * 60):
        e.append("La duración debe estar entre 1 y 1440 minutos.")
    return e


def errores_serie(s: SerieNueva) -> list[str]:
    e = []
    if s.numero_serie < 1:
        e.append("El número de serie debe ser 1 o mayor.")
    if s.repeticiones < 0:
        e.append("Las repeticiones no pueden ser negativas.")
    if s.kg is not None and s.kg < 0:
        e.append("Los kg no pueden ser negativos (déjalo vacío si es peso corporal).")
    if s.kg is not None and s.kg > 1000:
        e.append("Más de 1000 kg: revisa si sobra un cero.")
    if s.rpe is not None and not (1 <= s.rpe <= 10):
        e.append("El RPE va de 1 a 10.")
    return e


def numerar_series(series: list[SerieNueva]) -> list[SerieNueva]:
    """Numera 1, 2, 3… las series de cada ejercicio en el orden introducido."""
    cont: dict[int, int] = {}
    for s in series:
        cont[s.id_ejercicio] = cont.get(s.id_ejercicio, 0) + 1
        s.numero_serie = cont[s.id_ejercicio]
    return series


# ------------------------------------------------------------------ calendario
TIPOS_EVENTO = {"entreno": "🏋️ Entreno", "evento": "📌 Evento", "meta": "🎯 Meta"}
ESTADOS_EVENTO = {"pendiente": "⏳ Pendiente", "hecho": "✅ Hecho", "cancelado": "❌ Cancelado"}


@dataclass
class ObjetivoNuevo:
    descripcion: str
    valor_meta: float | None = None
    fecha_limite: date | None = None
    progreso: float | None = None     # % ; None = aún sin medir


@dataclass
class EventoNuevo:
    titulo: str
    tipo: str
    fecha: date
    hora: time | None = None
    estado: str = "pendiente"


def errores_objetivo(o: ObjetivoNuevo) -> list[str]:
    e = []
    if not o.descripcion or not o.descripcion.strip():
        e.append("Describe el objetivo (p. ej. «Press banca 100 kg»).")
    if o.progreso is not None and not (0 <= o.progreso <= 100):
        e.append("El progreso va de 0 a 100 %.")
    return e


def errores_evento(ev: EventoNuevo) -> list[str]:
    e = []
    if not ev.titulo or not ev.titulo.strip():
        e.append("Ponle un título al evento.")
    if ev.tipo not in TIPOS_EVENTO:
        e.append("Elige un tipo: entreno, evento o meta.")
    if ev.estado not in ESTADOS_EVENTO:
        e.append("Estado no válido.")
    return e


def estado_objetivo(o_fecha_limite: date | None, progreso: float | None, hoy: date | None = None) -> str:
    """Texto corto para mostrar cómo va un objetivo."""
    hoy = hoy or date.today()
    if progreso is not None and progreso >= 100:
        return "🏆 Conseguido"
    if o_fecha_limite is None:
        return "Sin fecha límite"
    dias = (o_fecha_limite - hoy).days
    if dias < 0:
        return f"⚠️ Venció hace {-dias} días"
    if dias == 0:
        return "⏰ Vence hoy"
    return f"Quedan {dias} días"


# ------------------------------------------------------------------ montaña (del prototipo)
METROS_POR_KG = 0.1            # cada 10 kg movidos (reps × kg) suman 1 m de altitud
METROS_CAMPAMENTO = 500
NIVELES = ["Valle", "Bosque", "Ladera", "Cresta", "Cima"]


@dataclass
class Montana:
    altitud: float
    nivel: int
    nombre_nivel: str
    progreso: float            # 0-1 hacia el siguiente campamento
    faltan: float              # metros para el siguiente campamento
    racha: int                 # días seguidos entrenando (hasta hoy o ayer)


def montana(volumen_total_kg: float, dias_entrenados: set[date], hoy: date | None = None) -> Montana:
    from datetime import timedelta
    hoy = hoy or date.today()
    alt = max(0.0, float(volumen_total_kg or 0)) * METROS_POR_KG
    nivel = int(alt // METROS_CAMPAMENTO) + 1
    resto = alt % METROS_CAMPAMENTO
    d = hoy if hoy in dias_entrenados else hoy - timedelta(days=1)
    racha = 0
    while d in dias_entrenados:
        racha += 1
        d -= timedelta(days=1)
    return Montana(alt, nivel, NIVELES[min(nivel, len(NIVELES)) - 1], resto / METROS_CAMPAMENTO,
                   METROS_CAMPAMENTO - resto, racha)


# ------------------------------------------------------------------ nutrición (del prototipo)
ACTIVIDAD = {"sedentario": 1.2, "ligero": 1.375, "moderado": 1.55, "alto": 1.725, "muy alto": 1.9}
OBJETIVOS = {"perder grasa": -400, "mantener": 0, "ganar músculo": 300}


@dataclass
class PlanCalculado:
    calorias: int
    proteinas_g: float
    carbohidratos_g: float
    grasas_g: float


def errores_evaluacion(edad, sexo, peso_kg, altura_cm, actividad, objetivo) -> list[str]:
    e = []
    if edad is None or not (14 <= edad <= 100):
        e.append("Indica una edad entre 14 y 100 años.")
    if sexo not in ("hombre", "mujer"):
        e.append("Indica el sexo (la fórmula lo necesita).")
    if peso_kg is None or not (30 <= peso_kg <= 300):
        e.append("Indica un peso entre 30 y 300 kg.")
    if altura_cm is None or not (120 <= altura_cm <= 230):
        e.append("Indica una altura entre 120 y 230 cm.")
    if actividad not in ACTIVIDAD:
        e.append("Elige un nivel de actividad.")
    if objetivo not in OBJETIVOS:
        e.append("Elige un objetivo.")
    return e


def calcular_plan(edad: int, sexo: str, peso_kg: float, altura_cm: float, actividad: str, objetivo: str) -> PlanCalculado:
    """Fórmula de Mifflin-St Jeor × actividad, ajustada al objetivo (igual que el prototipo).
    Proteína 2,2 g/kg al perder grasa y 1,8 g/kg si no; grasa 0,9 g/kg; el resto, carbohidratos."""
    bmr = 10 * peso_kg + 6.25 * altura_cm - 5 * edad + (5 if sexo == "hombre" else -161)
    kcal = bmr * ACTIVIDAD[actividad] + OBJETIVOS[objetivo]
    prot = peso_kg * (2.2 if objetivo == "perder grasa" else 1.8)
    grasa = peso_kg * 0.9
    carbs = max(0.0, (kcal - prot * 4 - grasa * 9) / 4)
    return PlanCalculado(round(kcal), round(prot, 1), round(carbs, 1), round(grasa, 1))


def edad_en(fecha_nacimiento: date | None, hoy: date | None = None) -> int | None:
    if fecha_nacimiento is None:
        return None
    hoy = hoy or date.today()
    return hoy.year - fecha_nacimiento.year - ((hoy.month, hoy.day) < (fecha_nacimiento.month, fecha_nacimiento.day))
