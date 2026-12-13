# Ensayo de compras y excepciones

Ejecuta el ensayo desde la carpeta `golpass` con Python 3 y Docker Compose disponibles.

```sh
python scripts/defensa.py --pausa
```

La aplicación habitual puede seguir funcionando en el puerto 8000. El comando crea una copia local con su propio PostgreSQL y las cuentas de demostración. La primera ejecución puede tardar mientras Docker prepara las imágenes. Si el puerto 18000 está ocupado, añade `--puerto 18001`.

## Qué mostrar en clase

| Paso | Resultado que debes observar | Por qué importa |
|---|---|---|
| Acceso | Sin sesión se recibe 401. Ana accede a sus entradas con 200 y recibe 403 al intentar consultar ventas. | Tener una cuenta y contar con un permiso son comprobaciones distintas. |
| Atomicidad | Se intenta comprar dos entradas de General. El pago rechazado devuelve 409 y quedan las 10 originales. | El descuento y la compra se revierten juntos. |
| Consistencia | Pedir 11 entradas devuelve 409. Una cantidad negativa devuelve 422. | El sistema respeta los cupos y las cantidades válidas. |
| Aislamiento | Ana y Luis intentan comprar el último Palco de $35. Una respuesta es 201 y la otra 409. | Solo una persona recibe el boleto. El ganador puede variar. |
| Doble envío | Se solicitan dos entradas de Tribuna a $20 y se repite la misma solicitud. El reintento devuelve los códigos de la primera compra. | Los ingresos de Tribuna siguen en $40. |
| Durabilidad | Con PostgreSQL detenido, la comprobación de salud devuelve 503. Tras el arranque se comparan cupos, compras, ingresos y códigos. | Se comprueba que la base se reinició y que los registros siguen intactos. |

Cuando el comando pida pulsar Intro, abre [la copia de ensayo](http://localhost:18000) con el puerto elegido. Ingresa como Valeria y abre **Ventas**. Filtra el primer partido, Liga de Quito frente a Barcelona SC. Debes ver **3 entradas vendidas, 13 disponibles y $75 de ingresos simulados**. El total disponible de todos los partidos incluye también el segundo encuentro.

Vuelve a la terminal y pulsa Intro para retirar la copia temporal. Sin `--pausa`, el comando termina automáticamente después de comprobar los datos. El ensayo no necesita borrar las compras habituales.

## Pruebas adicionales

Estos comandos ejecutan la suite de regresión en otra base temporal y retiran sus contenedores.

```sh
docker compose -f compose.pruebas.yaml up --build --exit-code-from pruebas
docker compose -f compose.pruebas.yaml down
```

Las pruebas fuerzan, entre otros casos, un fallo después de emitir boletos. Verifican que no queden registros parciales y que la respuesta 500 incluya la misma referencia que se guarda en el registro de errores. La interrupción se provoca exclusivamente dentro de pytest.

## Código para explicar

- [Reglas de la compra](../app/servicios/compras.py) y [descuento dentro de una transacción](../app/rutas/compras.py).
- [Bloqueo de localidades y comprobación de reintentos](../app/repositorios/ventas.py).
- [Mensajes de error y referencias de diagnóstico](../app/errores.py).
- [Escenarios de la defensa](../pruebas/defensa.py) y [arranque del entorno aislado](../scripts/defensa.py).
