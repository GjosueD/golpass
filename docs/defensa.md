# GolPass · Guía para la defensa

**Pregunta inicial** — Si dos personas pulsan *Confirmar compra* al mismo tiempo, ¿quién recibe la última entrada de Palco y cómo sabemos que solo se vendió una?

## Preparación antes de exponer

1. Revisa los [siete requisitos funcionales](../README.md#requisitos-funcionales) y los [accesos de prueba](../README.md#cuentas-de-prueba). Abre el proyecto, dos terminales en la raíz y el navegador.
2. Con Docker iniciado y conexión a internet, descarga las imágenes y prepara el ensayo. Estas instrucciones mantienen las ventas existentes.

```sh
docker compose pull db observabilidad
docker compose build app
python scripts/defensa.py
docker compose down
```

3. Comprueba que el ensayo finalice sin errores. El último comando deja los servicios habituales detenidos para levantarlos en vivo. Si los partidos originales ya empezaron o se agotaron, prepara antes un encuentro futuro con Valeria.
4. Usa el mismo dominio al abrir la aplicación y la API. Antes de empezar, abre una ventana privada sin sesión. Para ver el ensayo en el puerto 18000 utiliza **otro perfil del navegador**. Las cookies de un mismo dominio se comparten entre puertos.

## Recorrido de 14 minutos

El último minuto queda disponible para preguntas o demoras en el arranque.

| Minutos | Mostrar en vivo | Evidencia |
| --- | --- | --- |
| 0–1 | Presenta el caso del último Palco y resume los requisitos. | El aficionado compra y revisa sus boletos. El administrador publica partidos y controla los cupos e ingresos. |
| 1–2 | Abre [Compose](../compose.yaml). Ejecuta `docker compose up -d --wait` y `docker compose ps`. | Tres servicios saludables y [PostgreSQL conectado](http://localhost:8000/salud). |
| 2–3 | En otra terminal ejecuta `python scripts/defensa.py --pausa`. Mientras arranca, abre [Mis entradas en la API](http://localhost:8000/api/entradas) sin sesión. | La API devuelve 401. Entra como Ana en [GolPass](http://localhost:8000), vuelve a la misma URL y actualiza para obtener 200. |
| 3–5 | En la aplicación habitual muestra un rechazo simulado, desmarca la casilla y compra dos entradas de Tribuna. Abre sus QR. | El rechazo conserva el cupo. La compra aprobada genera dos códigos. [Ventas en la API](http://localhost:8000/api/administracion/ventas) devuelve 403 a Ana. |
| 5–8 | Revisa la salida de la segunda terminal y entra como Valeria en la [copia de ensayo](http://localhost:18000). Abre Ventas y filtra el primer partido. | En la copia hay dos compras, tres boletos y USD 75 después de reiniciar PostgreSQL. Explica las cuatro pruebas ACID de la tabla siguiente. |
| 8–10 | Abre [Grafana del ensayo](http://localhost:13001/d/golpass/golpass). Selecciona el registro de General con pago rechazado y abre *Trace*. | Se ven cuatro rechazos, dos ventas y un reintento. La traza termina en el pago. Compárala con la de Tribuna, que incluye la emisión. |
| 10–13 | Recorre los archivos y los cinco comentarios SOLID enlazados abajo. | Justifica quién comprueba la identidad, quién decide la venta y quién guarda los cambios. |
| 13–14 | En el navegador de Ana pulsa **Cerrar sesión**. Actualiza la dirección de sus entradas. En la segunda terminal pulsa Intro. | La API vuelve a responder 401 y Docker retira únicamente la copia temporal. |

**Tiempos de referencia** — En una copia recién clonada, con las imágenes disponibles, el arranque con construcción y espera de los tres servicios tardó 37 segundos. El ensayo automático sin pausa tardó unos 2 minutos, incluida la retirada de su copia. El tiempo de explicación oral está presupuestado en el guion. La primera descarga depende de la conexión.

## Las cuatro pruebas ACID

| Propiedad | Qué ocurre en el ensayo | Dónde verlo |
| --- | --- | --- |
| Atomicidad | El pago de dos entradas de General falla después de descontarlas. La transacción revierte el cambio y quedan 10. | [Inicio y fin de la transacción](../app/rutas/compras.py#L38) y [orden de descuento, pago y emisión](../app/servicios/compras.py#L106). |
| Consistencia | Pedir 11 cuando quedan 10 devuelve 409. Enviar una cantidad negativa devuelve 422. La base impide cupos negativos y totales incorrectos. | [Reglas de venta](../app/servicios/compras.py#L67) y [restricciones de las tablas](../app/modelos/__init__.py#L52). |
| Aislamiento | Ana y Luis solicitan la última entrada de Palco a la vez. Cualquiera puede ganar. Una petición devuelve 201 y la otra 409. | [Bloqueo de la localidad](../app/repositorios/ventas.py#L38) y [prueba simultánea](../pruebas/test_compras.py#L160). |
| Durabilidad | Tras detener PostgreSQL, la ruta de salud devuelve 503. Al reiniciarlo se comparan las ventas, los cupos y una huella de los códigos originales. | [Volumen de datos](../compose.yaml), [ejecución del reinicio](../scripts/defensa.py) y [comprobaciones antes y después](../pruebas/defensa.py). |

**Doble clic y concurrencia son casos distintos.** El bloqueo de la localidad protege el último cupo frente a compradores distintos. Para reconocer un [reintento de la misma persona](../app/repositorios/ventas.py#L14), primero se revisa la clave de la solicitud. Una repetición idéntica devuelve el recibo anterior con 200. La [restricción de unicidad](../app/modelos/__init__.py#L69) protege la combinación de usuario y clave.

## Dónde explicar SOLID

| Principio | Comentario en el código | Pregunta para la defensa |
| --- | --- | --- |
| S · Responsabilidad única | [Dibujar el QR](../app/servicios/entradas.py#L35) | ¿Qué cambia al agrandar el código? Solo su dibujo. La compra y el cupo permanecen iguales. |
| O · Abierto/cerrado | [Lista de reglas](../app/servicios/compras.py#L81) | ¿Cómo limitar una compra a una entrada? La [prueba del límite](../pruebas/test_compras.py#L83) agrega una regla temporal y luego verifica que las reglas habituales sigan aceptando dos. |
| L · Sustitución de Liskov | [Simuladores de pago](../app/servicios/compras.py#L46) | ¿Por qué se pueden intercambiar? Ambos reciben el importe y devuelven una decisión que la compra sabe interpretar. |
| I · Segregación de interfaces | [Operaciones de la caja](../app/servicios/compras.py#L58) | ¿Necesita la caja publicar partidos? Solo necesita buscar una compra previa, comprobar la localidad, registrar la venta y emitir los boletos. |
| D · Inversión de dependencias | [Servicio de compra](../app/servicios/compras.py#L90) | ¿Quién elige la base y el simulador? La [ruta de compra](../app/rutas/compras.py#L31) los proporciona. El servicio trabaja con las operaciones de caja y pago que necesita. |

## Mapa del código

- [Inicio de FastAPI](../app/main.py), [plantillas](../app/plantillas/) y [archivos del navegador](../app/static/). La interfaz y la API se sirven desde la misma aplicación.
- [Inicio de sesión](../app/seguridad/sesiones.py#L24), [control de sesión y rol](../app/seguridad/sesiones.py#L54) y [cierre](../app/seguridad/sesiones.py#L90). El servidor verifica la firma, la caducidad y la revocación en PostgreSQL. También [comprueba el propietario del QR](../app/servicios/entradas.py#L26).
- [Tratamiento de errores](../app/errores.py#L45). Los errores de validación indican qué corregir. Un fallo inesperado devuelve una referencia para consultar el registro. La [prueba de fallo durante la emisión](../pruebas/test_compras.py#L113) comprueba que se revierta la venta.
- [Métricas y registros](../app/observabilidad/telemetria.py#L86), [trazas de las consultas](../app/observabilidad/trazas.py#L38) y [panel de Grafana](../grafana/paneles/golpass.json). La referencia de la respuesta permite localizar la misma solicitud sin publicar contraseñas ni códigos de entrada.
- [Guía del ensayo](ensayo-fase-6.md) y [recorrido por Grafana](observabilidad.md). Usa los puertos 18000 y 13001 para los resultados del ensayo, y 8000 y 3001 para las operaciones manuales.
