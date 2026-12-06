from abc import ABC, abstractmethod
import hashlib

COLUMNAS_CSV = (
    "timestamp",
    "origen",
    "servicio",
    "navegador",
    "metodo_http",
    "endpoint",
    "codigo_estado",
    "tiempo_respuesta",
    "latencia",
    "session_id",
    "trace_id",
    "severidad",
    "mensaje",
    "host",
    "usuario",
    "accion",
    "objetivo",
    "direccion_ip"
)

class LogEntry(ABC):
    """Representa el comportamiento comun de un registro de Log Sense."""

    def __init__(self, timestamp, origen):
        self._timestamp = timestamp
        self._origen = origen

    @property
    def timestamp(self):
        return self._timestamp

    @property
    def origen(self):
        return self._origen

    def clave(self):
        """Devuelve la clave temporal utilizada por el Arbol B+."""
        return self._timestamp

    def huella(self):
        """Devuelve una huella estable construida con campos normalizados."""
        datos = self._timestamp + "|" + self._origen
        campos = self.campos_huella()

        indice = 0

        while indice < len(campos):
            datos += "|" + str(campos[indice])
            indice += 1

        return hashlib.sha256(datos.encode("utf-8")).hexdigest()

    def es_error(self):
        """Indica si el nivel del registro representa una falla."""
        nivel_actual = self.nivel()

        return nivel_actual == "ERROR" or nivel_actual == "CRITICAL"

    @abstractmethod
    def campos_huella(self):
        """Devuelve los campos especificos utilizados para calcular la huella."""

    @abstractmethod
    def nivel(self):
        """Devuelve INFO, WARNING, ERROR o CRITICAL."""

    @abstractmethod
    def a_fila(self):
        """Devuelve el registro respetando el esquema comun del CSV."""