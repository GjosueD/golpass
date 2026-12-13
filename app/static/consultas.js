import { buscarClub } from './clubes.js'

const buscar = selector => document.querySelector(selector)
const precio = centavos => '$' + (centavos / 100).toFixed(2)
const titulo = partido => partido.local + ' vs. ' + partido.visitante
const fecha = new Intl.DateTimeFormat('es-EC', {
  timeZone: 'America/Guayaquil', day: 'numeric', month: 'short', year: 'numeric',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})
const horario = partido => fecha.format(new Date(partido.inicio))
const visor = buscar('#visor')
const filtro = buscar('#partido-informe')

function encabezado(nodo, partido) {
  nodo.querySelector('h3').textContent = titulo(partido)
  nodo.querySelector('.horario').textContent = horario(partido)
  for (const nombre of [partido.local, partido.visitante]) {
    const club = buscarClub(nombre)
    if (!club) continue
    const escudo = new Image()
    escudo.alt = ''
    escudo.src = '/static/escudos/' + club.archivo + '.png'
    nodo.querySelector('.clubes').append(escudo)
  }
}

function ampliar(boleto, url) {
  buscar('#titulo-visor').textContent = titulo(boleto)
  buscar('#zona-visor').textContent = boleto.localidad + ' · Entrada #' + boleto.id
  buscar('#info-visor').textContent = horario(boleto) + ' · ' + boleto.estadio
  buscar('#codigo-visor').textContent = boleto.codigo
  buscar('#error-qr').textContent = ''
  const imagen = buscar('#qr-visor')
  imagen.hidden = false
  imagen.onerror = () => {
    imagen.hidden = true
    buscar('#error-qr').textContent = 'No se pudo cargar el QR. Actualiza tus entradas.'
  }
  imagen.src = url
  visor.showModal()
}

buscar('#cerrar-visor').onclick = () => visor.close()
visor.onclose = () => {
  buscar('#codigo-visor').textContent = ''
  buscar('#qr-visor').removeAttribute('src')
}

function crearBoleto(boleto) {
  const nodo = buscar('#plantilla-boleto').content.cloneNode(true)
  encabezado(nodo, boleto)
  nodo.querySelector('.etiqueta').textContent = boleto.iniciado ? 'Partido iniciado' : 'Entrada #' + boleto.id
  nodo.querySelector('.localidad').textContent = boleto.localidad
  nodo.querySelector('.estadio').textContent = boleto.estadio
  nodo.querySelector('.compra').textContent = 'Compra #' + boleto.compra_id
  nodo.querySelector('code').textContent = boleto.codigo
  nodo.querySelector('.importe').textContent = precio(boleto.precio_centavos)

  // El navegador solicita el QR con la misma sesión de quien abrió Mis entradas.
  const url = '/api/entradas/' + boleto.id + '/qr'
  const imagen = nodo.querySelector('.qr')
  const boton = nodo.querySelector('.ampliar')
  imagen.onerror = () => {
    imagen.hidden = true
    boton.querySelector('span').textContent = 'Reintentar QR'
  }
  imagen.src = url
  boton.onclick = () => ampliar(boleto, url)
  return nodo
}

export function mostrarEntradas(boletos) {
  const lista = buscar('#entradas')
  lista.replaceChildren(...boletos.map(crearBoleto))
  if (!boletos.length) {
    const enlace = document.createElement('a')
    enlace.href = '#partidos'
    enlace.className = 'accion'
    enlace.textContent = 'Ver próximos partidos'
    lista.append(enlace)
  }
  buscar('#resumen').textContent = 'Mis entradas: ' + boletos.length
}

function sumar(zonas) {
  return zonas.reduce((resultado, zona) => {
    resultado.vendidas += zona.vendidas
    resultado.disponibles += zona.disponibles
    resultado.ingresos_centavos += zona.ingresos_centavos
    return resultado
  }, {vendidas: 0, disponibles: 0, ingresos_centavos: 0})
}

function fila(seccion, nombre, datos) {
  const renglon = seccion.insertRow()
  const etiqueta = document.createElement('th')
  etiqueta.scope = 'row'
  etiqueta.textContent = nombre
  renglon.append(etiqueta)
  renglon.insertCell().textContent = datos.vendidas
  renglon.insertCell().textContent = datos.disponibles
  renglon.insertCell().textContent = precio(datos.ingresos_centavos)
}

function crearInforme(evento) {
  const nodo = buscar('#plantilla-informe').content.cloneNode(true)
  encabezado(nodo, evento)
  nodo.querySelector('.horario').textContent += ' · ' + evento.estadio
  const totales = sumar(evento.localidades)
  nodo.querySelector('.recaudacion strong').textContent = precio(totales.ingresos_centavos)
  nodo.querySelector('table').setAttribute('aria-label', 'Ventas de ' + titulo(evento))
  for (const zona of evento.localidades) {
    fila(nodo.querySelector('tbody'), zona.nombre, zona)
  }
  fila(nodo.querySelector('tfoot'), 'Total', totales)
  return nodo
}

export function mostrarVentas(partidos) {
  const anterior = filtro.value
  filtro.replaceChildren(new Option('Todos los partidos', ''))
  for (const evento of partidos) {
    filtro.add(new Option(titulo(evento) + ' · ' + horario(evento), evento.id))
  }
  if (partidos.some(p => String(p.id) === anterior)) filtro.value = anterior
  filtro.onchange = () => {
    // La tabla y los tres indicadores se calculan con la misma selección.
    const visibles = partidos.filter(p => !filtro.value || filtro.value === String(p.id))
    const totales = sumar(visibles.flatMap(p => p.localidades))
    buscar('#vendidas').textContent = totales.vendidas
    buscar('#restantes').textContent = totales.disponibles
    buscar('#ingresos').textContent = precio(totales.ingresos_centavos)
    buscar('#informes').replaceChildren(...visibles.map(crearInforme))
    buscar('#resumen').textContent = 'Partidos mostrados: ' + visibles.length
  }
  filtro.onchange()
}
