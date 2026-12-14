""" Prueba de carga de Log Sense (capitulo 9.2 de la memoria tecnica).
Genera conjuntos de N registros sinteticos, los inserta en el Arbol B+
y mide: tiempo de carga, tiempo de busqueda exacta, tiempo de busqueda
por rango, altura del arbol y contadores de duplicados.
Uso:
    python load_test.py            -> 1.000, 10.000, 50.000, 100.000
    python load_test.py 5000       -> solo 5.000
"""

import sys
import time
from datetime import datetime, timedelta

from arbol.bplus_tree import BPlusTree
from dominio.browser_log import BrowserLog
from dominio.api_log import ApiLog
from dominio.alert_log import AlertLog
from dominio.audit_log import AuditLog


def generar_registros(cantidad):
    """Genera registros sinteticos con timestamps consecutivos."""
    base = datetime(2026, 1, 1, 0, 0, 0)
    servicios = ["API_V1", "PAGOS", "MONITOREO", "APP_WEB"]

    for i in range(cantidad):
        ts = (base + timedelta(seconds=i)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

        tipo = i % 4

        if tipo == 0:
            yield BrowserLog(
                ts, "Browser", "Chrome", "GET", f"/endpoint{i % 50}",
                200 + (i % 5) * 100, 100.0 + (i % 900), f"sess-{i % 500}"
            )
        elif tipo == 1:
            yield ApiLog(
                ts, "API", servicios[i % 4], "GET", f"/servicio{i % 30}",
                200 + (i % 4) * 100, 50.0 + (i % 800),
                f"trace-{i}", f"mensaje tipo {i % 10}"
            )
        elif tipo == 2:
            yield AlertLog(
                ts, "Alert", servicios[i % 4],
                ["INFO", "WARNING", "ERROR", "CRITICAL"][i % 4],
                f"alerta {i % 10}", f"host-{i % 20}"
            )
        else:
            yield AuditLog(
                ts, "Audit", f"usuario-{i % 200}", "LOGIN", "app",
                f"10.0.{i % 256}.{i % 250}"
            )


def medir_busqueda_exacta(arbol, timestamp, repeticiones=100):
    inicio = time.perf_counter()
    for _ in range(repeticiones):
        arbol.search(timestamp)
    return (time.perf_counter() - inicio) / repeticiones


def medir_busqueda_rango(arbol, desde, hasta, repeticiones=10):
    inicio = time.perf_counter()
    for _ in range(repeticiones):
        arbol.range_search(desde, hasta)
    return (time.perf_counter() - inicio) / repeticiones


def ejecutar_prueba(cantidad):
    print()
    print("=" * 60)
    print(f"PRUEBA DE CARGA - {cantidad} registros")
    print("=" * 60)

    arbol = BPlusTree()

    # --- Tiempo de carga (ingesta + indexacion) ---
    inicio = time.perf_counter()
    for registro in generar_registros(cantidad):
        arbol.insert(registro)
    tiempo_carga = time.perf_counter() - inicio

    print(f"Tiempo de carga:            {tiempo_carga:.3f} s")
    print(f"Altura del arbol:           {arbol.altura()}")
    print(f"Nodos totales:            {arbol.contar_nodos()}")
    print(f"Hojas:                   {arbol.contar_hojas()}")
    print(f"Huellas unicas:            {arbol.cantidad_huellas}")
    print(f"Duplicados detectados:      {arbol.duplicados}")

    # --- Busqueda exacta (timestamp del medio) ---
    base = datetime(2026, 1, 1)
    ts_medio = (base + timedelta(seconds=cantidad // 2)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    t_exacta = medir_busqueda_exacta(arbol, ts_medio)
    print(f"Busqueda exacta (promedio): {t_exacta * 1000:.3f} ms")

    # --- Busqueda por rango (todo el conjunto) ---
    ts_inicio = base.strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_fin = (base + timedelta(seconds=cantidad - 1)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    t_rango = medir_busqueda_rango(arbol, ts_inicio, ts_fin)
    print(f"Busqueda rango completo:    {t_rango:.3f} s")

    # --- Verificacion de estructura ---
    valido = arbol.validar_estructura()
    print(f"validar_estructura():       {'OK' if valido else 'FALLO'}")

    print()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        tamanos = []
        indice = 1
        while indice < len(sys.argv):
            tamanos.append(int(sys.argv[indice]))
            indice += 1
    else:
        tamanos = [1000, 10000, 50000, 100000]

    for n in tamanos:
        ejecutar_prueba(n)