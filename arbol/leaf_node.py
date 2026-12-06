class LeafNode:
    """Representa una hoja del Arbol B+ de Log Sense."""

    MAX_CLAVES = 3

    def __init__(self):
        self._claves = []
        self._registros = []
        self._siguiente = None

    @property
    def claves(self):
        """Devuelve una copia de las claves almacenadas en la hoja."""
        return self._claves[:]

    @property
    def registros(self):
        """Devuelve una copia de las colecciones almacenadas."""
        copia = []
        indice = 0

        while indice < len(self._registros):
            copia.append(self._registros[indice][:])
            indice += 1

        return copia

    @property
    def siguiente(self):
        """Devuelve la siguiente hoja de la cadena."""
        return self._siguiente

    def insert_record(self, registro):
        """
        Inserta un registro manteniendo las claves ordenadas.

        Si la clave ya existe, agrega el registro a la coleccion
        correspondiente.
        """
        clave = registro.clave()
        posicion = self._buscar_posicion(clave)

        if (
            posicion < len(self._claves)
            and self._claves[posicion] == clave
        ):
            self._registros[posicion].append(registro)
        else:
            self._claves.insert(posicion, clave)
            self._registros.insert(posicion, [registro])

    def find_exact(self, clave):
        """
        Devuelve los registros asociados a la clave.

        Si la clave no existe, devuelve una lista vacia.
        """
        posicion = self._buscar_posicion(clave)

        if (
            posicion < len(self._claves)
            and self._claves[posicion] == clave
        ):
            return self._registros[posicion][:]

        return []

    def find_range(self, desde, hasta):
        """
        Devuelve los registros de esta hoja comprendidos
        en el intervalo inclusivo [desde, hasta].
        """
        resultado = []
        posicion = self._buscar_posicion(desde)

        while (
            posicion < len(self._claves)
            and self._claves[posicion] <= hasta
        ):
            coleccion = self._registros[posicion]
            indice_registro = 0

            while indice_registro < len(coleccion):
                resultado.append(coleccion[indice_registro])
                indice_registro += 1

            posicion += 1

        return resultado

    def split(self):
        """
        Divide una hoja desbordada.

        La hoja actual conserva la mitad izquierda.
        La nueva hoja conserva la mitad derecha.

        Devuelve la primera clave de la nueva hoja y
        la referencia a esa hoja.
        """
        if not self.esta_desbordada():
            return None, None

        posicion_corte = len(self._claves) // 2

        hoja_derecha = LeafNode()

        hoja_derecha._claves = self._claves[posicion_corte:]
        hoja_derecha._registros = self._registros[posicion_corte:]

        self._claves = self._claves[:posicion_corte]
        self._registros = self._registros[:posicion_corte]

        hoja_derecha._siguiente = self._siguiente
        self._siguiente = hoja_derecha

        clave_separadora = hoja_derecha._claves[0]

        return clave_separadora, hoja_derecha

    def esta_desbordada(self):
        """Indica si la hoja supera la capacidad permitida."""
        return len(self._claves) > self.MAX_CLAVES

    def primera_clave(self):
        """Devuelve la primera clave de la hoja o None si esta vacia."""
        if len(self._claves) == 0:
            return None

        return self._claves[0]

    def ultima_clave(self):
        """Devuelve la ultima clave de la hoja o None si esta vacia."""
        if len(self._claves) == 0:
            return None

        return self._claves[len(self._claves) - 1]

    def cantidad_claves(self):
        """Devuelve la cantidad de claves almacenadas."""
        return len(self._claves)

    def _buscar_posicion(self, clave):
        """
        Localiza la posicion donde esta o deberia insertarse una clave.

        La busqueda se implementa manualmente para mantener las
        restricciones del trabajo practico.
        """
        posicion = 0

        while (
            posicion < len(self._claves)
            and self._claves[posicion] < clave
        ):
            posicion += 1

        return posicion