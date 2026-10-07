from splent_framework.fixtures.fixtures import *  # noqa: F401,F403
import pytest

from splent_framework.db import db
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_planner_calendars.models import Calendario
from splent_io.splent_feature_planner_tasks.models import Seccion, Tarea


def crear(objeto):
    db.session.add(objeto)
    db.session.commit()
    return objeto


def usuario(email):
    u = User(email=email, active=True)
    u.set_password("test1234")
    return crear(u)


def seccion(calendario, nombre, padre=None, orden=0, color="#780000"):
    return crear(Seccion(calendario_id=calendario.id, nombre=nombre, padre_id=padre.id if padre else None,
                         orden=orden, color=color))


def tarea(calendario, titulo, secciones=(), **campos):
    return crear(Tarea(user_id=calendario.user_id, calendario_id=calendario.id, titulo=titulo,
                       secciones=list(secciones), **campos))


@pytest.fixture(scope="function")
def cliente(test_client):
    """Ana (calendario «Personal») y Luis (calendario «De Luis»), base de datos limpia."""
    with test_client.application.app_context():
        ana, luis = usuario("ana@example.com"), usuario("luis@example.com")
        crear(Calendario(user_id=ana.id, nombre="Personal"))
        crear(Calendario(user_id=luis.id, nombre="De Luis"))
    yield test_client


@pytest.fixture
def ids(cliente):
    """Ids de los calendarios de ana y luis."""
    with cliente.application.app_context():
        return {c.nombre: c.id for c in Calendario.query.all()}
