"""Visualiza el arbol B+ del snapshot logs.db.

Imprime la estructura en texto y genera arbol.svg
(un grafico navegable que se abre en cualquier navegador).
Uso: python ver_arbol.py
"""

import os

from arbol.bplus_tree import BPlusTree
from arbol.internal_node import InternalNode
from arbol.leaf_node import LeafNode

ANCHO_CASILLA = 150
ALTO_NIVEL = 90
MARGEN = 20


def es_hoja(nodo):
    return type(nodo) == LeafNode


def texto_nodo(nodo):
    """Devuelve las lineas de texto a mostrar dentro de la caja."""
    if es_hoja(nodo):
        if len(nodo.claves) == 0:
            return ["(vacia)"]
        return [
            nodo.claves[0][:13],
            "...",
            nodo.claves[len(nodo.claves) - 1][:13]
        ]

    lineas = []
    indice = 0
    while indice < len(nodo.claves) and indice < 3:
        lineas.append(nodo.claves[indice][:13])
        indice += 1
    return lineas


def asignar_posiciones(nodo, profundidad, contador, posiciones, aristas):
    """Recorrido en orden: hojas a la izquierda, internos al centro."""
    nodo._x_visual = None
    nodo._y_visual = profundidad

    if es_hoja(nodo):
        nodo._x_visual = contador[0] * ANCHO_CASILLA + MARGEN
        contador[0] += 1
        posiciones.append(nodo)
        return

    hijos = nodo.hijos
    indice = 0
    while indice < len(hijos):
        hijo = hijos[indice]
        asignar_posiciones(
            hijo, profundidad + 1, contador, posiciones, aristas
        )
        aristas.append((nodo, hijo))
        indice += 1

    primero = hijos[0]._x_visual
    ultimo = hijos[len(hijos) - 1]._x_visual
    nodo._x_visual = (primero + ultimo) / 2
    posiciones.append(nodo)


def imprimir_ascii(nodo, nivel):
    pref = "  " * nivel
    if es_hoja(nodo):
        print(pref + "H " + str(nodo.claves))
        return
    print(pref + "N " + str(nodo.claves))
    hijos = nodo.hijos
    indice = 0
    while indice < len(hijos):
        imprimir_ascii(hijos[indice], nivel + 1)
        indice += 1


def generar_svg(nodo, posiciones, aristas, ruta_salida):
    total_hojas = 0
    indice = 0
    while indice < len(posiciones):
        if es_hoja(posiciones[indice]):
            total_hojas += 1
        indice += 1

    if total_hojas == 0:
        total_hojas = 1

    ancho = total_hojas * ANCHO_CASILLA + MARGEN * 2
    profundidad_max = 0
    indice = 0
    while indice < len(posiciones):
        if posiciones[indice]._y_visual > profundidad_max:
            profundidad_max = posiciones[indice]._y_visual
        indice += 1

    alto = (profundidad_max + 1) * ALTO_NIVEL + MARGEN * 2

    with open(ruta_salida, "w", encoding="utf-8") as svg:
        svg.write(
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'width="%d" height="%d" '
            'style="background:#ffffff">\n' % (ancho, alto)
        )

        indice = 0
        while indice < len(aristas):
            padre = aristas[indice][0]
            hijo = aristas[indice][1]
            x1 = padre._x_visual
            y1 = padre._y_visual * ALTO_NIVEL + ALTO_NIVEL
            x2 = hijo._x_visual
            y2 = hijo._y_visual * ALTO_NIVEL
            svg.write(
                '  <line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" '
                'stroke="#888" stroke-width="1.5"/>\n'
                % (x1, y1 + MARGEN, x2, y2 + MARGEN)
            )
            indice += 1

        indice = 0
        while indice < len(posiciones):
            actual = posiciones[indice]
            x = actual._x_visual
            y = actual._y_visual * ALTO_NIVEL + MARGEN
            ancho_caja = 130
            alto_caja = 20 + 14 * len(texto_nodo(actual))
            relleno = "#dbeafe" if es_hoja(actual) else "#fef3c7"
            borde = "#2563eb" if es_hoja(actual) else "#d97706"

            svg.write(
                '  <rect x="%.0f" y="%.0f" width="%d" height="%d" '
                'rx="6" fill="%s" stroke="%s" stroke-width="1.5"/>\n'
                % (x - ancho_caja / 2, y, ancho_caja, alto_caja,
                   relleno, borde)
            )

            lineas = texto_nodo(actual)
            j = 0
            while j < len(lineas):
                svg.write(
                    '  <text x="%.0f" y="%.0f" font-family="monospace" '
                    'font-size="11" text-anchor="middle" '
                    'fill="#111">%s</text>\n'
                    % (x, y + 18 + j * 14, lineas[j])
                )
                j += 1

            etiqueta = "H" if es_hoja(actual) else "N"
            svg.write(
                '  <text x="%.0f" y="%.0f" font-family="monospace" '
                'font-size="10" font-weight="bold" text-anchor="middle" '
                'fill="%s">%s</text>\n'
                % (x - ancho_caja / 2 + 8, y + 12, borde, etiqueta)
            )

            indice += 1

        svg.write("</svg>\n")


def main():
    ruta = "logs.db"

    if not os.path.exists(ruta):
        print("No existe", ruta, "- guarde el estado primero (opcion 7).")
        return

    arbol = BPlusTree()
    arbol.load(ruta)

    print("Estructura del arbol en", ruta)
    print("=" * 40)
    imprimir_ascii(arbol.raiz, 0)

    posiciones = []
    aristas = []
    contador = [0]
    asignar_posiciones(
        arbol.raiz, 0, contador, posiciones, aristas
    )

    generar_svg(arbol.raiz, posiciones, aristas, "arbol.svg")
    print()
    print("SVG generado: arbol.svg (abrir en el navegador)")


if __name__ == "__main__":
    main()
