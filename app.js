'use strict';
/* Limpiacajas: decide qué Pokémon de la caja de Pokémon Champions puedes soltar. */

const CLAVE = 'limpiacajas.caja.v1';
const USO_ALTO = 10;        // % a partir del cual "se usa mucho"
const USO_BAJO = 2;         // % por debajo del cual "casi no se usa"
const MUESTRA_PEQUENA = 200; // equipos

const S = {
  champions: null, purpura: {}, uso: null, porId: new Map(), indice: [],
  caja: [], filtroCaja: 'todos', filtroTodos: 'todos',
};
const $ = sel => document.querySelector(sel);

/* ---------- utilidades ---------- */
const normalizar = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const fecha = iso => iso
  ? new Date(iso.slice(0, 10) + 'T00:00:00').toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' })
  : '?';
const pct = n => n.toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' %';
const num = n => n.toLocaleString('es-ES');
const hoyISO = () => new Date().toISOString().slice(0, 10);
const diasHasta = iso => Math.round((new Date(iso + 'T00:00:00') - new Date(hoyISO() + 'T00:00:00')) / 864e5);

function imgSprite(img, p) {
  img.src = `https://play.pokemonshowdown.com/sprites/dex/${p.sprite}.png`;
  img.alt = p.es;
  img.onerror = () => {
    if (!img.dataset.reintento) {
      img.dataset.reintento = '1';
      img.src = `https://play.pokemonshowdown.com/sprites/gen5/${p.sprite}.png`;
    } else img.style.visibility = 'hidden';
  };
}

/* ---------- datos ---------- */
async function cargarDatos() {
  const pedir = n => fetch(`data/${n}.json`, { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null)).catch(() => null);
  const [champions, purpura, uso] = await Promise.all([pedir('champions'), pedir('purpura'), pedir('uso')]);
  if (!champions) throw new Error('No se han podido cargar los datos (data/champions.json).');
  S.champions = champions;
  S.purpura = purpura ? purpura.pokemon : {};
  S.purpuraMeta = purpura;
  S.uso = uso;
  for (const p of champions.pokemon) S.porId.set(p.id, p);
  S.indice = champions.pokemon.map(p => ({ p, clave: normalizar(`${p.es} ${p.en}`) }));
}

function cargarCaja() {
  try { S.caja = JSON.parse(localStorage.getItem(CLAVE)) || []; } catch { S.caja = []; }
  S.caja = S.caja.filter(e => S.porId.has(e.id));
}
const guardarCaja = () => localStorage.setItem(CLAVE, JSON.stringify(S.caja));

/* Caja dentro de un enlace: "garchomp.h,cobalion,sylveon.he" (h=HOME, s=shiny, r=regalo, e=entrenado) */
const MARCAS = { visitante: 'h', shiny: 's', regalo: 'r', entrenado: 'e' };
function codificarCaja(caja) {
  return caja.map(e => {
    const m = Object.entries(MARCAS).filter(([k]) => e[k]).map(([, c]) => c).join('');
    return e.id + (m ? '.' + m : '');
  }).join(',');
}
function decodificarCaja(texto) {
  return decodeURIComponent(texto).split(',').filter(Boolean).map((t, i) => {
    const [id, m = ''] = t.split('.');
    const e = { uid: Date.now().toString(36) + i, id };
    for (const [k, c] of Object.entries(MARCAS)) e[k] = m.includes(c);
    return e;
  }).filter(e => S.porId.has(e.id));
}
function cajaDesdeEnlace() {
  if (!location.hash.startsWith('#caja=')) return;
  const nueva = decodificarCaja(location.hash.slice(6));
  history.replaceState(null, '', location.pathname + location.search);
  if (!nueva.length) return;
  const aviso = S.caja.length ? ` Se reemplazarán los ${S.caja.length} que hay ahora en este navegador.` : '';
  if (confirm(`¿Cargar ${nueva.length} Pokémon desde el enlace?${aviso}`)) {
    S.caja = nueva;
    guardarCaja();
  }
}

/* ---------- análisis de un Pokémon ---------- */
function infoChampions(p) {
  const hoy = hoyISO();
  const vigente = r => !r.hasta || r.hasta >= hoy;
  return {
    normal: p.ranch.filter(r => r.tipo === 'normal' && vigente(r)),
    especial: p.ranch.filter(r => r.tipo === 'especial' && vigente(r)),
    evento: p.ranch.filter(r => r.tipo === 'evento' && vigente(r)),
    // Regalo "activo": con fecha de fin futura, o sin fecha de fin y empezado hace menos de 35 días
    regalos: p.regalos.map(r => ({
      ...r,
      activo: r.hasta ? r.hasta >= hoy : (r.desde && diasHasta(r.desde) > -35 && r.desde <= hoy),
    })),
  };
}

function infoUso(id) {
  const fuentes = (S.uso?.fuentes || []).map(f => {
    let valor = f.uso[id];
    const fueraTop = valor === undefined && !!f.codigo; // Pikalytics solo da el top 50
    if (valor === undefined && !f.codigo) valor = 0;
    return { ...f, valor, fueraTop };
  });
  const valores = fuentes.map(f => f.valor).filter(v => typeof v === 'number');
  return { fuentes, max: valores.length ? Math.max(...valores) : null };
}

function lineasUso(u) {
  const reg = S.champions.regulacion.nombre;
  const res = [];
  const torneos = u.fuentes.filter(f => f.tipo === 'torneos');
  if (torneos.length) {
    const partes = torneos.map(f => {
      const v = f.fueraTop ? 'fuera del top 50' : pct(f.valor);
      const extra = f.equipos != null
        ? `${f.nombre.split(' ')[0]}, ${num(f.equipos)} equipos${f.equipos < MUESTRA_PEQUENA ? ', muestra pequeña' : ''}`
        : `${f.nombre.split(' ')[0]}, ${fecha(f.fecha)}`;
      return `${v} (${extra})`;
    });
    res.push({ t: `Uso en torneos ${reg}: ${partes.join(' · ')}` });
    const nums = torneos.filter(f => typeof f.valor === 'number').map(f => f.valor);
    if (nums.length === 2 && Math.abs(nums[0] - nums[1]) > Math.max(8, 0.5 * Math.max(...nums))) {
      res.push({ t: 'Las fuentes de uso no coinciden mucho: tómalo con cautela.', cls: 'aviso' });
    }
  }
  const ranked = u.fuentes.find(f => f.tipo === 'ranked');
  res.push(ranked
    ? { t: `Uso en ranked: ${ranked.fueraTop ? 'fuera del top 50' : pct(ranked.valor)} (Pikalytics, ${fecha(ranked.fecha)})` }
    : { t: `Ranked ${reg}: aún no hay datos públicos (suelen salir al acabar cada temporada).`, cls: 'suave' });
  return res;
}

function lineasConseguir(p) {
  const ch = infoChampions(p);
  const d = S.purpura[p.id];
  const res = [];
  for (const r of ch.normal) {
    const dias = r.hasta ? diasHasta(r.hasta) : null;
    res.push({ t: `Champions: está en el Roster Ranch${r.hasta ? ' hasta el ' + fecha(r.hasta) : ''} (sale al azar en los lotes).` });
    if (dias !== null && dias <= 14) res.push({ t: `El Roster Ranch cambia en ${dias} días: puede dejar de estar.`, cls: 'aviso' });
  }
  if (ch.especial.length) {
    res.push(ch.normal.length
      ? { t: 'Ojo: también hay una versión especial en el Roster Ranch que solo se recluta una vez. Si el tuyo es esa, guárdalo.', cls: 'aviso' }
      : { t: 'Champions: Pokémon especial del Roster Ranch, solo se puede reclutar UNA vez.' });
  }
  for (const r of ch.evento) res.push({ t: `Champions: en el roster temporal «${r.roster}» hasta el ${fecha(r.hasta)}.` });
  for (const r of ch.regalos.filter(r => r.activo)) {
    res.push({ t: `Champions: ahora mismo se regala en «${r.evento}»${r.hasta ? ' (hasta el ' + fecha(r.hasta) + ')' : ''}.` });
  }
  const pasados = ch.regalos.filter(r => !r.activo);
  if (pasados.length) {
    res.push({ t: `Se regaló en: ${pasados.map(r => r.evento).join(', ')} (ya terminado). Si el tuyo es ese, márcalo como Regalo.`, cls: 'suave' });
  }
  if (!ch.normal.length && !ch.especial.length && !ch.evento.length && p.soloTransferencia) {
    res.push({ t: 'Champions: no se recluta; solo llega desde HOME.' });
  }
  if (d) {
    const pre = { facil: 'Púrpura: ', intercambio: 'Púrpura (solo con intercambio): ', no: 'Púrpura: ' }[d.nivel];
    res.push({ t: pre + d.como + (d.revisar ? ' (dato de la especie; la forma está sin verificar)' : '') });
  } else {
    res.push({ t: 'Púrpura: sin datos todavía.', cls: 'suave' });
  }
  return { lineas: res, ch, d };
}

/** Veredicto para un Pokémon de la caja. Devuelve {v, txt, razones} */
function veredicto(e) {
  const p = S.porId.get(e.id);
  const reg = S.champions.regulacion.nombre;
  const u = infoUso(p.id);
  const { lineas, ch, d } = lineasConseguir(p);
  const razones = [];
  if (!p.legal) razones.push({ t: `No es legal en ${reg}.`, cls: 'aviso' });

  if (e.visitante) {
    razones.push({ t: 'Es visitante de HOME: al devolverlo vuelve a HOME y no se pierde.' });
    razones.push({ t: 'HOME gratis tiene 30 huecos: asegúrate de que hay sitio.', cls: 'suave' });
    if (e.entrenado) razones.push({ t: 'Si vuelve a Champions con otra forma, pierde lo entrenado aquí.', cls: 'suave' });
    if (e.shiny || e.regalo) razones.push({ t: 'Es shiny o de regalo: en HOME sigue estando a salvo.', cls: 'suave' });
    return { v: 'home', txt: 'Devuélvelo a HOME', razones: razones.concat(lineasUso(u)) };
  }

  const facilChampions = ch.normal.length > 0;
  const facilPurpura = d?.nivel === 'facil';
  let v, txt, donde = [], prescindible = false;
  if (e.shiny || e.regalo) {
    v = 'guardar'; txt = 'Guárdalo';
    if (e.shiny) razones.push({ t: 'Es shiny: la especie se podrá conseguir, pero ese no.' });
    if (e.regalo) razones.push({ t: 'Es de regalo o evento: no se repite.' });
  } else if (facilPurpura) {
    // Lo único que cuenta como "fácil de recuperar": conseguirlo de forma permanente en Púrpura
    donde = ['Púrpura', facilChampions && 'Champions'].filter(Boolean);
    const extra = facilChampions ? ' (y a veces sale en el Roster Ranch)' : '';
    if (u.max !== null && u.max >= USO_ALTO) {
      v = 'pensar'; txt = 'Piénsatelo';
      razones.push({ t: `Lo puedes volver a capturar en Púrpura${extra}, pero se usa mucho (${pct(u.max)}).` });
    } else if (e.entrenado) {
      v = 'pensar'; txt = 'Piénsatelo';
      razones.push({ t: `Lo puedes volver a capturar en Púrpura${extra}, pero lo has entrenado: volver a entrenarlo cuesta VP.` });
    } else {
      v = 'soltar'; txt = 'Puedes soltarlo';
      const usoTxt = u.max === null ? 'no hay datos de uso'
        : u.max < USO_BAJO ? 'casi no se usa' : `su uso es moderado (${pct(u.max)})`;
      razones.push({ t: `Lo puedes volver a capturar en Púrpura${extra} y ${usoTxt}.` });
    }
  } else if (facilChampions) {
    // No está en Púrpura: solo volvería si sale al azar en el Roster Ranch
    donde = ['Champions'];
    const tambien = d?.nivel === 'intercambio' ? ' o intercambiando' : '';
    if (!e.entrenado && u.max !== null && u.max < USO_BAJO) {
      v = 'pensar'; txt = 'Prescindible'; prescindible = true;
      razones.push({ t: `No está en Púrpura: solo volvería si sale al azar en el Roster Ranch${tambien}. Pero casi no se usa (${pct(u.max)}).` });
    } else {
      v = 'guardar'; txt = 'Guárdalo';
      const porque = e.entrenado ? 'lo has entrenado' : u.max === null ? 'no hay datos de uso' : `se usa (${pct(u.max)})`;
      razones.push({ t: `No está en Púrpura: solo volvería si sale al azar en el Roster Ranch${tambien}, y ${porque}.` });
    }
  } else {
    v = 'guardar'; txt = 'Guárdalo';
    if (ch.especial.length) razones.push({ t: 'Es un Pokémon especial: solo se puede reclutar una vez.' });
    else if (d?.nivel === 'intercambio') razones.push({ t: 'Solo lo recuperarías intercambiando.' });
    else razones.push({ t: 'No podrías volver a conseguirlo con lo que tienes.' });
  }
  const filtro = prescindible ? 'prescindible' : v;
  return { v, txt, donde, filtro, razones: razones.concat(lineas, lineasUso(u)) };
}

/* ---------- interfaz: Mi caja ---------- */
const NOMBRES_V = {
  todos: 'Todos', soltar: 'Puedes soltarlo', home: 'A HOME', prescindible: 'Prescindible',
  pensar: 'Piénsatelo', guardar: 'Guárdalo',
};

function pintarRazones(ul, razones) {
  ul.replaceChildren(...razones.map(r => {
    const li = document.createElement('li');
    li.textContent = r.t;
    if (r.cls) li.className = r.cls;
    return li;
  }));
}

function pintarCaja() {
  const tpl = $('#tpl-tarjeta-caja');
  const items = S.caja.map(e => ({ e, r: veredicto(e) }));
  const cuentas = Object.fromEntries(Object.keys(NOMBRES_V).map(k => [k, 0]));
  cuentas.todos = items.length;
  for (const { r } of items) cuentas[r.filtro]++;

  $('#filtros-caja').replaceChildren(...Object.keys(NOMBRES_V).map(k => {
    const b = document.createElement('button');
    b.className = 'chip';
    b.textContent = `${NOMBRES_V[k]} (${cuentas[k]})`;
    b.setAttribute('aria-pressed', S.filtroCaja === k);
    b.onclick = () => { S.filtroCaja = k; pintarCaja(); };
    return b;
  }));
  $('#resumen').textContent = items.length
    ? `${items.length} Pokémon en la caja · ${cuentas.soltar + cuentas.home} huecos que puedes liberar sin perder nada` +
      (cuentas.prescindible ? ` · ${cuentas.prescindible} prescindibles más` : '')
    : '';
  $('#caja-vacia').hidden = items.length > 0;

  const visibles = items.filter(({ r }) => S.filtroCaja === 'todos' || r.filtro === S.filtroCaja);
  $('#lista-caja').replaceChildren(...visibles.map(({ e, r }) => {
    const p = S.porId.get(e.id);
    const li = tpl.content.firstElementChild.cloneNode(true);
    li.classList.add('v-' + r.v);
    imgSprite(li.querySelector('.sprite'), p);
    li.querySelector('.nombre').textContent = p.es;
    const ver = li.querySelector('.veredicto');
    ver.textContent = r.txt;
    ver.classList.add('v-' + r.v);
    for (const sitio of [...r.donde].reverse()) {
      const s = document.createElement('span');
      s.className = 'donde';
      s.textContent = sitio === 'Champions' ? '↻ Roster Ranch (al azar)' : '🎮 Púrpura';
      s.title = sitio === 'Champions' ? 'Puede volver a salir en los lotes al azar del Roster Ranch' : 'Se consigue de forma permanente en Pokémon Púrpura';
      ver.after(s);
    }
    pintarRazones(li.querySelector('.razones'), r.razones);
    for (const cb of li.querySelectorAll('input[data-marca]')) {
      cb.checked = !!e[cb.dataset.marca];
      cb.onchange = () => { e[cb.dataset.marca] = cb.checked; guardarCaja(); pintarCaja(); };
    }
    li.querySelector('.quitar').onclick = () => {
      S.caja = S.caja.filter(x => x !== e); guardarCaja(); pintarCaja(); pintarTodos();
    };
    return li;
  }));
}

/* ---------- autocompletado ---------- */
function buscar(texto, max = 12) {
  const q = normalizar(texto.trim());
  if (!q) return [];
  const empieza = [], contiene = [];
  for (const it of S.indice) {
    if (it.clave.startsWith(q) || it.clave.includes(' ' + q)) empieza.push(it.p);
    else if (it.clave.includes(q)) contiene.push(it.p);
  }
  return empieza.concat(contiene).slice(0, max);
}

function montarAutocompletado() {
  const input = $('#buscar-anadir');
  const lista = $('#sugerencias');
  let resultados = [], activo = 0;

  const cerrar = () => { lista.hidden = true; resultados = []; };
  const pintar = () => {
    lista.replaceChildren(...resultados.map((p, i) => {
      const li = document.createElement('li');
      li.setAttribute('aria-selected', i === activo);
      const img = document.createElement('img');
      imgSprite(img, p);
      const txt = document.createElement('div');
      const tengo = S.caja.filter(e => e.id === p.id).length;
      txt.innerHTML = `<div></div><small></small>`;
      txt.firstChild.textContent = p.es;
      txt.lastChild.textContent = (p.en !== p.es ? p.en : '') + (tengo ? ` · ya tienes ${tengo}` : '');
      li.append(img, txt);
      li.onmousedown = ev => { ev.preventDefault(); elegir(p); };
      return li;
    }));
    lista.hidden = resultados.length === 0;
  };
  const elegir = p => {
    S.caja.unshift({ uid: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), id: p.id,
      visitante: false, shiny: false, regalo: false, entrenado: false });
    guardarCaja();
    input.value = '';
    cerrar();
    S.filtroCaja = 'todos';
    pintarCaja(); pintarTodos();
    input.focus();
  };
  input.oninput = () => { resultados = buscar(input.value); activo = 0; pintar(); };
  input.onkeydown = ev => {
    if (lista.hidden) return;
    if (ev.key === 'ArrowDown') { activo = (activo + 1) % resultados.length; pintar(); ev.preventDefault(); }
    else if (ev.key === 'ArrowUp') { activo = (activo - 1 + resultados.length) % resultados.length; pintar(); ev.preventDefault(); }
    else if (ev.key === 'Enter') { if (resultados[activo]) elegir(resultados[activo]); ev.preventDefault(); }
    else if (ev.key === 'Escape') cerrar();
  };
  input.onblur = () => setTimeout(cerrar, 150);
}

/* ---------- interfaz: Todos ---------- */
/** Dificultad de conseguir un Pokémon: solo Púrpura cuenta como fácil (el Roster Ranch es al azar). */
function dificultad(p) {
  const d = S.purpura[p.id];
  if (d?.nivel === 'facil') return ['v-soltar', 'Fácil: Púrpura'];
  if (infoChampions(p).normal.length) return ['v-pensar', 'Al azar en el Roster Ranch'];
  if (d?.nivel === 'intercambio') return ['v-pensar', 'Con intercambio'];
  return ['v-guardar', 'Difícil'];
}

const FILTROS_TODOS = {
  todos: ['Todos', () => true],
  notengo: ['No los tengo', (p, t) => !t],
  tengo: ['Los tengo', (p, t) => t > 0],
  purpura: ['Fáciles (Púrpura)', p => S.purpura[p.id]?.nivel === 'facil'],
  ranch: ['Solo Roster Ranch', p => S.purpura[p.id]?.nivel !== 'facil' && infoChampions(p).normal.length > 0],
  dificil: ['Difíciles', p => !infoChampions(p).normal.length && S.purpura[p.id]?.nivel !== 'facil'],
};

function pintarTodos() {
  const q = normalizar($('#buscar-todos').value.trim());
  const tengo = new Map();
  for (const e of S.caja) tengo.set(e.id, (tengo.get(e.id) || 0) + 1);

  $('#filtros-todos').replaceChildren(...Object.entries(FILTROS_TODOS).map(([k, [nombre]]) => {
    const b = document.createElement('button');
    b.className = 'chip';
    b.textContent = nombre;
    b.setAttribute('aria-pressed', S.filtroTodos === k);
    b.onclick = () => { S.filtroTodos = k; pintarTodos(); };
    return b;
  }));

  const filtro = FILTROS_TODOS[S.filtroTodos][1];
  const lista = S.indice
    .filter(({ p, clave }) => (!q || clave.includes(q)) && filtro(p, tengo.get(p.id) || 0))
    .map(({ p }) => ({ p, u: infoUso(p.id) }))
    .sort((a, b) => (b.u.max ?? -1) - (a.u.max ?? -1) || a.p.num - b.p.num);

  $('#cuenta-todos').textContent = `${lista.length} Pokémon · ordenados por uso en ${S.champions.regulacion.nombre}`;
  const MAX = 120; // no pintar cientos de golpe
  $('#lista-todos').replaceChildren(...lista.slice(0, MAX).map(({ p, u }) => {
    const li = document.createElement('li');
    const { lineas, ch, d } = lineasConseguir(p);
    const [clase, etiqueta] = dificultad(p);
    li.className = 'tarjeta ' + clase;
    const img = document.createElement('img');
    img.className = 'sprite'; img.loading = 'lazy';
    imgSprite(img, p);
    const cuerpo = document.createElement('div');
    cuerpo.className = 'cuerpo';
    const titulo = document.createElement('div');
    titulo.className = 'titulo';
    const nombre = document.createElement('span');
    nombre.className = 'nombre'; nombre.textContent = p.es;
    const et = document.createElement('span');
    et.className = 'etiqueta ' + clase;
    et.textContent = etiqueta;
    titulo.append(nombre, et);
    const t = tengo.get(p.id);
    if (t) { const s = document.createElement('span'); s.className = 'tengo'; s.textContent = `En tu caja ×${t}`; titulo.append(s); }
    const ul = document.createElement('ul');
    ul.className = 'razones';
    pintarRazones(ul, lineas.concat(lineasUso(u)));
    cuerpo.append(titulo, ul);
    li.append(img, cuerpo);
    return li;
  }));
  if (lista.length > MAX) {
    const li = document.createElement('li');
    li.className = 'nota';
    li.textContent = `…y ${lista.length - MAX} más. Usa el buscador o los filtros.`;
    $('#lista-todos').append(li);
  }
}

/* ---------- interfaz: Datos ---------- */
function pintarAjustes() {
  const c = S.champions;
  const bloques = [
    [`Regulación ${c.regulacion.nombre}`, `Del ${fecha(c.regulacion.inicio)} al ${fecha(c.regulacion.fin)}` +
      (c.temporada ? ` · Temporada ${c.temporada.nombre} hasta el ${fecha(c.temporada.fin)}` : '') +
      ` · Legales, Roster Ranch y regalos: ${c.fuente}. Actualizado el ${fecha(c.generado)}.`],
  ];
  if (S.purpuraMeta) bloques.push([`Disponibilidad en ${S.purpuraMeta.juego}`, `${S.purpuraMeta.fuente}. Generado el ${fecha(S.purpuraMeta.generado)}.`]);
  for (const f of S.uso?.fuentes || []) {
    const det = f.equipos != null
      ? `${num(f.torneos)} torneos y ${num(f.equipos)} equipos entre el ${fecha(f.desde)} y el ${fecha(f.hasta)}. ${f.nota}`
      : `Formato «${f.codigo}», datos del ${fecha(f.fecha)}. ${f.nota}`;
    bloques.push([f.nombre, det]);
  }
  if (!S.uso) bloques.push(['Uso', 'Todavía no hay datos de uso.']);
  $('#info-fuentes').replaceChildren(...bloques.map(([t, d]) => {
    const div = document.createElement('div');
    div.className = 'fuente';
    div.innerHTML = '<b></b><span></span>';
    div.firstChild.textContent = t;
    div.lastChild.textContent = d;
    return div;
  }));

  $('#enlace').onclick = async () => {
    if (!S.caja.length) { alert('Tu caja está vacía.'); return; }
    const url = location.origin + location.pathname + '#caja=' + codificarCaja(S.caja);
    try {
      if (navigator.share) { await navigator.share({ title: 'Mi caja de Limpiacajas', url }); return; }
      await navigator.clipboard.writeText(url);
      alert('Enlace copiado. Mándatelo y ábrelo en el otro dispositivo.');
    } catch (err) {
      if (err?.name !== 'AbortError') prompt('Copia este enlace y ábrelo en el otro dispositivo:', url);
    }
  };
  $('#exportar').onclick = () => {
    const blob = new Blob([JSON.stringify({ version: 1, fecha: new Date().toISOString(), caja: S.caja }, null, 1)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `limpiacajas-${hoyISO()}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  $('#importar').onchange = async ev => {
    const f = ev.target.files[0];
    if (!f) return;
    try {
      const datos = JSON.parse(await f.text());
      const caja = (datos.caja || []).filter(e => S.porId.has(e.id));
      if (!confirm(`Se cargarán ${caja.length} Pokémon y se reemplazará la caja actual. ¿Seguir?`)) return;
      S.caja = caja; guardarCaja(); pintarCaja(); pintarTodos();
    } catch { alert('Ese archivo no es una copia válida.'); }
    ev.target.value = '';
  };
  $('#vaciar').onclick = () => {
    if (S.caja.length && confirm(`¿Quitar los ${S.caja.length} Pokémon de la caja? Haz antes una copia si la quieres guardar.`)) {
      S.caja = []; guardarCaja(); pintarCaja(); pintarTodos();
    }
  };
}

/* ---------- arranque ---------- */
function montarPestanas() {
  for (const b of document.querySelectorAll('.pestanas button')) {
    b.onclick = () => {
      for (const o of document.querySelectorAll('.pestanas button')) o.setAttribute('aria-selected', o === b);
      for (const v of document.querySelectorAll('.vista')) v.hidden = v.id !== 'vista-' + b.dataset.vista;
      window.scrollTo(0, 0);
    };
  }
}

(async function iniciar() {
  montarPestanas();
  try {
    await cargarDatos();
  } catch (err) {
    $('main').innerHTML = `<p class="vacio">${err.message}</p>`;
    return;
  }
  const r = S.champions.regulacion;
  $('#insignia-reg').textContent = `${r.nombre} · hasta ${fecha(r.fin)}`;
  cargarCaja();
  cajaDesdeEnlace();
  montarAutocompletado();
  $('#buscar-todos').oninput = pintarTodos;
  pintarCaja();
  pintarTodos();
  pintarAjustes();
})();
