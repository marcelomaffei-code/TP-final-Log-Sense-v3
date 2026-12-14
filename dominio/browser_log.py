from .http_log import HttpLog


class BrowserLog(HttpLog):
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
        super().__init__(
            timestamp,
            origen,
            metodo_http,
            endpoint,
            codigo_estado
        )

        self._navegador = navegador
        self._tiempo_respuesta = tiempo_respuesta
        self._session_id = session_id

    @property
    def navegador(self):
        return self._navegador

    @property
    def tiempo_respuesta(self):
        return self._tiempo_respuesta

    @property
    def session_id(self):
        return self._session_id

    def campos_huella(self):
        return (
            self._navegador,
        ) + self.campos_http() + (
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
