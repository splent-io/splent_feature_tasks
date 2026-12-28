from datetime import timedelta

from splent_framework.db import db

from splent_io.splent_feature_tasks.fechas import ahora, dia_mes

# Color con el que nacen las secciones nuevas (vinotinto)
COLOR_POR_DEFECTO = "#780000"


# Una tarea puede estar en varias secciones (siempre de su calendario)
tarea_seccion = db.Table(
    "tarea_seccion",
    db.Column("tarea_id", db.Integer, db.ForeignKey("tarea.id", ondelete="CASCADE"), primary_key=True),
    db.Column("seccion_id", db.Integer, db.ForeignKey("seccion.id", ondelete="CASCADE"), primary_key=True),
)


class Seccion(db.Model):
    """Sección (o subsección, un solo nivel) de un calendario, con color y orden manual."""

    __tablename__ = "seccion"

    id = db.Column(db.Integer, primary_key=True)
    calendario_id = db.Column(
        db.Integer, db.ForeignKey("calendario.id", ondelete="CASCADE"), nullable=False
    )
    nombre = db.Column(db.String(30), nullable=False)
    padre_id = db.Column(db.Integer, db.ForeignKey("seccion.id", ondelete="CASCADE"), nullable=True)
    color = db.Column(db.String(7), nullable=False, default=COLOR_POR_DEFECTO)
    # Posición entre sus hermanas (se reordenan arrastrando en la lista de tareas)
    orden = db.Column(db.Integer, nullable=False, default=0)

    # Relaciones declaradas aquí (tasks => calendars)
    calendario = db.relationship(
        "Calendario",
        backref=db.backref("secciones", cascade="all, delete-orphan", passive_deletes=True),
    )
    padre = db.relationship(
        "Seccion", remote_side=[id],
        backref=db.backref("subsecciones", cascade="all, delete-orphan", passive_deletes=True,
                           order_by="Seccion.orden"),
    )

    def __repr__(self):
        return f"Seccion<{self.id} {self.nombre_completo}>"

    def __str__(self):
        return self.nombre_completo

    @property
    def nombre_completo(self):
        """«Uni › Teoría» para las subsecciones, «Uni» para las principales."""
        return f"{self.padre.nombre} › {self.nombre}" if self.padre_id else self.nombre

    @property
    def color_texto(self):
        """Blanco o negro según la luminosidad del color de fondo, para que se lea bien."""
        r, g, b = (int(self.color[i:i + 2], 16) for i in (1, 3, 5))
        return "#111827" if (0.299 * r + 0.587 * g + 0.114 * b) > 160 else "#ffffff"


class Tarea(db.Model):
    __tablename__ = "tarea"

    id = db.Column(db.Integer, primary_key=True)
    # Quien la creó; quién la ve o la edita depende de su calendario. Si se borra su cuenta, la
    # tarea sigue en el calendario (que puede ser de otra persona) y deja de tener autor.
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="SET NULL", name="fk_tarea_user_id_user"),
        nullable=True,
    )
    calendario_id = db.Column(
        db.Integer, db.ForeignKey("calendario.id", ondelete="CASCADE"), nullable=False
    )
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text, nullable=False, default="")
    fecha_limite = db.Column(db.DateTime, nullable=True)
    # Horario opcional en el que se va a hacer la tarea (independiente de la fecha límite)
    inicio = db.Column(db.DateTime, nullable=True)
    fin = db.Column(db.DateTime, nullable=True)
    completada = db.Column(db.Boolean, nullable=False, default=False)
    # Posición manual en la lista (se cambia arrastrando); 0 = sin colocar, va arriba
    orden = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    creada = db.Column(db.DateTime, nullable=False, default=ahora)

    calendario = db.relationship(
        "Calendario",
        backref=db.backref("tareas", cascade="all, delete-orphan", passive_deletes=True),
    )
    usuario = db.relationship("User")
    secciones = db.relationship(
        "Seccion", secondary=tarea_seccion, backref=db.backref("tareas", lazy="dynamic"),
        passive_deletes=True,
    )

    def __repr__(self):
        return f"Tarea<{self.id} {self.titulo}>"

    def __str__(self):
        return self.titulo

    @property
    def vencida(self):
        return bool(self.fecha_limite and not self.completada and self.fecha_limite < ahora())

    @property
    def proxima(self):
        """Vence en las próximas 48 horas."""
        if not self.fecha_limite or self.completada or self.vencida:
            return False
        return self.fecha_limite - ahora() <= timedelta(hours=48)

    @property
    def horario(self):
        """Texto del horario: «mié 7 Oct, 10:00–12:00», «mié 7 Oct 22:00 → jue 8 Oct 01:00»..."""
        if not self.inicio:
            return ""
        inicio = self.inicio
        texto = f"{dia_mes(inicio)}, {inicio:%H:%M}"
        if self.fin:
            fin = self.fin
            if fin.date() == inicio.date():
                texto += f"–{fin:%H:%M}"
            else:
                texto = f"{dia_mes(inicio)} {inicio:%H:%M} → {dia_mes(fin)} {fin:%H:%M}"
        return texto
