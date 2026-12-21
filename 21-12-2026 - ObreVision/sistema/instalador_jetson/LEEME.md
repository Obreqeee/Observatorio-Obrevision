# ObreVision · Instalador para la Jetson

Instala el **panel interactivo con el asistente Quibar** (IA local: Whisper, Qwen2.5 1.5B en llama.cpp compilado
con CUDA para la GPU Orin, y Piper) y el **visor artificial** en la Jetson Orin Nano (Ubuntu 24.04, JetPack 7),
con MySQL 8 local. ObreGestor queda en el PC con Windows y se conecta a esta base por la red, cifrado.

> Preparado y revisado sin una Jetson a mano (sintaxis y lógica). La primera instalación real conviene hacerla
> con tiempo y revisar `obrevision-verificar` al final.

## Antes de empezar

- La Jetson con Internet, conectada a la misma red que el PC de ObreGestor, y **18 GB libres**.
- JetPack completo (CUDA en `/usr/local/cuda`). Si falta `nvcc`, Quibar queda en CPU: `sudo apt install nvidia-jetpack`.
- Copia **la carpeta `Suite_Colbun` completa** a la Jetson (o déjala en un pendrive). Dentro de `sistema/` debe tener
  `panel_interactivo`, `panel_asistente_quibar`, `panel_vision_artificial`, `panel_admin/database`, `preparar_todo.py`,
  `base_datos` e `instalador_jetson`.
- **Base de datos:** se usa el respaldo `sistema/bd*.sql` más reciente (p. ej. `bd-12-12.sql`). Si no hay ninguno
  (repositorio de GitHub), se carga la **base de prueba** `sistema/base_datos/obrevision_db_prueba.sql`.
- **Modelos de Quibar:** si `panel_asistente_quibar/modelos` ya trae Whisper, Qwen y la voz, no se descargan
  (ahorra 1,3 GB). Lo que falte se baja de Hugging Face.
- Pon los videos de respaldo de la cámara en `panel_vision_artificial/videos_contingencia` (opcional).

## Instalar

```bash
cd "/media/$USER/PENDRIVE/Suite_Colbun"     # o donde copiaste la carpeta
sudo bash INSTALAR_JETSON.sh
```

Pide:
1. El **PIN de salida** del panel (6 a 12 números). Al reinstalar se conserva.
2. La **clave de ObreGestor** (mínimo 12 caracteres). Es la que vas a escribir en Windows. No se guarda en texto.

Tarda **1 a 1,5 horas** la primera vez: compilar llama.cpp con CUDA (20-40 min), PyTorch y la exportación del
modelo YOLO a TensorRT son lo más largo. Al reinstalar no se recompila si la versión no cambió.
Si la Jetson trae MariaDB, pregunta antes de apartar sus datos (no los borra) y deja MySQL 8.

Al final, si la sesión gráfica está abierta, **calibra el dibujado del panel**: lo abre unos segundos con cada
modo y pregunta si se vio bien. Si no estaba la sesión abierta, abre **ObreVision Calibrar pantalla** en el menú de aplicaciones.

## Qué queda instalado

| Qué | Dónde / comando |
|---|---|
| Panel interactivo (se abre solo al iniciar sesión) | escritorio: **ObreVision Panel Interactivo** · `obrevision-panel` |
| Panel en modo seguro (si sale en blanco o parpadea) | menú de aplicaciones: **ObreVision Panel (modo seguro)** · `obrevision-panel --seguro` |
| Visor artificial (F8 rendimiento, Esc salir) | escritorio: **ObreVision Visión Artificial** · `obrevision-visor` |
| Elegir el modo de dibujado más fluido | menú de aplicaciones: **ObreVision Calibrar pantalla** · `obrevision-calibrar` |
| Asistente Quibar (se enciende solo con el panel) | `/opt/obrevision/app/panel_asistente_quibar` · motor: `motor_llm/llama-server` |
| Revisar todo (incluye Quibar: librerías, CUDA, modelos) | `obrevision-verificar` |
| Volver a exportar el modelo a TensorRT | `obrevision-tensorrt` |
| Cambiar credenciales o PIN a mano | `obrevision-credenciales panel` / `visor` |
| La IP cambió | `sudo obrevision-red` |
| Certificado para Windows | `/opt/obrevision/para_windows/obrevision-mysql-ca.pem` (y en el pendrive: `instalador_jetson/para_windows/`) |
| Registros | `~/.local/state/obrevision/` · instalación: `/var/log/obrevision-instalador.log` |

## Fluidez del panel (los 20 FPS)

La causa era el modo de dibujado **compat** (`WEBKIT_DISABLE_DMABUF_RENDERER=1`): en WebKitGTK apaga la
aceleración por hardware y todo se dibuja con la CPU. Ahora:

- El panel usa la GPU (`gpu`: DMA-BUF directo, o `shm`: GPU con entrega por memoria compartida). La calibración
  mide los dos (y `gpu-cpu`, `compat`) en esta pantalla y guarda el más fluido. Sin calibrar se usa `shm`.
- No hay ningún tope de FPS. `jetson_clocks` deja CPU, GPU y memoria al máximo y el modo de energía queda en MAXN.
- **Fluidez adaptativa** (`ADAPTAR=1`): el panel mide sus FPS mientras algo se mueve. Si no alcanza el 70 % de la
  frecuencia de la pantalla, cambia solo lo más caro de dibujar por equivalentes planos (primero los
  desenfoques de fondo, después las sombras de las aves que se mueven). Todas las funciones y animaciones
  siguen. `obrevision-panel --sin-adaptar` lo desactiva; la página con `?adaptar=reset` vuelve a empezar.
- `F8` muestra los FPS en el panel. `obrevision-panel --fps` lo deja visible desde el inicio.

## Quibar y la voz

Quibar va igual que en Windows: el panel lo enciende en segundo plano (puerto local 8770) y lo apaga al cerrarse.

- **Escucha:** Whisper Base (pywhispercpp) en la CPU de la Jetson; con `QUIBAR_WHISPER_CUDA=1` se compila para la GPU.
- **Responde:** primero las fichas y el conocimiento de la base (BM25 + validador); para preguntas abiertas,
  Qwen2.5 1.5B Q4_K_M en `llama-server`, compilado en la propia Jetson con CUDA (`sm_87`), con todas las capas en la GPU.
  Si la compilación CUDA falla, queda en CPU y `obrevision-verificar` lo avisa.
- **Habla:** Piper es_MX-claude-high (tono 1,14, velocidad 1,04). Los comandos del modo por voz siguen con Vosk.
- La primera pregunta tras encender tarda unos segundos más mientras carga los modelos.
- Sin Quibar (`QUIBAR=0`), el panel habla igual con Piper local y el refugio avisa que no está disponible.

## ObreGestor desde Windows

En el PC: `INSTALAR_WINDOWS.bat jetson`. Pide el servidor (`<nombre-de-la-jetson>.local` o su IP), el
certificado `obrevision-mysql-ca.pem` y la clave de ObreGestor. La cuenta `obregestor_app` solo entra desde la
red local y con TLS verificado. Conviene fijar la IP de la Jetson en el router (reserva DHCP).

## Opciones (instalador.env)

`BD_RESPALDO` (auto / prueba / archivo), `QUIBAR`, `QUIBAR_GPU`, `QUIBAR_LLAMA_TAG`, `QUIBAR_WHISPER_CUDA`,
`RED_OBREGESTOR` (auto / no / 192.168.0.%), `BD_SI_EXISTE` (preguntar / conservar / reemplazar), `RENDER`, `ADAPTAR`,
`TORCH_INDEX_URL` y versiones, `EXPORTAR_TENSORRT`, `MAXN`, `JETSON_CLOCKS`, `AUTOINICIO_PANEL`, `KIOSCO`,
`AUTOLOGIN`. Otras órdenes: `--si` (sin preguntas), `--revisar`, `--sin-bd`, `--solo-app` (solo actualiza el
código). Desinstalar: `sudo bash /opt/obrevision/instalador/desinstalar.sh`.

## Usuarios de la base de prueba

Solo si se cargó `obrevision_db_prueba.sql` (para ObreGestor desde Windows):

| Usuario | Clave | Rol |
|---|---|---|
| `guia.prueba` | `Guia#Prueba2026` | Guía (admin) |
| `desarrollador.prueba` | `Dev#Prueba2026` | Desarrollador |

Son cuentas de prueba públicas: cámbialas o desactívalas antes de usar el sistema con visitantes.
