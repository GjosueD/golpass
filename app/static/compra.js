import { consultar } from './api.js'

const buscar = selector => document.querySelector(selector)
const ventana = buscar('#seleccion')
const confirmar = buscar('#confirmar')
const rechazar = buscar('#rechazar')
const aviso = buscar('#error-compra')
const dinero = centavos => '$' + (centavos / 100).toFixed(2)

function mostrarRecibo(evento, cuando, zona, recibo) {
  buscar('#partido-recibo').textContent = evento.local + ' vs. ' + evento.visitante
  buscar('#fecha-recibo').textContent = cuando + ' · ' + evento.estadio
  buscar('#numero-recibo').textContent = 'Compra #' + recibo.compra_id
  buscar('#resumen-recibo').textContent =
    `${zona.nombre} · ${recibo.cantidad} × ${dinero(recibo.precio_centavos)}`
  buscar('#importe-recibo').textContent = dinero(recibo.total_centavos)
  buscar('#codigos').replaceChildren(...recibo.codigos.map(codigo => {
    const fila = document.createElement('li')
    fila.textContent = codigo
    return fila
  }))
  buscar('#recibo').showModal()
}

buscar('#aceptar').onclick = () => buscar('#recibo').close()
buscar('#ver-entradas').onclick = () => {
  buscar('#recibo').close()
  location.hash = 'mis-entradas'
}
buscar('#recibo').onclose = () => buscar('#codigos').replaceChildren()

export function prepararCompra(evento, cuando, { cargar, cerrar, correo }) {
  rechazar.checked = false
  rechazar.onchange = () => { aviso.textContent = '' }
  confirmar.onclick = async () => {
    if (confirmar.disabled) return
    const zona = evento.localidades.find(z => z.id === Number(buscar('#opciones :checked').value))
    const cantidad = buscar('#cantidad').valueAsNumber
    const pago = rechazar.checked ? 'rechazado' : 'aprobado'

    // Si se corta la conexión, el siguiente intento recupera el mismo comprobante.
    const intento = JSON.stringify(['golpass', correo, zona.id, cantidad, pago])
    const clave = sessionStorage.getItem(intento) || crypto.randomUUID()
    sessionStorage.setItem(intento, clave)

    const controles = ventana.querySelectorAll('button:enabled, input:enabled')
    controles.forEach(control => { control.disabled = true })
    ventana.oncancel = evento => evento.preventDefault()
    confirmar.textContent = 'Procesando…'
    aviso.textContent = ''
    try {
      const recibo = await consultar('compras', 'POST', {
        localidad_id: zona.id, cantidad, pago, clave_solicitud: clave,
      })
      sessionStorage.removeItem(intento)
      if (!ventana.open) return
      ventana.close()
      mostrarRecibo(evento, cuando, zona, recibo)
      await cargar()
    } catch (error) {
      if (!ventana.open) return
      if (error.estado === 401) return cerrar('Tu sesión venció. Vuelve a ingresar.')
      if (error.estado && error.estado < 500) {
        sessionStorage.removeItem(intento)
        aviso.textContent = error.message
        if (error.estado === 409 && pago === 'aprobado') {
          ventana.close()
          await cargar(error.message)
        }
      } else {
        const causa = error.estado ? error.message : 'No recibimos la confirmación.'
        aviso.textContent = causa + ' Revisa Mis entradas o reintenta con la misma selección para evitar duplicados.'
      }
    } finally {
      controles.forEach(control => { control.disabled = false })
      confirmar.textContent = 'Confirmar compra'
      ventana.oncancel = null
    }
  }
}
