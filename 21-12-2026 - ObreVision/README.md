# ObreVision IA · Suite Colbún

Sistema de exhibición y monitoreo de aves para el **Centro de Visitantes Angostura (Colbún)**.
Proyecto de Título · Ingeniería en Informática · INACAP Sede Los Ángeles · 2026.

Equipo: Ariel Gutiérrez Arias, Sebastián Obreque Bascur y Sergio Ibacache Parra. Profesor guía: Jonathan Garrido.

| Componente | Carpeta | Qué hace |
|---|---|---|
| Panel interactivo | `sistema/panel_interactivo` | Kiosco táctil para visitantes: fichas de aves, cantos, minijuegos, accesibilidad y modo por voz para personas ciegas. |
| Quibar (asistente IA) | `sistema/panel_asistente_quibar` | Responde por voz y chat con IA local (Whisper + Qwen2.5 + Piper). Lo abre el panel. |
| Visión artificial | `sistema/panel_vision_artificial` | Detecta aves en vivo con YOLO26m (8 especies + «otra_ave») y registra avistamientos. |
| ObreGestor | `sistema/panel_admin` | Administración: especies, contenido, usuarios, auditoría, respaldos y Quibar. |
| Base de datos | MySQL 8.4 (`obrevision_db`) | 29 tablas compartidas por los cuatro componentes. |

Todo funciona **sin Internet** una vez instalado (Internet solo para la instalación).

## Requisitos (Windows)

- Windows 10/11 de 64 bits, procesador x64 con AVX2, 8 GB de RAM (16 GB recomendados) y 15 GB libres en `C:` (25 GB recomendados).
- Python 3.11 de 64 bits (python.org). Si falta, el instalador ofrece instalarlo con WinGet.
- MySQL Community Server 8.4 LTS (o 8.0) con la clave de `root`.
- Microsoft Edge WebView2 Runtime (viene con Windows 11).
- Opcional: GPU NVIDIA con controlador actualizado (YOLO y Quibar la usan si está).

## Documentación

- `docs/ObreVision_Manual_Tecnico_Instalacion.pdf`: requisitos, arquitectura, instalación y solución de errores.
- `docs/ObreVision_Base_de_Datos.pdf`: modelo entidad-relación, diccionario de datos y datos de prueba.
- `docs/ObreVision_Proyecto_y_Tecnologias.pdf`: estructura, código fuente, tecnologías y dependencias.

## Instalación

1. Descarga el repositorio (Code → Download ZIP, o `git clone`) y descomprímelo, por ejemplo en `C:\Suite_Colbun`.
2. Doble clic en **`INSTALAR_WINDOWS.bat`**.
   - Copia el sistema a `C:\ObreVision` (ruta corta y sin tildes).
   - Crea el entorno de Python de cada componente y descarga lo que falta (PyTorch, modelos de Quibar, Vosk).
   - Si la base `obrevision_db` no existe, importa `sistema/base_datos/obrevision_db_prueba.sql`.
   - Crea las cuentas de servicio de MySQL con claves al azar, guardadas cifradas (DPAPI), y pide el PIN de salida del kiosco.
   - Deja 3 accesos en el Escritorio: Panel interactivo, Panel administrativo y Visión artificial.
3. `MANTENIMIENTO.bat` permite verificar, reparar entornos, reconfigurar la base o rehacer los accesos.

Funciona aunque el usuario de Windows tenga tildes o eñes: el instalador usa sus propias carpetas temporales.

## Usuarios de prueba (ObreGestor)

| Rol | Usuario |
|---|---|
| Guía (`admin`) | `guia.prueba` |
| Desarrollador (`obregestor_admin`) | `desarrollador.prueba` |

Las contraseñas están en `docs/ObreVision_Base_de_Datos.pdf` (sección 9). Cámbialas o desactiva estas cuentas en producción.

## Estructura

```
INSTALAR_WINDOWS.bat      instalación o actualización en Windows
MANTENIMIENTO.bat         verificar, reparar, base de datos y accesos
INSTALAR_JETSON.sh        instalación en NVIDIA Jetson (Linux)
docs/                     manual técnico, base de datos (diagramas ER y diccionario) y tecnologías
sistema/
  base_datos/             base de prueba (estructura + datos) y usuarios de prueba
  instalador/windows/     instalar.py y conectar_jetson.py
  instalador_jetson/      instalador para Jetson Orin Nano
  iconos_acceso_rapido/   íconos de los accesos del Escritorio
  panel_interactivo/      app/ (Python), static/ (HTML, CSS, JS), contenido/ (imágenes y cantos)
  panel_asistente_quibar/ Quibar: nlu/, recuperacion/, generacion/, stt/, tts/, evaluacion/
  panel_vision_artificial/ main.py, services/, web/, assets/models/best.pt, videos_contingencia/
  panel_admin/            ObreGestor: app/, static/, database/ (scripts SQL y migraciones)
  preparar_todo.py        base de datos, cuentas de servicio, credenciales y PIN
```

## Licencias de terceros

YOLO (Ultralytics) se distribuye bajo AGPL-3.0; Qwen2.5 bajo Apache-2.0; whisper.cpp y llama.cpp bajo MIT;
las voces Piper según su ficha en Hugging Face; los cantos de aves según `sistema/panel_interactivo/creditos/cantos_creditos.csv`.
