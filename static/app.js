const $ = s => document.querySelector(s);
const editor = $('#editor');
let referencias = [];
let pegados = [];
let temporizador;

async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos),
  });
  if (!r.ok) throw new Error((await r.json()).error);
  return r.headers.get('Content-Type').includes('json') ? r.json() : r.blob();
}

function crear(etiqueta, texto, clase) {
  const e = document.createElement(etiqueta);
  if (texto !== undefined) e.textContent = texto;
  if (clase) e.className = clase;
  return e;
}

// ---------- Guardado ----------
function cambiado() {
  $('#estado').textContent = 'Sin guardar…';
  clearTimeout(temporizador);
  temporizador = setTimeout(guardar, 1200);
}

async function guardar() {
  try {
    await api('/api/proyecto', { html: editor.innerHTML, referencias, pegados });
    $('#estado').textContent = 'Guardado';
  } catch (e) {
    $('#estado').textContent = 'No se pudo guardar: ¿está abierto app.py?';
  }
}

const PERMITIDAS = new Set(['P', 'DIV', 'H1', 'H2', 'H3', 'H4', 'H5', 'BLOCKQUOTE', 'UL', 'OL', 'LI', 'B', 'STRONG', 'I', 'EM', 'U', 'BR']);

function sanear(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  for (const el of [...doc.body.querySelectorAll('*')].reverse()) {
    if (!PERMITIDAS.has(el.tagName)) { el.replaceWith(...el.childNodes); continue; }
    for (const a of [...el.attributes]) {
      if (!(a.name === 'class' && a.value.split(/\s+/).every(c => ['', 'centro', 'salto'].includes(c)))) el.removeAttribute(a.name);
    }
  }
  return doc.body.innerHTML;
}

// ---------- Editor ----------
document.execCommand('defaultParagraphSeparator', false, 'p');
editor.addEventListener('input', () => { limpiarResaltado(); cambiado(); });
editor.addEventListener('paste', e => {
  e.preventDefault();
  const texto = e.clipboardData.getData('text/plain');
  // Se anota cada pegado largo para que recuerdes citarlo.
  if (texto.length > 200) pegados.push({ fecha: new Date().toISOString(), texto });
  document.execCommand('insertText', false, texto);
});
editor.addEventListener('drop', e => e.preventDefault());

document.querySelectorAll('[data-cmd]').forEach(b => {
  b.onmousedown = e => e.preventDefault();
  b.onclick = () => { document.execCommand(b.dataset.cmd); cambiado(); };
});

function bloqueActual() {
  let n = getSelection().anchorNode;
  if (!n || !editor.contains(n)) return null;
  while (n.parentNode !== editor && n !== editor) n = n.parentNode;
  return n === editor ? null : n;
}

$('#estilo').onchange = e => {
  const v = e.target.value;
  const etiqueta = v === 'cita' ? 'blockquote' : v === 'centro' ? 'p' : v;
  editor.focus();
  document.execCommand('formatBlock', false, etiqueta);
  const b = bloqueActual();
  if (b && b.nodeType === 1) b.classList.toggle('centro', v === 'centro');
  cambiado();
};

document.addEventListener('selectionchange', () => {
  const b = bloqueActual();
  if (!b || b.nodeType !== 1) return;
  $('#estilo').value = estiloDe(b);
});

$('#salto').onmousedown = e => e.preventDefault();
$('#salto').onclick = () => {
  const b = bloqueActual();
  if (b && b.nodeType === 1) { b.classList.toggle('salto'); cambiado(); }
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
  for (const [tipo, texto, salto] of secciones) {
    const e = crear(tipo === 'centro' ? 'p' : tipo, texto || '', tipo === 'centro' ? 'centro' : salto ? 'salto' : '');
    if (!texto) e.append(document.createElement('br'));
    editor.append(e);
  }
  cambiado();
};

// ---------- Documento -> bloques ----------
function estiloDe(el) {
  if (el.classList.contains('centro')) return 'centro';
  return { H1: 'h1', H2: 'h2', H3: 'h3', H4: 'h4', H5: 'h5', BLOCKQUOTE: 'cita' }[el.tagName] || 'p';
}

function bloques() {
  const lista = [];
  const recorrer = (nodo, estilo, salto) => {
    let textos = [];
    const cerrar = () => {
      if (textos.length) {
        lista.push({
          estilo, salto,
          texto: textos.map(t => t.data).join(''),
          runs: textos.map(t => {
            const dentro = s => { const x = t.parentElement.closest(s); return !!x && x !== editor && editor.contains(x); };
            return { t: t.data, b: dentro('b,strong'), i: dentro('i,em'), u: dentro('u') };
          }),
          nodos: textos,
        });
        textos = [];
        salto = false;
      }
    };
    for (const h of nodo.childNodes) {
      if (h.nodeType === 3) textos.push(h);
      else if (h.matches('b,strong,i,em,u')) {
        const w = document.createTreeWalker(h, NodeFilter.SHOW_TEXT);
        while (w.nextNode()) textos.push(w.currentNode);
      } else if (h.tagName === 'BR') cerrar();
      else {
        cerrar();
        const nuevo = h.tagName === 'LI' ? (h.parentElement.tagName === 'OL' ? 'ol' : 'ul')
          : h.tagName === 'UL' || h.tagName === 'OL' ? estilo : estiloDe(h);
        recorrer(h, nuevo, salto || h.classList.contains('salto'));
        salto = false;
      }
    }
    cerrar();
  };
  recorrer(editor, 'p', false);
  return lista;
}

// ---------- Referencias APA 6 ----------
const apellido = a => a.split(',')[0].trim();
const punto = s => s && (/[.?!]$/.test(s) ? s : s + '.');

function unir(lista, conector) {
  if (lista.length < 2) return lista.join('');
  return lista.slice(0, -1).join(', ') + (lista.length > 2 ? ', ' : ' ') + conector + ' ' + lista.at(-1);
}

function formatear(r) {
  const conector = $('#conector').value;
  let autores = r.autores;
  if (autores.length > 7) autores = [...autores.slice(0, 6), '. . . ' + autores.at(-1)];
  let listaAutores = autores.length > 7 ? autores.join(', ')
    : autores.length === 1 ? autores[0]
    : autores.slice(0, -1).join(', ') + ', ' + conector + ' ' + autores.at(-1);
  if (r.autores.length > 7) listaAutores = autores.join(', ');
  const fecha = `(${r.anio || 's.f.'}). `;
  const url = !r.url ? '' : /^10\./.test(r.url) ? 'https://doi.org/' + r.url : r.url;
  const runs = [];
  const add = (t, i) => t && runs.push({ t, i: !!i });
  const titulo = () => add(punto(r.titulo), r.tipo !== 'articulo');
  if (listaAutores) { add(punto(listaAutores) + ' ' + fecha); titulo(); add(' '); }
  else { titulo(); add(' ' + fecha); }
  if (r.tipo === 'articulo') {
    const v = r.volumen.match(/^([^(]*)(.*)$/);
    add(r.fuente, true);
    if (v[1]) { add(', '); add(v[1].trim(), true); }
    add(v[2]);
    add(r.paginas ? ', ' + r.paginas : '');
    add('. ' + url);
  } else if (r.tipo === 'libro') {
    add([r.lugar, r.fuente].filter(Boolean).join(': '));
    add(r.lugar || r.fuente ? '. ' : '');
    add(url);
  } else if (r.tipo === 'tesis') {
    add(punto(`(${r.lugar || 'Tesis'}). ${r.fuente}`) + ' ');
    add(url && 'Recuperado de ' + url);
  } else {
    add(r.fuente && punto(r.fuente) + ' ');
    add(url && 'Recuperado de ' + url);
  }
  return runs;
}

const ordenadas = () => [...referencias].sort((a, b) =>
  (a.autores[0] || a.titulo).localeCompare(b.autores[0] || b.titulo, 'es') || a.anio.localeCompare(b.anio));

function textoCita(r, narrativa) {
  const nombres = r.autores.map(apellido);
  const anio = r.anio || 's.f.';
  const yaCitado = nombres.length && editor.textContent.includes(nombres[0]) && editor.textContent.includes(anio);
  let quien;
  if (!nombres.length) quien = `"${r.titulo}"`;
  else if (nombres.length >= 6 || (nombres.length >= 3 && yaCitado)) quien = nombres[0] + ' et al.';
  else quien = unir(nombres, narrativa ? 'y' : $('#conector').value);
  const pagina = $('#pagina').value.trim();
  const pag = !pagina ? '' : `, ${/[-–]/.test(pagina) ? 'pp.' : 'p.'} ${pagina}`;
  return narrativa ? `${quien} (${anio}${pag})` : `(${quien}, ${anio}${pag})`;
}

let ultimoCursor;
document.addEventListener('selectionchange', () => {
  const s = getSelection();
  if (s.rangeCount && editor.contains(s.anchorNode)) ultimoCursor = s.getRangeAt(0).cloneRange();
});

function insertar(texto) {
  editor.focus();
  if (ultimoCursor) { getSelection().removeAllRanges(); getSelection().addRange(ultimoCursor); }
  document.execCommand('insertText', false, texto);
}

function pintarReferencias() {
  $('#refs').replaceChildren(...ordenadas().map(r => {
    const li = crear('li');
    for (const run of formatear(r)) li.append(crear(run.i ? 'i' : 'span', run.t));
    const acciones = crear('div');
    for (const [nombre, accion] of [
      ['Citar (…)', () => insertar(textoCita(r, false))],
      ['Citar Autor (año)', () => insertar(textoCita(r, true))],
      ['¿Existe?', () => window.open('https://scholar.google.com/scholar?q=' + encodeURIComponent(r.titulo), '_blank', 'noopener,noreferrer')],
      ['Quitar', () => { referencias = referencias.filter(x => x !== r); pintarReferencias(); cambiado(); }],
    ]) {
      const b = crear('button', nombre);
      b.onclick = accion;
      acciones.append(b);
    }
    li.append(acciones);
    return li;
  }));
}

$('#formRef').onsubmit = e => {
  e.preventDefault();
  const r = Object.fromEntries(new FormData(e.target));
  for (const k in r) r[k] = r[k].trim();
  r.autores = r.autores.split('\n').map(a => a.trim()).filter(Boolean);
  referencias.push(r);
  e.target.reset();
  pintarReferencias();
  cambiado();
};
$('#conector').onchange = pintarReferencias;

// ---------- Fuentes ----------
function pintarFuentes(nombres) {
  $('#fuentes').replaceChildren(...nombres.map(n => {
    const li = crear('li', n + ' ');
    const b = crear('button', 'Quitar');
    b.onclick = async () => pintarFuentes((await api('/api/quitar-fuente', { nombre: n })).fuentes);
    li.append(b);
    return li;
  }));
}

$('#archivos').onchange = async e => {
  for (const archivo of e.target.files) {
    $('#estado').textContent = 'Leyendo ' + archivo.name + '…';
    const datos = await new Promise(ok => {
      const lector = new FileReader();
      lector.onload = () => ok(lector.result.split(',')[1]);
      lector.readAsDataURL(archivo);
    });
    try {
      pintarFuentes((await api('/api/fuente', { nombre: archivo.name, datos })).fuentes);
      $('#estado').textContent = 'Fuente cargada';
    } catch (err) { alert(archivo.name + ': ' + err.message); }
  }
  e.target.value = '';
};

// ---------- Revisión ----------
const TIPOS = {
  sin_atribuir: ['mal', 'Copiado sin cita: cítalo o escríbelo con tus ideas'],
  faltan_comillas: ['mal', 'Texto literal con cita pero sin comillas'],
  falta_cita: ['revisar', 'Entre comillas pero sin cita'],
  falta_pagina: ['revisar', 'Cita textual sin página'],
  correcta: ['bien', 'Cita textual correcta'],
};

function limpiarResaltado() { window.CSS?.highlights?.clear(); }

// Abre el buscador solo cuando tú lo pides: esa frase sí sale de tu equipo.
function botonBuscar(etiqueta, consulta, base = 'https://www.google.com/search?q=') {
  const b = crear('button', etiqueta);
  b.onclick = e => {
    e.stopPropagation();
    window.open(base + encodeURIComponent(consulta), '_blank', 'noopener,noreferrer');
  };
  return b;
}

function irA(li, r) {
  li.onclick = () => r.startContainer.parentElement.scrollIntoView({ block: 'center', behavior: 'smooth' });
}

function rango(bloque, inicio, fin) {
  const r = document.createRange();
  let pos = 0, abierto = false;
  for (const n of bloque.nodos) {
    const hasta = pos + n.length;
    if (!abierto && inicio < hasta) { r.setStart(n, inicio - pos); abierto = true; }
    if (abierto && fin <= hasta) { r.setEnd(n, fin - pos); return r; }
    pos = hasta;
  }
  return r;
}

$('#revisar').onclick = async () => {
  const lista = bloques();
  const informe = $('#informe');
  informe.replaceChildren(crear('p', 'Revisando… la primera vez con fuentes grandes puede tardar.', 'nota'));
  const res = await api('/api/revisar', {
    bloques: lista.map(({ estilo, texto }) => ({ estilo, texto })), referencias, umbral: $('#umbral').value,
  }).catch(e => { informe.replaceChildren(crear('p', 'Error: ' + e.message)); throw e; });
  limpiarResaltado();
  informe.replaceChildren(
    crear('div', res.porcentaje + ' %', 'cifra'),
    crear('p', `de ${res.palabras} palabras coincide con tus ${res.fuentes_cargadas} fuentes. Mal atribuido: ${res.porcentaje_mal_atribuido} %.`),
    crear('p', 'Solo compara con los archivos que cargaste. Compilatio compara además con internet y su propia base, así que su cifra será distinta.', 'nota'),
  );
  for (const f of res.por_fuente) informe.append(crear('div', `${f.porcentaje} % · ${f.nombre}`));

  const grupos = { mal: [], revisar: [], bien: [], parafrasis: [] };
  const ul = crear('ul');
  for (const h of res.hallazgos) {
    const r = rango(lista[h.bloque], h.inicio, h.fin);
    const [color, mensaje] = TIPOS[h.tipo];
    grupos[color].push(r);
    const li = crear('li', undefined, 'hallazgo ' + h.tipo);
    li.append(crear('b', mensaje), crear('div', `«${h.texto}»`), crear('div', h.fuentes.join(', '), 'nota'));
    irA(li, r);
    ul.append(li);
  }
  informe.append(ul);

  informe.append(crear('h3', 'Paráfrasis y traducciones'));
  const par = res.parafrasis;
  if (!par.disponible) {
    informe.append(crear('p', 'No instalada: esta revisión NO ha buscado paráfrasis. Cierra el programa y vuelve a abrir iniciar.bat con internet.', 'nota'));
  } else if (!par.hallazgos.length) {
    informe.append(crear('p', 'Ninguna oración se parece en significado a tus fuentes.'));
  }
  const ulp = crear('ul');
  for (const h of par.hallazgos) {
    const r = rango(lista[h.bloque], h.inicio, h.fin);
    const citada = h.tipo === 'parafrasis_citada';
    grupos.parafrasis.push(r);
    const li = crear('li', undefined, 'hallazgo ' + (citada ? 'correcta' : 'sin_atribuir'));
    li.append(
      crear('b', citada ? 'Paráfrasis con cita: comprueba que no calque el original' : 'Posible paráfrasis SIN cita'),
      crear('div', `Tuyo: «${h.texto}»`), crear('div', `Fuente: «${h.original}»`),
      crear('div', `${h.fuente} · parecido ${h.parecido} %`, 'nota'));
    irA(li, r);
    ulp.append(li);
  }
  informe.append(ulp);
  if (window.Highlight) {
    for (const [nombre, rangos] of Object.entries(grupos)) CSS.highlights.set(nombre, new Highlight(...rangos));
  }
  informe.append(crear('h3', 'Señales de redacción tipo IA'), crear('b', res.ia.nivel),
    crear('p', 'Orientativo: son reglas de estilo, no un detector. No predice el resultado de Compilatio.', 'nota'));
  const uli = crear('ul');
  for (const t of res.ia.restos) uli.append(crear('li', `Resto de asistente: «${t.texto}»`, 'hallazgo sin_atribuir'));
  for (const t of res.ia.globales) uli.append(crear('li', t));
  for (const t of res.ia.parrafos) {
    const li = crear('li', `«${t.inicio}…»: ${t.motivos.join('; ')}.`, 'hallazgo');
    irA(li, rango(lista[t.bloque], 0, 1));
    uli.append(li);
  }
  informe.append(uli);

  if (res.alteraciones.length) {
    informe.append(crear('h3', 'Texto alterado'));
    const ula = crear('ul');
    for (const a of res.alteraciones) ula.append(crear('li', a, 'hallazgo sin_atribuir'));
    informe.append(ula);
  }

  informe.append(crear('h3', 'Buscar en internet'),
    crear('p', 'Comprueba tus frases más largas. Al pulsar, esa frase se envía al buscador.', 'nota'));
  const largas = lista.filter(b => b.estilo === 'p')
    .flatMap(b => b.texto.split(/(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])/))
    .filter(f => f.split(/\s+/).length >= 12).sort((a, b) => b.length - a.length).slice(0, 8);
  const ulw = crear('ul');
  for (const f of largas) {
    const li = crear('li', f.slice(0, 90) + '… ');
    li.append(botonBuscar('Buscar', `"${f.split(/\s+/).slice(0, 25).join(' ')}"`));
    ulw.append(li);
  }
  informe.append(ulw);

  informe.append(crear('h3', 'Formato APA'));
  const avisos = crear('ul');
  for (const a of res.avisos.length ? res.avisos : ['Sin observaciones en citas y referencias.']) avisos.append(crear('li', a));
  informe.append(avisos);
  $('#guardarInforme').disabled = false;
  if (pegados.length) informe.append(crear('p', `Has pegado ${pegados.length} fragmento(s) largo(s). Comprueba que estén citados.`, 'nota'));
};

$('#guardarInforme').onclick = () => {
  const copia = $('#informe').cloneNode(true);
  copia.querySelectorAll('button').forEach(b => b.remove());
  const fecha = new Date().toLocaleString('es');
  const html = `<!DOCTYPE html><html lang="es"><meta charset="utf-8"><title>Informe de revisión</title>` +
    `<body style="font:14px system-ui;max-width:720px;margin:auto"><h1>Informe de revisión</h1><p>${fecha}</p>${copia.innerHTML}</body></html>`;
  const a = crear('a');
  a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
  a.download = 'informe-revision.html';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

// ---------- Exportar ----------
$('#exportar').onclick = async () => {
  const blob = await api('/api/exportar', {
    bloques: bloques().map(({ estilo, salto, runs }) => ({ estilo, salto, runs })),
    referencias: ordenadas().map(formatear),
  });
  const a = crear('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'tesis.docx';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

// ---------- Inicio ----------
(async () => {
  const { proyecto, fuentes } = await api('/api/proyecto');
  if (proyecto) {
    editor.innerHTML = sanear(proyecto.html);
    referencias = proyecto.referencias || [];
    pegados = proyecto.pegados || [];
  }
  if (!editor.firstChild) editor.innerHTML = '<p><br></p>';
  pintarReferencias();
  pintarFuentes(fuentes);
})();
