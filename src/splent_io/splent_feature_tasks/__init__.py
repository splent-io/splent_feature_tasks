from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_tasks import fechas
from splent_io.splent_feature_tasks.services import BuscadorTareasService, SeccionService, TareaService

tasks_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "TareaService", TareaService)
    register_service(app, "SeccionService", SeccionService)
    register_service(app, "BuscadorTareasService", BuscadorTareasService)
    # Fechas en español en las plantillas: {{ t.fecha_limite|fecha_larga }}
    app.jinja_env.filters["fecha_larga"] = fechas.fecha_larga
    app.jinja_env.filters["fecha_corta"] = fechas.fecha_corta


def inject_context_vars(app):
    return {}
