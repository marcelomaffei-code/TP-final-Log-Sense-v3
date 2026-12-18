# Log Sense — Trabajo Práctico Final
## Programación II — Universidad de la Marina Mercante
 
---

## 1. Descripción del sistema
 
Log Sense es una aplicación de consola en Python que procesa registros
tecnológicos provenientes de cuatro fuentes (Browser, API, Alert y Audit).
 
El sistema resuelve tres problemas:
 
- **Heterogeneidad**: cada fuente tiene formato y campos distintos →
  jerarquía de clases con una clase abstracta común.
- **Calidad de datos**: timestamps inválidos, valores inconsistentes y
  duplicados → etapa de parseo, validación y normalización previa a la
  indexación.
- **Consulta temporal**: recorrer todos los registros por cada consulta
  no escala → Árbol B+ de orden 4 indexado por timestamp con hojas
  enlazadas para búsqueda por intervalo en O(log n + k).
 
Funcionalidades: validación y normalización de registros, deduplicación
por huella SHA-256, indexación cronológica en Árbol B+ orden 4,
búsqueda exacta y por rango, paginación en bloques de 50, exportación
CSV, tres reportes (por servicio, corte diario, top 5 errores
recurrentes) y persistencia del estado entre ejecuciones.
 
## 2. Requisitos
 
- Python 3.11 o superior
- Sin dependencias externas (solo biblioteca estándar)
 
## 3. Estructura del proyecto
 
```
TP-final-Log-Sense/
├── main.py                  # Interfaz de consola (menú de 9 opciones)
├── errores.py               # Jerarquía LogSenseError + errores específicos
├── reportes.py              # Lógica de los tres reportes
├── ingesta/
│   └── ingestor.py          # Ingestor: lectura de archivo y contadores
├── dominio/                 # Modelo de registros (POO)
│   ├── log_entry.py         #   Clase abstracta LogEntry + COLUMNAS_CSV
│   ├── http_log.py          #   HttpLog: base común Browser/Api (HTTP)
│   ├── browser_log.py       #   BrowserLog
│   ├── api_log.py           #   ApiLog
│   ├── alert_log.py         #   AlertLog
│   └── audit_log.py         #   AuditLog
├── parser/
│   └── log_parser.py        # LogParser: parseo, validación, normalización
├── arbol/
│   ├── bplus_tree.py        # BPlusTree: índice, búsquedas, validación,
│   │                        # persistencia y contadores de nodos
│   ├── internal_node.py     # InternalNode
│   └── leaf_node.py         # LeafNode (hojas enlazadas por next)
├── datos/
│   └── datos_ejemplo.csv    # Datos de ejemplo
├── test/
│   └── test_log_sense.py    # 54 tests: unitarios, integración y casos CP
├── prueba_general.py        # Demo de defensa: carga, búsqueda y reportes
├── prueba_busqueda_compleja.py  # Demo: rango que atraviesa varias hojas
├── prueba_persistencia.py   # Demo: guardado y recuperación del estado
├── install.sh               # Instalación en EC2 (verifica Python >= 3.11)
├── start_service.sh         # Corrida de extremo a extremo en el servidor
├── DESPLIEGUE_AWS.md        # Guía de despliegue en EC2
├── ver_estado.py           # Inspecciona el snapshot logs.db
├── ver_arbol.py            # Imprime el árbol y genera arbol.svg
├── UML.md                  # Diagramas UML (Mermaid, se ven en GitHub)
├── load_test.py             # Prueba de carga (1k a 100k registros)
├── logs.db                  # Snapshot persistido (se genera al guardar)
└── README.md
```

 
## 4. Modelo de registros (`dominio/`)
 
`LogEntry` es una **clase abstracta** que define el contrato común:
 
- `clave()` → timestamp normalizado; es lo único que el árbol necesita
  para ordenar.
- `huella()` → huella SHA-256 con timestamp + origen + campos
  identificatorios; detecta duplicados.
- `nivel()` → abstracto; cada subclase define su cálculo.
- `es_error()` → concreto: true si el nivel es ERROR o CRITICAL.
- `a_fila()` → campos en el orden estable del esquema CSV (18 columnas).
 
| Clase | Campos propios | `nivel()` |
|---|---|---|
| `HttpLog` (abstracta) | método HTTP, endpoint, código de estado | derivado del status (5xx→ERROR, 4xx→WARNING, resto→INFO) |
| `BrowserLog(HttpLog)` | navegador, tiempo de respuesta, session_id | heredado de `HttpLog` |
| `ApiLog(HttpLog)` | servicio, latencia, trace_id, mensaje | heredado de `HttpLog` |
| `AlertLog` | servicio, severidad, mensaje, host | severidad normalizada |
| `AuditLog` | usuario, acción, objetivo, IP | siempre INFO |
 
Atributos privados con properties de solo lectura (encapsulamiento).
El árbol trabaja solo con el contrato `LogEntry`: abstracción, herencia,
polimorfismo y encapsulamiento aplicados.
 
## 5. Parser (`parser/log_parser.py`)
 
`LogParser.parse(linea)` recibe una línea CSV, identifica el origen por
la primera columna (BROWSER/API/ALERT/AUDIT) y **devuelve un `LogEntry`
válido o lanza una excepción** de la jerarquía `LogSenseError`
(`errores.py`).

- `UnknownLogFormatError`: formato no reconocido.
- `InvalidTimestampError`: timestamp no convertible.
- `InvalidRecordError`: cualquier otra validación de campos.
- `DuplicateEntryError`: la lanza `BPlusTree.insert()` ante huella
  duplicada.
- `StorageCorruptionError`: la lanza `BPlusTree.load()` cuando el
  snapshot no puede recuperarse o viola las invariantes.
- `RangeNotFoundError`: reservada; una búsqueda válida sin
  coincidencias devuelve una colección vacía (no es error).
 
- **Timestamp**: acepta `YYYY-MM-DDTHH:MM:SSZ`, `YYYY-MM-DD HH:MM:SS`,
  `YYYY-MM-DDTHH:MM:SS` y `DD/MM/YYYY HH:MM:SS`; normaliza a ISO 8601
  con `Z`.
- **Servicio**: variantes `api-v1`, `API_V1`, `Api V1` → `API_V1`.
- **Severidad**: INFORMATION→INFO, WARN→WARNING, ERR→ERROR,
  FATAL→CRITICAL; rechaza valores fuera del conjunto.
- **Campos obligatorios**: todos presentes y no vacíos.
- **Numéricos**: código de estado entero 100-599; tiempos/latencias
  finitos y no negativos.
- **Formato desconocido**: se rechaza con motivo y el lote continúa.
 
## 6. Árbol B+ de orden 4 (`arbol/`)
 
**Estructura**: internamente hasta 4 hijos y 3 claves separadoras; hojas
hasta 3 entradas (varios registros pueden compartir clave timestamp).
`LeafNode` mantiene el enlace `siguiente` a la próxima hoja.
 
**Operaciones**:
 
- `insert(registro)`: descenso por `find_child`, inserción en hoja y
  división con propagación de separadores hacia la raíz. Devuelve `True`
  si insertó; lanza `DuplicateEntryError` si la huella ya existe.
  División de
  hoja 2+2 con separador = primera clave de la hoja derecha (se copia,
  queda en la hoja). División interna promueve la clave media, que no
  permanece en ningún nodo resultante. Si se divide la raíz, crece un
  nuevo `InternalNode`.
- `search(timestamp)`: descenso logarítmico + búsqueda en hoja.
- `range_search(desde, hasta)`: un solo descenso hasta la hoja inicial
  y recorrido por `next` hasta superar el límite — O(log n + k).
- `validar_estructura()`: verifica claves ordenadas, ocupación mínima
  (≥2 hijos/entradas fuera de la raíz), coherencia de separadores
  (`max(izq) < sep == min(der)`), profundidad pareja de hojas, cadena
  `next` completa y coincidencia de huellas.
- `contar_nodos()` / `contar_hojas()` / `altura()`: métricas del árbol.
- `save(ruta)` / `load(ruta)`: serialización del snapshot completo
  (raíz, huellas, contador) con `pickle`; escritura atómica
  (`logs.db.tmp` + `os.replace` + `fsync`). `load()` reconstruye un
  candidato, ejecuta `validar_estructura()` y solo aplica el estado si
  es válido; devuelve `True` o lanza `StorageCorruptionError` sin tocar
  el estado vigente. `save()` conserva el contrato `(correcto, motivo)`.
 
## 7. Interfaz de consola (`main.py`)
 
`main.py` contiene solo interacción de consola: menú, entrada de datos,
despacho y visualización de resultados. La lógica de negocio vive en
módulos separados:

- **`ingesta/ingestor.py`** — `Ingestor.ingestar_archivo(ruta, arbol,
  parser)`: abre y lee el archivo, procesa línea por línea con
  `LogParser`, inserta los válidos en `BPlusTree` y contabiliza
  válidos/inválidos/duplicados. Cada línea problemática se registra y
  el lote continúa; los errores de sistema operativo y de codificación
  se propagan al llamador.
- **`reportes.py`** — los tres reportes con su agregación interna.

El menú de 9 opciones orquesta estos componentes:
 
1. **Cargar archivo**: delega en `Ingestor`; informa válidos, inválidos
   (número de línea y motivo) y duplicados. Si el archivo no existe,
   cancela sin tocar el árbol.
2. **Buscar por timestamp** → `search()`.
3. **Buscar por rango** → acepta fecha sola (se expande a
   00:00:00/23:59:59) o timestamp completo; valida inicio ≤ fin antes
   de llamar a `range_search()`.
4. **Paginar** → bloques de 50 sobre los últimos resultados.
5. **Exportar CSV** → encabezado `COLUMNAS_CSV` + `a_fila()`.
6. **Reportes** (implementados en `reportes.py`):
   - *Por servicio*: eventos, errores, % de fallos y último error por
     servicio (solo registros que poseen servicio).
   - *Corte diario*: totales por fecha/origen/nivel aprovechando el
     orden cronológico del árbol, sin reordenar.
   - *Errores recurrentes*: `range_search()` del intervalo, agrupa por
     firma normalizada (sin timestamp ni campos únicos como trace_id,
     session_id, IP) y muestra top 5 con cantidad, primera y última
     aparición.
7. **Guardar estado** / 8. **Recuperar estado** → `save()`/`load()`.
9. **Salir**.
 
Al iniciar, `main()` intenta `load("logs.db")`: si no existe arranca
vacío; si existe pero es inválido, informa y conserva el estado vacío.

La recuperación manual (opción 8) se distingue del inicio: si no existe
`logs.db`, informa que no hay estado guardado y **conserva el árbol que
ya está en memoria**, sin vaciarlo.

En las consultas temporales (búsqueda por rango y reporte de errores
recurrentes), presionar Enter vacío cancela la operación sin sustituir
los últimos resultados. Una nueva carga de archivo también descarta los
resultados de la consulta anterior.
 
## 8. Formato de entrada
 
Un registro por línea, formato CSV. Primera columna = origen:
 
**Browser** — 8 columnas
BROWSER,timestamp,navegador,metodo_http,endpoint,codigo_estado,tiempo_respuesta,session_id
 
**API** — 9 columnas
API,timestamp,servicio,metodo_http,endpoint,codigo_estado,latencia,trace_id,mensaje
 
**Alert** — 6 columnas
ALERT,timestamp,servicio,severidad,mensaje,host
 
**Audit** — 6 columnas
AUDIT,timestamp,usuario,accion,objetivo,direccion_ip
 
### Timestamps aceptados
 
- `2026-01-10T08:00:00Z` (ISO 8601 con Z)
- `2026-01-10T08:00:00` (ISO sin zona)
- `2026-01-10 08:00:00` (separador espacio)
- `10/01/2026 08:00:00` (DD/MM/YYYY)
 
Todos se normalizan a `YYYY-MM-DDTHH:MM:SSZ`.
 
### Ejemplo (`datos/datos_ejemplo.csv`)
 
```csv
BROWSER,2026-01-10 08:00:01,Chrome,GET,/home,200,120,sess-001
API,2026-01-10T08:01:00Z,api-v1,GET,/users,200,55,trace-aaa,consulta usuarios
ALERT,2026-01-10 08:02:00,pagos,CRITICAL,caida del servicio,host-01
AUDIT,2026-01-10T08:04:00Z,maria.garcia,LOGIN,app-web,10.0.0.5
```

## 9. Ejecución
```bash
python main.py                            # aplicación de consola
python -m unittest discover -s test -t .  # suite de tests
python load_test.py                       # prueba de carga completa
python load_test.py 50000                 # un tamaño puntual
python prueba_general.py                  # demo: carga, búsqueda y reportes
python prueba_busqueda_compleja.py        # demo: rango multi-hoja
python prueba_persistencia.py             # demo: guardado y recuperación

# Despliegue en AWS EC2 (ver DESPLIEGUE_AWS.md)
./install.sh && ./start_service.sh        # en la instancia Linux
```

## 10. Pruebas
**54 tests** con `unittest`, organizados por componente y mapeados a los
casos de prueba CP del Anexo A:
 
- **Excepciones**: toda la jerarquía `LogSenseError` hereda de
  `Exception`.
- **Modelo**: `LogEntry` no instanciable, `BrowserLog`/`ApiLog` son
  `HttpLog` con `nivel()` compartido, huellas, `a_fila()` de 18
  columnas.
- **Parser**: 4 formatos, normalizaciones (servicio, severidad,
  timestamp) y lanzamientos de `UnknownLogFormatError`,
  `InvalidTimestampError` e `InvalidRecordError`.
- **Ingestor**: lote mixto con contadores correctos (válidos,
  inválidos con número de línea, duplicados), archivo inexistente que
  propaga `OSError`.
- **LeafNode**: agrupación por clave, orden, `find_exact`,
  `find_range`, `split()` directo (sin desborde y división 2+2 con
  `next`).
- **InternalNode**: `find_child`, `insert_separator`, split con clave
  media.
- **BPlusTree**: inserción, `DuplicateEntryError`, división de hoja,
  árbol grande con `validar_estructura()`, rangos entre hojas,
  divisiones internas y cambio de raíz.
- **Persistencia**: roundtrip con los 4 tipos, archivo inexistente,
  archivo corrupto que no pisa estado, guardado fallido que conserva
  snapshot, `PermissionError` en guardado y recuperación, snapshot
  vacío, snapshot truncado y versión incompatible, todos rechazados con
  `StorageCorruptionError` sin sustituir el estado vigente.
- **Errores de entrada**: ruta inexistente (CP-29), `PermissionError`
  al abrir y `UnicodeDecodeError` durante la lectura, con cancelación
  controlada.
- **Interfaz**: lote mixto válido/inválido/duplicado, paginación en
  bloques de 50, exportación CSV, los tres reportes e intervalo
  invertido; inicio sin `logs.db` con árbol vacío, recuperación manual
  sin `logs.db` que conserva el árbol vigente, invalidación de
  resultados anteriores tras una nueva carga y cancelación controlada
  de la búsqueda por rango y de errores recurrentes.

## 11. Prueba de carga (capítulo 9.2)
load_test.py genera registros sintéticos con timestamps únicos consecutivos (peor caso razonable para el orden 4: una clave por entrada) y mide carga, altura, nodos, hojas, búsqueda exacta y rango.

| Registros | Carga | Altura | Nodos | Hojas | Búsqueda exacta | Rango completo |
|-----------|-------|--------|-------|-------|-----------------|----------------|
| 1.000     | 0.015 s | 7  | 751    | 500    | 0.002 ms | 0.001 s |
| 10.000    | 0.147 s | 9  | 7.501  | 5.000  | 0.005 ms | 0.005 s |
| 50.000    | 0.681 s | 10 | 37.499 | 25.000 | 0.004 ms | 0.028 s |
| 100.000   | 1.337 s | 11 | 75.002 | 50.000 | 0.003 ms | 0.048 s |

**Conclusiones**:
 
- La búsqueda exacta se mantiene ~constante (O(log n)): el descenso de
  7 a 11 niveles es despreciable.
- La altura crece como log₄(n): ×100 registros → solo +4 niveles
  (factor de ramificación del orden 4).
- Las hojas ≈ n/2 por las divisiones 2+2 (ocupación promedio ~2 claves);
  los nodos internos ≈ hojas/2 — estructura balanceada.
- El rango completo escala con k (O(log n + k)): 48 ms para devolver
  100.000 registros — el costo es materializar la colección.
- `validar_estructura()` devolvió OK en todos los tamaños tras ~33.000
  divisiones y propagaciones: evidencia de corrección de splits.
- Resultados de la implementación en memoria de orden 4; no se
  extrapolan a una implementación paginada.

## 12. Decisiones de diseño
- **Separación por responsabilidad**: `main.py` solo interactúa con la
  consola; la ingesta vive en `Ingestor` y los reportes en `reportes.py`.
  No hay fachada ni frameworks: cada módulo expone funciones/clases
  simples que el menú invoca directamente.
- **Huella SHA-256** sobre campos normalizados: deduplicación
  determinista; dos eventos idénticos en contenido son duplicados
  (limitación aceptada por la consigna).
- **Timestamp como clave string ISO**: ancho fijo → comparación
  lexicográfica equivalente a cronológica.
- **Pickle para persistencia**: snapshot completo del árbol; el árbol
  sigue siendo en RAM y `logs.db` solo guarda el último estado.
  Alternativa documentada: serialización JSON requeriría reconstruir
  los objetos `LogEntry` manualmente (el esquema CSV ya define el
  formato de cada fila), a costa de más código de (de)serialización.
- **Firma de errores sin identificadores únicos**: excluye timestamp,
  tiempos, latencia, trace_id, session_id e IP para agrupar el mismo
  problema ocurrido en distintos instantes.
- **CSV como formato de entrada**: cada registro es una fila con sus
  columnas, alineado con lo sugerido en la devolución del profesor.

## 13. Limitaciones conocidas
- El árbol reside completamente en memoria; `logs.db` es solo un
  snapshot del último guardado (sin journaling; cambios posteriores a
  la última carga pueden perderse si no se guardó).
- La deduplicación es por contenido: dos eventos legítimamente
  idénticos se consideran duplicados.
- `pickle` no es un formato portable ni seguro para datos no confiables.
- La búsqueda por rango devuelve la colección completa en memoria;
  la paginación se aplica sobre resultados ya materializados.

## 14. Autores
Marcelo Maffei — Universidad de la Marina Mercante