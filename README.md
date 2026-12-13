# GolPass · Requisitos del sistema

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
