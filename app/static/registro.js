import { consultar } from './api.js'
import { buscarClub } from './clubes.js'

const ventana = document.querySelector('#registro')
const formulario = document.querySelector('#alta')
const boton = formulario.querySelector('.principal')
const error = document.querySelector('#error-alta')

formulario.oninput = () => { error.textContent = '' }

function leerPartido() {
  const datos = new FormData(formulario)
  const local = buscarClub(datos.get('local'))?.nombre || datos.get('local').trim()
  const visitante = buscarClub(datos.get('visitante'))?.nombre || datos.get('visitante').trim()
  const estadio = datos.get('estadio').trim()
  if (!local || !visitante || !estadio) throw Error('Escribe los equipos y el estadio.')
  if (local.toLowerCase() === visitante.toLowerCase()) throw Error('Elige dos equipos distintos.')

  // El administrador escribe la hora de Ecuador continental, incluso cuando viaja.
  const inicio = new Date(datos.get('fecha') + 'T' + datos.get('hora') + '-05:00')
  if (!(inicio > new Date())) throw Error('Elige una fecha y hora futuras.')
  const localidades = ['General', 'Tribuna', 'Palco'].map(nombre => ({
    nombre,
    capacidad: Number(datos.get('cupo' + nombre)),
    precio_centavos: Math.round(Number(datos.get('precio' + nombre)) * 100),
  }))
  return {local, visitante, estadio, inicio: inicio.toISOString(), localidades}
}

export function configurarRegistro(cargar, cerrar) {
  document.querySelector('#nuevo').onclick = () => {
    error.textContent = ''
    ventana.showModal()
  }
  formulario.onsubmit = async evento => {
    evento.preventDefault()
    error.textContent = ''
    boton.disabled = true
    try {
      const partido = leerPartido()
      await consultar('partidos', 'POST', partido)
      ventana.close()
      formulario.reset()
      await cargar('Partido publicado. ' + partido.local + ' vs. ' + partido.visitante)
    } catch (fallo) {
      if (fallo.estado === 401) return cerrar('Tu sesión venció. Vuelve a ingresar.')
      error.textContent = fallo instanceof TypeError || fallo instanceof SyntaxError
        ? 'No pudimos confirmar la publicación. Actualiza la cartelera antes de reintentar.'
        : fallo.message
    } finally {
      boton.disabled = false
    }
  }
}
