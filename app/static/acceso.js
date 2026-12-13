const buscar = selector => document.querySelector(selector)
const acceso = buscar('#acceso')
const perfil = buscar('#perfil')
const aviso = buscar('#aviso')
const campoClave = buscar('#clave')

async function consultar(ruta, metodo = 'GET', datos) {
  const respuesta = await fetch('/api/' + ruta, {
    method: metodo,
    headers: datos ? {'Content-Type': 'application/json'} : {},
    body: JSON.stringify(datos),
  })
  if (respuesta.status === 204) return
  if (!respuesta.ok) {
    const error = new Error((await respuesta.json()).detail)
    error.estado = respuesta.status
    throw error
  }
  return respuesta.json()
}

function formulario(mensaje = '') {
  perfil.hidden = true
  acceso.hidden = false
  acceso.reset()
  campoClave.type = 'password'
  buscar('#mostrar').textContent = 'Mostrar'
  aviso.textContent = mensaje
}

// Los botones rellenan los datos. Solo el servidor decide quÃ© permisos tiene la cuenta.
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
  try {
    const cuenta = await consultar('sesion')
    const administra = cuenta.rol === 'administrador'
    const datos = await consultar(administra ? 'administracion' : 'aficionado')
    buscar('#saludo').textContent = 'Hola, ' + cuenta.nombre.split(' ')[0]
    buscar('#rol').textContent = cuenta.rol
    buscar('#identidad').textContent = cuenta.correo
    buscar('#resumen').textContent = administra
      ? `${datos.partidos} partidos registrados Â· ${datos.aficionados} aficionados`
      : `Mis entradas Â· ${datos.entradas}`
    acceso.reset()
    acceso.hidden = true
    perfil.hidden = false
    aviso.textContent = ''
  } catch (error) {
    formulario(error.estado === 401 ? '' : 'No pudimos consultar tu cuenta. Intenta de nuevo.')
  }
}

acceso.onsubmit = async evento => {
  evento.preventDefault()
  const boton = buscar('#acceso .principal')
  boton.disabled = true
  aviso.textContent = 'Verificando tus datosâ€¦'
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
    else aviso.textContent = 'No pudimos cerrar tu sesiÃ³n. Intenta de nuevo.'
  }
}

// Al volver a la pestaÃ±a comprobamos si se cerrÃ³ la cuenta en otra ventana.
window.addEventListener('pageshow', actualizar)
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && !perfil.hidden) actualizar()
})
