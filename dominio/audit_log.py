from .log_entry import LogEntry


class AuditLog(LogEntry):
    """Representa una accion registrada con fines de auditoria."""

    def __init__(
        self,
        timestamp,
        origen,
        usuario,
        accion,
        objetivo,
        direccion_ip
    ):
        super().__init__(timestamp, origen)

        self._usuario = usuario
        self._accion = accion
        self._objetivo = objetivo
        self._direccion_ip = direccion_ip

    @property
    def usuario(self):
        return self._usuario

    @property
    def accion(self):
        return self._accion

    @property
    def objetivo(self):
        return self._objetivo

    @property
    def direccion_ip(self):
        return self._direccion_ip

    def nivel(self):
        return "INFO"

    def campos_huella(self):
        return (
            self._usuario,
            self._accion,
            self._objetivo,
            self._direccion_ip
        )

    def a_fila(self):
        return (
            self._timestamp,
            self._origen,
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            self._usuario,
            self._accion,
            self._objetivo,
            self._direccion_ip
        )