from dominio.log_entry import COLUMNAS_CSV
from errores import InvalidTimestampError
from parser.log_parser import normalizar_timestamp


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


def obtener_timestamp(valor):
    """Normaliza un timestamp o informa el motivo del rechazo."""
    try:
        return normalizar_timestamp(valor), None
    except InvalidTimestampError as error:
        return None, str(error)
