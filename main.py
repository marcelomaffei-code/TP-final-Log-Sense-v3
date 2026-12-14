import csv
import os

import reportes
from datetime import datetime
from arbol.bplus_tree import BPlusTree
from dominio.log_entry import COLUMNAS_CSV
from errores import InvalidTimestampError, StorageCorruptionError
from ingesta.ingestor import Ingestor
from parser.log_parser import LogParser, normalizar_timestamp

RUTA_ESTADO = "logs.db"
TAMANIO_PAGINA = 50

def mostrar_menu():
    print()
    print("========================================")
    print("              LOG SENSE")
    print("========================================")
    print("1. Cargar archivo de registros")
    print("2. Buscar por timestamp")
    print("3. Buscar por rango temporal")
    print("4. Paginar ultimos resultados")
    print("5. Exportar resultados a CSV")
    print("6. Generar reportes")
    print("7. Guardar estado")
    print("8. Recuperar estado")
    print("9. Salir")
    print("========================================")

def cargar_archivo(arbol, parser):
    ruta = input("Ruta del archivo: ").strip()

    try:
        validos, invalidos, duplicados, rechazos = (
            Ingestor().ingestar_archivo(ruta, arbol, parser)
        )
    except UnicodeDecodeError as error:
        print("No se pudo leer el archivo por un problema de codificacion.")
        print(str(error))
        return

    except OSError as error:
        print("No se pudo abrir el archivo.")
        print(str(error))
        return

    indice = 0

    while indice < len(rechazos):
        numero_linea = rechazos[indice][0]
        motivo = rechazos[indice][1]

        print(
            "Linea "
            + str(numero_linea)
            + " rechazada: "
            + str(motivo)
        )
        indice += 1

    print()
    print("Resumen de carga")
    print("----------------")
    print("Validos:     " + str(validos))
    print("Invalidos:   " + str(invalidos))
    print("Duplicados:  " + str(duplicados))

def buscar_timestamp(arbol):
    valor = input("Timestamp: ").strip()
    timestamp, motivo = obtener_timestamp(valor)

    if timestamp is None:
        print(motivo)
        return []

    resultados = arbol.search(timestamp)
    mostrar_resultados(resultados)
    return resultados

def buscar_rango(arbol):
    print("  Ingrese fechas como 2026-01-10 o timestamps completos")
    print("  como 2026-01-10T08:00:00Z. Enter vacio para volver.")
 
    valor_desde = input("Desde: ").strip()
 
    if valor_desde == "":
        return None
 
    desde = normalizar_limite(valor_desde, es_inicio=True)
 
    if desde is None:
        return []
 
    valor_hasta = input("Hasta: ").strip()
 
    if valor_hasta == "":
        return None
 
    hasta = normalizar_limite(valor_hasta, es_inicio=False)
 
    if hasta is None:
        return []
 
    if desde > hasta:
        print(
            "El instante inicial no puede ser "
            "posterior al instante final."
        )
        return []
 
    resultados = arbol.range_search(desde, hasta)
 
    mostrar_resultados(resultados)
 
    return resultados

def normalizar_limite(valor, es_inicio):
    """
    Acepta fecha sola (se expande al inicio o fin del dia)
    o timestamp completo.
    """
    if len(valor) == 10 and valor[4] == "-" and valor[7] == "-":
        try:
            fecha = datetime.strptime(valor, "%Y-%m-%d")
        except ValueError:
            print("Fecha invalida. Use el formato AAAA-MM-DD.")
            return None
 
        if es_inicio:
            return fecha.strftime("%Y-%m-%dT00:00:00Z")
        return fecha.strftime("%Y-%m-%dT23:59:59Z")
 
    timestamp, motivo = obtener_timestamp(valor)
 
    if timestamp is None:
        print(motivo)
        return None
 
    return timestamp    

def obtener_timestamp(valor):
    try:
        timestamp = normalizar_timestamp(valor)
        return timestamp, None
    except InvalidTimestampError as error:
        return None, str(error)

def mostrar_resultados(resultados):
    if len(resultados) == 0:
        print("No se encontraron registros.")
        return
    print()
    print("Cantidad de registros: " + str(len(resultados)))
    print()
    indice = 0
    mostrados = 0
 
    while indice < len(resultados) and mostrados < TAMANIO_PAGINA:
        mostrar_registro(resultados[indice], indice + 1)
        indice += 1
        mostrados += 1
 
    if len(resultados) > TAMANIO_PAGINA:
        print(
            "... "
            + str(len(resultados) - TAMANIO_PAGINA)
            + " registros mas. Use la opcion 4 para paginar."
        )

def mostrar_registro(registro, numero):
    print(
        str(numero)
        + ". "
        + registro.clave()
        + " | "
        + registro.origen
        + " | "
        + registro.nivel()
    )


def paginar_resultados(resultados):
    if len(resultados) == 0:
        print("No hay resultados para paginar.")
        return

    cantidad_paginas = len(resultados) // TAMANIO_PAGINA

    if len(resultados) % TAMANIO_PAGINA != 0:
        cantidad_paginas += 1

    print(
        "Paginas disponibles: "
        + str(cantidad_paginas)
    )
    valor = input("Pagina: ").strip()

    try:
        pagina = int(valor)
    except ValueError:
        print("La pagina debe ser numerica.")
        return

    if pagina < 1 or pagina > cantidad_paginas:
        print("Pagina fuera de rango.")
        return

    inicio = (pagina - 1) * TAMANIO_PAGINA
    fin = inicio + TAMANIO_PAGINA

    if fin > len(resultados):
        fin = len(resultados)

    print()
    print(
        "Pagina "
        + str(pagina)
        + " de "
        + str(cantidad_paginas)
    )
    print()
    indice = inicio

    while indice < fin:
        mostrar_registro(
            resultados[indice],
            indice + 1
        )
        indice += 1

def exportar_csv(resultados):
    if len(resultados) == 0:
        print("No hay resultados para exportar.")
        return

    ruta = input("Ruta del CSV de salida: ").strip()

    if ruta == "":
        print("La ruta no puede estar vacia.")
        return

    try:
        archivo = open(
            ruta,
            "w",
            encoding="utf-8",
            newline=""
        )

        try:
            escritor = csv.writer(archivo)

            escritor.writerow(COLUMNAS_CSV)

            indice = 0

            while indice < len(resultados):
                escritor.writerow(
                    resultados[indice].a_fila()
                )
                indice += 1

        finally:
            archivo.close()

    except OSError as error:
        print("No se pudo exportar el archivo.")
        print(str(error))
        return

    print("Exportacion completada.")

def mostrar_menu_reportes():
    print()
    print("REPORTES")
    print("1. Reporte por servicio")
    print("2. Corte de control diario")
    print("3. Errores recurrentes")
    print("4. Volver")

def generar_reportes(arbol, resultados):
    mostrar_menu_reportes()

    opcion = input("Opcion: ").strip()

    if opcion == "1":
        reportes.reporte_por_servicio(resultados)
    elif opcion == "2":
        reportes.corte_control_diario(resultados)
    elif opcion == "3":
        reportes.errores_recurrentes(arbol)
    elif opcion == "4":
        print("Regresando al menu principal.")
    else:
        print("Opcion de reporte invalida.")

def guardar_estado(arbol):
    correcto, motivo = arbol.save(RUTA_ESTADO)

    if correcto:
        print("Estado guardado correctamente.")
    else:
        print("No se pudo guardar el estado.")
        print(str(motivo))

def recuperar_estado(arbol):
    if not os.path.exists(RUTA_ESTADO):
        print("No existe un estado guardado para recuperar.")
        return

    try:
        arbol.load(RUTA_ESTADO)
    except StorageCorruptionError as error:
        print("No se pudo recuperar el estado.")
        print(str(error))
        return

    print("Estado recuperado correctamente.")

def ejecutar():
    arbol = BPlusTree()
    parser = LogParser()
    ultimos_resultados = []

    try:
        arbol.load(RUTA_ESTADO)
    except StorageCorruptionError as error:
        print("No se pudo recuperar el estado anterior.")
        print(str(error))
    else:
        if arbol.esta_vacio():
            print("Log Sense iniciado con un arbol vacio.")
        else:
            print("Estado anterior recuperado.")

    ejecutando = True

    while ejecutando:
        mostrar_menu()

        opcion = input("Seleccione una opcion: ").strip()

        if opcion == "1":
            cargar_archivo(arbol, parser)
            ultimos_resultados = []

        elif opcion == "2":
            ultimos_resultados = buscar_timestamp(arbol)

        elif opcion == "3":
            resultados_rango = buscar_rango(arbol)

            if resultados_rango is not None:
                ultimos_resultados = resultados_rango

        elif opcion == "4":
            paginar_resultados(ultimos_resultados)

        elif opcion == "5":
            exportar_csv(ultimos_resultados)

        elif opcion == "6":
            generar_reportes(
                arbol,
                ultimos_resultados
            )

        elif opcion == "7":
            guardar_estado(arbol)

        elif opcion == "8":
            recuperar_estado(arbol)
            ultimos_resultados = []

        elif opcion == "9":
            ejecutando = False

        else:
            print("Opcion invalida.")
    print("Log Sense finalizado.")

if __name__ == "__main__":
    ejecutar()