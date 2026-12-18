# Despliegue de Log Sense en AWS EC2

Guía para ejecutar Log Sense en una instancia EC2 con Ubuntu.
La aplicación es de consola y no requiere puertos de red entrantes.

## 1. Requisitos previos

- Cuenta de AWS con permisos para EC2.
- Par de claves `.pem` para SSH (se genera al lanzar la instancia).
- Git instalado localmente para clonar el repositorio (o subir los
  archivos por `scp`).

## 2. Lanzar la instancia

1. AWS Console → **EC2** → **Launch instance**.
2. **Name**: `log-sense`.
3. **AMI**: Ubuntu Server 22.04 LTS (o superior).
4. **Instance type**: `t2.micro` (suficiente: la app no usa servicios
   externos ni base de datos).
5. **Key pair**: crear o seleccionar una para SSH.
6. **Network settings**: Security Group nuevo sin reglas inbound
   adicionales — solo SSH (22) es necesario para administrar la
   instancia. La aplicación no expone servicios de red.
7. **Storage**: 8 GB gp3 por defecto es suficiente.
8. **Launch instance** y anotar la **IPv4 pública**.

## 3. Conectarse y obtener el código

```bash
chmod 400 tu-clave.pem
ssh -i tu-clave.pem ubuntu@<IP_PUBLICA>
```

Dentro de la instancia:

```bash
sudo apt-get update
sudo apt-get install -y git python3

git clone https://github.com/marcelomaffei-code/TP-final-Log-Sense-v3.git
cd TP-final-Log-Sense-v3
```

Si el repositorio es privado, clone con token o suba el proyecto por
`scp`:

```bash
scp -i tu-clave.pem -r ./* ubuntu@<IP_PUBLICA>:~/log-sense/
```

## 4. Instalación y ejecución

```bash
chmod +x install.sh start_service.sh

./install.sh        # verifica Python >= 3.11 (sin dependencias externas)
./start_service.sh  # corrida de extremo a extremo no interactiva
```

`start_service.sh` ejecuta `prueba_general.py` y
`prueba_persistencia.py`, que ejercitan ingesta, búsqueda por rango,
reportes, persistencia y validación del árbol.

## 5. Uso interactivo

Para la consola completa:

```bash
python3 main.py
```

- Cargar datos: opción `1` → `datos/datos_ejemplo.csv` o
  `datos/datos_grande.csv`.
- Buscar rango: opción `3` → `2026-01-10` a `2026-01-12`.
- Reportes, paginación, exportación CSV: opciones `4`, `5`, `6`.
- Persistencia: opciones `7` y `8` (`logs.db` queda en el directorio).

## 6. Prueba de carga (capítulo 9.2)

La consigna exige medición con al menos 50.000 registros:

```bash
python3 load_test.py 50000
```

El resultado queda en la salida estándar y sirve como evidencia para la
memoria técnica (tiempos de carga, altura, nodos, hojas y búsquedas).

## 7. Notas

- **Compatibilidad Linux**: el proyecto usa solo la biblioteca
  estándar de Python; no hay dependencias que instalar.
- **Estado**: `logs.db` es un snapshot local del árbol. No se
  sincroniza entre reinicios de la instancia salvo que se guarde con
  la opción 7.
- **Detener la instancia**: desde la consola EC2 → *Instance state* →
  *Stop* (evita cargos por horas de cómputo).
- **JSON como alternativa**: la persistencia actual usa `pickle`;
  JSON queda documentado como alternativa en el README si se requiere
  un formato portable.
