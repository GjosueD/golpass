export async function consultar(ruta, metodo = 'GET', datos) {
  const respuesta = await fetch('/api/' + ruta, {
    method: metodo,
    headers: datos ? {'Content-Type': 'application/json'} : {},
    body: JSON.stringify(datos),
  })
  if (respuesta.status === 204) return
  if (!respuesta.ok) {
    const cuerpo = await respuesta.json().catch(() => ({}))
    const detalle = cuerpo.detail || 'No se pudo completar la operación.'
    const referencia = cuerpo.referencia ? ' Referencia: ' + cuerpo.referencia : ''
    const error = new Error(detalle + referencia)
    error.estado = respuesta.status
    throw error
  }
  return respuesta.json()
}
