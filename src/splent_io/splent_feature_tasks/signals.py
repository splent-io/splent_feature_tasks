"""Señales de splent_feature_tasks: «tarea-creada» cuando alguien crea una tarea desde su pantalla
(no las que crean otras features por su cuenta, como la siguiente de una repetición). Otras features
la escuchan, p. ej. para avisar por correo a quien comparte el calendario."""

from splent_framework.signals.signal_utils import define_signal

# tarea_creada.send(app, tarea=..., autor=...)
tarea_creada = define_signal("tarea-creada", "splent_feature_tasks")
