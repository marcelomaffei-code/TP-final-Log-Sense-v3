"""Inspecciona el snapshot logs.db sin abrir la aplicacion.

Carga el archivo con pickle y muestra metricas del arbol
mas una muestra de registros. Uso: python ver_estado.py
"""

import os
import pickle

from arbol.bplus_tree import BPlusTree


def recolectar_registros(nodo, resultados, limite):
    """Junta hasta `limite` registros recorriendo las hojas."""
    from arbol.internal_node import InternalNode
    from arbol.leaf_node import LeafNode

    if type(nodo) == LeafNode:
        indice = 0
        while indice < len(nodo.registros) and len(resultados) < limite:
            coleccion = nodo.registros[indice]
            j = 0
            while j < len(coleccion) and len(resultados) < limite:
                resultados.append(coleccion[j])
                j += 1
            indice += 1
    else:
        hijos = nodo.hijos
        indice = 0
        while indice < len(hijos) and len(resultados) < limite:
            recolectar_registros(hijos[indice], resultados, limite)
            indice += 1


def main():
    ruta = "logs.db"

    if not os.path.exists(ruta):
        print("No existe", ruta)
        return

    arbol = BPlusTree()

    try:
        arbol.load(ruta)
    except Exception as error:
        print("No se pudo cargar el estado:", error)
        return

    print("Estado cargado desde:", os.path.abspath(ruta))
    print("Altura del arbol:  ", arbol.altura())
    print("Nodos totales:      ", arbol.contar_nodos())
    print("Hojas:              ", arbol.contar_hojas())
    print("Huellas unicas:     ", arbol.cantidad_huellas)
    print("Duplicados:         ", arbol.duplicados)
    print("Estructura valida:  ", arbol.validar_estructura())
    print()

    muestra = []
    recolectar_registros(arbol.raiz, muestra, 5)

    print("Muestra de registros:")
    indice = 0
    while indice < len(muestra):
        fila = muestra[indice].a_fila()
        print(" ", fila[0], "|", fila[1], "|", fila[2])
        indice += 1


if __name__ == "__main__":
    main()
