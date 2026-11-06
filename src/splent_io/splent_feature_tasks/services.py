"""Tareas y secciones. Quién ve o edita cada una depende de su calendario, según
CalendarioService (que la feature de compartir puede ampliar)."""

from flask import abort, current_app
from splent_framework.db import db
from splent_framework.services.BaseService import BaseService
from splent_framework.services.service_locator import get_service_class

from splent_io.splent_feature_tasks.models import COLOR_POR_DEFECTO, Seccion, Tarea
from splent_io.splent_feature_tasks.repositories import SeccionRepository, TareaRepository
from splent_io.splent_feature_tasks.signals import tarea_creada


def calendarios():
    """El servicio de calendarios registrado (o el que lo refine)."""
    return get_service_class(current_app, "CalendarioService")()


def ids_de(user, calendario):
    """Ids de «calendario»: uno, una lista de ellos o, si no se indica, todos los que ve el usuario."""
    if not calendario:
        return [c.id for c in calendarios().visibles(user)]
    return [c.id for c in calendario] if isinstance(calendario, list) else [calendario.id]


def en_arbol(secciones):
    """Ordena secciones como árbol: cada principal (en su orden) seguida de sus subsecciones."""
    principales = sorted((s for s in secciones if not s.padre_id), key=lambda s: (s.orden, s.nombre.lower()))
    arbol = []
    for p in principales:
        arbol.append(p)
        arbol.extend(sorted((s for s in secciones if s.padre_id == p.id), key=lambda s: (s.orden, s.nombre.lower())))
    return arbol


def sin_principales_repetidas(secciones):
    """Las secciones de una tarea sin las principales que ya van en una subsección suya (con
    «Uni › Teoría» sobra «Uni»), en el orden del árbol. Una tarea puede estar en una subsección
    sin estar en su principal."""
    con_sub = {s.padre_id for s in secciones if s.padre_id}
    return sorted((s for s in secciones if s.id not in con_sub),
                  key=lambda s: ((s.padre or s).orden, (s.padre or s).nombre.lower(), s.orden, s.nombre.lower()))


def reordenar(objetos, ids):
    """Guarda en .orden la posición de cada objeto según la lista de ids (los que no estén
    en ella van detrás, en el orden que tenían)."""
    por_id = {str(o.id): o for o in objetos}
    ordenados = [por_id.pop(str(i)) for i in ids if str(i) in por_id] + list(por_id.values())
    for n, o in enumerate(ordenados, 1):
        o.orden = n
    db.session.commit()


class SeccionService(BaseService):
    def __init__(self):
        super().__init__(SeccionRepository())

    def visibles(self, user, calendario=None):
        return en_arbol(self.repository.de_calendarios(ids_de(user, calendario)))

    def editable_or_404(self, user, seccion_id):
        seccion = self.repository.get_by_id(seccion_id)
        if seccion is None or not calendarios().es_editable(user, seccion.calendario):
            abort(404)
        return seccion

    def _nombre_repetido(self, calendario, padre, nombre, excluir_id=None):
        hermanas = padre.subsecciones if padre else [s for s in calendario.secciones if not s.padre_id]
        return any(s.nombre.lower() == nombre.lower() and s.id != excluir_id for s in hermanas)

    def crear(self, calendario, nombre, color=None, padre=None):
        """Devuelve (sección, None) o (None, mensaje de error)."""
        nombre = (nombre or "").strip()[:30]
        if not nombre:
            return None, "Escribe un nombre para la sección."
        if padre is not None and (padre.calendario_id != calendario.id or padre.padre_id):
            return None, "Elige una sección principal de este calendario."
        if self._nombre_repetido(calendario, padre, nombre):
            return None, (f"Ya hay una subsección con ese nombre en {padre.nombre}." if padre
                          else f"Ya hay una sección con ese nombre en «{calendario.nombre}».")
        padre_id = padre.id if padre else None
        seccion = self.create(
            calendario_id=calendario.id, nombre=nombre, color=color or COLOR_POR_DEFECTO, padre_id=padre_id,
            orden=self.repository.ultimo_orden(calendario.id, padre_id) + 1,  # al final de sus hermanas
        )
        return seccion, None

    def buscar_o_crear(self, calendario, nombre, color=None, padre=None):
        """La sección con ese nombre (sin distinguir mayúsculas) o una nueva."""
        nombre = (nombre or "").strip()
        hermanas = padre.subsecciones if padre else [s for s in calendario.secciones if not s.padre_id]
        existente = next((s for s in hermanas if s.nombre.lower() == nombre.lower()), None)
        return existente or self.crear(calendario, nombre, color, padre)[0]

    def actualizar(self, seccion, nombre, color):
        """Nombre y color en línea. Devuelve un mensaje de error o None."""
        nombre = (nombre or "").strip()[:30]
        if not nombre:
            return "Escribe un nombre para la sección."
        if self._nombre_repetido(seccion.calendario, seccion.padre, nombre, excluir_id=seccion.id):
            return (f"Ya hay una subsección con ese nombre en {seccion.padre.nombre}." if seccion.padre_id
                    else f"Ya hay una sección con ese nombre en «{seccion.calendario.nombre}».")
        self.update(seccion.id, nombre=nombre, color=color or seccion.color)
        return None

    def mover(self, seccion, direccion):
        """Sube o baja una sección un puesto entre sus hermanas."""
        hermanas = self.repository.hermanas(seccion.calendario_id, seccion.padre_id)
        i = hermanas.index(seccion)
        j = i - 1 if direccion == "arriba" else i + 1
        if 0 <= j < len(hermanas):
            hermanas[i], hermanas[j] = hermanas[j], hermanas[i]
        reordenar(hermanas, [h.id for h in hermanas])

    def ordenar(self, user, ids):
        """Nuevo orden tras arrastrar: ids de secciones hermanas en su orden nuevo."""
        if not ids or not str(ids[0]).isdigit():
            abort(404)
        primera = self.editable_or_404(user, int(ids[0]))
        reordenar(self.repository.hermanas(primera.calendario_id, primera.padre_id), ids)

    def borrar(self, seccion):
        """Borra la sección y sus subsecciones; las tareas se quedan (sin esa sección)."""
        db.session.delete(seccion)
        db.session.commit()


class BuscadorTareasService:
    """El buscador de la lista de tareas. Va aparte de TareaService para que una feature pueda
    buscar de otra forma sin chocar con las que ya refinan ese servicio."""

    def filtrar(self, consulta, texto, user, calendario=None):
        """Deja en la consulta las tareas que contienen lo buscado en el título o la descripción."""
        return consulta.filter(Tarea.titulo.ilike(f"%{texto}%") | Tarea.descripcion.ilike(f"%{texto}%"))


class TareaService(BaseService):
    def __init__(self):
        super().__init__(TareaRepository())

    def consulta_visibles(self, user, calendario=None):
        return self.repository.consulta(ids_de(user, calendario))

    def editable_or_404(self, user, tarea_id):
        tarea = self.repository.get_by_id(tarea_id)
        if tarea is None or not calendarios().es_editable(user, tarea.calendario):
            abort(404)
        return tarea

    def mover(self, user, tarea_id, origen, destino, ids):
        """Tras arrastrar una tarea en la lista: si cambia de lista, pasa de la sección «origen» a
        «destino» (ids o "" para las tareas sin sección, arriba del calendario), y la lista de
        destino queda en el orden «ids»."""
        tarea = self.editable_or_404(user, tarea_id)
        suyas = {str(s.id): s for s in tarea.calendario.secciones}

        def seccion(valor):
            if not valor:
                return None
            if valor not in suyas:  # solo se mueve entre secciones de su calendario
                abort(404)
            return suyas[valor]

        o, d = seccion(origen), seccion(destino)
        if o is not d:
            if d is None:
                tarea.secciones = []
            else:
                if o in tarea.secciones:
                    tarea.secciones.remove(o)
                # sale de una subsección hacia fuera de su sección: deja también la sección principal
                if o is not None and o.padre in tarea.secciones and o.padre_id not in (d.id, d.padre_id):
                    tarea.secciones.remove(o.padre)
                if d not in tarea.secciones:
                    tarea.secciones.append(d)
        reordenar(Tarea.query.filter(Tarea.calendario_id == tarea.calendario_id,
                                     Tarea.id.in_([int(i) for i in ids if str(i).isdigit()] or [-1])).all(), ids)

    def marcar(self, user, tareas):
        """Añade a cada tarea t.editable (False si su calendario es de otra persona y solo se
        puede ver) y t.chips: sus secciones sin las principales que ya van en una subsección
        suya (con «Uni › Teoría» sobra «Uni»)."""
        tareas = list(tareas)
        editables = {c.id for c in calendarios().editables(user)}
        for t in tareas:
            t.editable = t.calendario_id in editables
            t.chips = sin_principales_repetidas(t.secciones)
        return tareas

    def guardar(self, tarea, user, datos, secciones, extra=None):
        """Crea (tarea=None) o actualiza una tarea con los datos limpios del formulario. «extra»
        son los campos del formulario que no son de la tarea: los que añaden otras features por
        el hook tasks.tarea.propiedades, para que las que refinan este servicio los lean."""
        completada_antes = bool(tarea and tarea.completada)
        nueva = tarea is None
        if nueva:
            tarea = Tarea(user_id=user.id)
            db.session.add(tarea)
        for campo in ("titulo", "descripcion", "calendario_id", "fecha_limite", "inicio", "fin", "completada"):
            if campo in datos:
                setattr(tarea, campo, datos[campo])
        tarea.secciones = secciones
        db.session.commit()
        self.guardar_extra(tarea, extra)
        if nueva:
            tarea_creada.send(current_app._get_current_object(), tarea=tarea, autor=user)
        if tarea.completada and not completada_antes:
            self.al_completar(tarea)
        return tarea

    def guardar_extra(self, tarea, extra):
        """Guarda los campos que otras features añaden al formulario (se llama con la tarea ya
        guardada y antes de al_completar). Aquí no hay ninguno."""

    def alternar(self, tarea):
        tarea.completada = not tarea.completada
        db.session.commit()
        if tarea.completada:
            self.al_completar(tarea)

    def al_completar(self, tarea):
        """Se llama cuando una tarea pasa a completada (para que las features que refinan este
        servicio reaccionen, p. ej. creando la siguiente repetición)."""

    def previsiones(self, user, calendario, desde, hasta):
        """Tareas que aún no existen pero se ven en el calendario entre dos días (p. ej. las
        próximas repeticiones), con .prevision = True. Aquí ninguna: las añade quien refine."""
        return []

    def borrar(self, tarea):
        db.session.delete(tarea)
        db.session.commit()
