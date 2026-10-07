from flask_wtf import FlaskForm
from wtforms import (BooleanField, DateTimeLocalField, SelectField, SelectMultipleField, StringField,
                     TextAreaField)
from wtforms.validators import DataRequired, Length, Optional, Regexp

from splent_io.splent_feature_planner_calendars import nombre_usuario
from splent_io.splent_feature_planner_tasks.models import COLOR_POR_DEFECTO

FORMATO = "%Y-%m-%dT%H:%M"


def _entero_o_nada(valor):
    return int(valor) if str(valor or "").isdigit() else None


class TareaForm(FlaskForm):
    """Nueva tarea o editar tarea. Las opciones de calendario y secciones dependen del usuario:
    se rellenan con preparar()."""

    titulo = StringField("Título", validators=[DataRequired("Escribe un título."), Length(max=200)])
    descripcion = TextAreaField("Descripción")
    calendario = SelectField("Calendario", coerce=int)
    fecha_limite = DateTimeLocalField("Fecha", format=FORMATO, validators=[Optional()])
    inicio = DateTimeLocalField("Empieza", format=FORMATO, validators=[Optional()])
    fin = DateTimeLocalField("Termina", format=FORMATO, validators=[Optional()])
    secciones = SelectMultipleField("Secciones", coerce=int, validators=[Optional()])
    completada = BooleanField("Completada")
    # Para crear una sección sin salir del formulario de la tarea
    nueva_seccion = StringField("Nueva sección", validators=[Optional(), Length(max=30)])
    nueva_seccion_color = StringField(
        "Color", default=COLOR_POR_DEFECTO,
        validators=[Optional(), Regexp(r"^#[0-9a-fA-F]{6}$", message="Usa formato #RRGGBB")],
    )
    nueva_seccion_padre = SelectField("Dentro de", coerce=_entero_o_nada, validate_choice=False)

    def preparar(self, calendarios, secciones):
        """calendarios: los editables (con .propio); secciones: las de esos calendarios, en árbol."""
        self.calendarios_editables = calendarios
        self.secciones_editables = secciones
        self.calendario.choices = [
            (c.id, c.nombre if c.propio else f"{c.nombre} (de {nombre_usuario(c.usuario)})") for c in calendarios
        ]
        self.secciones.choices = [(s.id, s.nombre_completo) for s in secciones]
        self.nueva_seccion_padre.choices = [(None, "Como sección principal")] + [
            (s.id, s.nombre) for s in secciones if not s.padre_id
        ]
        return self

    def validate(self, extra_validators=None):
        valido = super().validate(extra_validators)
        if self.fin.data and not self.inicio.data:
            self.inicio.errors.append("Indica también cuándo empieza.")
            valido = False
        elif self.inicio.data and self.fin.data and self.fin.data <= self.inicio.data:
            self.fin.errors.append("Tiene que terminar después de empezar.")
            valido = False
        calendario = next((c for c in self.calendarios_editables if c.id == self.calendario.data), None)
        if calendario:
            # Las secciones tienen que ser del calendario de la tarea
            por_id = {s.id: s for s in self.secciones_editables}
            if any(por_id[i].calendario_id != calendario.id for i in self.secciones.data or [] if i in por_id):
                self.secciones.errors.append(f"Elige solo secciones del calendario «{calendario.nombre}».")
                valido = False
            padre = por_id.get(self.nueva_seccion_padre.data)
            if padre and padre.calendario_id != calendario.id:
                self.nueva_seccion_padre.errors.append(f"Elige una sección del calendario «{calendario.nombre}».")
                valido = False
        return valido
