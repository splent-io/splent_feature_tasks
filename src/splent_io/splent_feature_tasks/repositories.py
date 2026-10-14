from splent_framework.db import db
from splent_framework.repositories.BaseRepository import BaseRepository

from splent_io.splent_feature_tasks.models import Seccion, Tarea


class SeccionRepository(BaseRepository):
    def __init__(self):
        super().__init__(Seccion)

    def de_calendarios(self, calendario_ids):
        if not calendario_ids:
            return []
        return Seccion.query.filter(Seccion.calendario_id.in_(calendario_ids)).all()

    def hermanas(self, calendario_id, padre_id):
        return (
            Seccion.query.filter_by(calendario_id=calendario_id, padre_id=padre_id)
            .order_by(Seccion.orden, Seccion.id)
            .all()
        )

    def ultimo_orden(self, calendario_id, padre_id):
        return (
            db.session.query(db.func.max(Seccion.orden))
            .filter_by(calendario_id=calendario_id, padre_id=padre_id)
            .scalar()
            or 0
        )


class TareaRepository(BaseRepository):
    def __init__(self):
        super().__init__(Tarea)

    def consulta(self, calendario_ids):
        """Tareas de esos calendarios: pendientes primero; dentro, en el orden en que se han
        colocado arrastrando y, a igualdad, las de fecha más cercana primero y las sin fecha al
        final; a igualdad, las más nuevas primero."""
        return Tarea.query.filter(Tarea.calendario_id.in_(calendario_ids or [-1])).order_by(
            Tarea.completada, Tarea.orden, Tarea.fecha_limite.is_(None), Tarea.fecha_limite, Tarea.creada.desc()
        )
