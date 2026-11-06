// Selector de fecha y hora para los campos [data-selector] (datetime-local) de la pantalla de tarea.
// Sustituye al desplegable del navegador, que no deja escribir la hora: un calendario a la izquierda
// y, a la derecha, una casilla para escribir la hora y columnas de horas y minutos que se deslizan.
// El campo se sigue pudiendo escribir; sin JavaScript queda el del navegador.
document.addEventListener("DOMContentLoaded", function () {
  var MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
               "Septiembre", "Octubre", "Noviembre", "Diciembre"];
  var INICIALES = ["L", "M", "X", "J", "V", "S", "D"];
  var abierto = null;  // el selector abierto, si hay alguno

  function dos(n) { return String(n).padStart(2, "0"); }
  function iso(d) { return d.getFullYear() + "-" + dos(d.getMonth() + 1) + "-" + dos(d.getDate()); }
  function hoy() { return iso(new Date()); }

  // «18:30», «1830», «18.30», «9», «9:5» → «18:30», «09:00», «09:05»; o null si no es una hora
  function leerHora(texto) {
    var t = (texto || "").trim().replace(/[.,h ]/g, ":");
    var m = t.match(/^(\d{1,2})(?::?(\d{1,2}))?$/);
    if (t.indexOf(":") === -1 && /^\d{3,4}$/.test(t)) m = [t, t.slice(0, -2), t.slice(-2)];
    if (!m) return null;
    var h = parseInt(m[1], 10), min = m[2] === undefined ? 0 : parseInt(m[2], 10);
    return h < 24 && min < 60 ? dos(h) + ":" + dos(min) : null;
  }

  document.querySelectorAll("input[type=datetime-local][data-selector]").forEach(function (input) {
    var envoltura = document.createElement("span");
    envoltura.className = "selector-fecha";
    input.parentNode.insertBefore(envoltura, input);
    envoltura.appendChild(input);

    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "selector-fecha-boton";
    boton.setAttribute("aria-label", "Elegir fecha y hora de " + (input.getAttribute("aria-label") || "la tarea"));
    boton.setAttribute("aria-expanded", "false");
    boton.innerHTML = '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><rect x="2" y="3" width="12" height="11" rx="2" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M2 6.5h12M5.5 1.8v2.4M10.5 1.8v2.4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>';
    envoltura.appendChild(boton);

    var panel = document.createElement("div");
    panel.className = "selector-panel";
    panel.hidden = true;
    panel.innerHTML =
      '<div class="selector-mes">' +
        '<div class="selector-mes-cabecera"><button type="button" data-mover="-1" aria-label="Mes anterior">‹</button>' +
        '<span class="selector-titulo"></span><button type="button" data-mover="1" aria-label="Mes siguiente">›</button></div>' +
        '<div class="selector-dias"></div>' +
        '<div class="selector-pie"><button type="button" data-borrar>Borrar</button><button type="button" data-hoy>Hoy</button></div>' +
      '</div>' +
      '<div class="selector-hora">' +
        '<input type="text" inputmode="numeric" maxlength="5" placeholder="hh:mm" aria-label="Escribe la hora">' +
        '<div class="selector-columnas"><div class="selector-columna" data-parte="h"></div><div class="selector-columna" data-parte="m"></div></div>' +
      '</div>';
    envoltura.appendChild(panel);

    var casilla = panel.querySelector(".selector-hora input");
    var horas = panel.querySelector('[data-parte="h"]'), minutos = panel.querySelector('[data-parte="m"]');
    for (var n = 0; n < 60; n++) {
      if (n < 24) horas.insertAdjacentHTML("beforeend", '<button type="button" data-valor="' + dos(n) + '">' + dos(n) + "</button>");
      minutos.insertAdjacentHTML("beforeend", '<button type="button" data-valor="' + dos(n) + '">' + dos(n) + "</button>");
    }
    var visto = new Date();  // el mes que enseña el calendario

    function partes() {
      var v = input.value || "";
      return v.indexOf("T") > 0 ? { dia: v.slice(0, 10), hora: v.slice(11, 16) } : { dia: "", hora: "" };
    }
    function poner(dia, hora) {
      var anterior = input.value;
      input.value = dia ? dia + "T" + (hora || input.dataset.hora || "00:00") : "";
      if (input.value !== anterior) {
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
      pintar();
    }
    function centrarEn(columna, valor) {
      var b = columna.querySelector('[data-valor="' + valor + '"]');
      var caja = columna.getBoundingClientRect(), suya = b.getBoundingClientRect();
      columna.scrollTop += suya.top + suya.height / 2 - (caja.top + caja.height / 2);
    }
    function marcar(columna, valor) {
      columna.querySelectorAll("button").forEach(function (b) { b.classList.toggle("elegido", b.dataset.valor === valor); });
    }
    function pintar(centrar) {
      var p = partes(), referencia = hoy();
      panel.querySelector(".selector-titulo").textContent = MESES[visto.getMonth()] + " " + visto.getFullYear();
      var primero = new Date(visto.getFullYear(), visto.getMonth(), 1);
      var dia = new Date(primero);
      dia.setDate(1 - (primero.getDay() + 6) % 7);  // el lunes de la primera semana
      var html = INICIALES.map(function (i) { return "<span>" + i + "</span>"; }).join("");
      for (var k = 0; k < 42; k++) {
        var d = iso(dia), clases = [];
        if (dia.getMonth() !== visto.getMonth()) clases.push("otro-mes");
        if (d === referencia) clases.push("hoy");
        if (d === p.dia) clases.push("elegido");
        html += '<button type="button" data-dia="' + d + '" class="' + clases.join(" ") + '"' +
                (d === p.dia ? ' aria-pressed="true"' : "") + ">" + dia.getDate() + "</button>";
        dia.setDate(dia.getDate() + 1);
      }
      panel.querySelector(".selector-dias").innerHTML = html;
      if (document.activeElement !== casilla) casilla.value = p.hora;
      marcar(horas, p.hora.slice(0, 2));
      marcar(minutos, p.hora.slice(3, 5));
      if (centrar) {
        // en la hora elegida o, si aún no hay, en la de ahora (sin elegirla)
        var ahora = new Date(), hora = p.hora || dos(ahora.getHours()) + ":" + dos(ahora.getMinutes());
        centrarEn(horas, hora.slice(0, 2));
        centrarEn(minutos, hora.slice(3, 5));
      }
    }
    function abrir() {
      if (abierto && abierto !== cerrar) abierto();
      var p = partes();
      visto = p.dia ? new Date(p.dia + "T00:00") : new Date();
      panel.hidden = false;
      boton.setAttribute("aria-expanded", "true");
      panel.style.left = "0";
      var caja = panel.getBoundingClientRect();
      if (caja.right > window.innerWidth - 8) panel.style.left = Math.max(8 - envoltura.getBoundingClientRect().left, window.innerWidth - 8 - caja.right) + "px";
      pintar(true);
      abierto = cerrar;
    }
    function cerrar() {
      panel.hidden = true;
      boton.setAttribute("aria-expanded", "false");
      if (abierto === cerrar) abierto = null;
    }

    boton.addEventListener("click", function () { if (panel.hidden) abrir(); else cerrar(); });
    panel.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      var p = partes();
      if (b.dataset.mover) {
        visto = new Date(visto.getFullYear(), visto.getMonth() + parseInt(b.dataset.mover, 10), 1);
        pintar();
      } else if (b.dataset.dia) {
        poner(b.dataset.dia, p.hora);
      } else if ("hoy" in b.dataset) {
        visto = new Date();
        poner(hoy(), p.hora);
      } else if ("borrar" in b.dataset) {
        poner("", "");
        cerrar();
      } else if (b.dataset.valor) {
        // una hora o un minuto de las columnas; sin día aún, el de hoy
        var hora = p.hora || input.dataset.hora || "00:00";
        hora = b.parentNode.dataset.parte === "h" ? b.dataset.valor + hora.slice(2) : hora.slice(0, 3) + b.dataset.valor;
        poner(p.dia || hoy(), hora);
      }
    });
    // La hora escrita se aplica en cuanto es una hora válida; Enter cierra
    casilla.addEventListener("input", function () {
      var hora = casilla.value.replace(/\D/g, "").length >= 3 || casilla.value.indexOf(":") > 0 ? leerHora(casilla.value) : null;
      casilla.setCustomValidity(hora || !casilla.value ? "" : "Escribe la hora como 18:30");
      if (hora) poner(partes().dia || hoy(), hora);
    });
    casilla.addEventListener("keydown", function (e) {
      if (e.key !== "Enter") return;
      e.preventDefault();  // que no se envíe el formulario
      var hora = leerHora(casilla.value);
      if (hora) {
        poner(partes().dia || hoy(), hora);
        cerrar();
        input.focus();
      } else {
        casilla.reportValidity();
      }
    });
    casilla.addEventListener("blur", function () { casilla.value = partes().hora; });
    // Lo que se escriba en el campo se ve en el selector si está abierto
    input.addEventListener("input", function () { if (!panel.hidden) pintar(); });
  });

  // Clic fuera: se mira la ruta del clic tal como era, porque al elegir un día el calendario se
  // vuelve a pintar y el botón pulsado ya no está en la página
  document.addEventListener("click", function (e) {
    if (abierto && !e.composedPath().some(function (el) { return el.classList && el.classList.contains("selector-fecha"); })) abierto();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && abierto) abierto();
  });
});
