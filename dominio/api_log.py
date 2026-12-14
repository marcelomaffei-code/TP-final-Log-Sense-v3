from .http_log import HttpLog


class ApiLog(HttpLog):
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
        super().__init__(
            timestamp,
            origen,
            metodo_http,
            endpoint,
            codigo_estado
        )

        self._servicio = servicio
        self._latencia = latencia
        self._trace_id = trace_id
        self._mensaje = mensaje

    @property
    def servicio(self):
        return self._servicio

    @property
    def latencia(self):
        return self._latencia

    @property
    def trace_id(self):
        return self._trace_id

    @property
    def mensaje(self):
        return self._mensaje

    def campos_huella(self):
        return (
            self._servicio,
        ) + self.campos_http() + (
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
