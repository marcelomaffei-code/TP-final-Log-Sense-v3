from .log_entry import LogEntry


class HttpLog(LogEntry):
    """Base comun para registros originados en llamadas HTTP."""

    def __init__(
        self,
        timestamp,
        origen,
        metodo_http,
        endpoint,
        codigo_estado
    ):
        super().__init__(timestamp, origen)

        self._metodo_http = metodo_http
        self._endpoint = endpoint
        self._codigo_estado = codigo_estado

    @property
    def metodo_http(self):
        return self._metodo_http

    @property
    def endpoint(self):
        return self._endpoint

    @property
    def codigo_estado(self):
        return self._codigo_estado

    def nivel(self):
        if 500 <= self._codigo_estado <= 599:
            return "ERROR"

        if 400 <= self._codigo_estado <= 499:
            return "WARNING"

        return "INFO"

    def campos_http(self):
        """Campos HTTP compartidos por la huella y la fila CSV."""
        return (
            self._metodo_http,
            self._endpoint,
            self._codigo_estado
        )
