"""Fechas en español y «ahora» en la hora de Madrid.

Las fechas se guardan sin zona horaria, en hora local (es lo que envía un
<input type="datetime-local">).
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("Europe/Madrid")

DIAS_ABREV = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
DIAS_CABECERA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
MESES_ABREV = ["", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
# Años que se pueden mostrar en los calendarios (evita errores con fechas fuera de rango)
ANIO_MIN, ANIO_MAX = 1900, 2200


def ahora():
    """Fecha y hora actuales en Madrid, sin zona (como las guardadas)."""
    return datetime.now(ZONA).replace(tzinfo=None)


def hoy():
    return ahora().date()


def dia_mes(momento):
    """«jue 8 Oct»"""
    return f"{DIAS_ABREV[momento.weekday()]} {momento.day} {MESES_ABREV[momento.month]}"


def fecha_larga(momento):
    """«jue 8 Oct 2026, 07:45» (formato de la fecha de una tarea en la lista)."""
    return f"{dia_mes(momento)} {momento.year}, {momento:%H:%M}"


def fecha_corta(momento):
    """«jue 8 Oct, 07:45»"""
    return f"{dia_mes(momento)}, {momento:%H:%M}"


def nombre_dia(dia, referencia=None):
    """«Hoy», «Mañana», «Ayer» o «Viernes 9 de octubre» (con el año si no es el actual)."""
    referencia = referencia or hoy()
    if dia == referencia:
        return "Hoy"
    if dia == referencia + timedelta(days=1):
        return "Mañana"
    if dia == referencia - timedelta(days=1):
        return "Ayer"
    texto = f"{DIAS[dia.weekday()]} {dia.day} de {MESES[dia.month]}"
    if dia.year != referencia.year:
        texto += f" de {dia.year}"
    return texto.capitalize()


def leer_fecha_hora(texto):
    """«2026-10-15T09:00» → datetime, o None si no es válida."""
    try:
        return datetime.strptime(texto or "", "%Y-%m-%dT%H:%M")
    except ValueError:
        return None
