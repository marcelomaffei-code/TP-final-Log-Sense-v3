from errores import DuplicateEntryError, LogSenseError


class Ingestor:
    """Coordina la lectura de un archivo y su ingesta al arbol.

    Procesa el archivo linea por linea: cada registro valido se
    inserta en el BPlusTree y cada problema de la linea se
    contabiliza sin interrumpir el lote.
    """

    def ingestar_archivo(self, ruta, arbol, parser):
        """Lee el archivo y alimenta el arbol.

        Devuelve una tupla (validos, invalidos, duplicados, rechazos)
        donde rechazos es una lista de tuplas (numero_linea, motivo).
        Los errores de acceso al archivo y de codificacion se propagan
        al llamador.
        """
        validos = 0
        invalidos = 0
        duplicados = 0
        rechazos = []
        numero_linea = 0

        archivo = open(ruta, "r", encoding="utf-8")

        try:
            for linea in archivo:
                numero_linea += 1

                try:
                    registro = parser.parse(linea)
                    arbol.insert(registro)
                    validos += 1
                except DuplicateEntryError:
                    duplicados += 1
                except LogSenseError as error:
                    invalidos += 1
                    rechazos.append(
                        (numero_linea, str(error))
                    )
        finally:
            archivo.close()

        return validos, invalidos, duplicados, rechazos
