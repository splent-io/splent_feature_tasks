"""Servicios de secciones y tareas contra la base de datos de pruebas."""

from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_planner_calendars.models import Calendario
from splent_io.splent_feature_planner_tasks.models import Seccion, Tarea
from splent_io.splent_feature_planner_tasks.services import SeccionService, TareaService
from splent_io.splent_feature_planner_tasks.tests.conftest import seccion, tarea


def test_secciones_crear_ordenar_y_borrar(cliente):
    with cliente.application.app_context():
        personal = Calendario.query.filter_by(nombre="Personal").first()
        srv = SeccionService()
        a, _ = srv.crear(personal, "A")
        b, _ = srv.crear(personal, "B")
        assert (a.orden, b.orden) == (1, 2)  # las nuevas van al final
        _, error = srv.crear(personal, "a")
        assert error == "Ya hay una sección con ese nombre en «Personal»."
        sub, _ = srv.crear(personal, "Sub", padre=a)
        _, error = srv.crear(personal, "X", padre=sub)  # solo un nivel
        assert error
        srv.mover(b, "arriba")
        assert [s.nombre for s in srv.visibles(personal.usuario)] == ["B", "A", "Sub"]
        t = tarea(personal, "Tema", [sub])
        srv.borrar(a)  # se lleva su subsección, no la tarea
        assert Seccion.query.count() == 1
        assert Tarea.query.get(t.id).secciones == []


def test_tareas_visibles_y_marcadas(cliente):
    with cliente.application.app_context():
        ana = User.query.filter_by(email="ana@example.com").first()
        personal = Calendario.query.filter_by(nombre="Personal").first()
        de_luis = Calendario.query.filter_by(nombre="De Luis").first()
        uni = seccion(personal, "Uni")
        teoria = seccion(personal, "Teoría", uni)
        tarea(personal, "Mía", [uni, teoria])
        tarea(de_luis, "Secreta")
        srv = TareaService()
        mias = srv.marcar(ana, srv.consulta_visibles(ana).all())
        assert [t.titulo for t in mias] == ["Mía"]
        assert mias[0].editable and mias[0].chips == [teoria]  # «Uni › Teoría», sin «Uni» suelto
