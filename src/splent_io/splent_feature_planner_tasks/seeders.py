from splent_framework.seeders.BaseSeeder import BaseSeeder

from splent_io.splent_feature_planner_calendars.models import Calendario
from splent_io.splent_feature_planner_tasks.models import Seccion, Tarea


class TareasSeeder(BaseSeeder):
    """Unas secciones y tareas de ejemplo en el primer calendario de cada usuario sembrado."""

    def run(self):
        for calendario in Calendario.query.all():
            if Seccion.query.filter_by(calendario_id=calendario.id).first():
                continue
            uni = Seccion(calendario_id=calendario.id, nombre="Universidad", color="#1d4ed8", orden=1)
            casa = Seccion(calendario_id=calendario.id, nombre="Casa", color="#15803d", orden=2)
            self.seed([uni, casa])
            self.seed([
                Tarea(user_id=calendario.user_id, calendario_id=calendario.id, titulo="Entregar práctica",
                      secciones=[uni]),
                Tarea(user_id=calendario.user_id, calendario_id=calendario.id, titulo="Poner lavadora",
                      secciones=[casa]),
            ])
