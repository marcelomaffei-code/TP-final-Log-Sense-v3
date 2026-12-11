import csv
import os

from datetime import datetime
from arbol.bplus_tree import BPlusTree
from dominio.log_entry import COLUMNAS_CSV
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
    validos = 0
    invalidos = 0
    duplicados = 0
    numero_linea = 0

    try:
        archivo = open(ruta, "r", encoding="utf-8")
        try:
            for linea in archivo:
                numero_linea += 1
                registro, motivo = parser.parse(linea)

                if registro is None:
                    invalidos += 1
                    print(
                        "Linea "
                        + str(numero_linea)
                        + " rechazada: "
                        + str(motivo)
                    )
                else:
                    insertado = arbol.insert(registro)

                    if insertado:
                        validos += 1
                    else:
                        duplicados += 1

        finally:
            archivo.close()

    except UnicodeDecodeError as error:
        print("No se pudo leer el archivo por un problema de codificacion.")
        print(str(error))
        return

    except OSError as error:
        print("No se pudo abrir el archivo.")
        print(str(error))
        return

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
    except ValueError as error:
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
        reporte_por_servicio(resultados)
    elif opcion == "2":
        corte_control_diario(resultados)
    elif opcion == "3":
        errores_recurrentes(arbol)
    elif opcion == "4":
        print("Regresando al menu principal.")
    else:
        print("Opcion de reporte invalida.")

def reporte_por_servicio(resultados):
    if len(resultados) == 0:
        print("No hay resultados para generar el reporte.")
        return

    servicios = []
    cantidad_eventos = []
    cantidad_errores = []
    ultimo_error = []
    indice = 0

    while indice < len(resultados):
        registro = resultados[indice]

        servicio = obtener_servicio(registro)

        if servicio is not None:
            posicion = buscar_valor(servicios, servicio)

            if posicion == -1:
                servicios.append(servicio)
                cantidad_eventos.append(0)
                cantidad_errores.append(0)
                ultimo_error.append(None)

                posicion = len(servicios) - 1

            cantidad_eventos[posicion] += 1

            if registro.es_error():
                cantidad_errores[posicion] += 1
                ultimo_error[posicion] = registro

        indice += 1

    if len(servicios) == 0:
        print("No hay registros con servicio asociado.")
        return

    print()
    print("REPORTE POR SERVICIO")
    print("--------------------")
    indice = 0
    while indice < len(servicios):
        porcentaje = (
            cantidad_errores[indice]
            * 100
            / cantidad_eventos[indice]
        )

        print()
        print("Servicio: " + servicios[indice])
        print(
            "Eventos: "
            + str(cantidad_eventos[indice])
        )
        print(
            "Errores: "
            + str(cantidad_errores[indice])
        )
        print(
            "Porcentaje de fallos: "
            + str(round(porcentaje, 2))
            + "%"
        )

        if ultimo_error[indice] is None:
            print("Ultimo error: ninguno")
        else:
            print(
                "Ultimo error: "
                + ultimo_error[indice].clave()
            )

        indice += 1

def obtener_servicio(registro):
    """ Obtiene el servicio utilizando el esquema CSV comun.
    La posicion 2 corresponde a la columna servicio.
    """
    fila = registro.a_fila()
    servicio = fila[2]

    if servicio == "":
        return None

    return servicio

def corte_control_diario(resultados):
    if len(resultados) == 0:
        print("No hay resultados para generar el reporte.")
        return

    fecha_actual = None
    browser = 0
    api = 0
    alert = 0
    audit = 0
    info = 0
    warning = 0
    error = 0
    critical = 0
    indice = 0

    while indice < len(resultados):
        registro = resultados[indice]

        fecha = registro.clave()[0:10]

        if fecha_actual is None:
            fecha_actual = fecha

        if fecha != fecha_actual:
            mostrar_corte_diario(
                fecha_actual,
                browser,
                api,
                alert,
                audit,
                info,
                warning,
                error,
                critical
            )

            fecha_actual = fecha

            browser = 0
            api = 0
            alert = 0
            audit = 0

            info = 0
            warning = 0
            error = 0
            critical = 0

        origen = registro.origen

        if origen == "Browser":
            browser += 1
        elif origen == "API":
            api += 1
        elif origen == "Alert":
            alert += 1
        elif origen == "Audit":
            audit += 1

        nivel = registro.nivel()

        if nivel == "INFO":
            info += 1
        elif nivel == "WARNING":
            warning += 1
        elif nivel == "ERROR":
            error += 1
        elif nivel == "CRITICAL":
            critical += 1

        indice += 1

    mostrar_corte_diario(
        fecha_actual,
        browser,
        api,
        alert,
        audit,
        info,
        warning,
        error,
        critical
    )

def mostrar_corte_diario(
    fecha,
    browser,
    api,
    alert,
    audit,
    info,
    warning,
    error,
    critical
):
    print()
    print("Fecha: " + str(fecha))

    print("Por origen:")
    print("  Browser: " + str(browser))
    print("  API:     " + str(api))
    print("  Alert:   " + str(alert))
    print("  Audit:   " + str(audit))

    print("Por nivel:")
    print("  INFO:     " + str(info))
    print("  WARNING:  " + str(warning))
    print("  ERROR:    " + str(error))
    print("  CRITICAL: " + str(critical))


def errores_recurrentes(arbol):
    valor_desde = input("Desde: ").strip()

    if valor_desde == "":
        print("Consulta cancelada.")
        return

    valor_hasta = input("Hasta: ").strip()

    if valor_hasta == "":
        print("Consulta cancelada.")
        return

    desde, motivo_desde = obtener_timestamp(valor_desde)
    if desde is None:
        print(motivo_desde)
        return

    hasta, motivo_hasta = obtener_timestamp(valor_hasta)
    if hasta is None:
        print(motivo_hasta)
        return

    if desde > hasta:
        print("El intervalo temporal es invalido.")
        return

    registros = arbol.range_search(desde, hasta)

    firmas = []
    cantidades = []
    primeras = []
    ultimas = []

    indice = 0

    while indice < len(registros):
        registro = registros[indice]

        if registro.es_error():
            firma = construir_firma_error(registro)

            posicion = buscar_valor(
                firmas,
                firma
            )

            if posicion == -1:
                firmas.append(firma)
                cantidades.append(1)
                primeras.append(registro.clave())
                ultimas.append(registro.clave())
            else:
                cantidades[posicion] += 1
                ultimas[posicion] = registro.clave()

        indice += 1

    if len(firmas) == 0:
        print("No se encontraron errores recurrentes.")
        return

    seleccionados = seleccionar_top_cinco(
        firmas,
        cantidades,
        primeras,
        ultimas
    )

    print()
    print("TOP 5 DE ERRORES RECURRENTES")
    print("----------------------------")

    indice = 0

    while indice < len(seleccionados):
        posicion = seleccionados[indice]

        print()
        print(
            str(indice + 1)
            + ". Firma: "
            + firmas[posicion]
        )
        print(
            "Cantidad: "
            + str(cantidades[posicion])
        )
        print(
            "Primera aparicion: "
            + primeras[posicion]
        )
        print(
            "Ultima aparicion: "
            + ultimas[posicion]
        )

        indice += 1


COLUMNAS_FIRMA_EXCLUIDAS = {
    "timestamp",
    "tiempo_respuesta",
    "latencia",
    "trace_id",
    "session_id",
    "direccion_ip",
}

def construir_firma_error(registro):
    """
    Construye una firma sin timestamp ni campos unicos de cada evento.
    """
    firma = registro.origen
 
    for columna, valor in zip(COLUMNAS_CSV, registro.a_fila()):
        if (
            columna not in COLUMNAS_FIRMA_EXCLUIDAS
            and valor != ""
        ):
            firma += "|" + str(valor)
 
    return firma

def seleccionar_top_cinco(
    firmas,
    cantidades,
    primeras,
    ultimas
):
    """ Selecciona hasta cinco posiciones con mayor cantidad.
    La seleccion se realiza manualmente sin sort ni sorted.
    """
    seleccionados = []

    limite = 5

    if len(firmas) < limite:
        limite = len(firmas)

    cantidad_seleccionada = 0

    while cantidad_seleccionada < limite:
        mejor_posicion = -1
        indice = 0

        while indice < len(firmas):
            ya_seleccionado = buscar_valor(
                seleccionados,
                indice
            )

            if ya_seleccionado == -1:
                if mejor_posicion == -1:
                    mejor_posicion = indice
                elif (
                    cantidades[indice]
                    > cantidades[mejor_posicion]
                ):
                    mejor_posicion = indice
                elif (
                    cantidades[indice]
                    == cantidades[mejor_posicion]
                    and primeras[indice]
                    < primeras[mejor_posicion]
                ):
                    mejor_posicion = indice

            indice += 1
        if mejor_posicion != -1:
            seleccionados.append(mejor_posicion)
        cantidad_seleccionada += 1
    return seleccionados

def buscar_valor(valores, buscado):
    """Busca manualmente un valor y devuelve su posicion."""
    posicion = -1
    indice = 0

    while indice < len(valores) and posicion == -1:
        if valores[indice] == buscado:
            posicion = indice
        indice += 1
    return posicion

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

    correcto, motivo = arbol.load(RUTA_ESTADO)

    if correcto:
        print("Estado recuperado correctamente.")
    else:
        print("No se pudo recuperar el estado.")
        print(str(motivo))

def ejecutar():
    arbol = BPlusTree()
    parser = LogParser()
    ultimos_resultados = []
    correcto, motivo = arbol.load(RUTA_ESTADO)

    if correcto:
        if arbol.esta_vacio():
            print("Log Sense iniciado con un arbol vacio.")
        else:
            print("Estado anterior recuperado.")
    else:
        print("No se pudo recuperar el estado anterior.")
        print(str(motivo))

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