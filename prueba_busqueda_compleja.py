"""Demostracion de busqueda por rango en Log Sense.

Inserta suficientes registros para ocupar varias hojas del arbol
y ejecuta una consulta temporal que las atraviesa. Muestra la
cantidad y el orden de los resultados y valida la estructura.
"""

from arbol.bplus_tree import BPlusTree
from dominio.api_log import ApiLog
from dominio.browser_log import BrowserLog
from dominio.alert_log import AlertLog


def timestamp(indice):
    """Genera timestamps consecutivos a partir de las 08:00."""
    hora = 8 + indice // 60
    minuto = indice % 60
    return "2026-01-10T%02d:%02d:00Z" % (hora, minuto)


def main():
    arbol = BPlusTree()

    indice = 0
    while indice < 120:
        ts = timestamp(indice)

        if indice % 3 == 0:
            registro = BrowserLog(
                ts, "Browser", "Chrome", "GET", "/pagina",
                200, 100.0, "sess-%03d" % indice
            )
        elif indice % 3 == 1:
            registro = ApiLog(
                ts, "API", "API_V1", "GET", "/users",
                200, 50.0, "trace-%03d" % indice, "consulta"
            )
        else:
            registro = AlertLog(
                ts, "Alert", "MONITOREO", "INFO",
                "evento %d" % indice, "host-01"
            )

        arbol.insert(registro)
        indice += 1

    print("Registros insertados: 120")
    print("Hojas del arbol:      ", arbol.contar_hojas())
    print("Altura del arbol:     ", arbol.altura())
    print("Estructura valida:    ", arbol.validar_estructura())
    print()

    desde = timestamp(30)
    hasta = timestamp(90)
    resultados = arbol.range_search(desde, hasta)

    print("Rango consultado: %s  ->  %s" % (desde, hasta))
    print("Resultados:        ", len(resultados))
    print()

    print("Primeros 3 y ultimos 3 (en orden):")
    limite = 3
    indice = 0
    while indice < limite and indice < len(resultados):
        print(" ", resultados[indice].clave())
        indice += 1

    indice = len(resultados) - limite
    if indice < 0:
        indice = 0

    while indice < len(resultados):
        print(" ", resultados[indice].clave())
        indice += 1

    ordenado = True
    indice = 1
    while indice < len(resultados):
        if resultados[indice - 1].clave() > resultados[indice].clave():
            ordenado = False
        indice += 1

    print()
    print("Resultados ordenados cronologicamente:", ordenado)
    print("Estructura valida tras consultas:",
          arbol.validar_estructura())


if __name__ == "__main__":
    main()
