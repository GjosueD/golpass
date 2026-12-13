import { prepararCompra } from './compra.js'

const buscar = selector => document.querySelector(selector)
const dinero = centavos => '$' + (centavos / 100).toFixed(2)
const cantidad = buscar('#cantidad')
const opciones = buscar('#opciones')
const ventana = buscar('#seleccion')
const menos = buscar('#menos')
const mas = buscar('#mas')

function elegir(zona) {
  cantidad.value = 1
  cantidad.max = zona.disponibles
  function calcular() {
    const n = cantidad.valueAsNumber
    const valido = Number.isInteger(n) && n >= 1 && n <= zona.disponibles
    buscar('#confirmar').disabled = !valido
    buscar('#error-compra').textContent = ''
    menos.disabled = !valido || n === 1
    mas.disabled = !valido || n === zona.disponibles
    buscar('#limite').textContent = valido ? '' : zona.disponibles === 1
      ? 'Solo queda una entrada.' : `Ingresa un número entero entre 1 y ${zona.disponibles}.`
    buscar('#detalle').textContent = valido ? `${zona.nombre} · ${n} × ${dinero(zona.precio_centavos)}` : ''
    // Calculamos con centavos enteros para que el total coincida con el precio anunciado.
    buscar('#total').textContent = valido ? dinero(n * zona.precio_centavos) : '—'
  }
  cantidad.oninput = calcular
  menos.onclick = () => { cantidad.stepDown(); calcular() }
  mas.onclick = () => { cantidad.stepUp(); calcular() }
  calcular()
}

export function mostrarLocalidades(evento, cuando, administrador, compra) {
  buscar('#titulo-seleccion').textContent = evento.local + ' vs. ' + evento.visitante
  buscar('#datos-evento').textContent = cuando + ' · ' + evento.estadio
  opciones.replaceChildren()
  const primera = evento.localidades.find(zona => zona.disponibles > 0)
  buscar('#calculo').hidden = administrador || !primera
  for (const zona of evento.localidades) {
    const fila = document.createElement(administrador ? 'div' : 'label')
    fila.className = 'zona'
    if (!administrador) {
      const radio = document.createElement('input')
      radio.type = 'radio'
      radio.name = 'localidad'
      radio.value = zona.id
      radio.disabled = zona.disponibles === 0
      radio.checked = zona === primera
      radio.onchange = () => elegir(zona)
      fila.append(radio)
    }
    const titulo = document.createElement('strong')
    titulo.textContent = zona.nombre
    const cupo = document.createElement('small')
    cupo.textContent = zona.disponibles === 0 ? 'Agotada' : zona.disponibles === 1
      ? '1 disponible' : zona.disponibles + ' disponibles'
    titulo.append(cupo)
    const precio = document.createElement('b')
    precio.textContent = dinero(zona.precio_centavos)
    fila.append(titulo, precio)
    opciones.append(fila)
  }
  buscar('#error-compra').textContent = ''
  if (!administrador && primera) {
    elegir(primera)
    prepararCompra(evento, cuando, compra)
  }
  ventana.showModal()
}

buscar('#volver').onclick = () => ventana.close()
