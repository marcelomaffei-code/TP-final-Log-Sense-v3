import os
import pickle

from errores import (
    DuplicateEntryError,
    LogSenseError,
    StorageCorruptionError
)
from .internal_node import InternalNode
from .leaf_node import LeafNode


class BPlusTree:
    """Arbol B+ de orden 4 indexado por timestamp."""

    VERSION_ESTADO = "LOG_SENSE_BPLUS_V1"

    def __init__(self):
        self._raiz = LeafNode()
        self._huellas = set()
        self._duplicados = 0

    @property
    def raiz(self):
        """Devuelve la raiz actual del arbol."""
        return self._raiz

    @property
    def duplicados(self):
        """Devuelve la cantidad acumulada de duplicados."""
        return self._duplicados

    @property
    def cantidad_huellas(self):
        """Devuelve la cantidad de eventos unicos almacenados."""
        return len(self._huellas)

    def insert(self, registro):
        """Inserta un registro cuando su huella no existe.
        Devuelve True si el registro fue insertado.
        Lanza DuplicateEntryError si la huella ya esta registrada.
        """
        huella = registro.huella()

        if huella in self._huellas:
            self._duplicados += 1
            raise DuplicateEntryError(
                "El registro ya existe en el arbol."
            )

        clave = registro.clave()
        camino = []
        nodo = self._raiz

        while type(nodo) == InternalNode:
            camino.append(nodo)
            nodo = nodo.find_child(clave)

        if type(nodo) != LeafNode:
            raise LogSenseError(
                "Estado interno invalido del arbol."
            )

        nodo.insert_record(registro)
        self._huellas.add(huella)

        if nodo.esta_desbordada():
            clave_separadora, nodo_derecho = nodo.split()

            self._propagar_division(
                nodo,
                clave_separadora,
                nodo_derecho,
                camino
            )

        return True

    def search(self, timestamp):
        """ Busca los registros asociados a un timestamp.
        Devuelve una lista vacia cuando no existen coincidencias.
        """
        hoja = self._buscar_hoja(timestamp)

        if hoja is None:
            return []

        return hoja.find_exact(timestamp)

    def range_search(self, desde, hasta):
        """Devuelve los registros del intervalo inclusivo.
        La interfaz debe validar el intervalo antes de llamar
        a este metodo. La comprobacion se repite por seguridad.
        """
        resultado = []

        if desde > hasta:
            return resultado

        hoja = self._buscar_hoja(desde)

        while hoja is not None:
            registros_locales = hoja.find_range(desde, hasta)
            indice = 0

            while indice < len(registros_locales):
                resultado.append(registros_locales[indice])
                indice += 1

            siguiente = hoja.siguiente

            if siguiente is None:
                hoja = None
            else:
                primera_siguiente = siguiente.primera_clave()

                if (
                    primera_siguiente is None
                    or primera_siguiente > hasta
                ):
                    hoja = None
                else:
                    hoja = siguiente

        return resultado

    def altura(self):
        """ Devuelve la cantidad de niveles del arbol.
        Un arbol cuya raiz es una hoja tiene altura uno.
        """
        altura_actual = 1
        nodo = self._raiz

        while (
            type(nodo) == InternalNode
            and nodo.cantidad_hijos() > 0
        ):
            hijos = nodo.hijos
            nodo = hijos[0]
            altura_actual += 1

        return altura_actual

    def esta_vacio(self):
        """Indica si el arbol no contiene registros."""
        if type(self._raiz) != LeafNode:
            return False

        return self._raiz.cantidad_claves() == 0

    def validar_estructura(self):
        """ Verifica las invariantes principales del Arbol B+.
        Comprueba claves, ocupaciones, separadores, profundidad,
        enlaces entre hojas, ciclos y huellas.
        """
        hojas = []
        visitados = set()

        resultado = self._validar_nodo(
            self._raiz,
            True,
            0,
            hojas,
            visitados
        )

        valido = resultado[0]

        if valido:
            valido = self._validar_cadena_hojas(hojas)

        if valido:
            valido = self._validar_huellas(hojas)

        return valido

    def save(self, ruta):
        """ Guarda el snapshot completo en un archivo temporal.
        Devuelve:
            (True, None) si finaliza correctamente.
            (False, motivo) si ocurre un error.
        """
        ruta_temporal = ruta + ".tmp"

        estado = (
            self.VERSION_ESTADO,
            self._raiz,
            self._huellas,
            self._duplicados
        )

        try:
            archivo = open(ruta_temporal, "wb")

            try:
                pickle.dump(
                    estado,
                    archivo,
                    protocol=pickle.HIGHEST_PROTOCOL
                )

                archivo.flush()
                os.fsync(archivo.fileno())
            finally:
                archivo.close()

            os.replace(ruta_temporal, ruta)

            return True, None

        except (OSError, pickle.PickleError) as error:
            self._eliminar_temporal(ruta_temporal)

            return False, str(error)

    def load(self, ruta):
        """ Recupera y valida un snapshot antes de aplicarlo.
        Si el archivo no existe, inicializa un arbol vacio.
        Un estado invalido no sustituye al estado vigente.
        Devuelve True si la recuperacion es correcta.
        Lanza StorageCorruptionError si el snapshot es invalido.
        """
        if not os.path.exists(ruta):
            self._reiniciar()
            return True

        try:
            archivo = open(ruta, "rb")

            try:
                estado = pickle.load(archivo)
            finally:
                archivo.close()

            valido, motivo = self._validar_estado_cargado(estado)

            if not valido:
                raise StorageCorruptionError(motivo)

            candidato = BPlusTree()
            candidato._raiz = estado[1]
            candidato._huellas = estado[2]
            candidato._duplicados = estado[3]

            if not candidato.validar_estructura():
                raise StorageCorruptionError(
                    "El estado recuperado no respeta "
                    "las invariantes del arbol."
                )

            self._raiz = candidato._raiz
            self._huellas = candidato._huellas
            self._duplicados = candidato._duplicados

            return True

        except (
            OSError,
            EOFError,
            pickle.PickleError,
            AttributeError,
            ImportError,
            IndexError,
            TypeError,
            ValueError
        ) as error:
            raise StorageCorruptionError(str(error))

    def _reiniciar(self):
        """Restablece el arbol a su estado inicial vacio."""
        self._raiz = LeafNode()
        self._huellas = set()
        self._duplicados = 0

    def _buscar_hoja(self, clave):
        """Desciende desde la raiz hasta la hoja correspondiente."""
        nodo = self._raiz

        while type(nodo) == InternalNode:
            nodo = nodo.find_child(clave)

            if nodo is None:
                return None

        if type(nodo) != LeafNode:
            return None

        return nodo

    def _propagar_division(
        self,
        nodo_izquierdo,
        clave_separadora,
        nodo_derecho,
        camino
    ):
        """ Propaga una division hacia los niveles superiores.
        Si no quedan padres en el camino, crea una nueva raiz.
        """
        propagando = True

        while propagando:
            if len(camino) == 0:
                nueva_raiz = InternalNode()
                nueva_raiz.agregar_primer_hijo(nodo_izquierdo)

                nueva_raiz.insert_separator(
                    clave_separadora,
                    nodo_derecho
                )

                self._raiz = nueva_raiz
                propagando = False
            else:
                padre = camino.pop()

                padre.insert_separator(
                    clave_separadora,
                    nodo_derecho
                )

                if padre.esta_desbordado():
                    nodo_izquierdo = padre

                    resultado = padre.split()
                    clave_separadora = resultado[0]
                    nodo_derecho = resultado[1]
                else:
                    propagando = False

    def _validar_nodo(
        self,
        nodo,
        es_raiz,
        profundidad,
        hojas,
        visitados
    ):
        """ Valida recursivamente un nodo.
        Devuelve una tupla con:
        valido, minimo, maximo y profundidad de las hojas.
        """
        identificador = id(nodo)

        if identificador in visitados:
            return False, None, None, -1

        visitados.add(identificador)

        if type(nodo) == LeafNode:
            return self._validar_hoja(
                nodo,
                es_raiz,
                profundidad,
                hojas
            )

        if type(nodo) == InternalNode:
            return self._validar_interno(
                nodo,
                es_raiz,
                profundidad,
                hojas,
                visitados
            )

        return False, None, None, -1

    def _validar_hoja(
        self,
        hoja,
        es_raiz,
        profundidad,
        hojas
    ):
        """Valida las invariantes locales de una hoja."""
        claves = hoja.claves
        colecciones = hoja.registros

        if len(claves) != len(colecciones):
            return False, None, None, -1

        if len(claves) > LeafNode.MAX_CLAVES:
            return False, None, None, -1

        if not es_raiz and len(claves) < 2:
            return False, None, None, -1

        if not self._claves_ordenadas(claves):
            return False, None, None, -1

        indice_clave = 0
        valido = True

        while indice_clave < len(claves) and valido:
            valido = self._validar_coleccion(
                colecciones[indice_clave],
                claves[indice_clave]
            )
            indice_clave += 1

        if not valido:
            return False, None, None, -1

        hojas.append(hoja)

        if len(claves) == 0:
            return True, None, None, profundidad

        return (
            True,
            claves[0],
            claves[len(claves) - 1],
            profundidad
        )

    def _validar_coleccion(self, coleccion, clave):
        """Comprueba que una coleccion de registros sea valida."""
        if type(coleccion) != list:
            return False

        if len(coleccion) == 0:
            return False

        indice_registro = 0

        while indice_registro < len(coleccion):
            registro = coleccion[indice_registro]

            try:
                clave_registro = registro.clave()
            except (AttributeError, TypeError):
                return False

            if clave_registro != clave:
                return False

            indice_registro += 1

        return True

    def _validar_interno(
        self,
        nodo,
        es_raiz,
        profundidad,
        hojas,
        visitados
    ):
        """Valida un nodo interno y todos sus descendientes."""
        claves = nodo.claves
        hijos = nodo.hijos

        if len(claves) > InternalNode.MAX_CLAVES:
            return False, None, None, -1

        if len(hijos) != len(claves) + 1:
            return False, None, None, -1

        if es_raiz:
            if len(claves) < 1 or len(hijos) < 2:
                return False, None, None, -1
        elif len(hijos) < 2:
            return False, None, None, -1

        if not self._claves_ordenadas(claves):
            return False, None, None, -1

        resultado = self._validar_hijos(
            nodo,
            profundidad,
            hojas,
            visitados
        )

        valido = resultado[0]
        minimos = resultado[1]
        maximos = resultado[2]
        profundidad_hojas = resultado[3]

        if valido:
            valido = self._validar_separadores(
                claves,
                minimos,
                maximos
            )

        if not valido:
            return False, None, None, -1

        return (
            True,
            minimos[0],
            maximos[len(maximos) - 1],
            profundidad_hojas
        )

    def _validar_hijos(
        self,
        nodo,
        profundidad,
        hojas,
        visitados
    ):
        """Valida los hijos de un nodo interno de forma recursiva."""
        hijos = nodo.hijos
        minimos = []
        maximos = []
        profundidad_hojas = None
        indice_hijo = 0
        valido = True

        while indice_hijo < len(hijos) and valido:
            resultado = self._validar_nodo(
                hijos[indice_hijo],
                False,
                profundidad + 1,
                hojas,
                visitados
            )

            if (
                not resultado[0]
                or resultado[1] is None
                or resultado[2] is None
            ):
                valido = False
            else:
                minimos.append(resultado[1])
                maximos.append(resultado[2])

                if profundidad_hojas is None:
                    profundidad_hojas = resultado[3]
                elif profundidad_hojas != resultado[3]:
                    valido = False

            indice_hijo += 1

        return valido, minimos, maximos, profundidad_hojas

    def _validar_separadores(self, claves, minimos, maximos):
        """Comprueba que cada separador divida correctamente."""
        indice_clave = 0

        while indice_clave < len(claves):
            separador = claves[indice_clave]
            maximo_izquierdo = maximos[indice_clave]
            minimo_derecho = minimos[indice_clave + 1]

            if maximo_izquierdo >= separador:
                return False

            if minimo_derecho != separador:
                return False

            indice_clave += 1

        return True

    def _validar_cadena_hojas(self, hojas):
        """Comprueba el orden y los enlaces next de las hojas."""
        if len(hojas) == 0:
            return False

        indice = 0
        valido = True

        while indice < len(hojas) - 1 and valido:
            hoja_actual = hojas[indice]
            hoja_siguiente = hojas[indice + 1]

            if hoja_actual.siguiente is not hoja_siguiente:
                valido = False
            else:
                ultima_actual = hoja_actual.ultima_clave()
                primera_siguiente = hoja_siguiente.primera_clave()

                if ultima_actual is None:
                    valido = False
                elif primera_siguiente is None:
                    valido = False
                elif ultima_actual >= primera_siguiente:
                    valido = False

            indice += 1

        if valido:
            ultima_hoja = hojas[len(hojas) - 1]

            if ultima_hoja.siguiente is not None:
                valido = False

        return valido

    def _validar_huellas(self, hojas):
        """ Comprueba que las huellas coincidan con los registros.
        Tambien detecta dos registros con la misma huella.
        """
        huellas_encontradas = set()
        indice_hoja = 0
        valido = True

        while indice_hoja < len(hojas) and valido:
            colecciones = hojas[indice_hoja].registros
            indice_coleccion = 0

            while (
                indice_coleccion < len(colecciones)
                and valido
            ):
                valido = self._validar_coleccion_huellas(
                    colecciones[indice_coleccion],
                    huellas_encontradas
                )
                indice_coleccion += 1

            indice_hoja += 1

        if valido and huellas_encontradas != self._huellas:
            valido = False

        if valido and self._duplicados < 0:
            valido = False

        return valido

    def _validar_coleccion_huellas(
        self,
        coleccion,
        huellas_encontradas
    ):
        """Registra las huellas de una coleccion sin duplicados."""
        indice_registro = 0

        while indice_registro < len(coleccion):
            registro = coleccion[indice_registro]

            try:
                huella = registro.huella()
            except (AttributeError, TypeError):
                return False

            if huella in huellas_encontradas:
                return False

            huellas_encontradas.add(huella)
            indice_registro += 1

        return True

    def _validar_estado_cargado(self, estado):
        """Valida el formato exterior del snapshot."""
        if type(estado) != tuple:
            return False, "El estado persistido debe ser una tupla."

        if len(estado) != 4:
            return False, "El estado persistido esta incompleto."

        if estado[0] != self.VERSION_ESTADO:
            return False, "La version del estado es incompatible."

        raiz = estado[1]

        if type(raiz) != LeafNode and type(raiz) != InternalNode:
            return False, "La raiz recuperada es invalida."

        if type(estado[2]) != set:
            return False, "El conjunto de huellas es invalido."

        if type(estado[3]) != int:
            return False, "El contador de duplicados es invalido."

        if estado[3] < 0:
            return False, "El contador de duplicados es invalido."

        return True, None

    def _claves_ordenadas(self, claves):
        """Comprueba que las claves sean estrictamente crecientes."""
        indice = 1
        ordenadas = True

        while indice < len(claves) and ordenadas:
            if claves[indice - 1] >= claves[indice]:
                ordenadas = False

            indice += 1

        return ordenadas

    def _eliminar_temporal(self, ruta_temporal):
        """Elimina un archivo temporal residual si existe."""
        if os.path.exists(ruta_temporal):
            try:
                os.remove(ruta_temporal)
            except OSError:
                return False

        return True

    def contar_nodos(self):
        """
        Devuelve la cantidad total de nodos del arbol
        (internos + hojas).
        """
        def contar(nodo):
            if type(nodo) == LeafNode:
                return 1

            total = 1
            hijos = nodo.hijos
            indice = 0

            while indice < len(hijos):
                total += contar(hijos[indice])
                indice += 1

            return total

        return contar(self._raiz)

    def contar_hojas(self):
        """Devuelve la cantidad de hojas del arbol."""
        def contar(nodo):
            if type(nodo) == LeafNode:
                return 1

            total = 0
            hijos = nodo.hijos
            indice = 0

            while indice < len(hijos):
                total += contar(hijos[indice])
                indice += 1

            return total

        return contar(self._raiz)