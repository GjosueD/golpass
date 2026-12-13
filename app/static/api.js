export async function consultar(ruta, metodo = 'GET', datos) {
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
