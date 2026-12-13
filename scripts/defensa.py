"""Ejecuta los escenarios del examen en una copia temporal de GolPass."""

import argparse
import os
from pathlib import Path
import subprocess
from uuid import uuid4


def main():
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("--pausa", action="store_true", help="Esperar antes de retirar el ensayo")
    opciones.add_argument("--puerto", default=18000, type=int, help="Puerto local de la copia")
    opciones.add_argument("--grafana", default=13001, type=int, help="Puerto del panel de ensayo")
    args = opciones.parse_args()
    if args.puerto == args.grafana or not all(1 <= p <= 65535 for p in (args.puerto, args.grafana)):
        opciones.error("Indica dos puertos diferentes entre 1 y 65535.")

    # Cada ensayo recibe un nombre y un volumen propios. Nunca reiniciamos la base habitual.
    proyecto = "golpass-ensayo-" + uuid4().hex[:12]
    raiz = Path(__file__).resolve().parents[1]
    entorno = {
        **os.environ, "APP_PORT": str(args.puerto), "GOLPASS_DEMO": "1",
        "GRAFANA_PORT": str(args.grafana),
        "POSTGRES_DB": "golpass_defensa", "POSTGRES_USER": "golpass_defensa",
        "POSTGRES_PASSWORD": "solo_ensayo", "COOKIE_SECURE": "0", "JWT_SECRET": "",
    }

    def compose(*comando):
        # En la defensa mostramos las comprobaciones. Si Docker falla, mostramos la causa.
        proceso = subprocess.run(
            ["docker", "compose", "-p", proyecto, "-f", "compose.yaml",
             "-f", "compose.defensa.yaml", *comando],
            cwd=raiz, env=entorno, capture_output=comando[0] != "exec",
        )
        if proceso.returncode:
            if proceso.stderr:
                print(proceso.stderr.decode("utf8", errors="replace"))
            proceso.check_returncode()

    def comprobar(nombre):
        compose("exec", "-T", "ensayo", "python", "-m", "pytest",
                "-q", "-s", "-p", "no:cacheprovider", "--tb=short",
                "pruebas/defensa.py::" + nombre)

    try:
        print("Preparando el ensayo aislado", proyecto, flush=True)
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "120", "ensayo")
        comprobar("test_antes")
        print("\nDURABILIDAD | Deteniendo PostgreSQL y comprobando el aviso de servicio temporal.", flush=True)
        compose("stop", "db")
        comprobar("test_sin_conexion")
        compose("up", "-d", "--wait", "--wait-timeout", "60", "db")
        comprobar("test_despues")
        comprobar("test_observabilidad")
        if args.pausa:
            print(f"Abre http://localhost:{args.puerto} y entra como administrador para ver Ventas.")
            print(f"Grafana del ensayo: http://localhost:{args.grafana}/d/golpass/golpass")
            input("Pulsa Intro al terminar la revisión. ")
    finally:
        # Solo se retiran la copia y el volumen creados para esta ejecución.
        compose("down", "-v", "--rmi", "local")
        print("Ensayo retirado. Los datos de la aplicación principal se conservan.")


if __name__ == "__main__":
    main()
