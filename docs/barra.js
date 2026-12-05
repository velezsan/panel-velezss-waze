// Barra de arriba del panel: marca y cambio entre los dos servidores.
(function () {
  function poner() {
    if (document.querySelector('.barra-top')) return;
    var ruta = location.pathname;
    var esNA = /\/na\//.test(ruta);
    var pagina = ruta.split('/').pop() || 'index.html';
    var soloRow = {};
    var otra = (esNA || !soloRow[pagina]) ? pagina : 'index.html';
    var nav = document.createElement('nav');
    nav.className = 'barra-top';
    nav.setAttribute('aria-label', 'Panel');
    var marca = document.createElement('a');
    marca.className = 'marca';
    marca.href = 'index.html';
    marca.title = 'Ir a la portada';
    marca.innerHTML = '<span class="logo">v</span><span>velezss</span><small>panel del mapa</small>';
    var caja = document.createElement('div');
    caja.className = 'servidores';
    var row = document.createElement('a');
    row.textContent = 'ROW · México';
    row.href = esNA ? '../' + otra : pagina;
    var na = document.createElement('a');
    na.textContent = 'NA · Frontera';
    na.href = esNA ? pagina : 'na/' + otra;
    (esNA ? na : row).className = 'act';
    (esNA ? na : row).setAttribute('aria-current', 'page');
    caja.appendChild(row);
    caja.appendChild(na);
    nav.appendChild(marca);
    nav.appendChild(caja);
    document.body.insertBefore(nav, document.body.firstChild);
  }
  if (document.body) poner(); else document.addEventListener('DOMContentLoaded', poner);
})();

// Aspecto común de las secciones: encabezado grande con tarjeta de resumen, estados
// en cuadrícula y la celda de "última edición". Las páginas que ya traen su propio
// diseño (portada, casetas, bloqueo bajo) no se tocan.
(function () {
  var MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var num = function (n) { return Number(n || 0).toLocaleString('es-MX'); };
  // "2024-03-05" -> "5 mar 2024"
  window.fechaEd = function (f) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(f || ''); return m ? (+m[3]) + ' ' + MES[+m[2] - 1] + ' ' + m[1] : ''; };
  // celda "Última edición" de una fila: quién fue y cuándo
  window.ultEd = function (r) {
    var q = r && r.ed, f = window.fechaEd(r && r.ef);
    if (!q && !f) return '<span class="ued nd">—</span>';
    return '<span class="ued">' + (q ? '<b>' + esc(q) + '</b>' : '') + (f ? '<span>' + f + '</span>' : '') + '</span>';
  };

  // página -> [índice de datos, campo con el total, cómo se llama lo que se lista]
  var CONF = {
    'sin-nombre.html': ['resumen.json', 'total', 'Segmentos'],
    'mal-escritas.html': ['ortografia/index.json', 'total', 'Calles'],
    'velocidades.html': ['velocidades/index.json', 'total', 'Segmentos'],
    'ancho.html': ['ancho/index.json', 'total', 'Segmentos'],
    'rojos.html': ['rojos/index.json', 'total', 'Segmentos'],
    'sin-velocidad.html': ['sinvel/index.json', 'total', 'Segmentos'],
    'camaras.html': ['camaras/index.json', 'total', 'Segmentos'],
    'vencidas.html': ['vencidas/index.json', 'total', 'Segmentos'],
    'comentarios.html': ['comentarios/index.json', 'total', 'Comentarios'],
    'places.html': ['places/index.json', 'orto', 'Places'],
    'places-sin-direccion.html': ['places/index.json', 'sin_dir', 'Places'],
    'puntos.html': ['places/index.json', 'puntos', 'Places']
  };

  function vestir() {
    var b = document.body;
    if (/(^| )(portada|peaje|candado|sec)( |$)/.test(b.className)) return;
    var header = document.querySelector('body > header'), main = document.querySelector('body > main');
    if (!header || !main) return;
    var esNA = /\/na\//.test(location.pathname), pagina = location.pathname.split('/').pop() || 'index.html';
    var c = CONF[pagina], sel = document.getElementById('sel-estado');
    b.classList.add('sec');

    // --- encabezado: servidor, título grande y, si hay datos, tarjeta de resumen
    var h1 = header.querySelector('h1');
    if (h1) {
      var wz = h1.querySelector('.wz');
      if (wz) wz.remove();
      var t = h1.firstChild;
      if (t && t.nodeType === 3) t.nodeValue = t.nodeValue.replace(/^[^A-Za-z0-9¿¡]+/, '');
    }
    // las ligas de la bajada ("← Volver al panel · …") van en su propio renglón
    var sub = header.querySelector('.sub'), liga = sub && sub.querySelector('a');
    if (liga) {
      var ligas = document.createElement('span');
      ligas.className = 'ligas';
      var previo = liga.previousSibling;
      while (liga) { var sig = liga.nextSibling; ligas.appendChild(liga); liga = sig; }
      if (previo && previo.nodeType === 3) previo.nodeValue = previo.nodeValue.replace(/[\s·]+$/, '');
      sub.appendChild(ligas);
    }
    var izq = document.createElement('div');
    while (header.firstChild) izq.appendChild(header.firstChild);
    var eb = document.createElement('div');
    eb.className = 'eyebrow';
    eb.textContent = esNA ? 'Servidor NA · Frontera' : 'Servidor ROW · México';
    izq.insertBefore(eb, izq.firstChild);
    header.appendChild(izq);
    header.classList.add('hero');
    if (c) {
      var card = document.createElement('div');
      card.className = 'cobertura';
      card.innerHTML = '<div class="cob-datos"><div class="l">' + (esNA ? 'Toda la franja' : 'Todo México') + '</div>' +
        '<div class="grande"><b id="sec-total">—</b><span>' + c[2].toLowerCase() + '</span></div>' +
        '<div class="sec-top" id="sec-top"></div><div class="pie">Actualizado <b id="sec-fecha">—</b></div></div>';
      header.appendChild(card);
      header.classList.add('con-tarjeta');
      fetch((esNA ? '../data-na/' : 'data/') + c[0], { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (d) {
        var edos = (d.estados || []).map(function (e) { return { slug: e.slug, nom: e.estado, n: e[c[1]] || 0 }; })
          .filter(function (e) { return e.n; }).sort(function (x, y) { return y.n - x.n; });
        document.getElementById('sec-total').textContent = num(d[c[1]] != null ? d[c[1]] : d.total);
        if (d.actualizado) document.getElementById('sec-fecha').textContent = new Date(d.actualizado).toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
        var tope = edos.length ? edos[0].n : 1;
        document.getElementById('sec-top').innerHTML = edos.slice(0, 4).map(function (e) {
          return '<button data-s="' + esc(e.slug) + '"><span class="nom">' + esc(e.nom) + '</span><span class="barra"><i style="width:' + Math.max(3, Math.round(100 * e.n / tope)) + '%"></i></span><span class="n">' + num(e.n) + '</span></button>';
        }).join('');
      }).catch(function () {});
      card.addEventListener('click', function (e) {
        var x = e.target.closest('button[data-s]');
        if (x && sel && [].some.call(sel.options, function (o) { return o.value === x.dataset.s; })) elegir(x.dataset.s);
      });
    }

    // --- estados en cuadrícula, en lugar del menú
    var abierto = true, caja = null, lista = null, visto = '';
    function elegir(v) {
      sel.value = v;
      abierto = v === '';
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      pintar();
    }
    function pintar() {
      if (!caja) return;
      var info = [].slice.call(sel.options).filter(function (o) { return o.value !== ''; }).map(function (o) {
        var m = /^(.*?)\s*\(([\d.,]+)\)\s*$/.exec(o.textContent);
        return { v: o.value, nom: m ? m[1] : o.textContent, n: m ? parseInt(m[2].replace(/\D/g, ''), 10) : null };
      });
      var tope = 1;
      info.forEach(function (i) { if (i.n != null && !/^__/.test(i.v)) tope = Math.max(tope, i.n); });
      var plegado = sel.value !== '' && !abierto, html = '';
      info.forEach(function (i) {
        if (plegado && i.v !== sel.value) return;
        html += '<button class="edo' + (/^__/.test(i.v) ? ' todo' : '') + (i.v === sel.value ? ' on' : '') + (i.n === 0 ? ' cero' : '') + '" data-s="' + esc(i.v) + '">' +
          '<span class="cab"><span class="nom">' + esc(i.nom) + '</span><span class="n">' + (i.n == null ? '' : num(i.n)) + '</span></span>' +
          '<span class="barra"><i style="width:' + (i.n == null ? 0 : Math.min(100, Math.round(100 * i.n / tope))) + '%"></i></span></button>';
      });
      if (plegado) html += '<button class="cambiar" data-cambiar="1">Cambiar de estado</button>';
      caja.className = 'estados' + (plegado ? ' plegado' : '');
      caja.innerHTML = html || '<div class="vacio">Cargando…</div>';
      visto = sel.value;
      lista.style.display = sel.value === '' ? 'none' : '';
    }
    if (c && sel) {
      var controles = sel.closest('.controls') || sel.parentNode;
      var sec = document.createElement('section');
      sec.className = 'bloque verde';
      sec.innerHTML = '<h2>Estado</h2><div class="estados"></div>';
      caja = sec.lastChild;
      lista = document.createElement('section');
      lista.className = 'bloque naranja';
      lista.innerHTML = '<h2>' + c[2] + '</h2>';
      var resto = [], n = controles;
      // la lista va de los filtros al paginador; lo que siga se queda donde está
      while (n) { resto.push(n); if (n.id === 'pager') break; n = n.nextSibling; }
      controles.parentNode.insertBefore(sec, controles);
      controles.parentNode.insertBefore(lista, controles);
      resto.forEach(function (x) { lista.appendChild(x); });
      sel.classList.add('sec-oculto');
      caja.addEventListener('click', function (e) {
        if (e.target.closest('[data-cambiar]')) { abierto = true; pintar(); return; }
        var x = e.target.closest('.edo');
        if (!x) return;
        if (x.dataset.s !== sel.value) { elegir(x.dataset.s); return; }
        if (abierto) { abierto = false; pintar(); } else elegir('');
      });
      new MutationObserver(pintar).observe(sel, { childList: true, subtree: true, characterData: true });
      sel.addEventListener('change', function () { if (sel.value !== visto) { abierto = sel.value === ''; pintar(); } });
      // la página también puede cambiar el estado por su cuenta (un clic en su tabla)
      setInterval(function () { if (sel.value !== visto) { abierto = sel.value === ''; pintar(); } }, 400);
      pintar();
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', vestir); else vestir();
})();
