class LogSenseError(Exception):
    """Error base del sistema Log Sense."""


class UnknownLogFormatError(LogSenseError):
    """La linea no corresponde a ningun formato admitido."""


class InvalidTimestampError(LogSenseError):
    """El timestamp no puede convertirse al formato esperado."""


class InvalidRecordError(LogSenseError):
    """El registro no cumple las validaciones de su formato."""


class DuplicateEntryError(LogSenseError):
    """Se intenta insertar un registro cuya huella ya existe."""


class StorageCorruptionError(LogSenseError):
    """El snapshot persistido no puede recuperarse o es invalido."""


class RangeNotFoundError(LogSenseError):
    """Reservada para busquedas sin resultados.

    Contrato actual: una consulta valida sin coincidencias devuelve
    una coleccion vacia, no se considera un error.
    """
