from .log_entry import LogEntry


class BrowserLog(LogEntry):
    """Representa una solicitud realizada desde un navegador."""

    def __init__(
        self,
        timestamp,
        origen,
        navegador,
        metodo_http,
        endpoint,
        codigo_estado,
        tiempo_respuesta,
        session_id
    ):
        super().__init__(timestamp, origen)

        self._navegador = navegador
        self._metodo_http = metodo_http
        self._endpoint = endpoint
        self._codigo_estado = codigo_estado
        self._tiempo_respuesta = tiempo_respuesta
        self._session_id = session_id

    @property
    def navegador(self):
        return self._navegador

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
    def tiempo_respuesta(self):
        return self._tiempo_respuesta

    @property
    def session_id(self):
        return self._session_id

    def nivel(self):
        if 500 <= self._codigo_estado <= 599:
            return "ERROR"

        if 400 <= self._codigo_estado <= 499:
            return "WARNING"

        return "INFO"

    def campos_huella(self):
        return (
            self._navegador,
            self._metodo_http,
            self._endpoint,
            self._codigo_estado,
            self._tiempo_respuesta,
            self._session_id
        )

    def a_fila(self):
        return (
            self._timestamp,
            self._origen,
            "",
            self._navegador,
            self._metodo_http,
            self._endpoint,
            self._codigo_estado,
            self._tiempo_respuesta,
            "",
            self._session_id,
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            ""
        )