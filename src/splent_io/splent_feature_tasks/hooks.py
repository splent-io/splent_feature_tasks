"""Enlace «Tareas» en la barra superior y «N tareas» + «Ver» en cada calendario de /calendarios/."""

from flask import render_template
from splent_framework.hooks.template_hooks import register_template_hook


def nav_tareas():
    return render_template("hooks/nav_tareas.html")


def calendario_contador(calendario):
    n = len(calendario.tareas)
    return f"{n} tarea{'' if n == 1 else 's'}"


def calendario_ver(calendario):
    return render_template("hooks/calendario_fila.html", c=calendario)


register_template_hook("calendars.nav", nav_tareas, order=10)  # Tareas · Calendario · Notas · Mis calendarios
register_template_hook("calendars.calendario.contador", calendario_contador, order=10)
register_template_hook("calendars.calendario.acciones", calendario_ver, order=10)
