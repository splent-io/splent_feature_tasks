"""Cómo se reparten las tareas en pantalla: por sección (con subsecciones), por día, y en los
días de un mes de calendario. Funciones puras sobre listas."""

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

from flask import url_for
from splent_framework.db import db

from splent_io.splent_feature_tasks.fechas import DIAS_CABECERA, MESES, hoy, nombre_dia
from splent_io.splent_feature_tasks.models import Tarea
from splent_io.splent_feature_tasks.services import sin_principales_repetidas


def agrupar_por_seccion(tareas, secciones, seccion_id, mostrar_vacias=False):
    """Un grupo por sección principal (en su orden), con sus subsecciones como subgrupos (una
    tarea con varias secciones aparece en cada una). Las tareas sin sección van primero, en un grupo
    sin sección (seccion=None) que se pinta sin cabecera, arriba del calendario. Con mostrar_vacias
    salen también las secciones sin tareas (para poder añadirles tareas, como en Asana). Si se
    filtra por una sección, solo sale esa (y si es una subsección, dentro de su sección principal)."""
    por_seccion = defaultdict(list)
    sin_seccion = []
    for t in tareas:
        ids = [s.id for s in t.secciones]
        for sid in ids:
            por_seccion[sid].append(t)
        if not ids:
            sin_seccion.append(t)
    filtro = int(seccion_id) if str(seccion_id).isdigit() else None

    grupos = []
    if sin_seccion:
        grupos.append({"seccion": None, "tareas": sin_seccion, "subgrupos": [], "total": len(sin_seccion)})
    for s in secciones:
        if s.padre_id:
            continue
        subgrupos = [{"seccion": sub, "tareas": por_seccion[sub.id], "total": len(por_seccion[sub.id])}
                     for sub in secciones
                     if sub.padre_id == s.id and (por_seccion[sub.id] or mostrar_vacias)
                     and filtro in (None, s.id, sub.id)]
        # Las que están también en una subsección suya solo salen en la subsección
        ids_subs = {sub.id for sub in secciones if sub.padre_id == s.id}
        directas = [t for t in por_seccion[s.id] if not ids_subs & {x.id for x in t.secciones}]
        if filtro not in (None, s.id):
            directas = []
        if directas or any(g["tareas"] for g in subgrupos) or (mostrar_vacias and filtro is None):
            total = len({t.id for t in directas} | {t.id for g in subgrupos for t in g["tareas"]})
            grupos.append({"seccion": s, "tareas": directas, "subgrupos": subgrupos, "total": total})
    return grupos


def agrupar_por_dia(tareas):
    """Un grupo por día: el de inicio del horario si lo tiene, si no el de la fecha límite.
    Las tareas sin ninguna fecha van a «Sin fecha», al final."""
    referencia = hoy()
    por_dia = defaultdict(list)
    sin_fecha = []
    for t in tareas:
        momento = t.inicio or t.fecha_limite
        if momento:
            por_dia[momento.date()].append((momento.time(), t))
        else:
            sin_fecha.append(t)
    grupos = [{"titulo": nombre_dia(d, referencia), "hoy": d == referencia, "total": len(por_dia[d]),
               "id": f"dia-{d:%Y-%m-%d}", "tareas": [t for _, t in sorted(por_dia[d], key=lambda par: par[0])]}
              for d in sorted(por_dia)]
    if sin_fecha:
        grupos.append({"titulo": "Sin fecha", "tareas": sin_fecha, "total": len(sin_fecha), "id": "sin-fecha"})
    return grupos


def tareas_entre(consulta, desde, hasta):
    """Tareas con fecha límite o con horario que caen (o se solapan) entre dos días."""
    ini = datetime.combine(desde, datetime.min.time())
    fin = datetime.combine(hasta + timedelta(days=1), datetime.min.time())
    return consulta.filter(db.or_(
        db.and_(Tarea.fecha_limite >= ini, Tarea.fecha_limite < fin),
        db.and_(Tarea.inicio < fin, Tarea.fin >= ini),
        db.and_(Tarea.inicio >= ini, Tarea.inicio < fin, Tarea.fin.is_(None)),
    ))


def entradas_por_dia(tareas, desde, hasta):
    """Reparte las tareas en los días del calendario: el día (o días) de su horario y el de
    su fecha límite. Si coinciden, sale una sola entrada marcada como límite."""
    por_dia = defaultdict(list)
    for t in tareas:
        entradas = {}
        if t.inicio:
            ini, fin = t.inicio, t.fin
            d, ultimo = max(ini.date(), desde), min((fin or ini).date(), hasta)
            while d <= ultimo:
                if d == ini.date():
                    if fin and fin.date() == d:
                        hora = f"{ini:%H:%M}–{fin:%H:%M}"
                    else:
                        hora = f"{ini:%H:%M}" + (" →" if fin else "")
                    orden = ini.time()
                else:
                    hora = f"→ {fin:%H:%M}" if d == fin.date() else "todo el día"
                    orden = datetime.min.time()
                entradas[d] = {"tarea": t, "hora": hora, "limite": False, "orden": orden}
                d += timedelta(days=1)
        if t.fecha_limite:
            limite = t.fecha_limite
            if desde <= limite.date() <= hasta:
                if limite.date() in entradas:
                    entradas[limite.date()]["limite"] = True
                else:
                    entradas[limite.date()] = {"tarea": t, "hora": f"{limite:%H:%M}", "limite": True,
                                               "orden": limite.time()}
        for d, entrada in entradas.items():
            por_dia[d].append(entrada)
    for entradas in por_dia.values():
        entradas.sort(key=lambda e: e["orden"])
    return por_dia


def mes_calendario(servicio, user, anio, mes, seleccionada=None, calendario=None):
    """Contexto de un mes de calendario (semanas, tareas por día...); con «calendario», solo
    sus tareas. «servicio» es el TareaService."""
    referencia = hoy()
    semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(anio, mes)
    inicio, fin = semanas[0][0], semanas[-1][-1]

    tareas_mes = servicio.marcar(user, tareas_entre(servicio.consulta_visibles(user, calendario), inicio, fin))
    por_dia = entradas_por_dia(tareas_mes + servicio.previsiones(user, calendario, inicio, fin), inicio, fin)

    filas = [[{"fecha": d, "entradas": por_dia.get(d, []), "otro_mes": d.month != mes,
               "hoy": d == referencia, "seleccionada": d == seleccionada}
              for d in semana] for semana in semanas]

    anterior = date(anio - 1, 12, 1) if mes == 1 else date(anio, mes - 1, 1)
    siguiente = date(anio + 1, 1, 1) if mes == 12 else date(anio, mes + 1, 1)
    return {"filas": filas, "dias": DIAS_CABECERA, "nombre_mes": MESES[mes].capitalize(), "anio": anio,
            "mes": mes, "anterior": anterior, "siguiente": siguiente, "hoy": referencia}


def migas_tarea(tarea, titulo, volver, dia=None):
    """Ruta de migas de una tarea (o de una nueva, con tarea=None), según de dónde se venga:
    Tareas › calendario › sección › tarea, o Calendario › día › calendario (sección) › tarea."""
    tramos = []
    secciones = sin_principales_repetidas(tarea.secciones) if tarea else []
    if volver.startswith("/calendario"):
        calendario = url_for("calendar_view.calendario")
        tramos.append(("Calendario", volver))
        if dia:
            tramos.append((nombre_dia(dia), url_for("calendar_view.calendario", anio=dia.year, mes=dia.month)))
        if tarea:
            nombres = ", ".join(s.nombre_completo for s in secciones)
            texto = f"{tarea.calendario.nombre} ({nombres})" if nombres else tarea.calendario.nombre
            tramos.append((texto, f"{calendario}?cal={tarea.calendario_id}"))
    else:
        lista = url_for("tasks.tareas")
        tramos.append(("Tareas", volver))

        def en_lista(seccion):
            return f"{lista}?cal={seccion.calendario_id}&vista=secciones&estado=todas&seccion={seccion.id}"

        if tarea:
            tramos.append((tarea.calendario.nombre, f"{lista}?cal={tarea.calendario_id}&vista=secciones"))
        if len(secciones) == 1:
            if secciones[0].padre_id:
                tramos.append((secciones[0].padre.nombre, en_lista(secciones[0].padre)))
            tramos.append((secciones[0].nombre, en_lista(secciones[0])))
        elif secciones:  # varias a la vez no son una jerarquía: van juntas en un tramo
            tramos.append([(s.nombre_completo, en_lista(s)) for s in secciones])
    tramos.append((tarea.titulo if tarea else titulo, None))
    return tramos
