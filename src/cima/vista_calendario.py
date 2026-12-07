"""Cuadrícula mensual en HTML (una tabla mantiene las 7 columnas también en el móvil)."""
from __future__ import annotations

import calendar
from datetime import date
from html import escape

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["L", "M", "X", "J", "V", "S", "D"]

ESTILO = """<style>
.cal{width:100%;border-collapse:collapse;table-layout:fixed;font-size:.8rem}
.cal th{padding:4px 0;color:#888;font-weight:600;text-align:center}
.cal td{border:1px solid rgba(128,128,128,.25);vertical-align:top;height:3.6rem;padding:2px 3px;overflow:hidden}
.cal .n{font-weight:600}
.cal .fuera{opacity:.25}
.cal .hoy{outline:2px solid #e0484f;outline-offset:-2px;border-radius:4px}
.cal .m{line-height:1.15;word-break:break-word}
</style>"""


def html_mes(anio: int, mes: int, marcas: dict[date, list[str]], hoy: date | None = None) -> str:
    """marcas: {día: ["🏋️", "📌", ...]} — iconos ya decididos fuera de aquí."""
    hoy = hoy or date.today()
    filas = []
    for semana in calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes):
        celdas = []
        for d in semana:
            clases = []
            if d.month != mes:
                clases.append("fuera")
            if d == hoy:
                clases.append("hoy")
            iconos = "".join(escape(i) for i in marcas.get(d, []))
            celdas.append(f'<td class="{" ".join(clases)}"><div class="n">{d.day}</div>'
                          f'<div class="m">{iconos}</div></td>')
        filas.append("<tr>" + "".join(celdas) + "</tr>")
    cab = "".join(f"<th>{d}</th>" for d in DIAS)
    return f'{ESTILO}<table class="cal"><tr>{cab}</tr>{"".join(filas)}</table>'


def limites_cuadricula(anio: int, mes: int) -> tuple[date, date]:
    semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes)
    return semanas[0][0], semanas[-1][-1]


def mes_siguiente(anio: int, mes: int, paso: int) -> tuple[int, int]:
    total = anio * 12 + (mes - 1) + paso
    return total // 12, total % 12 + 1
