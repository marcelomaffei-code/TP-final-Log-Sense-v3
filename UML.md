# Diagramas UML — Log Sense

Diagramas de clases del sistema en sintaxis Mermaid.
GitHub los renderiza automáticamente en este archivo.

## 1. Modelo de registros (`dominio/`)

```mermaid
classDiagram
    class LogEntry {
        <<abstracta>>
        #_timestamp: str
        #_origen: str
        +timestamp: str
        +origen: str
        +clave() str
        +huella() str
        +campos_huella() tuple
        +nivel() str
        +es_error() bool
        +a_fila() tuple
    }

    class HttpLog {
        <<abstracta>>
        #_metodo_http: str
        #_endpoint: str
        #_codigo_estado: int
        +metodo_http: str
        +endpoint: str
        +codigo_estado: int
        +nivel() str
        +campos_http() tuple
    }

    class BrowserLog {
        #_navegador: str
        #_tiempo_respuesta: float
        #_session_id: str
        +navegador: str
        +tiempo_respuesta: float
        +session_id: str
        +campos_huella() tuple
        +a_fila() tuple
    }

    class ApiLog {
        #_servicio: str
        #_latencia: float
        #_trace_id: str
        #_mensaje: str
        +servicio: str
        +latencia: float
        +trace_id: str
        +mensaje: str
        +campos_huella() tuple
        +a_fila() tuple
    }

    class AlertLog {
        #_servicio: str
        #_severidad: str
        #_mensaje: str
        #_host: str
        +servicio: str
        +severidad: str
        +mensaje: str
        +host: str
        +nivel() str
        +campos_huella() tuple
        +a_fila() tuple
    }

    class AuditLog {
        #_usuario: str
        #_accion: str
        #_objetivo: str
        #_direccion_ip: str
        +usuario: str
        +accion: str
        +objetivo: str
        +direccion_ip: str
        +nivel() str
        +campos_huella() tuple
        +a_fila() tuple
    }

    LogEntry <|-- HttpLog
    LogEntry <|-- AlertLog
    LogEntry <|-- AuditLog
    HttpLog <|-- BrowserLog
    HttpLog <|-- ApiLog
```

## 2. Estructura interna del índice (`arbol/`)

```mermaid
classDiagram
    class BPlusTree {
        #_raiz: InternalNode | LeafNode
        #_huellas: set
        #_duplicados: int
        +insert(registro) bool
        +search(timestamp) list
        +range_search(desde, hasta) list
        +validar_estructura() bool
        +save(ruta) tuple
        +load(ruta) bool
        +altura() int
        +contar_nodos() int
        +contar_hojas() int
    }

    class InternalNode {
        #_claves: list
        #_hijos: list
        +find_child(clave)
        +insert_separator(indice, clave)
        +split() tuple
        +estructura_consistente() bool
    }

    class LeafNode {
        #_claves: list
        #_registros: list
        #_siguiente: LeafNode
        +insert_record(registro) bool
        +find_exact(clave) list
        +find_range(desde, hasta) list
        +split() tuple
    }

    BPlusTree *-- InternalNode : composición
    BPlusTree *-- LeafNode : composición
    InternalNode o-- InternalNode : hijos
    InternalNode o-- LeafNode : hijos
    LeafNode --> LogEntry : registros
    LeafNode --> LeafNode : siguiente
```

## 3. Componentes del sistema

```mermaid
classDiagram
    class main {
        <<módulo>>
        +ejecutar()
        +cargar_archivo(arbol, parser)
        +buscar_timestamp(arbol)
        +buscar_rango(arbol)
        +paginar_resultados(resultados)
        +exportar_csv(resultados)
        +generar_reportes(arbol, resultados)
        +guardar_estado(arbol)
        +recuperar_estado(arbol)
    }

    class Ingestor {
        +ingestar_archivo(ruta, arbol, parser) tuple
    }

    class LogParser {
        +parse(linea) LogEntry
        -_parsear_browser(campos)
        -_parsear_api(campos)
        -_parsear_alert(campos)
        -_parsear_audit(campos)
    }

    class reportes {
        <<módulo>>
        +reporte_por_servicio(resultados)
        +corte_control_diario(resultados)
        +errores_recurrentes(arbol)
    }

    class LogSenseError {
        <<jerarquía>>
    }
    LogSenseError <|-- UnknownLogFormatError
    LogSenseError <|-- InvalidTimestampError
    LogSenseError <|-- InvalidRecordError
    LogSenseError <|-- DuplicateEntryError
    LogSenseError <|-- StorageCorruptionError
    LogSenseError <|-- RangeNotFoundError

    main ..> Ingestor : usa
    main ..> LogParser : usa
    main ..> BPlusTree : usa
    main ..> reportes : usa
    Ingestor ..> LogParser : usa
    Ingestor ..> BPlusTree : usa
    LogParser ..> BrowserLog : crea
    LogParser ..> ApiLog : crea
    LogParser ..> AlertLog : crea
    LogParser ..> AuditLog : crea
    reportes ..> BPlusTree : consulta
```

## 4. Flujo de ingesta (secuencia)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant M as main.py
    participant I as Ingestor
    participant P as LogParser
    participant T as BPlusTree
    participant E as LogEntry

    U->>M: opción 1 + ruta
    M->>I: ingestar_archivo(ruta, arbol, parser)
    loop cada línea
        I->>P: parse(linea)
        alt válida
            P->>E: instancia subclase
            P-->>I: LogEntry
            I->>T: insert(registro)
        else inválida
            P-->>I: excepción LogSenseError
            I->>I: contabiliza y continúa
        end
    end
    I-->>M: (válidos, inválidos, duplicados, rechazos)
    M-->>U: resumen de carga
```

## Relaciones (resumen para la memoria)

| Relación | Tipo |
|---|---|
| `BPlusTree` → `InternalNode` / `LeafNode` | composición (el árbol posee sus nodos) |
| `InternalNode` → hijos | agregación (referencia nodos) |
| `LeafNode` → `LogEntry` | agregación (la hoja referencia registros) |
| `LeafNode` → `LeafNode` | asociación (`siguiente`, hojas enlazadas) |
| `LogParser` → especializaciones `LogEntry` | dependencia (las instancia) |
| `Ingestor` → `LogParser`, `BPlusTree` | dependencia (los recibe por parámetro) |
| `main` → `Ingestor`, `LogParser`, `BPlusTree`, `reportes` | dependencia (orquestación) |
| `BrowserLog`/`ApiLog` → `HttpLog` → `LogEntry` | herencia |
