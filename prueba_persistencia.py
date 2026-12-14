"""Demostracion de persistencia de Log Sense.

Carga registros, guarda el estado en un archivo temporal y
recupera el arbol como si la aplicacion se hubiera reiniciado.
Comprueba que los datos persisten y que la estructura es valida.
"""

import os
import tempfile

from arbol.bplus_tree import BPlusTree
from dominio.api_log import ApiLog
from dominio.browser_log import BrowserLog


def main():
    ruta = os.path.join(tempfile.gettempdir(), "demo_estado.db")

    if os.path.exists(ruta):
        os.remove(ruta)

    arbol = BPlusTree()

    indice = 0
    while indice < 30:
        hora = 8 + indice // 60
        minuto = indice % 60
        ts = "2026-01-10T%02d:%02d:00Z" % (hora, minuto)

        if indice % 2 == 0:
            registro = BrowserLog(
                ts, "Browser", "Chrome", "GET", "/home",
                200, 90.0, "sess-%02d" % indice
            )
        else:
            registro = ApiLog(
                ts, "API", "API_V1", "POST", "/charge",
                201, 120.0, "trace-%02d" % indice, "ok"
            )

        arbol.insert(registro)
        indice += 1

    print("=== ANTES DE GUARDAR ===")
    print("Registros:  ", arbol.contar_nodos(), "nodos")
    print("Hojas:      ", arbol.contar_hojas())
    print("Altura:     ", arbol.altura())
    print("Valida:     ", arbol.validar_estructura())
    print()

    correcto, motivo = arbol.save(ruta)

    if not correcto:
        print("No se pudo guardar:", motivo)
        return

    print("Estado guardado en:", ruta)
    print()

    # Se simula el reinicio: un arbol nuevo recupera el snapshot.
    recuperado = BPlusTree()
    print("=== DESPUES DE RECUPERAR ===")
    print("load():     ", recuperado.load(ruta))
    print("Registros:  ", recuperado.contar_nodos(), "nodos")
    print("Hojas:      ", recuperado.contar_hojas())
    print("Altura:     ", recuperado.altura())
    print("Valida:     ", recuperado.validar_estructura())
    print()

    desde = "2026-01-10T08:00:00Z"
    hasta = "2026-01-10T23:59:59Z"
    resultados = recuperado.range_search(desde, hasta)
    print("Registros recuperados en el rango:", len(resultados))
    print()

    # Un duplicado del snapshot sigue siendo detectado.
    from errores import DuplicateEntryError
    try:
        recuperado.insert(ApiLog(
            "2026-01-10T08:01:00Z", "API", "API_V1", "POST",
            "/charge", 201, 120.0, "trace-01", "ok"))
        print("Duplicado: NO detectado (inesperado)")
    except DuplicateEntryError:
        print("Duplicado: detectado correctamente")

    os.remove(ruta)


if __name__ == "__main__":
    main()
