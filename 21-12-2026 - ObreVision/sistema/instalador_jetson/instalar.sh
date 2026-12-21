#!/usr/bin/env bash
# =====================================================================================================
#  ObreVision — Instalador para la Jetson Orin Nano (Ubuntu 24.04, JetPack 7, aarch64), CON Internet.
#
#  Instala el panel interactivo (con el asistente Quibar y su IA local: Whisper, Qwen2.5 en llama.cpp con
#  CUDA y Piper) y el visor artificial, más MySQL local con acceso por la red (cifrado TLS) para ObreGestor,
#  que queda en el PC con Windows.
#
#  Uso (desde la carpeta Suite_Colbun copiada a la Jetson, p. ej. en un pendrive):
#     sudo bash INSTALAR_JETSON.sh            instalación o actualización completa
#     sudo bash INSTALAR_JETSON.sh --si       sin preguntas (usa instalador.env)
#     sudo bash INSTALAR_JETSON.sh --revisar  solo revisa el equipo y la carpeta, no instala
#     sudo bash INSTALAR_JETSON.sh --sin-bd   no toca MySQL ni las credenciales
#     sudo bash INSTALAR_JETSON.sh --solo-app actualiza solo el código (entornos y BD intactos)
#  Configuración: sistema/instalador_jetson/instalador.env
# =====================================================================================================
set -Eeuo pipefail
umask 022
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ORIGEN="$(cd "$AQUI/.." && pwd)"
# shellcheck source=lib/comun.sh
source "$AQUI/lib/comun.sh"
# shellcheck source=lib/tls_mysql.sh
source "$AQUI/lib/tls_mysql.sh"

ARCHIVO_ENV="$AQUI/instalador.env"
CONFIRMADO=0; SOLO_REVISAR=0; SIN_BD=0; SOLO_APP=0
ARGS=("$@")
while [[ $# -gt 0 ]]; do
  case "$1" in
    -y|--si) CONFIRMADO=1; shift ;;
    --revisar) SOLO_REVISAR=1; shift ;;
    --sin-bd) SIN_BD=1; shift ;;
    --solo-app) SOLO_APP=1; shift ;;
    --env) ARCHIVO_ENV="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"; shift 2 ;;
    -h|--ayuda) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1 (usa --ayuda)"; exit 2 ;;
  esac
done
if [[ $EUID -ne 0 ]]; then
  echo "Se necesitan permisos de administrador; se pedirá tu contraseña."
  exec sudo -E bash "$0" "${ARGS[@]}"
fi

REGISTRO=/var/log/obrevision-instalador.log
{ echo; echo "=================== $(date '+%F %T') instalar.sh ${ARGS[*]:-}"; } >>"$REGISTRO"
trap 'error "Falló la línea $LINENO: $BASH_COMMAND"; echo "    Registro: $REGISTRO" >&2' ERR
cargar_env "$ARCHIVO_ENV"

DEST="${DIRECTORIO_INSTALACION:-/opt/obrevision}"
APPD="$DEST/app"
DB="${MYSQL_BASE:-obrevision_db}"
PUERTO_DB="${MYSQL_PUERTO:-3306}"
PY_SISTEMA=/usr/bin/python3
export DEBIAN_FRONTEND=noninteractive
PENDIENTES=(); IMPORTO_PRUEBA=0
pendiente() { aviso "$*"; PENDIENTES+=("$*"); }

U="${OBREVISION_USUARIO:-${SUDO_USER:-}}"
[[ -n "$U" && "$U" != root ]] || morir "Ejecuta con sudo desde tu usuario (o define OBREVISION_USUARIO en instalador.env). Los paneles no deben correr como root."
id "$U" >/dev/null 2>&1 || morir "El usuario '$U' no existe."
HOME_U="$(getent passwd "$U" | cut -d: -f6)"
GRUPO_U="$(id -gn "$U")"
como_usuario() {
  runuser -u "$U" -- env -i HOME="$HOME_U" USER="$U" LOGNAME="$U" PATH=/usr/local/bin:/usr/bin:/bin \
    LANG=C.UTF-8 PYTHONNOUSERSITE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 "$@"
}

# =====================================================================================================
comprobar_equipo() {
  titulo "1. Comprobando la Jetson"
  [[ "$(uname -m)" == aarch64 ]] || morir "Este equipo es $(uname -m); el instalador es para la Jetson (aarch64)."
  local ver; ver="$(version_ubuntu)"
  [[ "$ver" == 24.04 ]] && ok "Ubuntu $ver aarch64" || aviso "Ubuntu $ver (el instalador se preparó para 24.04)"
  if es_jetson; then ok "Jetson: $(head -n1 /etc/nv_tegra_release 2>/dev/null | cut -c1-70)"
  else aviso "No se detectó una Jetson: PyTorch y TensorRT pueden no tener GPU."; fi
  ok "$(awk '/MemTotal/{printf "%.1f GB de RAM", $2/1048576}' /proc/meminfo), $(nproc) núcleos"
  local base="$DEST" libre
  while [[ ! -d "$base" ]]; do base="$(dirname "$base")"; done
  libre="$(df --output=avail -BG "$base" | tail -n1 | tr -dc 0-9)"
  local minimo=12; es_si "${QUIBAR:-1}" && minimo=18
  ((libre >= minimo)) || morir "Hay ${libre} GB libres; se necesitan al menos ${minimo} GB (PyTorch, modelos de Quibar, llama.cpp, MySQL)."
  ok "Espacio libre: ${libre} GB"
  if curl -fsS --max-time 10 -o /dev/null https://pypi.org/simple/pip/; then ok "Internet disponible"
  else morir "No hay Internet (este instalador descarga paquetes de Ubuntu, PyTorch, llama.cpp y lo que falte de Quibar)."; fi
  ok "Usuario del kiosco: $U ($HOME_U)"
}

comprobar_origen() {
  titulo "2. Revisando la carpeta del proyecto"
  info "Origen: $ORIGEN"
  [[ -f "$ORIGEN/panel_interactivo/app/desktop.py" ]] || morir "Falta panel_interactivo junto a instalador_jetson."
  [[ -f "$ORIGEN/panel_vision_artificial/main.py" ]] || morir "Falta panel_vision_artificial junto a instalador_jetson."
  [[ -f "$ORIGEN/preparar_todo.py" ]] || morir "Falta preparar_todo.py (de ahí salen los permisos de las cuentas)."
  [[ -f "$ORIGEN/panel_vision_artificial/assets/models/best.pt" ]] || morir "Falta panel_vision_artificial/assets/models/best.pt"
  ok "Panel interactivo y visor artificial"
  [[ -d "$ORIGEN/panel_interactivo/modelos" ]] && compgen -G "$ORIGEN/panel_interactivo/modelos/vosk-model*" >/dev/null \
    && ok "Modelo Vosk (comandos del modo por voz)" || pendiente "Falta panel_interactivo/modelos/vosk-model-small-es-0.42"
  # auto = el bd*.sql más reciente de la carpeta del proyecto (o el nombre que diga BD_RESPALDO).
  # Si no hay ninguno (repositorio recién descargado) se usa la base de prueba base_datos/obrevision_db_prueba.sql.
  BASE_PRUEBA="$ORIGEN/base_datos/obrevision_db_prueba.sql"
  if [[ -z "${BD_RESPALDO:-}" || "${BD_RESPALDO}" == auto ]]; then
    RESPALDO="$(ls -t "$ORIGEN"/bd*.sql 2>/dev/null | head -n1 || true)"
    [[ -n "$RESPALDO" ]] || RESPALDO="$BASE_PRUEBA"
  elif [[ "${BD_RESPALDO}" == prueba ]]; then
    RESPALDO="$BASE_PRUEBA"
  else
    RESPALDO="$(ruta_abs "$ORIGEN" "$BD_RESPALDO")"
  fi
  if [[ -f "$RESPALDO" ]]; then
    local cab; cab="$(head -c 2 "$RESPALDO" | od -An -tx1 | tr -d ' ')"
    [[ "$cab" != fffe && "$cab" != feff ]] || morir "El respaldo $RESPALDO está en UTF-16; expórtalo de nuevo con mysqldump."
    ok "Respaldo de la base: $(basename "$RESPALDO") ($(du -h "$RESPALDO" | cut -f1))"
    [[ "$RESPALDO" == "$BASE_PRUEBA" ]] && info "Es la base de PRUEBA (17 especies, usuarios guia.prueba y desarrollador.prueba)."
  else
    RESPALDO=""; aviso "No hay respaldo de la base (bd*.sql ni base_datos/obrevision_db_prueba.sql); solo sirve si la base ya existe en la Jetson."
  fi
  # Asistente Quibar (parte del panel interactivo)
  QUIBAR_ORIGEN=0
  if ! es_si "${QUIBAR:-1}"; then
    info "Asistente Quibar: omitido (QUIBAR=0). El panel hablará con Piper sin el asistente."
  elif [[ -f "$ORIGEN/panel_asistente_quibar/iniciar.py" && -f "$ORIGEN/panel_asistente_quibar/requirements.txt" ]]; then
    QUIBAR_ORIGEN=1; ok "Asistente Quibar (panel_asistente_quibar)"
    local m falta=()
    for m in ggml-base.bin qwen2.5-1.5b-instruct-q4_k_m.gguf es_MX-claude-high.onnx; do
      [[ -s "$ORIGEN/panel_asistente_quibar/modelos/$m" ]] || falta+=("$m")
    done
    ((${#falta[@]})) && info "Modelos de Quibar que se descargarán: ${falta[*]} (hasta 1,3 GB)" \
      || ok "Modelos de Quibar en la carpeta (Whisper, Qwen2.5 1.5B, voz Piper)"
  else
    pendiente "Falta panel_asistente_quibar: el refugio de Quibar quedará sin asistente."
  fi
  VOZ_ORIGEN=""
  for f in "$ORIGEN/panel_asistente_quibar/modelos/es_MX-claude-high.onnx" "$ORIGEN/panel_interactivo/modelos/piper/es_MX-claude-high.onnx"; do
    [[ -s "$f" && -s "$f.json" ]] && { VOZ_ORIGEN="$f"; break; }
  done
  [[ -n "$VOZ_ORIGEN" ]] && ok "Voz de Quibar (Piper es_MX-claude-high) en la carpeta" || info "La voz de Quibar se descargará (63 MB)."
}

# =====================================================================================================
PIN=""; CLAVE_ADMIN=""; SUBRED=""; CIDR=""
leer_oculto() {   # variable mensaje
  local a b
  while :; do
    read -rsp "    $2: " a </dev/tty; echo
    read -rsp "    Repite: " b </dev/tty; echo
    [[ "$a" == "$b" ]] && { printf -v "$1" '%s' "$a"; return 0; }
    aviso "No coinciden."
  done
}
pin_valido() {
  [[ "$1" =~ ^[0-9]{6,12}$ ]] || return 1
  [[ "$(fold -w1 <<<"$1" | sort -u | wc -l)" -ge 3 ]] || return 1
  [[ ! "$1" =~ ^(123456|12345678|123456789|987654|654321)$ ]]
}
preguntas() {
  ((SIN_BD || SOLO_APP)) && return 0
  titulo "3. Datos para la instalación"
  # Red de ObreGestor
  if [[ "${RED_OBREGESTOR:-auto}" == no ]]; then
    info "ObreGestor por red: desactivado (RED_OBREGESTOR=no). MySQL solo escuchará en esta Jetson."
  else
    local ip pref
    read -r ip pref < <(ip_principal || echo "")
    if [[ "${RED_OBREGESTOR:-auto}" == auto ]]; then
      [[ -n "$ip" ]] || morir "No encuentro la IP de la Jetson. Conéctala a la red o define RED_OBREGESTOR en instalador.env."
      if [[ "$pref" == 16 ]]; then SUBRED="${ip%.*.*}.%"; CIDR="${ip%.*.*}.0.0/16"
      else SUBRED="${ip%.*}.%"; CIDR="${ip%.*}.0/24"; fi
    else
      SUBRED="$RED_OBREGESTOR"; CIDR="${RED_OBREGESTOR_CIDR:-}"
    fi
    [[ "$SUBRED" =~ ^[0-9.%]+$ ]] || morir "RED_OBREGESTOR inválido: $SUBRED (ejemplo: 192.168.1.%)"
    ok "ObreGestor podrá conectarse desde la red $SUBRED (IP de la Jetson: ${ip:-?}, TLS obligatorio)"
  fi
  # Base ya existente en la Jetson (de una instalación anterior): ¿se reemplaza por el respaldo nuevo?
  REEMPLAZAR_BD=0
  if [[ "${BD_SI_EXISTE:-preguntar}" == reemplazar ]]; then
    REEMPLAZAR_BD=1
  elif [[ -d "/var/lib/mysql/$DB" && -n "$RESPALDO" && "${BD_SI_EXISTE:-preguntar}" == preguntar && $CONFIRMADO == 0 ]]; then
    info "Esta Jetson ya tiene la base $DB (de una instalación anterior)."
    read -rp "    ¿Reemplazarla por $(basename "$RESPALDO")? La actual se respalda antes. [S/n] " r </dev/tty
    [[ "${r,,}" =~ ^n ]] || REEMPLAZAR_BD=1
  fi
  ((REEMPLAZAR_BD)) && ok "La base se cargará desde $(basename "$RESPALDO") (respaldando la actual si existe)"
  # PIN de salida: se conserva el actual si ya hay perfil guardado.
  if [[ -s "$APPD/panel_interactivo/runtime/configuracion/credenciales/interactivo.json" ]] && \
     ! es_si "${CAMBIAR_PIN:-0}"; then
    ok "PIN de salida: se conserva el actual (CAMBIAR_PIN=1 para cambiarlo)"
  elif [[ -n "${OBREVISION_PIN_SALIDA:-}" ]]; then
    pin_valido "$OBREVISION_PIN_SALIDA" || morir "OBREVISION_PIN_SALIDA debe tener 6 a 12 dígitos, al menos 3 distintos y no ser obvio."
    PIN="$OBREVISION_PIN_SALIDA"; ok "PIN tomado de instalador.env (bórralo del archivo al terminar)"
  else
    [[ -t 0 || -r /dev/tty ]] || morir "Sin consola para pedir el PIN: define OBREVISION_PIN_SALIDA en instalador.env."
    info "PIN para salir del modo kiosco del panel (6 a 12 números; sin MySQL también sirve 123456)."
    while :; do leer_oculto PIN "PIN de salida (no se muestra)"; pin_valido "$PIN" && break
      aviso "PIN inválido: 6 a 12 dígitos, al menos 3 distintos, sin secuencias obvias."; done
    ok "PIN registrado"
  fi
  # Clave de ObreGestor por red (se escribe igual después en Windows).
  if [[ -n "$SUBRED" ]]; then
    if [[ -f "$DEST/.obregestor_red" ]] && ! es_si "${CAMBIAR_CLAVE_OBREGESTOR:-0}"; then
      ok "Cuenta de ObreGestor por red: se conserva (CAMBIAR_CLAVE_OBREGESTOR=1 para cambiar la clave)"
    else
      [[ -r /dev/tty ]] || morir "Sin consola para pedir la clave de ObreGestor (ejecuta el instalador en una terminal)."
      info "Clave para que ObreGestor (PC con Windows) entre a esta base. Mínimo 12 caracteres."
      info "La escribirás igual en Windows con INSTALAR_WINDOWS.bat jetson. No se guarda en texto en la Jetson."
      while :; do leer_oculto CLAVE_ADMIN "Clave de ObreGestor"; ((${#CLAVE_ADMIN} >= 12)) && break
        aviso "Muy corta: usa al menos 12 caracteres."; done
      ok "Clave de ObreGestor registrada"
    fi
  fi
}

# =====================================================================================================
instalar_apt() {
  titulo "4. Paquetes del sistema"
  preparar_mysql_servidor
  ejecutar apt-get update || pendiente "apt-get update tuvo errores (se sigue con lo disponible)"
  local paquetes=() p
  while read -r p; do
    ((SIN_BD)) && [[ "$p" == mysql-server-8.0 ]] && continue
    paquetes+=("$p")
  done < <(leer_lista "$AQUI/requisitos/apt.txt")
  ejecutar apt-get install -y --no-install-recommends "${paquetes[@]}" || morir "No se pudieron instalar los paquetes del sistema (ver registro)."
  ok "${#paquetes[@]} paquetes del sistema"
  while read -r p; do
    if apt-cache show "$p" >/dev/null 2>&1; then
      ejecutar apt-get install -y --no-install-recommends "$p" && ok "$p" || aviso "$p no se pudo instalar"
    else
      info "$p no está en los repositorios (opcional)"
    fi
  done < <(leer_lista "$AQUI/requisitos/apt-opcional.txt")
}

# MySQL 8 no abre datos de MariaDB: si la Jetson trae MariaDB (o MySQL quedó "congelado"), se apartan sus
# datos (no se borran) y se deja MySQL 8 limpio. Es lo que detuvo la primera instalación en la Jetson.
preparar_mysql_servidor() {
  ((SIN_BD || SOLO_APP)) && return 0
  local mariadb=0
  dpkg -l 'mariadb-server*' 2>/dev/null | grep -q '^ii' && mariadb=1
  [[ -f /etc/mysql/FROZEN ]] && mariadb=1
  if [[ -d /var/lib/mysql && ! -e /var/lib/mysql/mysql.ibd ]] && compgen -G "/var/lib/mysql/aria_log*" >/dev/null; then mariadb=1; fi
  ((mariadb)) || return 0
  aviso "Hay MariaDB (o MySQL quedó congelado por datos de MariaDB). Se reemplaza por MySQL 8."
  if ((CONFIRMADO == 0)); then
    read -rp "    ¿Apartar los datos de MariaDB (no se borran) e instalar MySQL 8? [s/N] " r </dev/tty
    es_si "$r" || morir "Cancelado: ObreVision necesita MySQL 8."
  fi
  systemctl stop mariadb mysql 2>/dev/null || true
  if [[ -d /var/lib/mysql && ! -e /var/lib/mysql/mysql.ibd ]]; then
    local aparte; aparte="/var/lib/mysql.mariadb-$(date +%Y%m%d-%H%M%S)"
    mv /var/lib/mysql "$aparte" && ok "Datos de MariaDB apartados en $aparte"
  fi
  ejecutar apt-get purge -y 'mariadb-server*' 'mariadb-client*' galera-4 2>/dev/null || true
  rm -f /etc/mysql/FROZEN
  ok "MariaDB retirado"
}

asegurar_mysql_activo() {
  systemctl enable mysql >/dev/null 2>&1 || true
  if ! systemctl restart mysql >>"$REGISTRO" 2>&1; then
    if [[ ! -d /var/lib/mysql/mysql ]]; then
      info "Inicializando los datos de MySQL 8..."
      install -d -o mysql -g mysql -m 0750 /var/lib/mysql
      ejecutar mysqld --initialize-insecure --user=mysql --datadir=/var/lib/mysql || morir "No se pudo inicializar MySQL."
      systemctl restart mysql >>"$REGISTRO" 2>&1 || morir "MySQL no arranca (journalctl -u mysql)."
      mysql --protocol=socket -uroot --skip-password -e "ALTER USER 'root'@'localhost' IDENTIFIED WITH auth_socket" >>"$REGISTRO" 2>&1 || true
    else
      morir "MySQL no arranca con la configuración (journalctl -u mysql; /var/log/mysql/error.log)."
    fi
  fi
  local i; for i in $(seq 1 60); do mysqladmin --protocol=socket ping >/dev/null 2>&1 && break; sleep 1; done
}

MYSQL_ROOT=(); MYSQLDUMP_ROOT=()
conectar_root() {
  if mysql --protocol=socket -uroot -e 'SELECT 1' >/dev/null 2>&1; then
    MYSQL_ROOT=(mysql --protocol=socket -uroot --default-character-set=utf8mb4)
    MYSQLDUMP_ROOT=(mysqldump --protocol=socket -uroot)
  elif [[ -f /etc/mysql/debian.cnf ]] && mysql --defaults-file=/etc/mysql/debian.cnf -e 'SELECT 1' >/dev/null 2>&1; then
    MYSQL_ROOT=(mysql --defaults-file=/etc/mysql/debian.cnf --default-character-set=utf8mb4)
    MYSQLDUMP_ROOT=(mysqldump --defaults-file=/etc/mysql/debian.cnf)
    export OBV_MYSQL_DEFAULTS=/etc/mysql/debian.cnf
  else
    morir "No puedo entrar a MySQL como administrador (root tiene contraseña). Arreglo:
    sudo mysql -uroot -p   y luego   ALTER USER 'root'@'localhost' IDENTIFIED WITH auth_socket;"
  fi
}
sql_root() { "${MYSQL_ROOT[@]}" -N -B "$@"; }

# =====================================================================================================
copiar_aplicacion() {
  titulo "5. Copiando el panel interactivo, Quibar y el visor artificial a $APPD"
  mkdir -p "$APPD" "$DEST/bin" "$DEST/instalador" "$DEST/para_windows"
  limpiar_instalacion_anterior
  # Si el panel o el visor están abiertos, se cierran antes de reemplazar su código.
  pkill -TERM -u "$U" -f 'panel_interactivo/\.venv/bin/python.* -m app\.desktop' 2>/dev/null && sleep 2 || true
  pkill -TERM -u "$U" -f 'panel_vision_artificial/\.venv/bin/python.* main\.py' 2>/dev/null || true
  pkill -TERM -u "$U" -f 'panel_asistente_quibar/\.venv/bin/python.* iniciar\.py' 2>/dev/null || true
  pkill -TERM -u "$U" -f 'panel_asistente_quibar/motor_llm/llama-server' 2>/dev/null || true
  # Cámara, GPU (CUDA) y micrófono: el usuario necesita estos grupos (runuser los toma de inmediato).
  local grupos=video,audio; getent group render >/dev/null && grupos+=,render
  usermod -aG "$grupos" "$U" && ok "$U en los grupos ${grupos//,/, } (cámara, GPU, micrófono)"
  local ex=(--exclude .venv --exclude '.venv.*' --exclude __pycache__ --exclude runtime --exclude tests
            --exclude '*.pyc' --exclude registros)
  rsync -a --delete "${ex[@]}" --exclude contenido --exclude 'modelos/piper' "$ORIGEN/panel_interactivo/" "$APPD/panel_interactivo/"
  # Contenido: se suma sin borrar lo que el panel ya recibió desde ObreGestor.
  rsync -a "$ORIGEN/panel_interactivo/contenido/" "$APPD/panel_interactivo/contenido/"
  rsync -a --delete "${ex[@]}" --exclude videos_contingencia --exclude 'assets/models/best.engine*' --exclude .env \
    "$ORIGEN/panel_vision_artificial/" "$APPD/panel_vision_artificial/"
  mkdir -p "$APPD/panel_vision_artificial/videos_contingencia"
  # Asistente Quibar: código sin lo de Windows (.bat, motor_llm con .exe/.dll). modelos/ y datos/ se suman
  # sin borrar (datos/ recibe las fichas y el conocimiento que manda ObreGestor).
  if ((QUIBAR_ORIGEN)); then
    local QO="$ORIGEN/panel_asistente_quibar" QD="$APPD/panel_asistente_quibar"
    rsync -a --delete "${ex[@]}" --exclude modelos --exclude motor_llm --exclude datos --exclude '*.bat' \
      --exclude instalar_jetson.sh "$QO/" "$QD/"
    mkdir -p "$QD/modelos" "$QD/datos" "$QD/motor_llm"
    [[ -d "$QO/datos" ]] && rsync -a "$QO/datos/" "$QD/datos/"
    [[ -d "$QO/modelos" ]] && rsync -a --exclude '*.parcial' --exclude 'LEEME*' "$QO/modelos/" "$QD/modelos/"
    ok "Asistente Quibar copiado (modelos: $(du -sh "$QD/modelos" 2>/dev/null | cut -f1))"
  fi
  [[ -d "$ORIGEN/panel_vision_artificial/videos_contingencia" ]] && \
    rsync -a "$ORIGEN/panel_vision_artificial/videos_contingencia/" "$APPD/panel_vision_artificial/videos_contingencia/"
  # El .env del visor (opciones, sin claves) se copia solo si no existe uno propio de la Jetson.
  [[ -f "$ORIGEN/panel_vision_artificial/.env" && ! -f "$APPD/panel_vision_artificial/.env" ]] && \
    cp "$ORIGEN/panel_vision_artificial/.env" "$APPD/panel_vision_artificial/.env"
  # Voz de Quibar para el panel (Piper local).
  local voz="$APPD/panel_interactivo/modelos/piper"
  mkdir -p "$voz"
  if [[ ! -s "$voz/es_MX-claude-high.onnx" || ! -s "$voz/es_MX-claude-high.onnx.json" ]]; then
    if [[ -n "$VOZ_ORIGEN" ]]; then
      cp -f "$VOZ_ORIGEN" "$VOZ_ORIGEN.json" "$voz/"
    else
      local hf=https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_MX/claude/high
      curl -fL --retry 3 -o "$voz/es_MX-claude-high.onnx.part" "$hf/es_MX-claude-high.onnx" >>"$REGISTRO" 2>&1 \
        && curl -fL --retry 3 -o "$voz/es_MX-claude-high.onnx.json" "$hf/es_MX-claude-high.onnx.json" >>"$REGISTRO" 2>&1 \
        && mv "$voz/es_MX-claude-high.onnx.part" "$voz/es_MX-claude-high.onnx" \
        || pendiente "No se pudo descargar la voz de Quibar: el panel usará espeak-ng."
    fi
  fi
  [[ -s "$voz/es_MX-claude-high.onnx" ]] && ok "Voz de Quibar lista para el panel"
  # Íconos de los accesos (los mismos de Windows).
  mkdir -p "$DEST/iconos"
  if compgen -G "$ORIGEN/iconos_acceso_rapido/*.png" >/dev/null; then
    cp -f "$ORIGEN"/iconos_acceso_rapido/*.png "$DEST/iconos/" && ok "Íconos de acceso rápido"
  else
    aviso "No está la carpeta iconos_acceso_rapido: los accesos usarán un ícono genérico."
  fi
  # Herramientas del instalador (para obrevision-red, verificar, desinstalar).
  rsync -a --delete --exclude para_windows "$AQUI/" "$DEST/instalador/"
  install -m 0755 "$AQUI"/bin/obrevision-* "$DEST/bin/"
  cp -f "$ORIGEN/preparar_todo.py" "$DEST/instalador/preparar_todo.py"
  mkdir -p "$DEST/instalador/sql"
  cp -f "$ORIGEN"/panel_admin/database/{actualizar_especies.sql,asistente_modo_ciego.sql,asistente_quibar.sql} "$DEST/instalador/sql/" 2>/dev/null || true
  chown -R root:root "$DEST/instalador" "$DEST/bin"
  chown -R "$U:$GRUPO_U" "$APPD"
  local b; for b in "$DEST"/bin/obrevision-*; do ln -sfn "$b" "/usr/local/bin/$(basename "$b")"; done
  ok "Código copiado (contenido recibido y credenciales anteriores se conservan)"
}

# Lanzadores y autoinicio de la versión anterior (que forzaba el dibujo por CPU a ~20 FPS).
limpiar_instalacion_anterior() {
  local f quitados=0
  for f in /usr/local/bin/obrevision-interactivo /usr/local/bin/obrevision-detector /usr/local/bin/obregestor \
           /usr/local/bin/obrevision-rendimiento /usr/share/applications/obrevision-interactivo.desktop \
           /usr/share/applications/obrevision-detector.desktop /usr/share/applications/obregestor.desktop \
           "$HOME_U/.config/autostart/obrevision-interactivo.desktop" "$DEST/entorno.sh"; do
    [[ -e "$f" || -L "$f" ]] && { rm -f -- "$f"; quitados=$((quitados + 1)); }
  done
  ((quitados)) && ok "Se retiraron $quitados lanzadores/accesos de la instalación anterior"
  return 0
}

# =====================================================================================================
crear_venv() {   # carpeta
  local d="$1" sp m
  if [[ -x "$d/.venv/bin/python" ]] && como_usuario "$d/.venv/bin/python" -c 'import sys; assert sys.version_info[:2]==(3,12)' 2>/dev/null; then
    return 0
  fi
  rm -rf -- "$d/.venv"
  como_usuario "$PY_SISTEMA" -m venv "$d/.venv"
  # GTK/WebKit (python3-gi) y pycairo vienen de apt: se enlazan sin abrir todo el site-packages del sistema.
  sp="$(como_usuario "$d/.venv/bin/python" -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')"
  for m in gi cairo; do
    [[ -e "/usr/lib/python3/dist-packages/$m" ]] && ln -sfn "/usr/lib/python3/dist-packages/$m" "$sp/$m"
  done
  ejecutar como_usuario "$d/.venv/bin/python" -m pip install -U pip wheel || aviso "No se pudo actualizar pip en $(basename "$d") (se sigue)"
}

enlazar_tensorrt() {   # carpeta venv
  local sp f n=0
  sp="$(como_usuario "$1/.venv/bin/python" -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')"
  for f in /usr/lib/python3.12/dist-packages/tensorrt* /usr/lib/python3/dist-packages/tensorrt*; do
    [[ -e "$f" ]] || continue
    ln -sfn "$f" "$sp/$(basename "$f")"; n=$((n + 1))
  done
  ((n)) && ok "TensorRT de JetPack enlazado al visor" || pendiente "TensorRT de JetPack no está (python3-libnvinfer): el visor usará PyTorch (más lento)."
}

instalar_entornos() {
  titulo "6. Entornos de Python (cada sistema con su .venv)"
  local P="$APPD/panel_interactivo" V="$APPD/panel_vision_artificial"
  info "Panel interactivo: pywebview (GTK/WebKit), Vosk, Piper..."
  crear_venv "$P"
  ejecutar como_usuario "$P/.venv/bin/python" -m pip install -r "$DEST/instalador/requisitos/panel.txt" \
    || morir "pip no pudo instalar las librerías del panel (ver registro)."
  if como_usuario bash -c "cd '$P' && .venv/bin/python -c 'import gi; gi.require_version(\"WebKit2\",\"4.1\"); from gi.repository import WebKit2; import webview, mysql.connector, vosk, PIL, flask, psutil'" >>"$REGISTRO" 2>&1; then
    ok "Panel: librerías y WebKitGTK 4.1"
  else
    morir "El panel no carga sus librerías (ver $REGISTRO)."
  fi
  if como_usuario bash -c "cd '$P' && OBREVISION_ASISTENTE=no .venv/bin/python -c 'from app import tts; import sys; s=tts.status(); print(s); sys.exit(0 if s[\"engine\"]==\"piper\" else 1)'" >>"$REGISTRO" 2>&1; then
    ok "Panel: voz de Quibar con Piper local (mismo tono y velocidad)"
  else
    pendiente "Panel: Piper no cargó la voz; hablará con espeak-ng (ver registro)."
  fi

  info "Visor artificial: PyTorch CUDA (${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cu132}), YOLO... (10-20 min)"
  crear_venv "$V"
  local idx="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cu132}"
  local tv="torch==${TORCH_VERSION:-2.12.1}" vv="torchvision==${TORCHVISION_VERSION:-0.27.1}"
  if ! como_usuario "$V/.venv/bin/python" -c 'import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)' 2>/dev/null; then
    ejecutar como_usuario "$V/.venv/bin/python" -m pip install --index-url "$idx" "$tv" "$vv" \
      || ejecutar como_usuario "$V/.venv/bin/python" -m pip install --index-url "$idx" torch torchvision \
      || pendiente "No se pudo instalar PyTorch desde $idx."
  fi
  # Fijar torch/torchvision para que Ultralytics no los cambie por la versión sin GPU.
  como_usuario "$V/.venv/bin/python" -m pip freeze 2>/dev/null | grep -iE '^(torch|torchvision)==' >"$V/.venv/restricciones.txt" || true
  chown "$U:$GRUPO_U" "$V/.venv/restricciones.txt"
  ejecutar como_usuario "$V/.venv/bin/python" -m pip install -r "$DEST/instalador/requisitos/visor.txt" -c "$V/.venv/restricciones.txt" \
    || morir "pip no pudo instalar las librerías del visor (ver registro)."
  enlazar_tensorrt "$V"
  if como_usuario bash -c "cd '$V' && .venv/bin/python -c 'import tkinter, customtkinter, cv2, ultralytics, mysql.connector, psutil'" >>"$REGISTRO" 2>&1; then
    ok "Visor: librerías"
  else
    morir "El visor no carga sus librerías (ver $REGISTRO)."
  fi
  local cuda
  cuda="$(como_usuario "$V/.venv/bin/python" -c 'import torch;x=torch.ones(256,256,device="cuda",dtype=torch.float16);print(torch.__version__, torch.cuda.get_device_name(0), float((x@x).sum()))' 2>>"$REGISTRO" | tail -n1 || true)"
  if [[ -n "$cuda" ]]; then ok "PyTorch con GPU: $cuda"
  else pendiente "PyTorch no usa la GPU: YOLO irá en CPU. Revisa TORCH_INDEX_URL para JetPack 7.2 en instalador.env."; fi
}

# =====================================================================================================
# llama-server compilado EN la Jetson con CUDA para la GPU Orin (sm_87). El binario queda en
# $DEST/src/llama.cpp/build/bin y motor_llm/llama-server es un enlace a él (así encuentra sus bibliotecas).
compilar_llama() {   # carpeta de Quibar
  local M="$1/motor_llm" SRC="$DEST/src/llama.cpp" tag="${QUIBAR_LLAMA_TAG:-b12977}" gpu=0 modo hilos ram
  local base=(-DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF
              -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=ON -DGGML_NATIVE=ON)
  if es_si "${QUIBAR_GPU:-1}"; then
    if [[ -x /usr/local/cuda/bin/nvcc ]]; then gpu=1
    else pendiente "No está nvcc (/usr/local/cuda): llama.cpp se compila para CPU. Instala nvidia-jetpack o cuda-toolkit."; fi
  fi
  modo=cpu; ((gpu)) && modo=cuda
  if [[ -x "$M/llama-server" && "$(cat "$M/version.txt" 2>/dev/null)" == "$tag $modo" ]] && \
     como_usuario "$M/llama-server" --version >/dev/null 2>&1; then
    ok "llama.cpp $tag ($modo) ya compilado"; return 0
  fi
  # 8 GB compartidos con la GPU: CUDA compila con mucha memoria por proceso.
  ram="$(awk '/MemTotal|SwapTotal/{s+=$2} END{printf "%d", s/1048576}' /proc/meminfo)"
  hilos="${QUIBAR_COMPILAR_HILOS:-}"; [[ -n "$hilos" ]] || { hilos=4; ((ram < 12)) && hilos=2; }
  info "Descargando llama.cpp $tag..."
  mkdir -p "$DEST/src"; rm -rf -- "$SRC"
  if ! ejecutar git clone --depth 1 --branch "$tag" https://github.com/ggml-org/llama.cpp "$SRC"; then
    aviso "No existe la versión $tag: se usa la más reciente de llama.cpp."
    rm -rf -- "$SRC"
    ejecutar git clone --depth 1 https://github.com/ggml-org/llama.cpp "$SRC" || { pendiente "No se pudo descargar llama.cpp (GitHub)."; return 1; }
    tag="$(git -C "$SRC" rev-parse --short HEAD)"
  fi
  local listo=0
  if ((gpu)); then
    info "Compilando llama.cpp con CUDA para la GPU Orin ($hilos procesos, 20-40 minutos; no apagues la Jetson)..."
    if ejecutar env PATH="/usr/local/cuda/bin:$PATH" cmake -S "$SRC" -B "$SRC/build" "${base[@]}" -DGGML_CUDA=ON \
         -DCMAKE_CUDA_ARCHITECTURES="${QUIBAR_CUDA_ARQ:-87}" -DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc \
       && ejecutar env PATH="/usr/local/cuda/bin:$PATH" cmake --build "$SRC/build" --config Release --target llama-server -j "$hilos"; then
      listo=1
    else
      pendiente "La compilación con CUDA falló: llama.cpp queda para CPU (Quibar responde más lento)."
      gpu=0; modo=cpu
    fi
  fi
  if ((listo == 0)); then
    rm -rf -- "$SRC/build"
    info "Compilando llama.cpp para CPU ($hilos procesos, 5-10 minutos)..."
    ejecutar cmake -S "$SRC" -B "$SRC/build" "${base[@]}" \
      && ejecutar cmake --build "$SRC/build" --config Release --target llama-server -j "$hilos" \
      || { pendiente "No se pudo compilar llama.cpp: Quibar responderá con sus fichas, sin el modelo de lenguaje."; return 1; }
  fi
  local bin; bin="$(find "$SRC/build" -type f -name llama-server -perm -u+x | head -n1)"
  [[ -n "$bin" ]] || { pendiente "La compilación de llama.cpp no dejó llama-server."; return 1; }
  chmod -R a+rX "$SRC"
  rm -f -- "$M"/*.exe "$M"/*.dll "$M"/ggml-cuda* "$M/llama-server"
  ln -sfn "$bin" "$M/llama-server"
  # Quibar decide si pasa capas a la GPU buscando ggml-cuda* en motor_llm/ (en Windows es ggml-cuda.dll).
  ((gpu)) && printf 'llama.cpp %s compilado con CUDA (sm_%s) en esta Jetson.\n' "$tag" "${QUIBAR_CUDA_ARQ:-87}" >"$M/ggml-cuda-jetson.txt"
  printf '%s %s\n' "$tag" "$modo" >"$M/version.txt"
  chown -h "$U:$GRUPO_U" "$M" "$M"/*
  local v; v="$(como_usuario "$M/llama-server" --version 2>&1 | grep -m1 -iE 'version|build' || true)"
  ok "llama-server listo ($modo${v:+, $v})"
}

instalar_quibar() {
  titulo "7. Asistente Quibar con IA local (Whisper, Qwen2.5 1.5B en llama.cpp, Piper)"
  local Q="$APPD/panel_asistente_quibar"
  if ((QUIBAR_ORIGEN == 0)) || [[ ! -f "$Q/iniciar.py" ]]; then info "Sin asistente Quibar: se omite."; return 0; fi
  info "Entorno de Python: Flask, waitress, pywhispercpp (se compila si no hay rueda aarch64), Piper..."
  crear_venv "$Q"
  if ! ejecutar como_usuario "$Q/.venv/bin/python" -m pip install -r "$Q/requirements.txt"; then
    pendiente "pip no pudo instalar las librerías de Quibar (ver registro): el refugio quedará sin asistente."
    return 0
  fi
  if es_si "${QUIBAR_WHISPER_CUDA:-0}" && [[ -x /usr/local/cuda/bin/nvcc ]]; then
    info "Recompilando Whisper con CUDA (QUIBAR_WHISPER_CUDA=1, 15-30 minutos)..."
    ejecutar como_usuario env GGML_CUDA=1 CUDACXX=/usr/local/cuda/bin/nvcc PATH=/usr/local/cuda/bin:/usr/local/bin:/usr/bin:/bin \
      "$Q/.venv/bin/python" -m pip install --force-reinstall --no-deps --no-binary pywhispercpp pywhispercpp \
      && ok "Whisper con CUDA" || pendiente "Whisper con CUDA no compiló: queda en CPU (funciona igual, algo más lento)."
  fi
  if como_usuario bash -c "cd '$Q' && .venv/bin/python -c 'import flask, waitress, numpy, sounddevice, pywhispercpp, mysql.connector, importlib.util as u; assert u.find_spec(\"piper_tts\") or u.find_spec(\"piper\")'" >>"$REGISTRO" 2>&1; then
    ok "Quibar: librerías"
  else
    pendiente "Quibar no carga sus librerías (ver $REGISTRO): el refugio quedará sin asistente."
    return 0
  fi
  compilar_llama "$Q" || true
  # Descarga solo lo que falte (lo copiado desde la carpeta no se vuelve a bajar) y reanuda si se corta.
  info "Revisando los modelos de Quibar (se descarga solo lo que falte)..."
  ejecutar como_usuario bash -c "cd '$Q' && .venv/bin/python descargar_modelos.py" \
    || pendiente "Faltan modelos de Quibar. Reintentar: cd $Q && .venv/bin/python descargar_modelos.py"
  ok "Modelos de Quibar: $(du -sh "$Q/modelos" 2>/dev/null | cut -f1)"
  chown -R "$U:$GRUPO_U" "$Q"
  if como_usuario bash -c "cd '$Q' && timeout 180 .venv/bin/python iniciar.py --diagnostico" >>"$REGISTRO" 2>&1; then
    ok "Quibar: diagnóstico completo (detalle en el registro)"
  else
    aviso "El diagnóstico de Quibar avisó algo (ver $REGISTRO). Se puede repetir: obrevision-verificar"
  fi
}

# =====================================================================================================
configurar_mysql() {
  titulo "8. MySQL local (con acceso cifrado para ObreGestor por la red)"
  local bind=127.0.0.1
  [[ -n "$SUBRED" || -f "$DEST/.obregestor_red" ]] && bind=0.0.0.0
  getent group mysql >/dev/null || morir "No existe el grupo mysql: ¿se instaló mysql-server-8.0?"
  generar_tls_mysql 0 || morir "No se pudieron crear los certificados TLS de MySQL."
  ok "Certificado TLS del servidor: ${TLS_SAN//,/ }"
  cat >/etc/mysql/mysql.conf.d/zz-obrevision.cnf <<EOF
# Generado por el instalador ObreVision ($(date '+%F')). Sin claves.
[mysqld]
bind-address = $bind
mysqlx-bind-address = 127.0.0.1
port = $PUERTO_DB
event_scheduler = ON
skip-name-resolve = ON
# Memoria compartida con la GPU (8 GB): MySQL moderado.
innodb_buffer_pool_size = ${MYSQL_BUFFER_POOL_MB:-256}M
performance_schema = OFF
max_connections = 80
max_allowed_packet = 64M
character-set-server = utf8mb4
collation-server = utf8mb4_0900_ai_ci
# TLS propio de ObreVision (la cuenta de red de ObreGestor lo exige: REQUIRE SSL).
ssl_ca = $TLS_DIR/ca.pem
ssl_cert = $TLS_DIR/servidor.pem
ssl_key = $TLS_DIR/servidor-key.pem
tls_version = TLSv1.2,TLSv1.3
EOF
  asegurar_mysql_activo
  conectar_root
  ok "MySQL $(sql_root -e 'SELECT VERSION()') activo (escucha en $bind:$PUERTO_DB; TLS $(sql_root -e "SHOW VARIABLES LIKE 'have_ssl'" | awk '{print $2}'))"

  local existe; existe="$(sql_root -e "SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='$DB'")"
  if [[ "$existe" == 1 && "${REEMPLAZAR_BD:-0}" != 1 ]]; then
    ok "La base $DB ya existe: se conserva con sus datos"
  elif [[ -n "$RESPALDO" ]]; then
    if [[ "$existe" == 1 ]]; then
      mkdir -p /var/backups/obrevision
      local copia; copia="/var/backups/obrevision/${DB}_$(date +%Y%m%d_%H%M%S).sql.gz"
      "${MYSQLDUMP_ROOT[@]}" --single-transaction --routines --triggers --events --hex-blob \
        --databases "$DB" 2>>"$REGISTRO" | gzip >"$copia" || morir "No se pudo respaldar la base actual; no se reemplazó nada."
      ok "Base anterior respaldada en $copia"
      sql_root -e "DROP DATABASE \`$DB\`"
    fi
    importar_respaldo
  else
    morir "No existe la base $DB y no hay respaldo para importar (bd*.sql en la carpeta del proyecto)."
  fi
  aplicar_actualizaciones
  crear_cuentas
  abrir_firewall
  exportar_ca "$DEST/para_windows" "$AQUI/para_windows"
  [[ -s "$DEST/para_windows/obrevision-mysql-ca.pem" ]] && ok "Certificado para Windows: $DEST/para_windows/obrevision-mysql-ca.pem"
  [[ -s "$AQUI/para_windows/obrevision-mysql-ca.pem" ]] && ok "Copia en el pendrive: instalador_jetson/para_windows/obrevision-mysql-ca.pem"
}

importar_respaldo() {
  # CRLF -> LF y sin DEFINER/GTID (respaldos de Windows). mysqldump escapa todo \r dentro de textos y BLOB.
  local filtro=(-e '1s/^\xEF\xBB\xBF//' -e 's/\r$//' -e '/@@GLOBAL.GTID_PURGED/d' -e 's/DEFINER=`[^`]*`@`[^`]*`//g')
  local uso; uso="$(LC_ALL=C grep -a -m1 -oE '^USE `[^`]+`' "$RESPALDO" | cut -d'`' -f2 || true)"
  [[ -z "$uso" || "$uso" == "$DB" ]] || morir "El respaldo es de la base '$uso' pero MYSQL_BASE=$DB."
  info "Importando $(basename "$RESPALDO") (puede tardar un par de minutos)..."
  sql_root -e "CREATE DATABASE IF NOT EXISTS \`$DB\` CHARACTER SET utf8mb4"
  if ! LC_ALL=C sed -E "${filtro[@]}" "$RESPALDO" | "${MYSQL_ROOT[@]}" "$DB" 2>"/tmp/obv-import.err"; then
    cat /tmp/obv-import.err >>"$REGISTRO"; tail -n 6 /tmp/obv-import.err >&2
    morir "Falló la importación del respaldo."
  fi
  rm -f /tmp/obv-import.err
  [[ "$RESPALDO" == "$BASE_PRUEBA" ]] && IMPORTO_PRUEBA=1
  ok "Base importada: $(sql_root -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$DB' AND table_type='BASE TABLE'") tablas"
  # Los paneles registrados en el PC de origen quedan inactivos (si no, ObreGestor esperaría que reciban
  # cada imagen nueva). Los de esta Jetson se registran solos al abrir.
  local n; n="$(sql_root "$DB" -e "UPDATE dispositivos SET activo=0 WHERE activo=1; SELECT ROW_COUNT();" 2>>"$REGISTRO" | tail -n1 || echo 0)"
  ok "$n dispositivo(s) del PC de origen quedaron inactivos"
}

aplicar_actualizaciones() {
  local f n err
  for f in actualizar_especies.sql asistente_quibar.sql asistente_modo_ciego.sql; do
    [[ -f "$DEST/instalador/sql/$f" ]] || { aviso "Falta $f; se omite."; continue; }
    err="$("${MYSQL_ROOT[@]}" --force "$DB" <"$DEST/instalador/sql/$f" 2>&1 >/dev/null || true)"
    n="$(grep -c '^ERROR' <<<"$err" || true)"
    printf '%s\n' "$err" >>"$REGISTRO"
    # Los scripts son repetibles: un error de "ya existe" al volver a aplicarlos es normal.
    if [[ "$n" == 0 ]]; then ok "$f aplicado"
    else info "$f aplicado ($n aviso(s) de elementos que ya existían; detalle en el registro)"; fi
  done
  [[ "$(sql_root -e 'SELECT @@event_scheduler')" == ON ]] && ok "Programador de eventos activo (limpia avistamientos de más de 24 h)"
}

crear_cuentas() {
  local salida subred_cuenta=""
  [[ -n "$CLAVE_ADMIN" ]] && subred_cuenta="$SUBRED"
  salida="$(printf '%s\n%s\n' "$PIN" "$CLAVE_ADMIN" | "$PY_SISTEMA" -I "$DEST/instalador/lib/bd_jetson.py" cuentas \
    --origen "$DEST/instalador" --app "$APPD" --usuario "$U" --puerto "$PUERTO_DB" \
    --subred "$subred_cuenta" 2>>"$REGISTRO")" || true
  PIN=""; local hubo_admin=0; [[ -n "$CLAVE_ADMIN" ]] && hubo_admin=1; CLAVE_ADMIN=""
  local linea
  while IFS= read -r linea; do
    case "$linea" in
      OK*) ok "${linea#OK }" ;;
      ERROR*) pendiente "${linea#ERROR }" ;;
      *) [[ -n "$linea" ]] && aviso "${linea#AVISO }" ;;
    esac
  done <<<"$salida"
  if ((hubo_admin)) && grep -q 'obregestor_app@' <<<"$salida"; then
    printf 'subred=%s\nfecha=%s\n' "$SUBRED" "$(date '+%F %T')" >"$DEST/.obregestor_red"
  fi
}

abrir_firewall() {
  [[ -n "$SUBRED" ]] || return 0
  if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q 'Status: active'; then
    if [[ -n "$CIDR" ]]; then
      ufw allow from "$CIDR" to any port "$PUERTO_DB" proto tcp >>"$REGISTRO" 2>&1 && ok "Firewall: MySQL abierto solo para $CIDR"
    else
      pendiente "Firewall activo: abre el puerto $PUERTO_DB para el PC de ObreGestor (define RED_OBREGESTOR_CIDR)."
    fi
  fi
}

# =====================================================================================================
exportar_tensorrt() {
  titulo "9. Visor: modelo YOLO en TensorRT FP16 (lo más rápido en la Jetson)"
  local M="$APPD/panel_vision_artificial/assets/models"
  if ! es_si "${EXPORTAR_TENSORRT:-1}"; then info "Omitido (EXPORTAR_TENSORRT=0): el visor usará best.pt"; return 0; fi
  local actual; actual="$(como_usuario "$APPD/panel_vision_artificial/.venv/bin/python" -c 'import tensorrt;print(tensorrt.__version__)' 2>/dev/null || true)"
  if [[ -z "$actual" ]]; then info "Sin TensorRT: el visor usará best.pt con PyTorch."; return 0; fi
  if [[ -s "$M/best.engine" && "$(cat "$M/best.engine.trt" 2>/dev/null)" == "$actual" && "$M/best.engine" -nt "$M/best.pt" ]]; then
    ok "Motor TensorRT $actual ya exportado"; return 0
  fi
  info "Exportando (10-25 minutos; no apagues la Jetson)..."
  if como_usuario env OBREVISION_HOME="$DEST" "$DEST/bin/obrevision-tensorrt" >>"$REGISTRO" 2>&1; then
    ok "best.engine listo (TensorRT $actual, FP16, 960 px)"
  else
    pendiente "La exportación a TensorRT falló: el visor usa best.pt. Reintentar: obrevision-tensorrt"
  fi
}

# =====================================================================================================
rendimiento_jetson() {
  titulo "10. Rendimiento de la Jetson (sin limitar FPS)"
  if command -v nvpmodel >/dev/null && es_si "${MAXN:-1}"; then
    local id; id="$(grep -oE 'POWER_MODEL ID=[0-9]+ NAME=MAXN[A-Z_]*' /etc/nvpmodel.conf 2>/dev/null | tail -n1 | sed -E 's/.*ID=([0-9]+).*/\1/')"
    if [[ -n "$id" ]]; then
      if nvpmodel -q 2>/dev/null | grep -q "MAXN"; then ok "Modo de energía: $(nvpmodel -q 2>/dev/null | head -n1)"
      else echo no | nvpmodel -m "$id" >>"$REGISTRO" 2>&1 && ok "Modo de energía MAXN (id $id). Puede requerir reiniciar." \
        || pendiente "nvpmodel -m $id falló"; fi
    else
      aviso "No encontré un modo MAXN en /etc/nvpmodel.conf"
    fi
  fi
  if command -v jetson_clocks >/dev/null && es_si "${JETSON_CLOCKS:-1}"; then
    cat >/etc/systemd/system/obrevision-jetson-clocks.service <<'EOF'
[Unit]
Description=ObreVision: CPU, GPU y memoria de la Jetson a su frecuencia máxima
After=nvpmodel.service multi-user.target

[Service]
Type=oneshot
ExecStart=/usr/bin/jetson_clocks
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable --now obrevision-jetson-clocks.service >>"$REGISTRO" 2>&1 \
      && ok "jetson_clocks al iniciar (GPU y memoria a máxima frecuencia)" || pendiente "No se pudo activar jetson_clocks"
  fi
}

# =====================================================================================================
escribir_env() {
  local asistente=no
  es_si "${QUIBAR:-1}" && [[ -x "$APPD/panel_asistente_quibar/.venv/bin/python" && -f "$APPD/panel_asistente_quibar/iniciar.py" ]] && asistente=auto
  cat >"$DEST/obrevision.env" <<EOF
# ObreVision en la Jetson (generado por el instalador $(date '+%F')). Sin claves. Solo CLAVE=valor.
OBREVISION_HOME=$DEST
# Modo de dibujado inicial del panel: auto = el que eligió obrevision-calibrar (o shm si no se calibró).
OBREVISION_RENDER_INICIAL=${RENDER:-auto}
# 1 = si la pantalla no alcanza a ir fluida, cambia desenfoques/sombras por equivalentes planos. No limita FPS.
OBREVISION_ADAPTAR=${ADAPTAR:-1}
# Asistente Quibar: auto = el panel lo enciende al abrir (no = sin asistente; la voz sigue siendo Piper local).
OBREVISION_ASISTENTE=$asistente
OBREVISION_TTS=auto
OBREVISION_VOZ=claude
# Visor: FP16 en la GPU de la Jetson (el .env del PC lo apaga para tarjetas GTX 16xx).
IA_FP16=1
# Cámara USB de la Jetson: /dev/video0 (en el PC el .env trae 1). Se puede cambiar en la ventana del visor.
CAMERA_SOURCE=0
EOF
  [[ -n "${IA_UI_FPS:-}" ]] && echo "IA_UI_FPS=$IA_UI_FPS" >>"$DEST/obrevision.env"
  chmod 0644 "$DEST/obrevision.env"
}

entrada_menu() {   # archivo nombre comentario ejecutable [terminal] [icono]
  local icono="${6:-$DEST/icono.png}"
  [[ -f "$icono" ]] || icono="$DEST/icono.png"
  cat >"$1" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$2
Comment=$3
Exec=$4
Icon=$icono
Terminal=${5:-false}
Categories=Education;Science;
StartupNotify=true
EOF
}

integrar_escritorio() {
  titulo "11. Accesos, inicio automático y kiosco"
  escribir_env
  local icono="$DEST/iconos/02_Panel_Interactivo_Obrevision.png"
  [[ -f "$icono" ]] || icono="$(find "$APPD/panel_interactivo/contenido/marca" -maxdepth 2 -iname '*.png' 2>/dev/null | head -n1)"
  [[ -n "$icono" ]] || icono="$(find "$APPD/panel_interactivo/static" -maxdepth 2 -iname '*.webp' 2>/dev/null | head -n1)"
  [[ -n "$icono" ]] && cp -f "$icono" "$DEST/icono.png"
  local A=/usr/share/applications I="$DEST/iconos"
  local IP="$I/02_Panel_Interactivo_Obrevision.png" IV="$I/03_Vision_Artificial_Colbun.png"
  entrada_menu "$A/obrevision-panel.desktop" "ObreVision Panel Interactivo" "Panel interactivo del museo" "$DEST/bin/obrevision-panel" false "$IP"
  entrada_menu "$A/obrevision-panel-seguro.desktop" "ObreVision Panel (modo seguro)" "Si la ventana sale en blanco o parpadea" "$DEST/bin/obrevision-panel --seguro" false "$IP"
  entrada_menu "$A/obrevision-visor.desktop" "ObreVision Visión Artificial" "Detección de aves con IA" "$DEST/bin/obrevision-visor" false "$IV"
  entrada_menu "$A/obrevision-calibrar.desktop" "ObreVision Calibrar pantalla" "Elige el modo de dibujado más fluido" "$DEST/bin/obrevision-calibrar" true "$IP"
  ok "Accesos en el menú de aplicaciones"
  if es_si "${CREAR_ACCESOS_ESCRITORIO:-1}"; then
    local esc; esc="$(como_usuario xdg-user-dir DESKTOP 2>/dev/null || true)"
    [[ -n "$esc" && -d "$esc" && "$esc" != "$HOME_U" ]] || esc="$HOME_U/Escritorio"
    [[ -d "$esc" ]] || esc="$HOME_U/Desktop"
    if [[ -d "$esc" ]]; then
      # En el escritorio solo los 2 programas (ObreGestor está en el PC con Windows). Calibrar y modo
      # seguro quedan en el menú de aplicaciones.
      rm -f "$esc"/obrevision-panel-seguro.desktop "$esc"/obrevision-calibrar.desktop
      local f; for f in obrevision-panel.desktop obrevision-visor.desktop; do
        install -m 0755 -o "$U" -g "$GRUPO_U" "$A/$f" "$esc/$f"
      done
      como_usuario bash -c "for f in '$esc'/obrevision-*.desktop; do gio set \"\$f\" metadata::trusted true 2>/dev/null; done" || true
      ok "Accesos en el escritorio ($esc): Panel Interactivo y Visión Artificial"
    fi
  fi
  local auto="$HOME_U/.config/autostart/obrevision-panel.desktop"
  if es_si "${AUTOINICIO_PANEL:-1}"; then
    install -d -o "$U" -g "$GRUPO_U" "$HOME_U/.config" "$HOME_U/.config/autostart"
    entrada_menu "$auto" "ObreVision Panel Interactivo" "Inicio automático del kiosco" "$DEST/bin/obrevision-panel" false "$DEST/iconos/02_Panel_Interactivo_Obrevision.png"
    printf 'X-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=6\n' >>"$auto"
    chown "$U:$GRUPO_U" "$auto"; ok "El panel se abre solo al iniciar sesión"
  else
    rm -f -- "$auto"
  fi
  if es_si "${KIOSCO:-1}" && command -v dconf >/dev/null; then
    mkdir -p /etc/dconf/profile /etc/dconf/db/local.d
    [[ -f /etc/dconf/profile/user ]] || printf 'user-db:user\nsystem-db:local\n' >/etc/dconf/profile/user
    grep -q '^system-db:local' /etc/dconf/profile/user || echo 'system-db:local' >>/etc/dconf/profile/user
    cat >/etc/dconf/db/local.d/00-obrevision-kiosco <<'EOF'
[org/gnome/desktop/session]
idle-delay=uint32 0

[org/gnome/desktop/screensaver]
lock-enabled=false
idle-activation-enabled=false

[org/gnome/settings-daemon/plugins/power]
sleep-inactive-ac-type='nothing'
EOF
    dconf update && ok "Pantalla sin bloqueo ni suspensión (kiosco)"
  fi
  if es_si "${AUTOLOGIN:-0}" && [[ -f /etc/gdm3/custom.conf ]]; then
    cp -n /etc/gdm3/custom.conf /etc/gdm3/custom.conf.antes-obrevision
    sed -i '/^#\?[[:space:]]*AutomaticLogin\(Enable\)\?[[:space:]]*=.*/d' /etc/gdm3/custom.conf
    if grep -q '^\[daemon\]' /etc/gdm3/custom.conf; then
      sed -i "/^\[daemon\]/a AutomaticLoginEnable=true\nAutomaticLogin=$U" /etc/gdm3/custom.conf
    else
      printf '\n[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin=%s\n' "$U" >>/etc/gdm3/custom.conf
    fi
    ok "Inicio de sesión automático para $U"
  fi
  fc-cache -f >/dev/null 2>&1 || true
}

# Si el usuario tiene la sesión gráfica abierta, la calibración del dibujado corre ahí mismo.
calibrar_si_hay_sesion() {
  titulo "12. Calibración del dibujado del panel"
  local pid var envs=()
  pid="$(pgrep -u "$U" -n -x gnome-shell || pgrep -u "$U" -n -f 'gnome-session' || true)"
  if [[ -z "$pid" || ! -r "/proc/$pid/environ" ]]; then
    info "No hay sesión gráfica abierta de $U. Después, en la Jetson: menú de aplicaciones → \"ObreVision Calibrar pantalla\" (o obrevision-calibrar)."
    PENDIENTES+=("Calibrar el dibujado del panel: menú de aplicaciones → \"ObreVision Calibrar pantalla\" (2 minutos)")
    return 0
  fi
  for var in DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS XDG_SESSION_TYPE; do
    local v; v="$(tr '\0' '\n' <"/proc/$pid/environ" | sed -n "s/^$var=//p" | head -n1)"
    [[ -n "$v" ]] && envs+=("$var=$v")
  done
  if ((CONFIRMADO)); then
    info "Calibración automática (sin preguntas)."
    runuser -u "$U" -- env -i HOME="$HOME_U" USER="$U" PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 "${envs[@]}" \
      "$DEST/bin/obrevision-calibrar" --auto </dev/null || pendiente "La calibración no terminó: obrevision-calibrar"
  else
    info "Se abrirá el panel unos segundos con cada modo. Mira la pantalla de la Jetson y responde aquí."
    runuser -u "$U" -- env -i HOME="$HOME_U" USER="$U" PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 "${envs[@]}" \
      "$DEST/bin/obrevision-calibrar" || pendiente "La calibración no terminó: obrevision-calibrar"
  fi
  local elegido; elegido="$(cat "$HOME_U/.config/obrevision/render" 2>/dev/null || true)"
  [[ -n "$elegido" ]] && ok "Modo de dibujado del panel: $elegido"
}

# =====================================================================================================
[[ "${OBREVISION_SOLO_FUNCIONES:-0}" == 1 ]] && return 0

titulo "ObreVision — instalación en la Jetson (panel interactivo con Quibar + visor artificial)"
info "Configuración: $ARCHIVO_ENV · Destino: $DEST"
comprobar_equipo
comprobar_origen
((SOLO_REVISAR)) && { titulo "Revisión terminada: la Jetson y la carpeta están listas"; exit 0; }
if ((CONFIRMADO == 0)); then
  read -rp "    ¿Instalar ObreVision en esta Jetson? [s/N] " r </dev/tty
  es_si "$r" || { info "Cancelado. No se modificó nada."; exit 0; }
fi
preguntas
if ((SOLO_APP == 0)); then instalar_apt; fi
copiar_aplicacion
if ((SOLO_APP == 0)); then
  instalar_entornos
  instalar_quibar
  if ((SIN_BD == 0)); then configurar_mysql; else info "MySQL y credenciales omitidos (--sin-bd)."; fi
  exportar_tensorrt
  rendimiento_jetson
fi
integrar_escritorio
titulo "Verificación"
bash "$DEST/instalador/verificar.sh" --resumen || true
((SOLO_APP)) || calibrar_si_hay_sesion

titulo "ObreVision instalado en la Jetson"
info "Panel:  ícono \"ObreVision Panel Interactivo\" (se abre solo al iniciar sesión) · comando obrevision-panel"
grep -q '^OBREVISION_ASISTENTE=auto' "$DEST/obrevision.env" 2>/dev/null && \
  info "Quibar: se enciende solo con el panel (la primera respuesta tarda mientras carga los modelos)"
((IMPORTO_PRUEBA)) && \
  info "Base de prueba cargada · ObreGestor: guia.prueba / Guia#Prueba2026 (Guía) · desarrollador.prueba / Dev#Prueba2026"
info "Visor:  ícono \"ObreVision Visión Artificial\" · comando obrevision-visor  (F8 rendimiento, Esc salir)"
if [[ -f "$DEST/.obregestor_red" ]]; then
  read -r IP_J _ < <(ip_principal || echo "?")
  info "ObreGestor (PC con Windows): INSTALAR_WINDOWS.bat jetson"
  info "    Servidor: $(hostname -s).local  (o $IP_J) · Usuario: obregestor_app · Certificado: para_windows/obrevision-mysql-ca.pem"
fi
if ((${#PENDIENTES[@]})); then
  echo; aviso "Pendientes:"; for p in "${PENDIENTES[@]}"; do aviso "  - $p"; done
fi
info "Registro: $REGISTRO · Revisar después: obrevision-verificar"
info "Reinicia la Jetson una vez para aplicar grupos, modo de energía y el inicio automático."
