# Seguir una compra en Grafana

## Ensayo para la defensa

Desde la carpeta del proyecto, con Docker y Python 3 disponibles, ejecuta el [ensayo de compras](ensayo-fase-6.md).

```sh
python scripts/defensa.py --pausa
```

El comando prepara una copia de GolPass con sus propios datos. Cuando aparezca la indicación de pulsar Intro, deja la terminal abierta y visita [Grafana del ensayo](http://localhost:13001/d/golpass/golpass). Si el puerto está ocupado, añade `--grafana 13002` y usa ese puerto en el navegador.

1. **Comprueba los totales.** Prometheus muestra dos compras aprobadas y tres entradas vendidas. Una compra fue de Palco y la otra de dos entradas de Tribuna. El reintento de Tribuna recuperó la compra original. Los ingresos siguen en $75 en la sección Ventas de la [aplicación de ensayo](http://localhost:18000).
2. **Explica los cuatro rechazos.** Falló un pago, se pidieron más entradas de las disponibles, se envió una cantidad negativa y dos personas disputaron el último Palco. Solo una de ellas logró comprarlo.
3. **Localiza el pago rechazado.** En *Registro de compras*, busca la fila de General con cantidad 2, motivo de pago rechazado y respuesta 409. Ábrela y selecciona el enlace *Trace* junto a `trace_id`. El identificador de Loki coincide con la referencia impresa en la terminal y con la cabecera `X-Request-ID` de esa respuesta.
4. **Sigue los pasos en Tempo.** Se ve la validación de cupo, la actualización en PostgreSQL y el pago fallido. La actualización se revirtió y General conserva sus diez entradas. Compara con la compra aprobada de Tribuna, donde sí aparece *Emitir entradas*.
5. **Cierra la copia.** Pulsa Intro en la terminal. Se eliminan los datos y los registros del ensayo. La aplicación habitual conserva sus ventas.

Sin `--pausa`, el comando realiza las mismas comprobaciones y retira la copia automáticamente. El [ensayo automatizado](../pruebas/defensa.py) consulta las tres fuentes de Grafana y coteja las referencias de una compra aprobada y un pago rechazado.

![Panel de Grafana durante el ensayo con dos compras, tres entradas, cuatro rechazos y un reintento](grafana-ensayo.png)

## Aplicación habitual

```sh
docker compose up -d --build --wait
```

Abre [GolPass](http://localhost:8000) y el [panel de Grafana](http://localhost:3001/d/golpass/golpass). Docker carga el panel automáticamente. Los datos pueden tardar unos segundos en aparecer.

- Los contadores y las duraciones medias se calculan desde el arranque de la aplicación. Las ventas anteriores siguen disponibles en Administración. El panel agrupa las solicitudes por respuesta HTTP y muestra las seis operaciones con mayor duración media.
- Los registros y las trazas muestran los últimos 30 minutos por defecto. Amplía el periodo para revisar operaciones anteriores. El volumen `telemetria` conserva los datos de Grafana al detener los servicios con `docker compose down`.
- Las comprobaciones de salud de Docker y la descarga de recursos de la página se excluyen de las métricas de la API. Las solicitudes inválidas pueden carecer de datos del partido si se rechazaron antes de consultar la localidad.
- El panel local está pensado para demostraciones. Se publica solo en la máquina donde se ejecuta Docker.

## Código para explicar

- [Seguimiento de solicitudes y contadores](../app/observabilidad/telemetria.py).
- [Pasos de la compra](../app/servicios/compras.py) y [operaciones de PostgreSQL](../app/observabilidad/trazas.py). Se guarda el tipo de operación, sin copiar la consulta ni sus valores.
- [Pruebas de privacidad y fallos de emisión](../pruebas/test_observabilidad.py). Comprueban que los registros y trazas omiten contraseñas, sesiones, claves de compra y códigos de los boletos.
- [Panel de GolPass](../grafana/paneles/golpass.json) y [configuración de carga automática](../grafana/proveedor.yaml).
