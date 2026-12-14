import csv
import math
from datetime import datetime

from errores import (
    InvalidRecordError,
    InvalidTimestampError,
    UnknownLogFormatError
)
from dominio.alert_log import AlertLog
from dominio.api_log import ApiLog
from dominio.audit_log import AuditLog
from dominio.browser_log import BrowserLog


class LogParser:
    """Interpreta, valida y normaliza una linea de entrada.

    parse() devuelve un LogEntry valido o lanza una excepcion
    de la jerarquia LogSenseError.
    """

    def parse(self, linea):
        """ Convierte una linea en un objeto LogEntry concreto.
        Lanza:
            UnknownLogFormatError si el formato no es reconocido.
            InvalidTimestampError si el timestamp es invalido.
            InvalidRecordError si algun campo no supera la validacion.
        """
        if linea is None:
            raise InvalidRecordError("La linea no puede ser nula.")

        linea_limpia = linea.strip()

        if linea_limpia == "":
            raise InvalidRecordError("La linea no puede estar vacia.")

        campos = self._separar_columnas(linea_limpia)
        origen = self._obtener_origen(campos)

        if origen == "BROWSER":
            return self._parsear_browser(campos)
        if origen == "API":
            return self._parsear_api(campos)
        if origen == "ALERT":
            return self._parsear_alert(campos)
        if origen == "AUDIT":
            return self._parsear_audit(campos)

        raise UnknownLogFormatError(
            "El formato del registro es desconocido."
        )

    def _separar_columnas(self, linea):
        try:
            lector = csv.reader(
                (linea,),
                skipinitialspace=True,
                strict=True
            )
            campos = next(lector)
        except csv.Error as error:
            raise InvalidRecordError(str(error))

        indice = 0

        while indice < len(campos):
            campos[indice] = campos[indice].strip()
            indice += 1

        return campos

    def _obtener_origen(self, campos):
        if len(campos) == 0:
            raise InvalidRecordError("La linea no contiene columnas.")

        origen = campos[0].strip().upper()

        if origen == "":
            raise InvalidRecordError("El origen es obligatorio.")

        return origen

    def _campos_base(self, campos, cantidad_esperada, origen):
        """Validaciones comunes a los cuatro formatos."""
        self._validar_cantidad(campos, cantidad_esperada, origen)
        self._validar_obligatorios(campos, origen)
        return normalizar_timestamp(campos[1])

    def _parsear_browser(self, campos):
        timestamp = self._campos_base(campos, 8, "Browser")

        navegador = limpiar_texto(campos[2])
        metodo_http = normalizar_metodo_http(campos[3])
        endpoint = limpiar_texto(campos[4])
        codigo_estado = convertir_entero(
            campos[5],
            "codigo de estado"
        )
        tiempo_respuesta = convertir_numero(
            campos[6],
            "tiempo de respuesta"
        )
        session_id = limpiar_texto(campos[7])

        validar_codigo_estado(codigo_estado)
        validar_numero_no_negativo(
            tiempo_respuesta,
            "tiempo de respuesta"
        )

        return BrowserLog(
            timestamp,
            "Browser",
            navegador,
            metodo_http,
            endpoint,
            codigo_estado,
            tiempo_respuesta,
            session_id
        )

    def _parsear_api(self, campos):
        timestamp = self._campos_base(campos, 9, "API")

        servicio = normalizar_servicio(campos[2])
        metodo_http = normalizar_metodo_http(campos[3])
        endpoint = limpiar_texto(campos[4])
        codigo_estado = convertir_entero(
            campos[5],
            "codigo de estado"
        )
        latencia = convertir_numero(
            campos[6],
            "latencia"
        )
        trace_id = limpiar_texto(campos[7])
        mensaje = limpiar_texto(campos[8])

        validar_codigo_estado(codigo_estado)
        validar_numero_no_negativo(latencia, "latencia")

        return ApiLog(
            timestamp,
            "API",
            servicio,
            metodo_http,
            endpoint,
            codigo_estado,
            latencia,
            trace_id,
            mensaje
        )

    def _parsear_alert(self, campos):
        timestamp = self._campos_base(campos, 6, "Alert")

        servicio = normalizar_servicio(campos[2])
        severidad = normalizar_severidad(campos[3])
        mensaje = limpiar_texto(campos[4])
        host = limpiar_texto(campos[5])

        return AlertLog(
            timestamp,
            "Alert",
            servicio,
            severidad,
            mensaje,
            host
        )

    def _parsear_audit(self, campos):
        timestamp = self._campos_base(campos, 6, "Audit")

        usuario = limpiar_texto(campos[2])
        accion = limpiar_texto(campos[3]).upper()
        objetivo = limpiar_texto(campos[4])
        direccion_ip = limpiar_texto(campos[5])

        return AuditLog(
            timestamp,
            "Audit",
            usuario,
            accion,
            objetivo,
            direccion_ip
        )

    def _validar_cantidad(self, campos, cantidad_esperada, origen):
        cantidad_recibida = len(campos)

        if cantidad_recibida != cantidad_esperada:
            mensaje = (
                origen
                + " requiere "
                + str(cantidad_esperada)
                + " columnas y se recibieron "
                + str(cantidad_recibida)
                + "."
            )
            raise InvalidRecordError(mensaje)

    def _validar_obligatorios(self, campos, origen):
        indice = 0

        while indice < len(campos):
            if campos[indice].strip() == "":
                mensaje = (
                    "El campo "
                    + str(indice + 1)
                    + " de "
                    + origen
                    + " es obligatorio."
                )
                raise InvalidRecordError(mensaje)

            indice += 1


def limpiar_texto(valor):
    """Elimina espacios exteriores y unifica espacios consecutivos."""
    texto = valor.strip()
    resultado = ""
    espacio_anterior = False
    indice = 0

    while indice < len(texto):
        caracter = texto[indice]

        if caracter.isspace():
            if not espacio_anterior:
                resultado += " "

            espacio_anterior = True
        else:
            resultado += caracter
            espacio_anterior = False

        indice += 1

    return resultado


def normalizar_timestamp(valor):
    """Convierte una fecha admitida al formato ISO 8601 del sistema."""
    texto = valor.strip()

    formatos = (
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%d/%m/%Y %H:%M:%S"
    )

    fecha = None
    indice = 0

    while indice < len(formatos) and fecha is None:
        try:
            fecha = datetime.strptime(texto, formatos[indice])
        except ValueError:
            fecha = None

        indice += 1

    if fecha is None:
        raise InvalidTimestampError("El timestamp es invalido.")

    return fecha.strftime("%Y-%m-%dT%H:%M:%SZ")


def normalizar_servicio(valor):
    """
    Normaliza variantes como api-v1, API_V1 y Api V1 a API_V1.
    """
    servicio = limpiar_texto(valor).upper()
    resultado = ""
    separador_anterior = False
    indice = 0

    while indice < len(servicio):
        caracter = servicio[indice]

        if caracter == " " or caracter == "-" or caracter == "_":
            if not separador_anterior:
                resultado += "_"

            separador_anterior = True
        else:
            resultado += caracter
            separador_anterior = False

        indice += 1

    resultado = resultado.strip("_")

    if resultado == "":
        raise InvalidRecordError("El servicio es obligatorio.")

    return resultado


def normalizar_severidad(valor):
    """Reduce las variantes al conjunto de severidades admitidas."""
    severidad = limpiar_texto(valor).upper()

    if severidad == "INFORMATION":
        severidad = "INFO"
    elif severidad == "WARN":
        severidad = "WARNING"
    elif severidad == "ERR":
        severidad = "ERROR"
    elif severidad == "FATAL":
        severidad = "CRITICAL"

    permitidas = (
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL"
    )

    encontrada = False
    indice = 0

    while indice < len(permitidas) and not encontrada:
        encontrada = severidad == permitidas[indice]
        indice += 1

    if not encontrada:
        raise InvalidRecordError(
            "La severidad no pertenece al conjunto admitido."
        )

    return severidad


def normalizar_metodo_http(valor):
    """Limpia el metodo HTTP y lo convierte a mayusculas."""
    metodo = limpiar_texto(valor).upper()

    if metodo == "":
        raise InvalidRecordError("El metodo HTTP es obligatorio.")

    return metodo


def convertir_entero(valor, nombre_campo):
    """Convierte un campo textual a entero."""
    try:
        numero = int(valor)
    except ValueError:
        mensaje = "El campo " + nombre_campo + " debe ser entero."
        raise InvalidRecordError(mensaje)

    return numero


def convertir_numero(valor, nombre_campo):
    """Convierte un campo textual a numero real finito."""
    try:
        numero = float(valor)
    except ValueError:
        mensaje = "El campo " + nombre_campo + " debe ser numerico."
        raise InvalidRecordError(mensaje)

    if not math.isfinite(numero):
        mensaje = (
            "El campo "
            + nombre_campo
            + " debe ser un numero finito."
        )
        raise InvalidRecordError(mensaje)

    return numero


def validar_codigo_estado(codigo_estado):
    """Valida el rango general de un codigo de estado HTTP."""
    if codigo_estado < 100 or codigo_estado > 599:
        raise InvalidRecordError(
            "El codigo de estado debe estar entre 100 y 599."
        )


def validar_numero_no_negativo(numero, nombre_campo):
    """Rechaza tiempos y latencias negativos."""
    if numero < 0:
        mensaje = (
            "El campo "
            + nombre_campo
            + " no puede ser negativo."
        )
        raise InvalidRecordError(mensaje)
