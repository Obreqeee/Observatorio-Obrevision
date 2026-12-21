# shellcheck shell=bash
# Funciones comunes del instalador ObreVision. Se carga con `source`.

# ---------- Salida y registro ----------
if [[ -t 1 ]]; then
  C_OK=$'\e[32m'; C_AV=$'\e[33m'; C_ER=$'\e[31m'; C_TI=$'\e[1;36m'; C_FIN=$'\e[0m'
else
  C_OK=; C_AV=; C_ER=; C_TI=; C_FIN=
fi
REGISTRO="${REGISTRO:-/dev/null}"

_log()   { printf '%s %s\n' "$(date '+%F %T')" "$*" >>"$REGISTRO" 2>/dev/null || true; }
titulo() { printf '\n%s==> %s%s\n' "$C_TI" "$*" "$C_FIN"; _log "==> $*"; }
info()   { printf '    %s\n' "$*"; _log "    $*"; }
ok()     { printf '    %s✔%s %s\n' "$C_OK" "$C_FIN" "$*"; _log "OK  $*"; }
aviso()  { printf '    %s!%s %s\n' "$C_AV" "$C_FIN" "$*" >&2; _log "AVISO $*"; }
error()  { printf '\n%sERROR:%s %s\n' "$C_ER" "$C_FIN" "$*" >&2; _log "ERROR $*"; }
morir()  { error "$*"; printf '    Registro completo: %s\n' "$REGISTRO" >&2; exit 1; }

# Ejecuta un comando dejando su salida en el registro; muestra el final si falla.
ejecutar() {
  _log "\$ $*"
  local tmp; tmp=$(mktemp)
  if "$@" >"$tmp" 2>&1; then
    cat "$tmp" >>"$REGISTRO" 2>/dev/null || true; rm -f "$tmp"; return 0
  else
    local rc=$?
    cat "$tmp" >>"$REGISTRO" 2>/dev/null || true
    printf '%s--- últimas líneas ---%s\n' "$C_AV" "$C_FIN" >&2
    tail -n 25 "$tmp" >&2; rm -f "$tmp"; return "$rc"
  fi
}

# ---------- Lectura segura del .env ----------
# No ejecuta el archivo: solo acepta líneas CLAVE=valor. Las variables ya
# definidas en el entorno tienen prioridad.
cargar_env() {
  local archivo="$1" linea clave valor n=0
  [[ -f "$archivo" ]] || morir "No existe el archivo de configuración: $archivo"
  while IFS= read -r linea || [[ -n "$linea" ]]; do
    n=$((n+1))
    linea="${linea%$'\r'}"
    [[ "$linea" =~ ^[[:space:]]*(#|$) ]] && continue
    if [[ "$linea" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=(.*)$ ]]; then
      clave="${BASH_REMATCH[1]}"; valor="${BASH_REMATCH[2]}"
      valor="${valor#"${valor%%[![:space:]]*}"}"
      if [[ "$valor" =~ ^\"(.*)\"[[:space:]]*(#.*)?$ ]] || [[ "$valor" =~ ^\'(.*)\'[[:space:]]*(#.*)?$ ]]; then
        valor="${BASH_REMATCH[1]}"
      else
        valor="${valor%%[[:space:]]#*}"
        valor="${valor%"${valor##*[![:space:]]}"}"
      fi
      if [[ -z "${!clave+x}" ]]; then
        printf -v "$clave" '%s' "$valor"
        export "${clave?}"
      fi
    else
      aviso "$(basename "$archivo"):$n ignorada (no es CLAVE=valor)"
    fi
  done <"$archivo"
}

ruta_abs() { local base="$1" p="$2"; [[ "$p" == /* ]] && printf '%s' "$p" || printf '%s/%s' "$base" "$p"; }
es_si() { [[ "${1,,}" =~ ^(1|si|sí|s|yes|y|true)$ ]]; }

# ---------- Sistema ----------
es_jetson() { [[ -f /etc/nv_tegra_release ]] || grep -qi tegra /proc/device-tree/compatible 2>/dev/null; }
version_ubuntu() { ( . /etc/os-release 2>/dev/null; printf '%s' "${VERSION_ID:-?}" ); }

# Lee una lista de paquetes o requisitos (ignora comentarios y líneas vacías).
leer_lista() { sed -e 's/#.*//' -e 's/[[:space:]]\+/\n/g' "$1" | sed '/^$/d'; }

# IPv4 principal (la de la ruta por omisión) y su prefijo, p. ej. "192.168.1.50 24".
ip_principal() {
  local dev ip
  dev="$(ip -o route get 1.1.1.1 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')"
  [[ -n "$dev" ]] || dev="$(ip -o -4 addr show scope global 2>/dev/null | awk '{print $2; exit}')"
  [[ -n "$dev" ]] || return 1
  ip="$(ip -o -4 addr show dev "$dev" scope global 2>/dev/null | awk '{print $4; exit}')"
  [[ -n "$ip" ]] || return 1
  printf '%s %s\n' "${ip%/*}" "${ip#*/}"
}

# Todas las IPv4 globales del equipo (para el certificado del servidor MySQL).
ips_equipo() { ip -o -4 addr show scope global 2>/dev/null | awk '{split($4,a,"/"); print a[1]}' | sort -u; }
