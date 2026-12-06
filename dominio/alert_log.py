from .log_entry import LogEntry


class AlertLog(LogEntry):
    """Representa una alerta emitida por un sistema de monitorizacion."""

    def __init__(
        self,
        timestamp,
        origen,
        servicio,
        severidad,
        mensaje,
        host
    ):
        super().__init__(timestamp, origen)

        self._servicio = servicio
        self._severidad = severidad
        self._mensaje = mensaje
        self._host = host

    @property
    def servicio(self):
        return self._servicio

    @property
    def severidad(self):
        return self._severidad

    @property
    def mensaje(self):
        return self._mensaje

    @property
    def host(self):
        return self._host

    def nivel(self):
        return self._severidad

    def campos_huella(self):
        return (
            self._servicio,
            self._severidad,
            self._mensaje,
            self._host
        )

    def a_fila(self):
        return (
            self._timestamp,
            self._origen,
            self._servicio,
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            self._severidad,
            self._mensaje,
            self._host,
            "",
            "",
            "",
            ""
        )