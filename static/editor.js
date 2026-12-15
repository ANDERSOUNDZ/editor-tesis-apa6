// Herramientas de edición (cinta estilo WordPad / LibreOffice) y lectura del documento.
const EN_LINEA = 'b,strong,i,em,u,s,strike,sub,sup,span,font';
const PERMITIDAS = new Set('P DIV H1 H2 H3 H4 H5 BLOCKQUOTE UL OL LI B STRONG I EM U S STRIKE SUB SUP SPAN FONT BR IMG TABLE TBODY TR TD TH'.split(' '));
const ESTILOS_CSS = ['text-align', 'margin-left', 'line-height', 'font-family', 'font-size', 'color', 'background-color',
  'font-weight', 'font-style', 'text-decoration-line', 'vertical-align', 'width'];
const CLASES = ['centro', 'salto', 'indice'];

function sanear(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  for (const el of [...doc.body.querySelectorAll('*')].reverse()) {
    if (['SCRIPT', 'STYLE'].includes(el.tagName)) { el.remove(); continue; }
    if (!PERMITIDAS.has(el.tagName)) { el.replaceWith(...el.childNodes); continue; }
    const estilo = ESTILOS_CSS.map(p => [p, el.style.getPropertyValue(p)]).filter(([, v]) => v && !/url\(/i.test(v));
    const clases = [...el.classList].filter(c => CLASES.includes(c));
    const src = el.getAttribute('src');
    for (const a of [...el.attributes]) {
      if (!(el.tagName === 'FONT' && ['face', 'color'].includes(a.name))) el.removeAttribute(a.name);
    }
    if (estilo.length) el.setAttribute('style', estilo.map(([p, v]) => `${p}: ${v}`).join('; '));
    if (clases.length) el.className = clases.join(' ');
    if (clases.includes('indice')) el.setAttribute('contenteditable', 'false');
    if (el.tagName === 'IMG') {
      if (/^data:image\/(png|jpeg);base64,/.test(src || '')) el.setAttribute('src', src);
      else el.remove();
    }
  }
  return doc.body.innerHTML;
}

// ---------- Lectura del documento ----------
function estiloDe(el) {
  if (el.classList.contains('centro')) return 'centro';
  return { H1: 'h1', H2: 'h2', H3: 'h3', H4: 'h4', H5: 'h5', BLOCKQUOTE: 'cita' }[el.tagName] || 'p';
}

function hex(color) {
  if (!color) return undefined;
  if (color.startsWith('#')) return color.slice(1);
  const m = color.match(/[\d.]+/g);
  if (!m || m[3] === '0') return undefined;
  return m.slice(0, 3).map(n => Number(n).toString(16).padStart(2, '0')).join('');
}

function formato(nodo) {
  const f = {};
  for (let el = nodo.parentElement; el && el !== editor; el = el.parentElement) {
    const t = el.tagName, s = el.style;
    if (t === 'B' || t === 'STRONG' || s.fontWeight === 'bold' || Number(s.fontWeight) >= 600) f.b = true;
    if (t === 'I' || t === 'EM' || s.fontStyle === 'italic') f.i = true;
    if (t === 'U' || s.textDecorationLine.includes('underline')) f.u = true;
    if (t === 'S' || t === 'STRIKE' || s.textDecorationLine.includes('line-through')) f.s = true;
    if (t === 'SUB' || s.verticalAlign === 'sub') f.sub = true;
    if (t === 'SUP' || s.verticalAlign === 'super') f.sup = true;
    f.color ??= hex(s.color || el.getAttribute('color'));
    f.fondo ??= hex(s.backgroundColor);
    f.fuente ??= (s.fontFamily || el.getAttribute('face') || '').split(',')[0].replace(/["']/g, '') || undefined;
    if (!f.tam && s.fontSize.endsWith('pt')) f.tam = parseFloat(s.fontSize);
    if (!f.tam && s.fontSize.endsWith('px')) f.tam = parseFloat(s.fontSize) * 0.75;
  }
  return f;
}

function propiedades(el) {
  const p = {};
  if (el.style.textAlign) p.alineacion = el.style.textAlign;
  if (el.style.marginLeft.endsWith('cm')) p.sangria = parseFloat(el.style.marginLeft);
  if (el.style.lineHeight) p.interlineado = parseFloat(el.style.lineHeight);
  return p;
}

const zoomActual = () => Number($('#zoom').value) || 1;
const titulos = () => [...editor.querySelectorAll('h1,h2,h3')]
  .filter(h => h.textContent.trim()).map(h => ({ nivel: Number(h.tagName[1]), texto: h.textContent.trim() }));

// Lista plana de párrafos. Sirve para revisar, buscar y exportar.
function bloques() {
  const lista = [];
  let textos = [], ctx = { estilo: 'p' }, salto = false, tablas = 0;
  const emitir = extra => { lista.push({ ...ctx, salto, texto: '', runs: [], nodos: [], ...extra }); salto = false; };
  const cerrar = () => {
    if (!textos.length) return;
    emitir({ texto: textos.map(t => t.data).join(''), runs: textos.map(t => ({ t: t.data, ...formato(t) })), nodos: textos });
    textos = [];
  };
  const dentroDe = (contexto, hijos) => {
    cerrar();
    const previo = ctx, antes = lista.length;
    ctx = contexto;
    hijos.forEach(visitar);
    cerrar();
    if (lista.length === antes) emitir({});  // párrafo o celda vacíos
    ctx = previo;
  };
  function visitar(n) {
    if (n.nodeType === 3) return void textos.push(n);
    if (n.nodeType !== 1) return;
    if (n.tagName === 'BR') return cerrar();
    if (n.tagName === 'IMG') {
      cerrar();
      const caja = n.getBoundingClientRect();
      return emitir({ estilo: 'imagen', imagen: { datos: n.getAttribute('src'), ancho: caja.width / zoomActual(), alto: caja.height / zoomActual() } });
    }
    if (n.matches(EN_LINEA)) return n.childNodes.forEach(visitar);
    if (n.classList.contains('salto')) salto = true;
    if (n.classList.contains('indice')) {
      cerrar();
      return emitir({ estilo: 'indice', entradas: titulos() });
    }
    if (n.tagName === 'TABLE') {
      cerrar();
      const tabla = ++tablas;
      [...n.rows].forEach((fila, f) => [...fila.cells].forEach((celda, c) =>
        dentroDe({ estilo: 'p', tabla, fila: f, col: c, ...propiedades(celda) }, [...celda.childNodes])));
      return;
    }
    if (n.tagName === 'UL' || n.tagName === 'OL') {
      cerrar();
      n.childNodes.forEach(visitar);
      return cerrar();
    }
    const estilo = n.tagName === 'LI' ? (n.parentElement.tagName === 'OL' ? 'ol' : 'ul') : estiloDe(n);
    dentroDe({ ...ctx, estilo: ctx.tabla ? 'p' : estilo, ...propiedades(n) }, [...n.childNodes]);
  }
  editor.childNodes.forEach(visitar);
  cerrar();
  return lista;
}

// ---------- Deshacer / rehacer ----------
const pila = [];
let indicePila = -1, esperaPila;

function posicionCursor() {
  const s = getSelection();
  if (!s.rangeCount || !editor.contains(s.anchorNode)) return null;
  const r = document.createRange();
  r.selectNodeContents(editor);
  r.setEnd(s.anchorNode, s.anchorOffset);
  return r.toString().length;
}

function ponerCursor(pos) {
  if (pos === null) return;
  const w = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    if (pos <= w.currentNode.length) return getSelection().collapse(w.currentNode, pos);
    pos -= w.currentNode.length;
  }
}

function instantanea() {
  clearTimeout(esperaPila);
  const html = editor.innerHTML;
  if (pila[indicePila]?.html === html) return;
  pila.splice(indicePila + 1);
  pila.push({ html, cursor: posicionCursor() });
  if (pila.length > 100) pila.shift();
  indicePila = pila.length - 1;
}

function mover(paso) {
  instantanea();
  const destino = pila[indicePila + paso];
  if (!destino) return;
  indicePila += paso;
  editor.innerHTML = destino.html;
  editor.focus();
  ponerCursor(destino.cursor);
  limpiarResaltado();
  guardarPronto();
}

// ---------- Cambios ----------
function contar() {
  const texto = editor.innerText;
  const palabras = (texto.match(/[\p{L}\p{N}]+/gu) || []).length;
  const paginas = Math.max(1, Math.ceil(editor.scrollHeight / 1056));
  $('#conteo').textContent = `${palabras} palabras · ${texto.replace(/\n/g, '').length} caracteres · aprox. ${paginas} pág.`;
}

function guardarPronto() { cambiado(); contar(); }

function modificado() {
  limpiarResaltado();
  guardarPronto();
  clearTimeout(esperaPila);
  esperaPila = setTimeout(instantanea, 400);
}

function volver() {
  if (ultimoCursor && !editor.contains(getSelection().anchorNode)) {
    editor.focus();
    getSelection().removeAllRanges();
    getSelection().addRange(ultimoCursor);
  } else editor.focus();
}

function orden(nombre, valor = null, conCss = false) {
  volver();
  instantanea();
  document.execCommand('styleWithCSS', false, conCss);
  document.execCommand(nombre, false, valor);
  modificado();
}

function seleccionados() {
  volver();
  if (!getSelection().rangeCount) return [];
  const r = getSelection().getRangeAt(0);
  const todos = [...editor.querySelectorAll('p,h1,h2,h3,h4,h5,blockquote,li,div:not(.indice),td')]
    .filter(el => r.intersectsNode(el) && !el.closest('.indice'));
  return todos.filter(el => !todos.some(otro => otro !== el && el.contains(otro)));
}

function enBloques(accion) {
  const elegidos = seleccionados();
  instantanea();
  elegidos.forEach(accion);
  modificado();
}

function tamanoLetra(pt) {
  orden('fontSize', '7');
  editor.querySelectorAll('font[size="7"]').forEach(f => {
    const s = crear('span');
    s.style.fontSize = pt + 'pt';
    s.append(...f.childNodes);
    f.replaceWith(s);
    getSelection().selectAllChildren(s);
  });
  $('#tamano').value = pt;
  modificado();
}

function pasoTamano(paso) {
  const opciones = [...$('#tamano').options].map(o => o.value);
  const i = Math.max(0, Math.min(opciones.length - 1, opciones.indexOf($('#tamano').value) + paso));
  tamanoLetra(opciones[i]);
}

// ---------- Cinta ----------
// Los botones no deben quitar la selección del texto.
document.querySelector('header').addEventListener('mousedown', e => { if (e.target.closest('button')) e.preventDefault(); });

document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => {
  document.querySelectorAll('[data-tab]').forEach(x => x.classList.toggle('activa', x === b));
  document.querySelectorAll('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== b.dataset.tab);
});
document.querySelectorAll('[data-abrir]').forEach(b => b.onclick = () => {
  const panel = $('#' + b.dataset.abrir);
  panel.hidden = !panel.hidden;
  if (!panel.hidden) $('#buscar').focus();
});
document.querySelectorAll('[data-cmd]').forEach(b => b.onclick = () => orden(b.dataset.cmd));
document.querySelectorAll('[data-undo]').forEach(b => b.onclick = () => mover(b.dataset.undo === 'deshacer' ? -1 : 1));

$('#fuente').onchange = e => orden('fontName', e.target.value, true);
$('#tamano').onchange = e => tamanoLetra(e.target.value);
$('#mayor').onclick = () => pasoTamano(1);
$('#menor').onclick = () => pasoTamano(-1);
$('#colorLetra').onchange = e => orden('foreColor', e.target.value, true);
$('#colorFondo').onchange = e => orden('hiliteColor', e.target.value, true);

$('#limpiar').onclick = () => {
  orden('removeFormat');
  enBloques(el => el.removeAttribute('style'));
};

let brocha = null;
$('#clonar').onclick = () => {
  volver();
  const nodo = getSelection().anchorNode;
  if (!nodo) return;
  brocha = formato(nodo.nodeType === 3 ? nodo : nodo.firstChild || nodo);
  $('#estado').textContent = 'Selecciona el texto al que aplicar el formato';
};
editor.addEventListener('mouseup', () => {
  if (!brocha || getSelection().isCollapsed) return;
  const f = brocha;
  brocha = null;
  orden('removeFormat');
  for (const [clave, nombre] of [['b', 'bold'], ['i', 'italic'], ['u', 'underline'], ['s', 'strikeThrough']]) {
    if (f[clave]) orden(nombre);
  }
  if (f.fuente) orden('fontName', f.fuente, true);
  if (f.color) orden('foreColor', '#' + f.color, true);
  if (f.fondo) orden('hiliteColor', '#' + f.fondo, true);
  if (f.tam) tamanoLetra(f.tam);
});

$('#pegar').onclick = async () => {
  try {
    pegarTexto(await navigator.clipboard.readText());
  } catch { alert('El navegador no permitió leer el portapapeles. Usa Ctrl+V.'); }
};

document.querySelectorAll('[data-sangria]').forEach(b => b.onclick = () => enBloques(el => {
  const actual = parseFloat(el.style.marginLeft) || 0;
  const nueva = Math.max(0, Math.round((actual + 1.27 * Number(b.dataset.sangria)) * 100) / 100);
  el.style.marginLeft = nueva ? nueva + 'cm' : '';
}));
$('#interlineado').onchange = e => {
  const v = e.target.value;
  if (v) enBloques(el => el.style.lineHeight = v);
  e.target.value = '';
};
$('#marcas').onclick = () => editor.classList.toggle('marcas');

function bloqueActual() {
  let n = getSelection().anchorNode;
  if (!n || !editor.contains(n)) return null;
  while (n !== editor && n.parentNode !== editor) n = n.parentNode;
  return n === editor ? null : n;
}

$('#estilo').onchange = e => {
  const v = e.target.value;
  orden('formatBlock', v === 'cita' ? 'blockquote' : v === 'centro' ? 'p' : v);
  const b = bloqueActual();
  if (b && b.nodeType === 1) b.classList.toggle('centro', v === 'centro');
  modificado();
};

document.addEventListener('selectionchange', () => {
  const b = bloqueActual();
  if (b && b.nodeType === 1) $('#estilo').value = estiloDe(b);
});

// ---------- Insertar ----------
let imagenElegida = null;
editor.addEventListener('click', e => {
  imagenElegida?.classList.remove('elegida');
  imagenElegida = e.target.tagName === 'IMG' ? e.target : null;
  imagenElegida?.classList.add('elegida');
});

$('#imagen').onchange = e => {
  const archivo = e.target.files[0];
  e.target.value = '';
  if (!archivo) return;
  const img = new Image();
  img.onload = () => {
    const escala = Math.min(1, 1400 / img.width);
    const lienzo = Object.assign(document.createElement('canvas'), { width: img.width * escala, height: img.height * escala });
    lienzo.getContext('2d').drawImage(img, 0, 0, lienzo.width, lienzo.height);
    const datos = lienzo.toDataURL(archivo.type === 'image/png' ? 'image/png' : 'image/jpeg', 0.85);
    const ancho = Math.min(15, img.width / 96 * 2.54).toFixed(2);
    orden('insertHTML', `<img src="${datos}" style="width: ${ancho}cm">`);
    URL.revokeObjectURL(img.src);
  };
  img.src = URL.createObjectURL(archivo);
};
document.querySelectorAll('[data-imagen]').forEach(b => b.onclick = () => {
  if (!imagenElegida?.isConnected) return alert('Primero haz clic en la imagen.');
  instantanea();
  const cm = imagenElegida.getBoundingClientRect().width / zoomActual() / 96 * 2.54;
  imagenElegida.style.width = Math.min(16.5, cm * Number(b.dataset.imagen)).toFixed(2) + 'cm';
  modificado();
});

$('#tabla').onclick = () => {
  const filas = Math.max(1, Math.min(50, $('#filas').value | 0)), cols = Math.max(1, Math.min(10, $('#columnas').value | 0));
  const fila = '<tr>' + '<td><br></td>'.repeat(cols) + '</tr>';
  orden('insertHTML', `<table><tbody>${fila.repeat(filas)}</tbody></table><p><br></p>`);
};
document.querySelectorAll('[data-tabla]').forEach(b => b.onclick = () => {
  volver();
  const nodo = getSelection().anchorNode;
  const celda = (nodo?.nodeType === 3 ? nodo.parentElement : nodo)?.closest('td,th');
  if (!celda || !editor.contains(celda)) return alert('Pon el cursor dentro de una tabla.');
  instantanea();
  const fila = celda.parentElement, tabla = celda.closest('table'), c = celda.cellIndex;
  const accion = b.dataset.tabla;
  if (accion === 'fila+') {
    const nueva = tabla.insertRow(fila.rowIndex + 1);
    for (let i = 0; i < fila.cells.length; i++) nueva.insertCell().append(crear('br'));
  } else if (accion === 'fila-') tabla.deleteRow(fila.rowIndex);
  else for (const f of [...tabla.rows]) {
    if (accion === 'col+') f.insertCell(c + 1).append(crear('br'));
    else if (f.cells[c]) f.deleteCell(c);
  }
  if (!tabla.rows.length || !tabla.rows[0].cells.length) tabla.remove();
  modificado();
});

$('#salto').onclick = () => {
  volver();
  const b = bloqueActual();
  if (b && b.nodeType === 1) { instantanea(); b.classList.toggle('salto'); modificado(); }
};
$('#fecha').onclick = () => orden('insertText', new Date().toLocaleDateString('es', { day: 'numeric', month: 'long', year: 'numeric' }));
$('#simbolo').onchange = e => { if (e.target.value) orden('insertText', e.target.value); e.target.value = ''; };

$('#indice').onclick = () => {
  volver();
  instantanea();
  let caja = editor.querySelector('.indice');
  if (!caja) {
    caja = crear('div', undefined, 'indice salto');
    caja.contentEditable = 'false';
    const b = bloqueActual();
    if (b) b.before(caja); else editor.prepend(caja);
  }
  const encabezado = crear('p', 'Índice', 'centro');
  caja.replaceChildren(encabezado, ...titulos().map(t => {
    const p = crear('p', t.texto);
    p.style.marginLeft = (t.nivel - 1) * 1.27 + 'cm';
    return p;
  }));
  modificado();
};

$('#plantilla').onclick = () => {
  if (editor.textContent.trim() && !confirm('Se añadirá la plantilla al final del documento. ¿Continuar?')) return;
  const secciones = [
    ['centro', 'Nombre de la universidad'], ['centro', 'Título de la tesis'], ['centro', 'Autor'], ['centro', 'Ciudad, año'],
    ['h1', 'Resumen', true], ['p'], ['h1', 'Introducción', true], ['p'],
    ['h1', 'Planteamiento del problema', true], ['h2', 'Objetivo general'], ['p'], ['h2', 'Objetivos específicos'], ['p'], ['h2', 'Justificación'], ['p'],
    ['h1', 'Marco teórico', true], ['h2', 'Antecedentes'], ['p'], ['h2', 'Bases teóricas'], ['p'],
    ['h1', 'Metodología', true], ['h2', 'Diseño'], ['p'], ['h2', 'Participantes'], ['p'], ['h2', 'Instrumentos'], ['p'], ['h2', 'Procedimiento'], ['p'],
    ['h1', 'Resultados', true], ['p'], ['h1', 'Discusión', true], ['p'], ['h1', 'Conclusiones', true], ['p'],
  ];
  instantanea();
  for (const [tipo, texto, salto] of secciones) {
    const e = crear(tipo === 'centro' ? 'p' : tipo, texto || '', tipo === 'centro' ? 'centro' : salto ? 'salto' : '');
    if (!texto) e.append(crear('br'));
    editor.append(e);
  }
  modificado();
};

// ---------- Buscar y reemplazar ----------
function coincidencias() {
  const q = $('#buscar').value.toLowerCase();
  const lista = [];
  if (!q) return lista;
  for (const b of bloques()) {
    if (!b.nodos.length) continue;
    const texto = b.texto.toLowerCase();
    for (let i = texto.indexOf(q); i >= 0; i = texto.indexOf(q, i + q.length)) lista.push(rango(b, i, i + q.length));
  }
  return lista;
}

function siguiente() {
  const todas = coincidencias();
  const actual = ultimoCursor && editor.contains(ultimoCursor.endContainer) ? ultimoCursor : null;
  const r = todas.find(x => !actual || x.compareBoundaryPoints(Range.END_TO_START, actual) >= 0) || todas[0];
  if (!r) return void ($('#estado').textContent = 'No se encontró');
  editor.focus();
  getSelection().removeAllRanges();
  getSelection().addRange(r);
  r.startContainer.parentElement.scrollIntoView({ block: 'center' });
  ultimoCursor = r.cloneRange();
}

$('#siguiente').onclick = siguiente;
$('#buscar').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); siguiente(); } };
$('#reemplazar').onclick = () => {
  if ($('#buscar').value && getSelection().toString().toLowerCase() === $('#buscar').value.toLowerCase()) {
    orden('insertText', $('#reemplazo').value);
  }
  siguiente();
};
$('#reemplazarTodo').onclick = () => {
  const todas = coincidencias().reverse();
  instantanea();
  for (const r of todas) { r.deleteContents(); r.insertNode(document.createTextNode($('#reemplazo').value)); }
  modificado();
  $('#estado').textContent = `${todas.length} reemplazo(s)`;
};

// ---------- Diseño y vista ----------
function aplicarConfig() {
  $('#papel').value = config.papel;
  $('#margen').value = config.margen;
  $('#fuenteDoc').value = config.fuente;
  $('#tamanoDoc').value = config.tamano;
  editor.style.width = config.papel === 'a4' ? '21cm' : '21.59cm';
  editor.style.minHeight = config.papel === 'a4' ? '29.7cm' : '27.94cm';
  editor.style.setProperty('--margen', config.margen + 'cm');
  editor.style.setProperty('--fuente', `"${config.fuente}"`);
  editor.style.setProperty('--tamano', config.tamano + 'pt');
}
for (const [id, clave] of [['papel', 'papel'], ['margen', 'margen'], ['fuenteDoc', 'fuente'], ['tamanoDoc', 'tamano']]) {
  $('#' + id).onchange = e => {
    config[clave] = clave === 'margen' ? Math.max(1, Math.min(5, Number(e.target.value) || 2.54)) : e.target.value;
    aplicarConfig();
    guardarPronto();
  };
}
$('#apa').onclick = () => { config = { ...CONFIG_APA }; aplicarConfig(); guardarPronto(); };
$('#zoom').onchange = () => editor.style.zoom = zoomActual();
$('#verPanel').onclick = () => $('aside').hidden = !$('aside').hidden;
$('#gestionar').onclick = () => {
  $('aside').hidden = false;
  $('#secReferencias').open = true;
  $('#secReferencias').scrollIntoView();
};
$('#ortografia').onclick = e => {
  editor.spellcheck = !editor.spellcheck;
  e.target.textContent = 'Ortografía: ' + (editor.spellcheck ? 'sí' : 'no');
};

// ---------- Archivo ----------
function descargar(blob, nombre) {
  const a = crear('a');
  a.href = URL.createObjectURL(blob);
  a.download = nombre;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function cargarProyecto(p) {
  editor.innerHTML = sanear(p.html || '') || '<p><br></p>';
  referencias = p.referencias || [];
  pegados = p.pegados || [];
  config = { ...CONFIG_APA, ...p.config };
  aplicarConfig();
  pintarReferencias();
}

async function reemplazarDocumento(nuevo) {
  if (editor.textContent.trim() && !confirm('Se reemplazará el documento actual (queda una versión en datos/historial). ¿Continuar?')) return;
  await guardar(true);
  cargarProyecto(nuevo);
  instantanea();
  guardarPronto();
}

$('#nuevo').onclick = () => reemplazarDocumento({});
$('#copia').onclick = () => descargar(new Blob([JSON.stringify(proyecto())], { type: 'application/json' }), 'tesis-copia.json');
$('#recuperar').onchange = async e => {
  const archivo = e.target.files[0];
  e.target.value = '';
  try { await reemplazarDocumento(JSON.parse(await archivo.text())); } catch { alert('Ese archivo no es una copia válida.'); }
};
$('#abrir').onchange = async e => {
  const archivo = e.target.files[0];
  e.target.value = '';
  try {
    const { html } = await api('/api/importar', { nombre: archivo.name, datos: await enBase64(archivo) });
    await reemplazarDocumento({ ...proyecto(), html });
  } catch (err) { alert(err.message); }
};
$('#imprimir').onclick = () => print();
$('#exportar').onclick = async () => {
  try {
    descargar(await api('/api/exportar', {
      bloques: bloques().map(({ nodos, texto, ...resto }) => resto),
      referencias: ordenadas().map(formatear), config,
    }), 'tesis.docx');
  } catch (err) { alert('No se pudo exportar: ' + err.message); }
};

// ---------- Teclado y portapapeles ----------
function pegarTexto(texto) {
  // Se anota cada pegado largo para que recuerdes citarlo.
  if (texto.length > 200) pegados.push({ fecha: new Date().toISOString(), texto });
  orden('insertText', texto);
}
editor.addEventListener('paste', e => { e.preventDefault(); pegarTexto(e.clipboardData.getData('text/plain')); });
editor.addEventListener('drop', e => e.preventDefault());
editor.addEventListener('input', modificado);
editor.addEventListener('keydown', e => {
  if (!e.ctrlKey && !e.metaKey) return;
  const k = e.key.toLowerCase();
  if (k === 'z' || k === 'y') { e.preventDefault(); mover(k === 'y' || e.shiftKey ? 1 : -1); }
  if (k === 'f' || k === 'h') { e.preventDefault(); $('#buscador').hidden = false; $('#buscar').focus(); }
});

document.execCommand('defaultParagraphSeparator', false, 'p');
iniciar();
