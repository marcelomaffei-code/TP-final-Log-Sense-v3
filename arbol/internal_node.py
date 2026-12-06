class InternalNode:
    """Representa un nodo interno del Arbol B+ de Log Sense."""

    MAX_CLAVES = 3

    def __init__(self):
        self._claves = []
        self._hijos = []

    @property
    def claves(self):
        """Devuelve una copia de las claves separadoras."""
        return self._claves[:]

    @property
    def hijos(self):
        """Devuelve una copia de las referencias a los hijos."""
        return self._hijos[:]

    def find_child(self, clave):
        """Devuelve el hijo cuyo intervalo contiene la clave."""
        if len(self._hijos) == 0:
            return None

        posicion = self.find_child_index(clave)

        return self._hijos[posicion]

    def find_child_index(self, clave):
        """Devuelve el indice del hijo correspondiente a la clave."""
        posicion = 0

        while (
            posicion < len(self._claves)
            and clave >= self._claves[posicion]
        ):
            posicion += 1

        return posicion

    def insert_separator(self, clave, hijo_derecho):
        """
        Inserta una clave separadora y el nuevo hijo derecho.

        La clave se incorpora manteniendo el orden y el nuevo
        hijo queda inmediatamente a la derecha del separador.
        """
        posicion = self._buscar_posicion_separador(clave)

        self._claves.insert(posicion, clave)
        self._hijos.insert(posicion + 1, hijo_derecho)

    def split(self):
        """
        Divide un nodo interno desbordado.

        La clave media sube al padre y no permanece en ninguno
        de los dos nodos resultantes.

        Devuelve la clave que sube y el nuevo nodo derecho.
        """
        if not self.esta_desbordado():
            return None, None

        posicion_media = len(self._claves) // 2
        clave_que_sube = self._claves[posicion_media]

        nodo_derecho = InternalNode()

        nodo_derecho._claves = self._claves[
            posicion_media + 1:
        ]

        nodo_derecho._hijos = self._hijos[
            posicion_media + 1:
        ]

        self._claves = self._claves[
            :posicion_media
        ]

        self._hijos = self._hijos[
            :posicion_media + 1
        ]

        return clave_que_sube, nodo_derecho

    def esta_desbordado(self):
        """Indica si el nodo supera las tres claves permitidas."""
        return len(self._claves) > self.MAX_CLAVES

    def cantidad_claves(self):
        """Devuelve la cantidad de claves del nodo."""
        return len(self._claves)

    def cantidad_hijos(self):
        """Devuelve la cantidad de hijos del nodo."""
        return len(self._hijos)

    def agregar_primer_hijo(self, hijo):
        """
        Agrega el primer hijo a un nodo interno vacio.

        Devuelve True si se agrego el hijo.
        """
        agregado = False

        if len(self._hijos) == 0:
            self._hijos.append(hijo)
            agregado = True

        return agregado

    def estructura_consistente(self):
        """
        Comprueba la relacion basica entre claves e hijos.

        Un nodo interno utilizado debe tener exactamente
        un hijo mas que claves.
        """
        if len(self._claves) == 0:
            return (
                len(self._hijos) == 0
                or len(self._hijos) == 1
            )

        return len(self._hijos) == len(self._claves) + 1

    def _buscar_posicion_separador(self, clave):
        """
        Localiza la posicion donde debe insertarse
        una clave separadora.
        """
        posicion = 0

        while (
            posicion < len(self._claves)
            and self._claves[posicion] < clave
        ):
            posicion += 1

        return posicion