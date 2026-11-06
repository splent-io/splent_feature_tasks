from datetime import datetime

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from splent_framework.services.service_locator import service_proxy
from splent_io.splent_feature_auth.decorators import login_required
from splent_io.splent_feature_calendars.utils import calendario_activo, calendarios_elegidos, url_siguiente

from splent_io.splent_feature_tasks import tasks_bp
from splent_io.splent_feature_tasks.fechas import ANIO_MAX, ANIO_MIN, hoy
from splent_io.splent_feature_tasks.forms import TareaForm
from splent_io.splent_feature_tasks.models import Tarea
from splent_io.splent_feature_tasks.vistas import agrupar_por_dia, agrupar_por_seccion, mes_calendario, migas_tarea

# Por el localizador de servicios, para que otras features puedan refinarlos
calendarios = service_proxy("CalendarioService")
tareas_srv = service_proxy("TareaService")
secciones_srv = service_proxy("SeccionService")
buscador_srv = service_proxy("BuscadorTareasService")

INICIO = "tasks.tareas"


# ---------- Lista de tareas ----------

@tasks_bp.route("/tareas/", methods=["GET"])
@login_required
def tareas():
    elegidos, cals = calendarios_elegidos(calendarios, current_user)
    activo = elegidos[0] if len(elegidos) == 1 else None
    consulta = tareas_srv.consulta_visibles(current_user, elegidos) if cals else None

    estado = request.args.get("estado", "pendientes")
    seccion_id = request.args.get("seccion", "")
    q = request.args.get("q", "").strip()
    lista = []
    if consulta is not None:
        if estado == "pendientes":
            consulta = consulta.filter(Tarea.completada.is_(False))
        elif estado == "completadas":
            consulta = consulta.filter(Tarea.completada.is_(True))
        if q:
            consulta = buscador_srv.filtrar(consulta, q, current_user, elegidos)
        lista = consulta.all()
        if seccion_id.isdigit():  # la sección o cualquiera de sus subsecciones
            sid = int(seccion_id)
            lista = [t for t in lista if any(s.id == sid or s.padre_id == sid for s in t.secciones)]
        lista = tareas_srv.marcar(current_user, lista)

    # Vista elegida (por calendario o por día); se recuerda en la sesión
    vista = request.args.get("vista")
    if vista in ("secciones", "dias"):
        session["vista_tareas"] = vista
    else:
        vista = session.get("vista_tareas", "secciones")

    secciones = secciones_srv.visibles(current_user, elegidos) if cals else []
    # Buscando o filtrando por sección solo salen los grupos con resultados
    filtrando = bool(q or seccion_id.isdigit())

    bloques = []
    if vista == "dias":
        grupos = agrupar_por_dia(lista)
    else:
        # Un bloque por calendario (o solo por los elegidos), con sus secciones
        for c in elegidos or cals:
            grupos_cal = agrupar_por_seccion(
                [t for t in lista if t.calendario_id == c.id], [s for s in secciones if s.calendario_id == c.id],
                seccion_id, mostrar_vacias=not filtrando)
            if grupos_cal or not filtrando:
                bloques.append({"calendario": c, "grupos": grupos_cal})
        grupos = [g for b in bloques for g in b["grupos"]]

    return render_template("tasks/tareas.html", grupos=grupos, bloques=bloques, vista=vista,
                           activo=activo, elegidos=elegidos, calendarios=cals, secciones=secciones, estado=estado,
                           seccion_id=seccion_id, q=q, filtrando=filtrando,
                           # En «Por día» con varios calendarios, cada tarea indica el suyo
                           mostrar_calendario=vista == "dias" and not activo and len(cals) > 1)


# ---------- Nueva / editar / borrar / completar ----------

def _calendario_para_formulario(form):
    """Mes del calendario lateral del formulario: el de la fecha elegida, o ?mes=AAAA-MM, o el actual."""
    seleccionada = form.fecha_limite.data.date() if form.fecha_limite.data else None
    referencia = hoy()
    anio, mes = (seleccionada.year, seleccionada.month) if seleccionada else (referencia.year, referencia.month)
    try:
        anio_q, mes_q = (int(x) for x in request.args.get("mes", "").split("-"))
        if 1 <= mes_q <= 12:
            anio, mes = anio_q, mes_q
    except ValueError:
        pass
    if not ANIO_MIN <= anio <= ANIO_MAX:
        anio, mes = referencia.year, referencia.month
    return mes_calendario(tareas_srv, current_user, anio, mes, seleccionada)


def _dia_de(tarea=None):
    """Día por el que se ha llegado a una tarea desde el calendario: una tarea puede salir en varios,
    así que el enlace dice cuál (?dia=2026-10-05, o ?fecha= al crearla). Si no, el suyo."""
    texto = request.args.get("dia") or request.args.get("fecha") or ""
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        momento = tarea and (tarea.inicio or tarea.fecha_limite)
        return momento.date() if momento else None


def _formulario(editables):
    secciones = [s for s in secciones_srv.visibles(current_user) if s.calendario_id in {c.id for c in editables}]
    return TareaForm().preparar(editables, secciones)


def _guardar(form, tarea=None):
    """Guarda la tarea del formulario, con la sección nueva si se escribió una."""
    por_id = {s.id: s for s in form.secciones_editables}
    seleccion = [por_id[i] for i in form.secciones.data or [] if i in por_id]
    datos = {"titulo": form.titulo.data.strip(), "descripcion": form.descripcion.data or "",
             "calendario_id": form.calendario.data, "fecha_limite": form.fecha_limite.data,
             "inicio": form.inicio.data, "fin": form.fin.data}
    if tarea is not None:
        datos["completada"] = form.completada.data
    nombre = (form.nueva_seccion.data or "").strip()
    if nombre:
        calendario = next(c for c in form.calendarios_editables if c.id == form.calendario.data)
        nueva = secciones_srv.buscar_o_crear(calendario, nombre, form.nueva_seccion_color.data,
                                             por_id.get(form.nueva_seccion_padre.data))
        if nueva and nueva not in seleccion:
            seleccion.append(nueva)
    return tareas_srv.guardar(tarea, current_user, datos, seleccion, extra=request.form)


@tasks_bp.route("/tareas/nueva/", methods=["GET", "POST"])
@login_required
def tarea_crear():
    activo, cals = calendario_activo(calendarios, current_user)
    editables = [c for c in cals if c.editable]
    if not editables:
        # Toda tarea va en un calendario: si se han eliminado todos, primero hay que crear uno
        flash("Para crear tareas necesitas un calendario. Crea uno aquí.", "info")
        return redirect(url_for("calendars.index"))
    form = _formulario(editables)
    if request.method == "GET":
        form.calendario.data = activo.id if activo and activo.editable else editables[0].id
        # Desde el calendario: /tareas/nueva/?fecha=2026-10-05
        try:
            form.fecha_limite.data = datetime.strptime(request.args.get("fecha", ""), "%Y-%m-%d").replace(hour=23, minute=59)
        except ValueError:
            pass
        # Desde el + de la lista: ?seccion=3 o ?calendario=2 (sin sección)
        if request.args.get("calendario", "").isdigit() and int(request.args["calendario"]) in {c.id for c in editables}:
            form.calendario.data = int(request.args["calendario"])
        seccion = next((s for s in form.secciones_editables if str(s.id) == request.args.get("seccion")), None)
        if seccion:
            form.calendario.data, form.secciones.data = seccion.calendario_id, [seccion.id]
    elif form.validate_on_submit():
        _guardar(form)
        flash("Tarea creada.", "success")
        return redirect(url_siguiente(INICIO))
    volver = url_siguiente(INICIO)
    return render_template("tasks/tarea_form.html", form=form, titulo="Nueva tarea", volver=volver,
                           tramos=migas_tarea(None, "Nueva tarea", volver, _dia_de()),
                           cal=_calendario_para_formulario(form))


@tasks_bp.route("/tareas/<int:tarea_id>/editar/", methods=["GET", "POST"])
@login_required
def tarea_editar(tarea_id):
    tarea = tareas_srv.editable_or_404(current_user, tarea_id)
    editables = [c for c in calendarios.con_marcas(current_user) if c.editable]
    form = _formulario(editables)
    if request.method == "GET":
        for campo in ("titulo", "descripcion", "fecha_limite", "inicio", "fin", "completada"):
            getattr(form, campo).data = getattr(tarea, campo)
        form.calendario.data = tarea.calendario_id
        form.secciones.data = [s.id for s in tarea.secciones]
    elif form.validate_on_submit():
        _guardar(form, tarea)
        flash("Tarea actualizada.", "success")
        return redirect(url_siguiente(INICIO))
    volver = url_siguiente(INICIO)
    return render_template("tasks/tarea_form.html", form=form, titulo="Editar tarea", tarea=tarea, volver=volver,
                           tramos=migas_tarea(tarea, "Editar tarea", volver, _dia_de(tarea)),
                           cal=_calendario_para_formulario(form))


@tasks_bp.route("/tareas/<int:tarea_id>/borrar/", methods=["GET", "POST"])
@login_required
def tarea_borrar(tarea_id):
    tarea = tareas_srv.editable_or_404(current_user, tarea_id)
    if request.method == "POST":
        tareas_srv.borrar(tarea)
        flash("Tarea eliminada.", "success")
        return redirect(url_siguiente(INICIO))
    return render_template("calendars/confirmar_borrar.html", objeto=tarea.titulo, tipo="la tarea",
                           volver=url_for(INICIO))


@tasks_bp.route("/tareas/<int:tarea_id>/toggle/", methods=["POST"])
@login_required
def tarea_toggle(tarea_id):
    tareas_srv.alternar(tareas_srv.editable_or_404(current_user, tarea_id))
    return redirect(url_siguiente(INICIO))


@tasks_bp.route("/tareas/mover/", methods=["POST"])
@login_required
def tareas_mover():
    """Tras arrastrar una tarea (calendars.js): de qué sección sale, a cuál va y el nuevo orden."""
    f = request.form
    if not f.get("tarea", "").isdigit():
        return "", 404
    tareas_srv.mover(current_user, int(f["tarea"]), f.get("origen", ""), f.get("destino", ""), f.getlist("orden"))
    return "", 204


# ---------- Secciones (se gestionan desde la propia lista de tareas) ----------

def _errores(error):
    if error:
        flash(error, "error")


@tasks_bp.route("/secciones/", methods=["GET"])
@login_required
def secciones():
    """La antigua página de secciones: todo está en la lista de tareas."""
    return redirect(url_for(INICIO))


@tasks_bp.route("/secciones/nueva/", methods=["POST"])
@login_required
def seccion_crear():
    """«+ Añadir sección» al final de un calendario o «Nueva subsección» en el menú de una sección."""
    cid = request.form.get("calendario", "")
    calendario = next((c for c in calendarios.editables(current_user) if str(c.id) == cid), None)
    if calendario is None:
        return "", 404
    padre = None
    if request.form.get("padre", "").isdigit():
        padre = secciones_srv.editable_or_404(current_user, int(request.form["padre"]))
    seccion, error = secciones_srv.crear(calendario, request.form.get("nombre"), request.form.get("color"), padre)
    if seccion:
        flash("Subsección creada." if seccion.padre_id else "Sección creada.", "success")
    _errores(error)
    return redirect(url_siguiente(INICIO))


@tasks_bp.route("/secciones/ordenar/", methods=["POST"])
@login_required
def secciones_ordenar():
    """Nuevo orden tras arrastrar (calendars.js): ids de secciones hermanas en su orden nuevo."""
    secciones_srv.ordenar(current_user, request.form.getlist("orden"))
    return "", 204


@tasks_bp.route("/secciones/<int:seccion_id>/actualizar/", methods=["POST"])
@login_required
def seccion_actualizar(seccion_id):
    """Edición en línea: guarda nombre/color desde la cabecera de la sección."""
    seccion = secciones_srv.editable_or_404(current_user, seccion_id)
    _errores(secciones_srv.actualizar(seccion, request.form.get("nombre"), request.form.get("color")))
    return redirect(url_siguiente(INICIO))


@tasks_bp.route("/secciones/<int:seccion_id>/mover/", methods=["POST"])
@login_required
def seccion_mover(seccion_id):
    secciones_srv.mover(secciones_srv.editable_or_404(current_user, seccion_id), request.form.get("direccion"))
    return redirect(url_siguiente(INICIO))


@tasks_bp.route("/secciones/<int:seccion_id>/borrar/", methods=["GET", "POST"])
@login_required
def seccion_borrar(seccion_id):
    seccion = secciones_srv.editable_or_404(current_user, seccion_id)
    if request.method == "POST":
        secciones_srv.borrar(seccion)
        flash("Sección eliminada.", "success")
        return redirect(url_siguiente(INICIO))
    return render_template("calendars/confirmar_borrar.html", objeto=seccion.nombre_completo,
                           tipo="la sección", volver=url_for(INICIO))
