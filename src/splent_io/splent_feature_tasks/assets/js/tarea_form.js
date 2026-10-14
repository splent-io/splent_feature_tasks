// Pantalla de tarea: elegir el día en el calendario lateral, proponer la hora de fin y
// mostrar solo las secciones del calendario elegido.

document.addEventListener("DOMContentLoaded", function () {
  var input = document.getElementById("fecha_limite");
  var celdas = document.querySelectorAll(".calendario-mini .cal-celda[data-fecha]");
  if (!input || !celdas.length) return;

  celdas.forEach(function (celda) {
    celda.addEventListener("click", function () {
      var hora = "23:59";
      if (input.value && input.value.includes("T")) {
        hora = input.value.split("T")[1];
      }
      input.value = celda.dataset.fecha + "T" + hora;
      celdas.forEach(function (c) { c.classList.remove("seleccionada"); });
      celda.classList.add("seleccionada");
    });
  });
});

// Al poner la hora de inicio, si no hay hora de fin se propone una hora después
document.addEventListener("DOMContentLoaded", function () {
  var inicio = document.getElementById("inicio");
  var fin = document.getElementById("fin");
  if (!inicio || !fin) return;

  function dos(n) { return String(n).padStart(2, "0"); }

  inicio.addEventListener("change", function () {
    if (!inicio.value || fin.value) return;
    var d = new Date(inicio.value);
    if (isNaN(d)) return;
    d.setHours(d.getHours() + 1);
    fin.value = d.getFullYear() + "-" + dos(d.getMonth() + 1) + "-" + dos(d.getDate()) +
                "T" + dos(d.getHours()) + ":" + dos(d.getMinutes());
  });
});

// Al cambiar de calendario solo se ofrecen sus secciones (las de otro se desmarcan)
document.addEventListener("DOMContentLoaded", function () {
  var calendario = document.getElementById("calendario");
  if (!calendario) return;
  var casillas = document.querySelectorAll(".opciones-secciones input[data-calendario]");
  var padres = document.querySelectorAll("#nueva_seccion_padre option[data-calendario]");
  var aviso = document.querySelector(".sin-secciones");

  function filtrar() {
    var visibles = 0;
    casillas.forEach(function (casilla) {
      var suya = casilla.dataset.calendario === calendario.value;
      casilla.closest("label").hidden = !suya;
      if (!suya) casilla.checked = false;
      if (suya) visibles++;
    });
    padres.forEach(function (opcion) {
      var suya = opcion.dataset.calendario === calendario.value;
      opcion.hidden = opcion.disabled = !suya;
      if (!suya && opcion.selected) opcion.parentNode.value = "";
    });
    if (aviso) aviso.hidden = visibles > 0;
  }
  calendario.addEventListener("change", filtrar);
  filtrar();
});

// La × de «Nueva sección» la descarta: se cierra y se vacía, para que al guardar no se cree
document.addEventListener("DOMContentLoaded", function () {
  var detalle = document.querySelector(".nueva-seccion-detalle");
  if (!detalle) return;
  var nombre = detalle.querySelector("input[name=nueva_seccion]");
  var color = detalle.querySelector("input[name=nueva_seccion_color]");
  var padre = detalle.querySelector("select[name=nueva_seccion_padre]");

  detalle.querySelector(".nueva-seccion-cancelar").addEventListener("click", function () {
    detalle.open = false;
  });
  // al abrirla se escribe directamente el nombre
  detalle.querySelector("summary").addEventListener("click", function () {
    if (!detalle.open) requestAnimationFrame(function () { nombre.focus(); });
  });
  // cerrarla desde «+ Nueva sección» también la descarta
  detalle.addEventListener("toggle", function () {
    if (detalle.open) return;
    nombre.value = "";
    color.value = color.defaultValue;
    padre.value = "";
  });
});
