# GolPass · Entradas para el fútbol ecuatoriano

**¿Qué pasa si dos aficionados compran la última entrada de Palco al mismo tiempo?** GolPass confirma una sola venta. La segunda persona recibe un aviso de cupo agotado y el administrador ve un único boleto vendido.

GolPass es una aplicación web para publicar partidos, comprar entradas por localidad y consultar ingresos. Los encuentros son ficticios, los precios se expresan en dólares y los horarios corresponden a Ecuador continental. Cada compra cubre una localidad de un partido y genera un QR distinto por entrada. Los pagos son simulados y los códigos sirven únicamente para la demostración.

[Ejecutar con Docker](#ejecutar-con-docker) · [Cuentas de prueba](#cuentas-de-prueba) · [Capturas](#recorrido-con-capturas) · [Requisitos](#requisitos-funcionales) · [Pruebas](#pruebas-y-ensayo) · [Guía de defensa](docs/defensa.md)

![Cartelera de GolPass con Liga de Quito frente a Barcelona SC y Emelec frente a Independiente del Valle](docs/capturas/cartelera.png)

## Ejecutar con Docker

Necesitas Git, un navegador y Docker con Compose v2. En Windows, inicia Docker Desktop con contenedores Linux. La primera ejecución necesita internet para descargar las imágenes y las dependencias. Docker instala Python y PostgreSQL dentro de los contenedores.

### 1. Obtener el proyecto

```sh
git clone https://github.com/GjosueD/golpass.git
cd golpass
docker compose version
```

Ejecuta los comandos siguientes desde la carpeta que contiene [compose.yaml](compose.yaml).

### 2. Configurar el entorno local

La demostración funciona con los valores incluidos en Compose. Si tienes libres los puertos **8000** y **3001**, puedes ir directamente al paso 3.

Para modificar los valores, copia [.env.example](.env.example) una sola vez. En PowerShell usa `Copy-Item .env.example .env` y en Linux o macOS usa `cp .env.example .env`. Edita `.env` antes de iniciar los servicios y mantenlo fuera de Git.

| Variable | Valor inicial | Para qué sirve |
| --- | --- | --- |
| `APP_PORT` / `GRAFANA_PORT` | `8000` / `3001` | Puertos locales. Si alguno está ocupado, cámbialo y ajusta los enlaces al abrir el navegador. |
| `GOLPASS_DEMO` | `1` | Carga los usuarios y partidos de ejemplo. Con `0` se ocultan los accesos rápidos y se omite la carga. Las cuentas ya creadas permanecen en la base. |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `golpass` / `golpass` / `golpass_local` | Datos locales de conexión. Elige los valores antes de crear el volumen por primera vez. |
| `JWT_SECRET` | Vacío | Se genera una clave al arrancar y hay que volver a iniciar sesión tras reiniciar la aplicación. Para conservar las sesiones vigentes usa una clave privada aleatoria de al menos 32 bytes. |
| `COOKIE_SECURE` | `0` | Permite usar HTTP localmente. Con HTTPS se puede activar con `1`. |

Esta configuración está destinada a una demostración local. Las cuentas son públicas y Grafana permite consultar el panel sin iniciar sesión. Los puertos se publican en `127.0.0.1`.

### 3. Construir y arrancar

```sh
docker compose up -d --build --wait
docker compose ps
```

Espera a que `app`, `db` y `observabilidad` aparezcan como `healthy`. En el primer arranque se crean las tablas, tres cuentas y dos partidos para 14 y 21 días después de la instalación.

| Enlace local | Qué comprobar |
| --- | --- |
| [GolPass](http://localhost:8000) | Aparece el formulario de inicio de sesión con las cuentas de prueba. |
| [Estado del servicio](http://localhost:8000/salud) | Devuelve `{"estado":"operativo","postgresql":"conectado"}`. |
| [Swagger UI](http://localhost:8000/docs) | Permite consultar y probar las operaciones de la API. |
| [Grafana](http://localhost:3001/d/golpass/golpass) | El panel de GolPass se carga automáticamente. Genera actividad en la aplicación para ver registros y trazas. |

### 4. Detener y volver a iniciar

```sh
docker compose down
docker compose up -d --wait
```

El primer comando retira los contenedores y conserva los volúmenes `datos` y `telemetria`. El segundo vuelve a levantar los servicios. **Evita `down -v` en la aplicación habitual** si quieres conservar compras y boletos.

## Cuentas de prueba

Selecciona una cuenta y pulsa **Iniciar sesión**. También puedes escribir el correo y la contraseña común `GolPass2026!`.

| Nombre | Correo | Rol y permisos |
| --- | --- | --- |
| Ana Torres | `ana@golpass.test` | Aficionado. Compra entradas y consulta sus propios boletos. |
| Luis Vega | `luis@golpass.test` | Aficionado. Permite comprobar la privacidad de las entradas y la competencia por el último cupo. |
| Valeria Ruiz | `admin@golpass.test` | Administrador. Publica partidos y consulta las ventas por localidad. |

Para cambiar de cuenta, pulsa **Cerrar sesión**. Para probar dos cuentas a la vez, usa una ventana normal y otra privada. La sesión dura hasta 60 minutos y se revoca al salir.

## Recorrido con capturas

Las capturas corresponden a una ejecución de Docker con datos de prueba. Las fechas, los códigos QR y los números de compra cambian en cada instalación. Abre cada imagen para verla en detalle.

### Acceso y compra

1. Entra como Ana y pulsa **Elegir entradas** en Liga de Quito contra Barcelona SC.
2. Selecciona dos entradas de General, marca **Simular rechazo** y confirma. El mensaje indica que se mantienen los diez cupos.
3. Desmarca la simulación, cambia a Tribuna y elige dos entradas. Comprueba el total de **$40** antes de confirmar.

| Inicio de sesión | Pago rechazado en General |
| --- | --- |
| ![Acceso de los aficionados y la administradora](docs/capturas/acceso.png) | ![Rechazo simulado de dos entradas sin descontar cupo](docs/capturas/rechazo.png) |
| **Selección de dos entradas de Tribuna** | **Comprobante de la compra de $40** |
| ![Localidades, precios, cupos y total por pagar](docs/capturas/compra.png) | ![Compra confirmada con los dos códigos emitidos](docs/capturas/recibo.png) |

### Mis entradas

Pulsa **Ver mis entradas**. Los dos boletos pertenecen a la misma compra y cada uno tiene su propio código. Pulsa **Ampliar QR** para verlo en pantalla. Cierra la sesión y entra como Luis para comprobar que su lista sigue vacía.

![Dos boletos de Tribuna de Ana con códigos QR diferentes](docs/capturas/boletos.png)

<details>
<summary>Ver el boleto ampliado en una pantalla móvil</summary>

<img src="docs/capturas/qr.png" width="300" alt="Vista móvil de la primera entrada de Tribuna con su QR ampliado">

</details>

### Administración

Entra como Valeria. En **Ventas**, filtra por el mismo partido. Quedan tres de los cinco cupos de Tribuna, los diez de General y el único de Palco. En **Partidos → Nuevo partido** puedes publicar otro encuentro indicando equipos distintos, estadio, fecha futura y los precios y cupos de las tres localidades.

| Ventas de Liga de Quito contra Barcelona SC | Publicación de Aucas contra Emelec |
| --- | --- |
| ![Informe de dos entradas vendidas, catorce disponibles y cuarenta dólares](docs/capturas/ventas.png) | ![Formulario de creación de un partido con sus tres localidades](docs/capturas/nuevo-partido.png) |

### Seguimiento en Grafana

El panel muestra **una compra aprobada, dos entradas y un rechazo**. En *Registro de compras*, abre la fila con respuesta 409 y selecciona *Trace* junto a `trace_id`. La traza termina en el pago rechazado. PostgreSQL revierte el descuento y la emisión de boletos nunca empieza.

| Métricas, registros y trazas de las compras | Pasos del pago rechazado |
| --- | --- |
| ![Panel de Grafana con los resultados de las operaciones de Ana](docs/capturas/grafana.png) | ![Traza de Tempo desde la solicitud hasta el rechazo tras actualizar el cupo](docs/capturas/traza.png) |

Los contadores se calculan desde el arranque de la aplicación. El panel **Ventas** consulta el historial guardado en PostgreSQL. La [guía de observabilidad](docs/observabilidad.md) explica cómo comparar ambas vistas.

## Requisitos funcionales

| Código | Requisito |
| --- | --- |
| RF01 | El sistema deberá permitir que los aficionados y administradores inicien sesión con su correo y contraseña y cierren su sesión. |
| RF02 | El sistema deberá mostrar al aficionado los próximos partidos con los equipos, el estadio, la fecha, la hora de Ecuador y el precio mínimo de entrada. |
| RF03 | El sistema deberá permitir al aficionado elegir General, Tribuna o Palco, consultar el precio y el cupo disponible, seleccionar la cantidad de entradas y revisar el total antes de confirmar. |
| RF04 | El sistema deberá comprobar la disponibilidad al confirmar la compra, procesar el pago simulado y emitir un boleto por cada entrada adquirida. Deberá rechazar cantidades inválidas, compras sin cupo y ventas de partidos ya iniciados. |
| RF05 | El sistema deberá permitir a cada aficionado consultar únicamente sus propios boletos, con el partido, la fecha, el estadio, la localidad y un código único representado en un QR. |
| RF06 | El sistema deberá permitir al administrador registrar partidos entre dos equipos distintos, indicar el estadio y la fecha y hora futuras, y definir el precio y la capacidad de cada localidad. |
| RF07 | El sistema deberá permitir al administrador consultar las entradas vendidas, los cupos restantes y los ingresos simulados por partido y localidad. |

## Requisitos no funcionales

| Código | Requisito |
| --- | --- |
| RNF01 | El sistema deberá verificar la identidad y los permisos de cada usuario en las operaciones protegidas y rechazar las sesiones vencidas o cerradas. |
| RNF02 | El sistema deberá aplicar los cinco principios SOLID e identificar en el código, mediante comentarios en español, dónde y por qué se aplica cada uno. |
| RNF03 | El sistema deberá garantizar las propiedades ACID en cada compra. El descuento de cupos, el registro de la compra y la emisión de boletos deberán confirmarse juntos o revertirse por completo. |
| RNF04 | El sistema deberá evitar la sobreventa ante compras simultáneas y los cobros o boletos duplicados cuando se repita la misma solicitud. |
| RNF05 | El sistema deberá conservar las compras confirmadas, los boletos y los cupos restantes después de reiniciar la aplicación o la base de datos. |
| RNF06 | El sistema deberá comunicar los errores de forma comprensible y registrar los fallos sin exponer contraseñas, datos de sesión ni códigos de boletos. |
| RNF07 | El sistema deberá generar registros, métricas y trazas que permitan consultar tiempos de respuesta, contar compras aprobadas y rechazadas y seguir una solicitud hasta la base de datos. |
| RNF08 | El sistema deberá permitir el arranque conjunto de la aplicación, PostgreSQL y las herramientas de observabilidad mediante Docker Compose. |

## Arquitectura y tecnologías

GolPass reúne la interfaz y la API en una aplicación por capas. El navegador envía la localidad y la cantidad. El servidor obtiene la identidad de la sesión, lee el precio vigente y calcula el importe en centavos para evitar errores de redondeo.

| Servicio de Docker | Tecnologías | Responsabilidad |
| --- | --- | --- |
| `app` | Python 3.11, FastAPI, Uvicorn, Jinja2, HTML, CSS, JavaScript | Interfaz, API, permisos y reglas de compra. PyJWT gestiona la firma de las sesiones, Argon2 protege las contraseñas y Segno genera los QR. |
| `db` | PostgreSQL 17, consultado mediante SQLAlchemy y psycopg | Usuarios, sesiones, partidos, localidades, compras y boletos. Guarda los cambios de cada venta en una sola transacción. |
| `observabilidad` | OpenTelemetry y Grafana LGTM | La aplicación envía métricas a Prometheus, registros a Loki y trazas a Tempo a través del recolector. Grafana los reúne en un panel. |

Consulta las [dependencias y versiones](requirements.txt), el [Dockerfile](Dockerfile), el [esquema de datos](app/modelos/__init__.py) y el [origen de los escudos de LigaPro](app/static/escudos/FUENTES.md).

### Cómo se protege la última entrada

1. La API comprueba la sesión, el rol de aficionado y los datos de la solicitud.
2. Dentro de la transacción, la caja comprueba si ese usuario ya confirmó la misma solicitud. Un reintento idéntico recupera el recibo y sus códigos.
3. PostgreSQL bloquea la fila de la localidad con `SELECT … FOR UPDATE`. Si dos personas piden el último cupo, la segunda espera y vuelve a comprobar la disponibilidad antes de comprar.
4. El servidor descuenta el cupo, registra la compra, simula el pago y emite los boletos. Un fallo revierte todos esos cambios.

| Propiedad ACID | Cómo comprobarla |
| --- | --- |
| Atomicidad | Un pago rechazado deja las diez entradas de General disponibles. |
| Consistencia | Se rechazan cantidades negativas y pedidos superiores al cupo. La base exige cantidades y precios positivos. |
| Aislamiento | Dos solicitudes simultáneas por el último Palco producen una venta y un rechazo. |
| Durabilidad | Tras reiniciar PostgreSQL permanecen los mismos boletos, importes y cupos. |

La [guía del código y la defensa](docs/defensa.md) enlaza los cinco comentarios SOLID, las transacciones, los permisos, las excepciones y la instrumentación.

## Pruebas y ensayo

### Pruebas automáticas en Docker

```sh
docker compose -f compose.pruebas.yaml up --build --exit-code-from pruebas
docker compose -f compose.pruebas.yaml down
```

El primer comando ejecuta pytest contra una base temporal de PostgreSQL. El resultado esperado es **41 pruebas aprobadas** y código de salida 0. El segundo retira el entorno de pruebas. Se comprueban permisos, compras simultáneas, reintentos, reversión ante errores, privacidad de los QR, informes y observabilidad.

### Demostración con reinicio de PostgreSQL

Para este ensayo adicional necesitas Python 3 en tu equipo. El programa usa la biblioteca estándar y ejecuta las comprobaciones dentro de Docker.

```sh
python scripts/defensa.py --pausa
```

Si corresponde, usa `python3` o `py` en lugar de `python`. El comando crea una copia aislada y comprueba las ventas antes y después de reiniciar su base. Cuando la terminal pida pulsar Intro, abre la [copia de ensayo](http://localhost:18000) como Valeria y el [panel del ensayo](http://localhost:13001/d/golpass/golpass). Puedes cambiar ambos puertos con `--puerto 18001 --grafana 13002`.

Si también estás usando la aplicación habitual, abre la copia de ensayo en otro perfil del navegador. Así mantendrás separadas las sesiones de ambas aplicaciones.

**Resultado del ensayo** — Dos compras, tres entradas y **USD 75**. A los USD 40 de Tribuna se suman USD 35 de la única entrada de Palco. Grafana también registra cuatro rechazos y un reintento. Estos datos pertenecen a la copia temporal y se eliminan al pulsar Intro. Consulta el [detalle de los escenarios](docs/ensayo-fase-6.md) para repetirlos.

## Solución de problemas

| Síntoma | Qué revisar |
| --- | --- |
| Un contenedor sigue arrancando o aparece como `unhealthy` | Ejecuta `docker compose ps` y `docker compose logs --tail=80 app db observabilidad`. Comprueba que Docker esté iniciado y que los puertos estén libres. |
| La cartelera está vacía | Las fechas originales se conservan al reiniciar. Si ya pasaron, entra como Valeria y publica un partido futuro. |
| La API devuelve 401 o 403 | Con 401 inicia sesión de nuevo. Con 403 revisa el rol. En Swagger usa el mismo navegador y el mismo dominio que en GolPass. |
| Grafana aún no muestra la compra | Espera unos segundos, actualiza el panel y revisa el intervalo de tiempo. Usa el puerto 3001 para la aplicación habitual y 13001 para el ensayo. |
