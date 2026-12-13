import { consultar } from './api.js'
import { configurarRegistro } from './registro.js'
import { mostrarLocalidades } from './seleccion.js'
import { buscarClub } from './clubes.js'

const buscar = selector => document.querySelector(selector)
const cartelera = buscar('#cartelera')
const mensaje = buscar('#mensaje')
let revision = 0

// La fecha del partido siempre se presenta en la hora del estadio.
const fecha = new Intl.DateTimeFormat('es-EC', {
  timeZone: 'America/Guayaquil', weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
})
const hora = new Intl.DateTimeFormat('es-EC', {
  timeZone: 'America/Guayaquil', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})

const colores = new Map([
  ['liga de quito', ['LDU', '#f5f8ff', '#c22842']],
  ['barcelona sc', ['BSC', '#ffdb43', '#c62d35']],
  ['emelec', ['EME', '#3786ef', '#c2e0fd']],
  ['independiente del valle', ['IDV', '#172238', '#4cc3ff']],
])

function prepararEscudo(equipo, nombre, lado) {
  const letras = nombre.split(/\s+/).map(palabra => palabra[0]).join('')
  const [siglas, fondo, franja] = colores.get(nombre.toLowerCase()) || [
    (letras.length > 1 ? letras : nombre).slice(0, 3).toUpperCase(),
    lado === 0 ? '#63ded2' : '#ffab79', '#fff',
  ]
  equipo.querySelector('h3').textContent = nombre
  equipo.querySelector('.escudo span').textContent = siglas
  equipo.style.setProperty('--fondo', fondo)
  equipo.style.setProperty('--franja', franja)
  const club = buscarClub(nombre)
  if (club) {
    const imagen = new Image()
    imagen.className = 'escudo-real'
    imagen.alt = ''
    // Si el escudo no se puede cargar, se siguen viendo las iniciales.
    imagen.onload = () => equipo.querySelector('.escudo').replaceWith(imagen)
    imagen.src = '/static/escudos/' + club.archivo + '.png'
  }
}

function tarjeta(evento, administrador, compra) {
  const nodo = buscar('#tarjeta').content.cloneNode(true)
  const fechaHora = new Date(evento.inicio)
  const cuando = fecha.format(fechaHora) + '  ·  ' + hora.format(fechaHora)
  const tiempo = nodo.querySelector('time')
  tiempo.dateTime = evento.inicio
  tiempo.textContent = cuando
  const equipos = nodo.querySelectorAll('.equipo')
  prepararEscudo(equipos[0], evento.local, 0)
  prepararEscudo(equipos[1], evento.visitante, 1)
  nodo.querySelector('.sede span').textContent = evento.estadio

  const agotado = evento.desde_centavos === null
  nodo.querySelector('.precio small').hidden = agotado
  nodo.querySelector('.precio strong').textContent = agotado
    ? 'Agotado' : '$' + (evento.desde_centavos / 100).toFixed(2)
  const boton = nodo.querySelector('button')
  boton.textContent = administrador || agotado ? 'Ver localidades' : 'Elegir entradas'
  boton.onclick = () => {
    if (Date.now() >= fechaHora.getTime()) {
      mensaje.textContent = 'El partido ya comenzó. Actualiza la cartelera.'
      return
    }
    mostrarLocalidades(evento, cuando, administrador, compra)
  }
  return nodo
}

export function limpiarCartelera() {
  revision++
  document.querySelectorAll('dialog[open]').forEach(ventana => ventana.close())
  cartelera.replaceChildren()
  buscar('#alta').reset()
  buscar('#resumen').textContent = ''
  mensaje.textContent = ''
}

export async function abrirCartelera(cuenta, cerrar) {
  const administrador = cuenta.rol === 'administrador'
  buscar('#nuevo').hidden = !administrador

  async function cargar(confirmacion = '') {
    // Si el usuario cambió de cuenta, ignoramos los resultados de la sesión anterior.
    const turno = ++revision
    buscar('#recargar').disabled = true
    try {
      const [eventos, datos] = await Promise.all([
        consultar('partidos'), consultar(administrador ? 'administracion' : 'aficionado'),
      ])
      if (turno !== revision) return
      const compra = { cargar, cerrar, correo: cuenta.correo }
      cartelera.replaceChildren(...eventos.map(evento => tarjeta(evento, administrador, compra)))
      mensaje.textContent = confirmacion || (eventos.length ? '' : 'Aún no hay próximos partidos.')
      buscar('#resumen').textContent = administrador
        ? `Partidos registrados: ${datos.partidos} · Aficionados: ${datos.aficionados}`
        : `Mis entradas: ${datos.entradas}`
    } catch (error) {
      if (turno !== revision) return
      if (error.estado === 401) return cerrar('Tu sesión venció. Vuelve a ingresar.')
      mensaje.textContent = confirmacion + ' No se pudo cargar la cartelera. Pulsa Actualizar.'
    } finally {
      if (turno === revision) buscar('#recargar').disabled = false
    }
  }

  buscar('#recargar').onclick = () => cargar()
  if (administrador) configurarRegistro(cargar, cerrar)
  await cargar()
}

document.querySelectorAll('.cerrar').forEach(boton => {
  boton.onclick = () => boton.closest('dialog').close()
})
