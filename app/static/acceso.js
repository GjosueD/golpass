import { consultar } from './api.js'
import { abrirCartelera, limpiarCartelera } from './cartelera.js'

const buscar = selector => document.querySelector(selector)
const acceso = buscar('#acceso')
const perfil = buscar('#perfil')
const aviso = buscar('#aviso')
const campoClave = buscar('#clave')

const entrada = buscar('#entrada')
buscar('#logo').append(buscar('.marca').cloneNode(true))
let cuentaActual = ''
let revision = 0

function formulario(mensaje = '') {
  revision++
  cuentaActual = ''
  limpiarCartelera()
  history.replaceState(null, '', location.pathname)
  document.title = 'GolPass · Acceso'
  entrada.hidden = false
  perfil.hidden = true
  acceso.hidden = false
  acceso.reset()
  campoClave.type = 'password'
  buscar('#mostrar').textContent = 'Mostrar'
  aviso.textContent = mensaje
}

// Los botones rellenan los datos. Solo el servidor decide qué permisos tiene la cuenta.
document.querySelectorAll('[data-correo]').forEach(boton => {
  boton.onclick = () => {
    buscar('#correo').value = boton.dataset.correo
    campoClave.value = buscar('fieldset').dataset.clave
    aviso.textContent = ''
    buscar('#acceso .principal').focus()
  }
})

buscar('#mostrar').onclick = evento => {
  const oculta = campoClave.type === 'password'
  campoClave.type = oculta ? 'text' : 'password'
  evento.target.textContent = oculta ? 'Ocultar' : 'Mostrar'
}

async function actualizar() {
  const turno = ++revision
  try {
    const cuenta = await consultar('sesion')
    if (turno !== revision) return
    if (cuentaActual !== cuenta.correo + cuenta.rol) {
      limpiarCartelera()
      cuentaActual = cuenta.correo + cuenta.rol
    } else if (document.querySelector('dialog[open]')) {
      return
    }
    buscar('#saludo').textContent = cuenta.nombre
    buscar('#rol').textContent = cuenta.rol
    document.title = 'GolPass · Cartelera'
    entrada.hidden = true
    acceso.reset()
    acceso.hidden = true
    perfil.hidden = false
    aviso.textContent = ''
    await abrirCartelera(cuenta, formulario)
  } catch (error) {
    if (turno !== revision) return
    if (error.estado === 401) return formulario()
    const detalle = error.estado ? error.message : 'No pudimos consultar tu cuenta. Intenta de nuevo.'
    if (perfil.hidden) formulario(detalle)
    else buscar('#mensaje').textContent = detalle
  }
}

acceso.onsubmit = async evento => {
  evento.preventDefault()
  const boton = buscar('#acceso .principal')
  boton.disabled = true
  aviso.textContent = 'Verificando tus datos…'
  try {
    await consultar('sesion', 'POST', {correo: buscar('#correo').value, clave: campoClave.value})
    await actualizar()
  } catch (error) {
    aviso.textContent = error.estado ? error.message : 'No pudimos conectar con GolPass.'
  } finally {
    boton.disabled = false
  }
}

buscar('#salir').onclick = async () => {
  try {
    await consultar('sesion', 'DELETE')
    formulario()
  } catch (error) {
    if (error.estado === 401) formulario()
    else buscar('#mensaje').textContent = error.estado ? error.message : 'No pudimos cerrar tu sesión. Intenta de nuevo.'
  }
}

// Al volver a la pestaña comprobamos si se cerró la cuenta en otra ventana.
window.addEventListener('pageshow', actualizar)
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && !perfil.hidden) actualizar()
})
