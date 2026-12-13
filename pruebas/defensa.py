"""Escenarios en vivo. Ejecutar desde la raíz con python scripts/defensa.py."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from threading import Barrier
from time import monotonic, sleep
from uuid import uuid4

import httpx
from sqlalchemy import func, select

from app.base_datos import motor
from app.inicializar import CLAVE_DEMO
from app.modelos import boletos, compras

RESUMEN = Path("/tmp/resultado-golpass.json")
TRAZAS = Path("/tmp/trazas-golpass.json")


@contextmanager
def abrir(nombre):
    with httpx.Client(base_url="http://app:8000/api/", timeout=12) as cliente:
        respuesta = cliente.post("sesion", json={
            "correo": nombre + "@golpass.test", "clave": CLAVE_DEMO,
        })
        assert respuesta.status_code == 200
        yield cliente


def pedido(zona, cantidad, pago="aprobado"):
    return dict(localidad_id=zona, cantidad=cantidad, pago=pago, clave_solicitud=str(uuid4()))


def resumen(admin):
    assert motor.url.database == "golpass_defensa"
    informe = admin.get("administracion/ventas").raise_for_status().json()[0]
    with motor.connect() as conexion:
        codigos = conexion.scalars(select(boletos.c.codigo).order_by(boletos.c.id)).all()
        ventas = conexion.scalar(select(func.count()).select_from(compras))
        inicio = conexion.scalar(select(func.pg_postmaster_start_time()))
    # Comparamos todos los códigos sin imprimirlos ni guardarlos en el informe del ensayo.
    return {
        "inicio": inicio.isoformat(),
        "cupos": {zona["nombre"]: zona["disponibles"] for zona in informe["localidades"]},
        "compras": ventas, "boletos": len(codigos),
        "ingresos": sum(zona["ingresos_centavos"] for zona in informe["localidades"]),
        "huella": sha256(b"".join(codigo.bytes for codigo in codigos)).hexdigest(),
    }


def mostrar(titulo, estado):
    print(f"  {titulo} | cupos {estado['cupos']} | {estado['compras']} compras | "
          f"{estado['boletos']} boletos | USD {estado['ingresos'] / 100:.2f}", flush=True)


def test_antes():
    assert motor.url.database == "golpass_defensa"
    assert httpx.get("http://app:8000/api/entradas").status_code == 401
    with abrir("ana") as ana, abrir("luis") as luis, abrir("admin") as admin:
        assert ana.get("entradas").status_code == 200
        assert ana.get("administracion/ventas").status_code == 403
        print("\nACCESO | Sin sesión 401 · Aficionado 200 · Administración denegada 403")
        partido = ana.get("partidos").raise_for_status().json()[0]
        zonas = {zona["nombre"]: zona["id"] for zona in partido["localidades"]}
        antes = resumen(admin)
        assert antes["cupos"] == {"General": 10, "Tribuna": 5, "Palco": 1}
        assert antes["compras"] == antes["boletos"] == antes["ingresos"] == 0

        print("\nATOMICIDAD | Intento de dos entradas de General con pago rechazado")
        mostrar("Antes", antes)
        rechazo = ana.post("compras", json=pedido(zonas["General"], 2, "rechazado"))
        assert rechazo.status_code == 409 and "rechazado" in rechazo.json()["detail"]
        actual = resumen(admin)
        mostrar("Después del 409", actual)
        assert actual == antes

        print("\nCONSISTENCIA | General tiene 10 cupos")
        for cantidad, esperado in [(11, 409), (-1, 422)]:
            respuesta = ana.post("compras", json=pedido(zonas["General"], cantidad))
            assert respuesta.status_code == esperado
            print(f"  Solicitud de {cantidad} -> {esperado} · {respuesta.json()['detail']}")
            assert resumen(admin) == antes
        mostrar("Después de ambos intentos", resumen(admin))

        print("\nAISLAMIENTO | Ana y Luis intentan comprar la última entrada de Palco")
        salida = Barrier(2, timeout=10)

        def disputar(cliente):
            datos = pedido(zonas["Palco"], 1)
            salida.wait()
            return cliente.post("compras", json=datos).status_code

        with ThreadPoolExecutor(max_workers=2) as grupo:
            estados = list(grupo.map(disputar, [ana, luis]))
        print(f"  Ana {estados[0]} · Luis {estados[1]}")
        assert sorted(estados) == [201, 409]
        actual = resumen(admin)
        mostrar("Después", actual)
        assert actual["cupos"]["Palco"] == 0
        assert actual["compras"] == actual["boletos"] == 1 and actual["ingresos"] == 3500

        print("\nDOBLE ENVÍO | Dos entradas de Tribuna a USD 20 cada una")
        datos = pedido(zonas["Tribuna"], 2)
        primera = ana.post("compras", json=datos)
        repetida = ana.post("compras", json=datos)
        assert (primera.status_code, repetida.status_code) == (201, 200)
        assert primera.json() == repetida.json()
        assert len(set(primera.json()["codigos"])) == 2
        print("  Compra 201 · Reintento 200 · Los dos códigos coinciden")
        final = resumen(admin)
        mostrar("Antes de reiniciar", final)
        assert final["cupos"] == {"General": 10, "Tribuna": 3, "Palco": 0}
        assert (final["compras"], final["boletos"], final["ingresos"]) == (2, 3, 7500)
        RESUMEN.write_text(json.dumps(final), encoding="utf8")
        # Guardamos las referencias para localizar las mismas dos solicitudes en Grafana.
        TRAZAS.write_text(json.dumps({
            "aprobada": primera.headers["X-Request-ID"],
            "rechazada": rechazo.headers["X-Request-ID"],
        }), encoding="utf8")


def test_sin_conexion():
    respuesta = httpx.get("http://app:8000/salud", timeout=30)
    assert respuesta.status_code == 503
    print("  PostgreSQL detenido · /salud devuelve 503")


def test_despues():
    antes = json.loads(RESUMEN.read_text(encoding="utf8"))
    with abrir("admin") as admin:
        despues = resumen(admin)
    mostrar("Después del reinicio", despues)
    assert antes.pop("inicio") != despues.pop("inicio")
    assert antes == despues
    print("  Reinicio confirmado. Se conservaron los cupos, las ventas y los tres códigos originales.")


def comprobar_panel(grafana, referencias):
    panel = grafana.get("dashboards/uid/golpass").raise_for_status().json()["dashboard"]
    assert {"loki", "tempo", "prometheus"} <= {p["datasource"]["uid"] for p in panel["panels"]}

    def consultar(ruta, **parametros):
        return grafana.get("datasources/proxy/uid/" + ruta, params=parametros).raise_for_status().json()

    medidas = consultar("prometheus/api/v1/query", query="golpass_compras_total or golpass_entradas_total")
    totales = {
        fila["metric"].get("resultado", "entradas"): int(fila["value"][1])
        for fila in medidas["data"]["result"]
    }
    assert totales == {"aprobada": 2, "rechazada": 4, "reintento": 1, "error": 0, "entradas": 3}

    registros = consultar("loki/loki/api/v1/query_range", query='{service_name="golpass"} | ruta="/api/compras"')
    eventos = {fila["stream"]["trace_id"]: fila["stream"]["resultado"] for fila in registros["data"]["result"]}
    for resultado, referencia in referencias.items():
        assert eventos.get(referencia) == resultado
        traza = consultar("tempo/api/traces/" + referencia)
        pasos = {
            paso["name"] for lote in traza["batches"]
            for grupo in lote["scopeSpans"] for paso in grupo["spans"]
        }
        assert {"POST /api/compras", "Validar horario y cupo", "PostgreSQL · UPDATE", "Pago simulado"} <= pasos
        assert ("Emitir entradas" in pasos) == (resultado == "aprobada")


def test_observabilidad():
    referencias = json.loads(TRAZAS.read_text(encoding="utf8"))
    # Cada fuente se actualiza a su ritmo. Esperamos hasta que las tres muestren las mismas compras.
    limite = monotonic() + 45
    with httpx.Client(base_url="http://observabilidad:3000/api/", timeout=5) as grafana:
        while True:
            try:
                comprobar_panel(grafana, referencias)
                break
            except (AssertionError, httpx.HTTPError, KeyError):
                if monotonic() >= limite:
                    raise
                sleep(2)
    print("\nGRAFANA | 2 compras aprobadas · 3 entradas · 4 rechazos · 1 reintento")
    for resultado, referencia in referencias.items():
        print(f"  Compra {resultado} en Loki y Tempo · {referencia}")
