import os
import sys
import tempfile
import unittest
import pickle
from unittest.mock import patch
import contextlib
import csv
import io

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arbol.bplus_tree import BPlusTree
from arbol.internal_node import InternalNode
from arbol.leaf_node import LeafNode
from dominio.log_entry import COLUMNAS_CSV, LogEntry
from dominio.browser_log import BrowserLog
from dominio.api_log import ApiLog
from dominio.http_log import HttpLog
from dominio.alert_log import AlertLog
from dominio.audit_log import AuditLog
from parser.log_parser import LogParser
from errores import (
    DuplicateEntryError,
    InvalidRecordError,
    InvalidTimestampError,
    LogSenseError,
    RangeNotFoundError,
    StorageCorruptionError,
    UnknownLogFormatError
)

TS = "2026-01-10T08:00:00Z"

def browser(ts=TS, **kw):
    args = dict(timestamp=ts, origen="Browser", navegador="Chrome",
                metodo_http="GET", endpoint="/home", codigo_estado=200,
                tiempo_respuesta=120.0, session_id="s1")
    args.update(kw)
    return BrowserLog(**args)
  
def api(ts=TS, **kw):
    args = dict(timestamp=ts, origen="API", servicio="API_V1",
                metodo_http="GET", endpoint="/users", codigo_estado=200,
                latencia=55.0, trace_id="t1", mensaje="ok")
    args.update(kw)
    return ApiLog(**args)
 
def alert(ts=TS, **kw):
    args = dict(timestamp=ts, origen="Alert", servicio="PAGOS",
                severidad="INFO", mensaje="ok", host="h1")
    args.update(kw)
    return AlertLog(**args)
 
def audit(ts=TS, **kw):
    args = dict(timestamp=ts, origen="Audit", usuario="u1",
                accion="LOGIN", objetivo="app", direccion_ip="10.0.0.1")
    args.update(kw)
    return AuditLog(**args)

def timestamps(n, base="2026-01-10T08:00:00Z"):
    from datetime import datetime, timedelta
    t0 = datetime.strptime(base, "%Y-%m-%dT%H:%M:%SZ")
    return [(t0 + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for i in range(n)]

class TestModelo(unittest.TestCase):
    def test_logentry_abstracta(self):
        with self.assertRaises(TypeError):
            LogEntry(TS, "X")

    def test_nivel_por_status(self):
        self.assertEqual(browser(codigo_estado=200).nivel(), "INFO")
        self.assertEqual(browser(codigo_estado=404).nivel(), "WARNING")
        self.assertEqual(browser(codigo_estado=503).nivel(), "ERROR")
        self.assertEqual(api(codigo_estado=500).nivel(), "ERROR")
        self.assertEqual(alert(severidad="CRITICAL").nivel(), "CRITICAL")
        self.assertEqual(audit().nivel(), "INFO")
        self.assertFalse(audit().es_error())
        self.assertTrue(alert(severidad="ERROR").es_error())

    def test_huellas(self):
        self.assertNotEqual(browser().huella(), api().huella())
        self.assertNotEqual(browser(session_id="a").huella(),
                            browser(session_id="b").huella())
        self.assertEqual(browser(codigo_estado=200).huella(),
                         browser(codigo_estado=200).huella())

    def test_a_fila_18_columnas(self):
        for reg in (browser(), api(), alert(), audit()):
            fila = reg.a_fila()
            self.assertEqual(len(fila), len(COLUMNAS_CSV))

    def test_browser_y_api_son_httplog(self):
        self.assertIsInstance(browser(), HttpLog)
        self.assertIsInstance(api(), HttpLog)
        self.assertIsInstance(browser(), LogEntry)
        self.assertIsInstance(api(), LogEntry)

    def test_nivel_httplog_compartido(self):
        for codigo, esperado in ((200, "INFO"), (404, "WARNING"),
                                 (500, "ERROR"), (503, "ERROR")):
            self.assertEqual(browser(codigo_estado=codigo).nivel(), esperado)
            self.assertEqual(api(codigo_estado=codigo).nivel(), esperado)

class TestParser(unittest.TestCase):
    def setUp(self):
        self.p = LogParser()

    def test_cuatro_formatos(self):
        self.assertIsInstance(
            self.p.parse("BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1"),
            BrowserLog)
        self.assertIsInstance(
            self.p.parse("API,2026-01-10T08:00:00Z,api-v1,GET,/u,200,5,t1,ok"),
            ApiLog)
        self.assertIsInstance(
            self.p.parse("ALERT,2026-01-10 08:00:00,pagos,critical,caido,h1"),
            AlertLog)
        self.assertIsInstance(
            self.p.parse("AUDIT,2026-01-10T08:00:00Z,u,LOGIN,app,10.0.0.1"),
            AuditLog)

    def test_normalizaciones(self):
        r = self.p.parse("API,2026-01-10 08:00:00,Api V1,get,/u,200,5,t1,ok")
        self.assertEqual(r.servicio, "API_V1")
        self.assertEqual(r.metodo_http, "GET")
        self.assertEqual(r.timestamp, "2026-01-10T08:00:00Z")
        for variante in ("api-v1", "API_V1", "Api V1"):
            self.assertEqual(
                self.p.parse(
                    f"API,2026-01-10T08:00:00Z,{variante},GET,/u,200,5,t,m"
                ).servicio, "API_V1")

    def test_severidades(self):
        for entrada, esperado in (("info", "INFO"), ("warn", "WARNING"),
                                  ("error", "ERROR"), ("fatal", "CRITICAL"),
                                  ("INFORMATION", "INFO")):
            r = self.p.parse(
                f"ALERT,2026-01-10T08:00:00Z,pagos,{entrada},msg,h1")
            self.assertEqual(r.severidad, esperado)

    def test_linea_invalida_lanza_excepcion(self):
        with self.assertRaises(UnknownLogFormatError):
            self.p.parse("CUALQUIERA,a,b,c")

        with self.assertRaises(InvalidTimestampError):
            self.p.parse("BROWSER,no-fecha,Chrome,GET,/h,200,10,s1")

        with self.assertRaises(InvalidRecordError):
            self.p.parse("AUDIT,2026-01-10T08:00:00Z,u,,app,10.0.0.1")

        with self.assertRaises(InvalidRecordError):
            self.p.parse("BROWSER,2026-01-10T08:00:00,Chrome,GET,/h,99,10,s1")

    def test_cantidad_columnas(self):
        with self.assertRaises(InvalidRecordError):
            self.p.parse("BROWSER,2026-01-10T08:00:00Z,Chrome,GET,/h,200,10")

class TestLeafNode(unittest.TestCase):
    def setUp(self):
        self.hoja = LeafNode()

    def test_insert_misma_clave_agrupa(self):
        self.hoja.insert_record(browser(session_id="a"))
        self.hoja.insert_record(browser(session_id="b"))
        self.assertEqual(len(self.hoja.claves), 1)

    def test_insert_ordena(self):
        ts = timestamps(4)
        for t in reversed(ts):
            self.hoja.insert_record(api(ts=t, trace_id=t))
        self.assertEqual(self.hoja.claves, sorted(self.hoja.claves))

    def test_find_exact_y_range(self):
        ts = timestamps(5)
        for i, t in enumerate(ts):
            self.hoja.insert_record(api(ts=t, trace_id=f"t{i}"))
        self.assertEqual(len(self.hoja.find_exact(ts[2])), 1)
        self.assertEqual(self.hoja.find_exact("1999-01-01T00:00:00Z"), [])
        self.assertEqual(len(self.hoja.find_range(ts[1], ts[3])), 3)
        self.assertEqual(self.hoja.find_range(ts[4], ts[0]), [])

    def test_split(self):
        sep, der = self.hoja.split()
        self.assertIsNone(sep)
        self.assertIsNone(der)

        ts = timestamps(4)
        for i, t in enumerate(ts):
            self.hoja.insert_record(api(ts=t, trace_id=f"x{i}"))
        self.assertTrue(self.hoja.esta_desbordada())

        sep, der = self.hoja.split()
        self.assertEqual(sep, ts[2])
        self.assertIs(der, self.hoja.siguiente)
        self.assertEqual(len(self.hoja.claves), 2)
        self.assertEqual(len(der.claves), 2)
        self.assertEqual(der.primera_clave(), ts[2])
        self.assertEqual(len(der.find_exact(ts[2])), 1)
        self.assertEqual(len(der.find_exact(ts[3])), 1)


class TestInternalNode(unittest.TestCase):
    def test_find_child(self):
        hijos = [LeafNode() for _ in range(3)]
        nodo = InternalNode()
        nodo._claves = ["2026-01-02T00:00:00Z", "2026-01-03T00:00:00Z"]
        nodo._hijos = hijos
        self.assertIs(nodo.find_child("2026-01-01T00:00:00Z"), hijos[0])
        self.assertIs(nodo.find_child("2026-01-02T00:00:00Z"), hijos[1])
        self.assertIs(nodo.find_child("2026-01-04T00:00:00Z"), hijos[2])

    def test_insert_separator(self):
        h0, h1, h2 = LeafNode(), LeafNode(), LeafNode()
        nodo = InternalNode()
        nodo._claves = ["m"]
        nodo._hijos = [h0, h1]
        nodo.insert_separator("z", h2)
        self.assertEqual(nodo.claves, ["m", "z"])
        self.assertEqual(nodo.hijos, [h0, h1, h2])

    def test_split_clave_media_sube(self):
        hijos = [LeafNode() for _ in range(5)]
        nodo = InternalNode()
        nodo._claves = ["k1", "k2", "k3", "k4"]
        nodo._hijos = hijos
        media, der = nodo.split()
        self.assertEqual(media, "k3")
        self.assertEqual(nodo.claves, ["k1", "k2"])
        self.assertEqual(nodo.hijos, hijos[:3])
        self.assertEqual(der.claves, ["k4"])
        self.assertEqual(der.hijos, hijos[3:])

class TestBPlusTree(unittest.TestCase):
    def setUp(self):
        self.tree = BPlusTree()

    def test_insert_search_duplicados(self):
        self.assertTrue(self.tree.insert(browser()))
        with self.assertRaises(DuplicateEntryError):
            self.tree.insert(browser())
        self.assertEqual(self.tree.duplicados, 1)
        self.assertEqual(len(self.tree.search(TS)), 1)
        self.assertEqual(self.tree.search("1999-01-01T00:00:00Z"), [])
        # mismo timestamp, distinto contenido
        self.assertTrue(self.tree.insert(browser(session_id="otro")))
        self.assertEqual(len(self.tree.search(TS)), 2)

    def test_division_hoja(self):
        ts = timestamps(4)
        for t in ts:
            self.tree.insert(browser(ts=t, session_id=t))
        self.assertIsInstance(self.tree.raiz, InternalNode)
        hoja = self.tree._buscar_hoja(ts[0])
        self.assertEqual(len(hoja.claves), 2)
        self.assertEqual(hoja.siguiente.claves[0], ts[2])

    def test_arbol_grande_y_rango(self):
        ts = timestamps(60)
        for i, t in enumerate(ts):
            self.tree.insert(api(ts=t, trace_id=f"t{i}"))
        self.assertTrue(self.tree.validar_estructura())
        self.assertEqual(len(self.tree.range_search(ts[0], ts[-1])), 60)
        res = self.tree.range_search(ts[10], ts[20])
        self.assertEqual(len(res), 11)
        claves = [r.clave() for r in res]
        self.assertEqual(claves, sorted(claves))
        self.assertEqual(self.tree.range_search(ts[5], ts[4]), [])
        self.assertGreater(self.tree.altura(), 1)

    def test_esta_vacio(self):
        self.assertTrue(self.tree.esta_vacio())
        self.tree.insert(browser())
        self.assertFalse(self.tree.esta_vacio())

class TestPersistencia(unittest.TestCase):
    def setUp(self):
        fd, self.tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.remove(self.tmp)

    def tearDown(self):
        for suf in ("", ".tmp"):
            try:
                os.remove(self.tmp + suf)
            except OSError:
                pass

    def test_save_load_roundtrip(self):
        tree = BPlusTree()
        ts = timestamps(30)
        for i, t in enumerate(ts):
            tree.insert(api(ts=t, trace_id=f"t{i}"))
        tree.insert(browser(ts="2026-01-10T09:00:00Z"))
        tree.insert(alert(ts="2026-01-10T09:30:00Z", severidad="ERROR"))
        tree.insert(audit(ts="2026-01-10T10:00:00Z"))
        self.assertTrue(tree.validar_estructura())
        ok, motivo = tree.save(self.tmp)
        self.assertTrue(ok, motivo)

        nuevo = BPlusTree()
        self.assertTrue(nuevo.load(self.tmp))
        self.assertTrue(nuevo.validar_estructura())
        self.assertEqual(nuevo.duplicados, tree.duplicados)
        self.assertEqual(len(nuevo.range_search(ts[0], ts[-1])), 30)
        # el duplicado se sigue detectando tras recuperar
        with self.assertRaises(DuplicateEntryError):
            nuevo.insert(api(ts=ts[0], trace_id="t0"))

    def test_archivo_inexistente(self):
        tree = BPlusTree()
        self.assertTrue(
            tree.load(os.path.join(tempfile.gettempdir(), "no_existe_x.db")))
        self.assertTrue(tree.esta_vacio())

    def test_archivo_corrupto_no_pisa_estado(self):
        tree = BPlusTree()
        tree.insert(browser())
        with open(self.tmp, "wb") as f:
            f.write(b"basura")
        with self.assertRaises(StorageCorruptionError):
            tree.load(self.tmp)
        # el estado vigente no fue reemplazado
        self.assertEqual(len(tree.search(TS)), 1)

    def test_guardado_fallido_conserva_snapshot(self):
        tree = BPlusTree()
        ts = timestamps(10)
        for i, t in enumerate(ts):
            tree.insert(api(ts=t, trace_id=f"t{i}"))
        ok, _ = tree.save(self.tmp)
        self.assertTrue(ok)
        ok, _ = tree.save(os.path.join(tempfile.gettempdir(),
                                       "dir_falso", "x.db"))
        self.assertFalse(ok)
        nuevo = BPlusTree()
        self.assertTrue(nuevo.load(self.tmp))
        self.assertEqual(len(nuevo.range_search(ts[0], ts[-1])), 10)

    def test_guardado_permiso_denegado_conserva_snapshot(self):
        tree = BPlusTree()
        ts = timestamps(10)
        for i, t in enumerate(ts):
            tree.insert(api(ts=t, trace_id=f"t{i}"))
        ok, _ = tree.save(self.tmp)
        self.assertTrue(ok)
        with patch("builtins.open",
                   side_effect=PermissionError("denegado")):
            ok, motivo = tree.save(self.tmp)
        self.assertFalse(ok)
        self.assertIsNotNone(motivo)
        nuevo = BPlusTree()
        self.assertTrue(nuevo.load(self.tmp))
        self.assertEqual(len(nuevo.range_search(ts[0], ts[-1])), 10)

    def test_recuperacion_permiso_denegado_conserva_estado(self):
        tree = BPlusTree()
        tree.insert(browser())
        with open(self.tmp, "wb") as f:
            f.write(b"snapshot")
        with patch("builtins.open",
                   side_effect=PermissionError("denegado")):
            with self.assertRaises(StorageCorruptionError):
                tree.load(self.tmp)
        self.assertEqual(len(tree.search(TS)), 1)

    def test_snapshot_vacio_rechazado(self):
        with open(self.tmp, "wb") as f:
            pass
        tree = BPlusTree()
        tree.insert(browser())
        with self.assertRaises(StorageCorruptionError):
            tree.load(self.tmp)
        self.assertEqual(len(tree.search(TS)), 1)

    def test_snapshot_truncado_rechazado(self):
        arbol_origen = BPlusTree()
        ts = timestamps(10)
        for i, t in enumerate(ts):
            arbol_origen.insert(api(ts=t, trace_id=f"t{i}"))
        ok, _ = arbol_origen.save(self.tmp)
        self.assertTrue(ok)
        with open(self.tmp, "rb") as f:
            datos = f.read()
        with open(self.tmp, "wb") as f:
            f.write(datos[:len(datos) // 2])
        tree = BPlusTree()
        tree.insert(browser())
        with self.assertRaises(StorageCorruptionError):
            tree.load(self.tmp)
        self.assertEqual(len(tree.search(TS)), 1)

    def test_snapshot_version_incompatible(self):
        estado = (
            "LOG_SENSE_BPLUS_V0",
            LeafNode(),
            set(),
            0
        )
        with open(self.tmp, "wb") as f:
            pickle.dump(estado, f)
        tree = BPlusTree()
        tree.insert(browser())
        with self.assertRaises(StorageCorruptionError) as ctx:
            tree.load(self.tmp)
        self.assertIn("incompatible", str(ctx.exception))
        self.assertEqual(len(tree.search(TS)), 1)

class TestIngestor(unittest.TestCase):
    """Ingestor: lectura de archivo, parseo, insercion y contadores."""

    def _archivo(self, lineas):
        fd, ruta = tempfile.mkstemp(suffix=".log")
        os.close(fd)
        with open(ruta, "w", encoding="utf-8") as f:
            for linea in lineas:
                f.write(linea + "\n")
        self.addCleanup(os.remove, ruta)
        return ruta

    def test_lote_mixto_contabiliza(self):
        from ingesta.ingestor import Ingestor
        ruta = self._archivo([
            "BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1",
            "API,2026-01-10T08:00:01Z,api,GET,/u,200,5,t,m",
            "BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1",
            "LINEA ROTA",
            "AUDIT,2026-01-10T08:00:02Z,u,LOGIN,app,10.0.0.1",
        ])
        arbol = BPlusTree()
        validos, invalidos, duplicados, rechazos = (
            Ingestor().ingestar_archivo(ruta, arbol, LogParser()))
        self.assertEqual(validos, 3)
        self.assertEqual(invalidos, 1)
        self.assertEqual(duplicados, 1)
        self.assertEqual(len(rechazos), 1)
        self.assertEqual(rechazos[0][0], 4)
        self.assertTrue(arbol.validar_estructura())

    def test_archivo_inexistente_propaga_error(self):
        from ingesta.ingestor import Ingestor
        with self.assertRaises(OSError):
            Ingestor().ingestar_archivo(
                os.path.join(tempfile.gettempdir(), "no_existe_i.log"),
                BPlusTree(),
                LogParser())


class TestIntegracion(unittest.TestCase):
    def test_flujo_parser_arbol(self):
        p = LogParser()
        tree = BPlusTree()
        lineas = [
            "BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1",
            "BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1",  # dup
            "API,2026-01-10T08:00:01Z,api-v1,GET,/u,200,5,t1,ok",
            "LINEA ROTA",
            "ALERT,2026-01-10 08:00:02,pagos,critical,caido,h1",
            "AUDIT,2026-01-10T08:00:03Z,u,LOGIN,app,10.0.0.1",
        ]
        validos = invalidos = 0
        for linea in lineas:
            try:
                registro = p.parse(linea)
                tree.insert(registro)
                validos += 1
            except DuplicateEntryError:
                pass
            except LogSenseError:
                invalidos += 1
        self.assertEqual(validos, 4)
        self.assertEqual(invalidos, 1)
        self.assertEqual(tree.duplicados, 1)
        res = tree.range_search("2026-01-10T00:00:00Z",
                                "2026-01-10T23:59:59Z")
        self.assertEqual(len(res), 4)

    def test_carga_archivo_menu(self):
        import main
        ruta = os.path.join(tempfile.gettempdir(), "lote_test.log")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1\n")
            f.write("API,2026-01-10T08:00:01Z,api-v1,GET,/u,200,5,t1,ok\n")
            f.write("MALA,xxx\n")
        tree = BPlusTree()
        try:
            with patch("builtins.input", return_value=ruta):
                main.cargar_archivo(tree, LogParser())
        finally:
            os.remove(ruta)
        self.assertEqual(len(tree.range_search(
            "2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z")), 2)

class TestErroresDeEntrada(unittest.TestCase):
    """Escenarios de error controlado durante la carga de archivos."""

    def test_cp29_ruta_inexistente(self):
        import main
        arbol = BPlusTree()
        arbol.insert(browser())
        salida = io.StringIO()
        with patch("builtins.input",
                   return_value="no_existe_este_archivo.log"), \
                contextlib.redirect_stdout(salida):
            main.cargar_archivo(arbol, LogParser())
        self.assertIn("No se pudo abrir", salida.getvalue())
        self.assertEqual(len(arbol.search(TS)), 1)

    def test_permiso_denegado_al_abrir(self):
        import main
        arbol = BPlusTree()
        arbol.insert(browser())
        salida = io.StringIO()
        with patch("builtins.input", return_value="cualquiera.log"), \
                patch("builtins.open",
                      side_effect=PermissionError("denegado")), \
                contextlib.redirect_stdout(salida):
            main.cargar_archivo(arbol, LogParser())
        self.assertIn("No se pudo abrir", salida.getvalue())
        self.assertEqual(len(arbol.search(TS)), 1)

    def test_codificacion_invalida_cancela_controlado(self):
        import main
        ruta = os.path.join(tempfile.gettempdir(), "latin1.log")
        try:
            with open(ruta, "wb") as f:
                f.write(
                    "BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,"
                    "200,10,s1\n".encode("utf-8"))
                f.write(
                    "BROWSER,2026-01-10 08:01:00,nandú,GET,/h,"
                    "200,10,s2\n".encode("latin-1"))
            arbol = BPlusTree()
            salida = io.StringIO()
            with patch("builtins.input", return_value=ruta), \
                    contextlib.redirect_stdout(salida):
                main.cargar_archivo(arbol, LogParser())
            texto = salida.getvalue()
            self.assertIn("codificacion", texto)
            self.assertLessEqual(arbol.cantidad_huellas, 1)
            self.assertEqual(
                arbol.search("2026-01-10T08:01:00Z"), [])
            self.assertTrue(arbol.validar_estructura())
        finally:
            try:
                os.remove(ruta)
            except OSError:
                pass

class TestRecuperacionYResultados(unittest.TestCase):
    """Inicio sin estado, recuperacion manual y ciclo de resultados."""

    def _ruta_temporal(self, suffix=".db"):
        fd, ruta = tempfile.mkstemp(suffix=suffix)
        os.close(fd)
        os.remove(ruta)
        return ruta

    def _limpiar(self, rutas):
        for ruta in rutas:
            for suf in ("", ".tmp"):
                try:
                    os.remove(ruta + suf)
                except OSError:
                    pass

    def test_inicio_sin_logs_db_arranca_vacio(self):
        import main
        ruta_db = self._ruta_temporal()
        salida = io.StringIO()
        try:
            with patch.object(main, "RUTA_ESTADO", ruta_db), \
                    patch("builtins.input", return_value="9"), \
                    contextlib.redirect_stdout(salida):
                main.ejecutar()
        finally:
            self._limpiar([ruta_db])
        self.assertIn("arbol vacio", salida.getvalue())

    def test_recuperar_estado_inexistente_conserva_arbol(self):
        import main
        arbol = BPlusTree()
        arbol.insert(browser())
        ruta_db = self._ruta_temporal()
        salida = io.StringIO()
        with patch.object(main, "RUTA_ESTADO", ruta_db), \
                contextlib.redirect_stdout(salida):
            main.recuperar_estado(arbol)
        self.assertIn("No existe", salida.getvalue())
        self.assertEqual(len(arbol.search(TS)), 1)

    def test_nueva_carga_descarta_resultados_previos(self):
        import main
        arbol_guardado = BPlusTree()
        arbol_guardado.insert(browser())
        ruta_db = self._ruta_temporal()
        self.assertTrue(arbol_guardado.save(ruta_db)[0])

        ruta_log = os.path.join(
            tempfile.gettempdir(), "lote_ls.log")
        with open(ruta_log, "w", encoding="utf-8") as f:
            f.write(
                "API,2026-01-10T09:00:00Z,api-v1,GET,/u,200,5,"
                "t9,ok\n")

        entrada = ["2", TS, "1", ruta_log, "4", "9"]
        salida = io.StringIO()
        try:
            with patch.object(main, "RUTA_ESTADO", ruta_db), \
                    patch("builtins.input", side_effect=entrada), \
                    contextlib.redirect_stdout(salida):
                main.ejecutar()
        finally:
            self._limpiar([ruta_db, ruta_log])
        self.assertIn(
            "No hay resultados para paginar", salida.getvalue())

    def test_cancelar_rango_conserva_resultados(self):
        import main
        arbol_guardado = BPlusTree()
        arbol_guardado.insert(browser())
        ruta_db = self._ruta_temporal()
        self.assertTrue(arbol_guardado.save(ruta_db)[0])

        entrada = ["2", TS, "3", "", "4", "1", "9"]
        salida = io.StringIO()
        try:
            with patch.object(main, "RUTA_ESTADO", ruta_db), \
                    patch("builtins.input", side_effect=entrada), \
                    contextlib.redirect_stdout(salida):
                main.ejecutar()
        finally:
            self._limpiar([ruta_db])
        texto = salida.getvalue()
        self.assertIn("Paginas disponibles: 1", texto)
        self.assertNotIn("No hay resultados para paginar", texto)

    def test_buscar_rango_enter_vacio_devuelve_none(self):
        import main
        arbol = BPlusTree()
        arbol.insert(browser())
        with patch("builtins.input", return_value=""):
            self.assertIsNone(main.buscar_rango(arbol))
        with patch("builtins.input",
                   side_effect=["2026-01-10T00:00:00Z", ""]):
            self.assertIsNone(main.buscar_rango(arbol))

    def test_errores_recurrentes_cancelacion(self):
        import reportes
        arbol = BPlusTree()
        arbol.insert(browser())
        salida = io.StringIO()
        with patch("builtins.input", side_effect=["", ""]), \
                contextlib.redirect_stdout(salida):
            reportes.errores_recurrentes(arbol)
        with patch("builtins.input",
                   side_effect=["2026-01-10T00:00:00Z", ""]), \
                contextlib.redirect_stdout(salida):
            reportes.errores_recurrentes(arbol)
        self.assertIn("cancelada", salida.getvalue())

class TestExcepciones(unittest.TestCase):
    """Jerarquia minima de errores propios del sistema."""

    def test_todas_heredan_de_logsenseerror(self):
        for cls in (
            UnknownLogFormatError,
            InvalidTimestampError,
            InvalidRecordError,
            DuplicateEntryError,
            StorageCorruptionError,
            RangeNotFoundError
        ):
            self.assertTrue(issubclass(cls, LogSenseError))
            self.assertTrue(issubclass(cls, Exception))


class TestCasosCP(unittest.TestCase):
    """Casos de prueba trazables del Anexo A (CP-05 a CP-24)."""
 
    # ---------------------------------------------------------
    # CP-05: lote mixto (validos + invalidos + duplicados)
    # ---------------------------------------------------------
    def test_cp05_lote_mixto(self):
        import main
        contenido = (
            "API,2026-01-10T08:00:00Z,pagos,GET,/u,200,5,t1,ok\n"
            "API,2026-01-10T08:00:00Z,pagos,GET,/u,200,5,t1,ok\n"  # dup
            "BROWSER,2026-01-10 08:00:01,Chrome,GET,/h,200,10,s1\n"
            "BROWSER,no-es-fecha,Chrome,GET,/h,200,10,s1\n"       # invalido
            "LINEA ROTA SIN FORMATO\n"                            # invalido
        )
        ruta = os.path.join(tempfile.gettempdir(), "lote_cp05.csv")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(contenido)
 
        arbol = BPlusTree()
        salida = io.StringIO()
        try:
            with patch("builtins.input", return_value=ruta), \
                    contextlib.redirect_stdout(salida):
                main.cargar_archivo(arbol, LogParser())
        finally:
            os.remove(ruta)
 
        texto = salida.getvalue()
        self.assertIn("Validos:     2", texto)
        self.assertIn("Invalidos:   2", texto)
        self.assertIn("Duplicados:  1", texto)
        self.assertEqual(arbol.duplicados, 1)
 
    # ---------------------------------------------------------
    # CP-13 y CP-14: division interna y cambio de raiz
    # ---------------------------------------------------------
    def test_cp13_division_interna(self):
        # con ~200 timestamps unicos el arbol alcanza altura >= 3,
        # lo que implica que nodos internos se dividieron
        arbol = BPlusTree()
        ts = timestamps(200, base="2026-01-01T00:00:00Z")
        for i, t in enumerate(ts):
            arbol.insert(api(ts=t, trace_id=f"t{i}"))
        self.assertGreaterEqual(arbol.altura(), 3)
        self.assertTrue(arbol.validar_estructura())
        self.assertEqual(len(arbol.range_search(ts[0], ts[-1])), 200)
 
    def test_cp14_cambio_de_raiz(self):
        # raiz hoja -> raiz interna al primer desborde
        arbol = BPlusTree()
        self.assertIsInstance(arbol.raiz, LeafNode)
        self.assertEqual(arbol.altura(), 1)
        ts = timestamps(4)
        for t in ts:
            arbol.insert(browser(ts=t, session_id=t))
        self.assertIsInstance(arbol.raiz, InternalNode)
        self.assertEqual(arbol.altura(), 2)
        arbol.validar_estructura()
 
    # ---------------------------------------------------------
    # CP-15/16 ya cubiertos en TestBPlusTree; CP-19 intervalo
    # invertido lo rechaza la interfaz antes de llamar al arbol
    # ---------------------------------------------------------
    def test_cp19_intervalo_invertido(self):
        import main
        arbol = BPlusTree()
        arbol.insert(browser())
        with patch("builtins.input",
                   side_effect=["2026-01-10T10:00:00Z",
                                "2026-01-10T09:00:00Z"]):
            resultado = main.buscar_rango(arbol)
        self.assertEqual(resultado, [])
 
    # ---------------------------------------------------------
    # CP-20: paginacion en bloques de 50
    # ---------------------------------------------------------
    def test_cp20_paginacion(self):
        import main
        ts = timestamps(120, base="2026-01-01T00:00:00Z")
        resultados = [api(ts=t, trace_id=f"t{i}") for i, t in enumerate(ts)]
        salida = io.StringIO()
        with patch("builtins.input", return_value="2"), \
                contextlib.redirect_stdout(salida):
            main.paginar_resultados(resultados)
        texto = salida.getvalue()
        self.assertIn("Pagina 2 de 3", texto)
 
    # ---------------------------------------------------------
    # CP-21: exportacion CSV con encabezado y orden temporal
    # ---------------------------------------------------------
    def test_cp21_exportar_csv(self):
        import main
        ts = timestamps(5, base="2026-01-10T08:00:00Z")
        resultados = [browser(ts=t, session_id=f"s{i}") for i, t in enumerate(ts)]
        ruta = os.path.join(tempfile.gettempdir(), "salida_cp21.csv")
        try:
            with patch("builtins.input", return_value=ruta), \
                    contextlib.redirect_stdout(io.StringIO()):
                main.exportar_csv(resultados)
            with open(ruta, newline="", encoding="utf-8") as f:
                filas = list(csv.reader(f))
            self.assertEqual(filas[0], list(COLUMNAS_CSV))
            self.assertEqual(len(filas), 6)  # encabezado + 5
            marcas = [fila[0] for fila in filas[1:]]
            self.assertEqual(marcas, sorted(marcas))
        finally:
            try:
                os.remove(ruta)
            except OSError:
                pass
 
    # ---------------------------------------------------------
    # CP-22: reporte por servicio
    # ---------------------------------------------------------
    def test_cp22_reporte_por_servicio(self):
        import reportes
        ts = timestamps(4, base="2026-01-10T08:00:00Z")
        resultados = [
            api(ts=ts[0], servicio="PAGOS", codigo_estado=500,
                trace_id="a", mensaje="falla db"),
            api(ts=ts[1], servicio="PAGOS", codigo_estado=500,
                trace_id="b", mensaje="falla db"),
            api(ts=ts[2], servicio="PAGOS", codigo_estado=200,
                trace_id="c", mensaje="ok"),
            alert(ts=ts[3], servicio="MONITOREO", severidad="ERROR",
                  mensaje="cpu", host="h1"),
        ]
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            reportes.reporte_por_servicio(resultados)
        texto = salida.getvalue()
        self.assertIn("REPORTE POR SERVICIO", texto)
        self.assertIn("PAGOS", texto)
        self.assertIn("MONITOREO", texto)
        # PAGOS: 3 eventos, 2 errores -> 66.67%
        self.assertIn("66.67", texto)
 
    # ---------------------------------------------------------
    # CP-23: corte de control diario (sin reordenar)
    # ---------------------------------------------------------
    def test_cp23_corte_diario(self):
        import reportes
        resultados = [
            audit(ts="2026-01-10T08:00:00Z", usuario="u1"),
            api(ts="2026-01-10T09:00:00Z", trace_id="a"),
            audit(ts="2026-01-11T08:00:00Z", usuario="u2"),
        ]
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            reportes.corte_control_diario(resultados)
        texto = salida.getvalue()
        self.assertEqual(texto.count("Fecha:"), 2)
        self.assertIn("2026-01-10", texto)
        self.assertIn("2026-01-11", texto)
 
    # ---------------------------------------------------------
    # CP-24: errores recurrentes (top 5 por firma)
    # ---------------------------------------------------------
    def test_cp24_errores_recurrentes(self):
        import reportes
        arbol = BPlusTree()
        ts = timestamps(4, base="2026-01-10T08:00:00Z")
        # mismo error, trace_id y timestamp distintos -> misma firma
        for i, t in enumerate(ts[:3]):
            arbol.insert(api(ts=t, servicio="PAGOS", codigo_estado=500,
                             endpoint="/users", mensaje="falla db",
                             trace_id=f"trace-{i}"))
        arbol.insert(api(ts=ts[3], servicio="PAGOS", codigo_estado=200,
                         endpoint="/users", mensaje="ok", trace_id="ok"))
        salida = io.StringIO()
        with patch("builtins.input",
                   side_effect=["2026-01-10T00:00:00Z",
                                "2026-01-10T23:59:59Z"]), \
                contextlib.redirect_stdout(salida):
            reportes.errores_recurrentes(arbol)
        texto = salida.getvalue()
        self.assertIn("TOP 5 DE ERRORES RECURRENTES", texto)
        self.assertIn("Cantidad: 3", texto)  # los 3 errores agrupan

if __name__ == "__main__":
    unittest.main()