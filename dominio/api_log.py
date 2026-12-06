from .log_entry import LogEntry


class ApiLog(LogEntry):
    """Representa una invocacion realizada a un servicio mediante una API."""

    def __init__(
        self,
        timestamp,
        origen,
        servicio,
        metodo_http,
        endpoint,
        codigo_estado,
        latencia,
        trace_id,
        mensaje
    ):
        super().__init__(timestamp, origen)

        self._servicio = servicio
        self._metodo_http = metodo_http
        self._endpoint = endpoint
        self._codigo_estado = codigo_estado
        self._latencia = latencia
        self._trace_id = trace_id
        self._mensaje = mensaje

    @property
    def servicio(self):
        return self._servicio

    @property
    def metodo_http(self):
        return self._metodo_http

    @property
    def endpoint(self):
        return self._endpoint

    @property
    def codigo_estado(self):
        return self._codigo_estado

    @property
    def latencia(self):
        return self._latencia

    @property
    def trace_id(self):
        return self._trace_id

    @property
    def mensaje(self):
        return self._mensaje

    def nivel(self):
        if 500 <= self._codigo_estado <= 599:
            return "ERROR"

        if 400 <= self._codigo_estado <= 499:
            return "WARNING"

        return "INFO"

    def campos_huella(self):
        return (
            self._servicio,
            self._metodo_http,
            self._endpoint,
            self._codigo_estado,
            self._latencia,
            self._trace_id,
            self._mensaje
        )

    def a_fila(self):
        return (
            self._timestamp,
            self._origen,
            self._servicio,
            "",
            self._metodo_http,
            self._endpoint,
            self._codigo_estado,
            "",
            self._latencia,
            "",
            self._trace_id,
            "",
            self._mensaje,
            "",
            "",
            "",
            "",
            ""
        )