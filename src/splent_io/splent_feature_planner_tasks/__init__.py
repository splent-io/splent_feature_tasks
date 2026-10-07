from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_planner_tasks import fechas
from splent_io.splent_feature_planner_tasks.services import SeccionService, TareaService

planner_tasks_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "TareaService", TareaService)
    register_service(app, "SeccionService", SeccionService)
    # Fechas en español en las plantillas: {{ t.fecha_limite|fecha_larga }}
    app.jinja_env.filters["fecha_larga"] = fechas.fecha_larga
    app.jinja_env.filters["fecha_corta"] = fechas.fecha_corta


def inject_context_vars(app):
    return {}
