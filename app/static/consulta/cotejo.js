// Copia la referencia del fragmento (#...) al formulario y la quita de la barra de direcciones.
(function () {
  var formulario = document.getElementById("form-cotejo");
  if (!formulario) return;
  var referencia = window.location.hash.slice(1);
  if (/^[A-Za-z0-9_-]{43}$/.test(referencia)) {
    document.getElementById("referencia").value = referencia;
    history.replaceState(null, "", window.location.pathname);
  } else {
    document.getElementById("sin-referencia").hidden = false;
    formulario.querySelector("button").disabled = true;
  }
})();
