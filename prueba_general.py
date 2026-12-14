"""Demostracion general de Log Sense para la defensa.

Carga un lote mixto (los cuatro origenes, un duplicado y una
linea invalida), muestra estadisticas, ejecuta una busqueda,
los tres reportes y valida la estructura del arbol.
"""

import os
import tempfile
from unittest.mock import patch

import reportes
from arbol.bplus_tree import BPlusTree
from ingesta.ingestor import Ingestor
from parser.log_parser import LogParser


LINEAS = [
    "BROWSER,2026-01-10 08:00:01,Chrome,GET,/home,200,120,sess-001",
    "BROWSER,2026-01-10 08:05:00,Firefox,POST,/login,401,340,sess-002",
    "BROWSER,2026-01-10 08:10:00,Safari,GET,/status,503,900,sess-003",
    "API,2026-01-10T08:01:00Z,api-v1,GET,/users,200,55,trace-aaa,consulta usuarios",
    "API,2026-01-10T08:02:00Z,pagos,POST,/cargo,500,812,trace-bbb,error interno db",
    "API,2026-01-10T08:03:00Z,monitoreo,GET,/health,200,12,trace-ccc,ok",
    "ALERT,2026-01-10 08:04:00,pagos,CRITICAL,caida del servicio,host-01",
    "ALERT,2026-01-10 08:06:00,monitoreo,warning,latencia elevada,host-02",
    "AUDIT,2026-01-10T08:07:00Z,maria.garcia,LOGIN,app-web,10.0.0.5",
    "AUDIT,2026-01-10T08:08:00Z,admin,DELETE,/tmp/logs,10.0.0.1",
    "BROWSER,2026-01-10 08:00:01,Chrome,GET,/home,200,120,sess-001",
    "LINEA ROTA SIN FORMATO",
]


def main():
    ruta = os.path.join(tempfile.gettempdir(), "demo_log_sense.log")

    with open(ruta, "w", encoding="utf-8") as archivo:
        indice = 0
        while indice < len(LINEAS):
            archivo.write(LINEAS[indice] + "\n")
            indice += 1

    try:
        arbol = BPlusTree()
        parser = LogParser()

        print("=== CARGA ===")
        validos, invalidos, duplicados, rechazos = (
            Ingestor().ingestar_archivo(ruta, arbol, parser)
        )
        print("Validos:", validos)
        print("Invalidos:", invalidos)
        print("Duplicados:", duplicados)
        indice = 0
        while indice < len(rechazos):
            print("  linea", rechazos[indice][0], ":", rechazos[indice][1])
            indice += 1

        print()
        print("=== BUSQUEDA POR TIMESTAMP ===")
        resultados = arbol.search("2026-01-10T08:02:00Z")
        print("Registros en 08:02:00:", len(resultados))
        indice = 0
        while indice < len(resultados):
            print(" ", resultados[indice].a_fila()[0],
                  resultados[indice].origen)
            indice += 1

        print()
        print("=== REPORTE POR SERVICIO ===")
        rango = arbol.range_search(
            "2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z")
        reportes.reporte_por_servicio(rango)

        print()
        print("=== CORTE DE CONTROL DIARIO ===")
        reportes.corte_control_diario(rango)

        print()
        print("=== ERRORES RECURRENTES ===")
        with patch(
            "builtins.input",
            side_effect=["2026-01-10T00:00:00Z",
                         "2026-01-10T23:59:59Z"]
        ):
            reportes.errores_recurrentes(arbol)

        print()
        print("=== VALIDACION ===")
        print("validar_estructura():", arbol.validar_estructura())
        print("altura:", arbol.altura(),
              "| nodos:", arbol.contar_nodos(),
              "| hojas:", arbol.contar_hojas())
    finally:
        os.remove(ruta)


if __name__ == "__main__":
    main()
