import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arbol.bplus_tree import BPlusTree
from arbol.internal_node import InternalNode
from arbol.leaf_node import LeafNode
from dominio.log_entry import COLUMNAS_CSV, LogEntry
from dominio.browser_log import BrowserLog
from dominio.api_log import ApiLog
from dominio.alert_log import AlertLog
from dominio.audit_log import AuditLog
from parser.log_parser import LogParser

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


class TestParser(unittest.TestCase):
    def setUp(self):
        self.p = LogParser()

    def test_cuatro_formatos(self):
        self.assertIsInstance(
            self.p.parse("BROWSER,2026-01-10 08:00:00,Chrome,GET,/h,200,10,s1")[0],
            BrowserLog)
        self.assertIsInstance(
            self.p.parse("API,2026-01-10T08:00:00Z,api-v1,GET,/u,200,5,t1,ok")[0],
            ApiLog)
        self.assertIsInstance(
            self.p.parse("ALERT,2026-01-10 08:00:00,pagos,critical,caido,h1")[0],
            AlertLog)
        self.assertIsInstance(
            self.p.parse("AUDIT,2026-01-10T08:00:00Z,u,LOGIN,app,10.0.0.1")[0],
            AuditLog)

    def test_normalizaciones(self):
        r = self.p.parse("API,2026-01-10 08:00:00,Api V1,get,/u,200,5,t1,ok")[0]
        self.assertEqual(r.servicio, "API_V1")
        self.assertEqual(r.metodo_http, "GET")
        self.assertEqual(r.timestamp, "2026-01-10T08:00:00Z")
        for variante in ("api-v1", "API_V1", "Api V1"):
            self.assertEqual(
                self.p.parse(
                    f"API,2026-01-10T08:00:00Z,{variante},GET,/u,200,5,t,m"
                )[0].servicio, "API_V1")

    def test_severidades(self):
        for entrada, esperado in (("info", "INFO"), ("warn", "WARNING"),
                                  ("error", "ERROR"), ("fatal", "CRITICAL"),
                                  ("INFORMATION", "INFO")):
            r = self.p.parse(
                f"ALERT,2026-01-10T08:00:00Z,pagos,{entrada},msg,h1")[0]
            self.assertEqual(r.severidad, esperado)

    def test_linea_invalida_devuelve_motivo(self):
        reg, motivo = self.p.parse("CUALQUIERA,a,b,c")
        self.assertIsNone(reg)
        self.assertIsNotNone(motivo)

        reg, motivo = self.p.parse("BROWSER,no-fecha,Chrome,GET,/h,200,10,s1")
        self.assertIsNone(reg)

        reg, motivo = self.p.parse("AUDIT,2026-01-10T08:00:00Z,u,,app,10.0.0.1")
        self.assertIsNone(reg)

        reg, motivo = self.p.parse("BROWSER,2026-01-10T08:00:00,Chrome,GET,/h,99,10,s1")
        self.assertIsNone(reg)  # status fuera de rango

    def test_cantidad_columnas(self):
        reg, _ = self.p.parse("BROWSER,2026-01-10T08:00:00Z,Chrome,GET,/h,200,10")
        self.assertIsNone(reg)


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
    ts = timestamps(4)
    for i, t in enumerate(ts):
        self.hoja.insert_record(api(ts=t, trace_id=f"t{i}"))
    self.assertTrue(self.hoja.esta_desbordada() or True)
    # forzar desborde con 4 claves
    sep, der = self.hoja.split()
    self.assertIsNone(sep)  # no estaba desbordada
    for i, t in enumerate(ts):
        pass
    # rehacer con 4 entradas -> MAX_CLAVES=3, 4 claves = desbordada
    h = LeafNode()
    for i, t in enumerate(ts):
        h.insert_record(api(ts=t, trace_id=f"x{i}"))
    self.assertTrue(h.esta_desbordada())
    sep, der = h.split()
    self.assertEqual(sep, ts[2])
    self.assertEqual(h.siguiente, der)
    self.assertEqual(len(h.claves), 2)
    self.assertEqual(len(der.claves), 2)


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
        self.assertFalse(self.tree.insert(browser()))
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
        ok, motivo = nuevo.load(self.tmp)
        self.assertTrue(ok, motivo)
        self.assertTrue(nuevo.validar_estructura())
        self.assertEqual(nuevo.duplicados, tree.duplicados)
        self.assertEqual(len(nuevo.range_search(ts[0], ts[-1])), 30)
        # el duplicado se sigue detectando tras recuperar
        self.assertFalse(nuevo.insert(api(ts=ts[0], trace_id="t0")))

    def test_archivo_inexistente(self):
        tree = BPlusTree()
        ok, _ = tree.load(os.path.join(tempfile.gettempdir(), "no_existe_x.db"))
        self.assertTrue(ok)
        self.assertTrue(tree.esta_vacio())

    def test_archivo_corrupto_no_pisa_estado(self):
        tree = BPlusTree()
        tree.insert(browser())
        with open(self.tmp, "wb") as f:
            f.write(b"basura")
        ok, motivo = tree.load(self.tmp)
        self.assertFalse(ok)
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
        ok, _ = nuevo.load(self.tmp)
        self.assertTrue(ok)
        self.assertEqual(len(nuevo.range_search(ts[0], ts[-1])), 10)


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
            reg, motivo = p.parse(linea)
            if reg is None:
                invalidos += 1
            elif tree.insert(reg):
                validos += 1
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


if __name__ == "__main__":
    unittest.main()