# shellcheck shell=bash
# Certificados TLS de MySQL para que ObreGestor (Windows) se conecte a la Jetson verificando al servidor.
#
# Se crea UNA autoridad (CA) propia que no cambia, y un certificado del servidor con todos los nombres e
# IP de la Jetson. Si cambia la IP, solo se renueva el del servidor (obrevision-red) y Windows sigue
# confiando en la misma CA: no hay que volver a copiar nada al PC.

TLS_DIR="${TLS_DIR:-/etc/mysql/obrevision-tls}"

generar_tls_mysql() {   # [forzar_servidor=0]
  local forzar="${1:-0}" nombre ips san ip tmp
  install -d -m 0750 -o root -g mysql "$TLS_DIR"
  tmp="$(mktemp -d)"
  if [[ ! -s "$TLS_DIR/ca.pem" || ! -s "$TLS_DIR/ca-key.pem" ]]; then
    openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 3650 \
      -keyout "$TLS_DIR/ca-key.pem" -out "$TLS_DIR/ca.pem" \
      -subj "/O=ObreVision/CN=ObreVision MySQL CA $(hostname -s)" \
      -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
      >/dev/null 2>&1 || { rm -rf "$tmp"; return 1; }
    forzar=1
  fi
  nombre="$(hostname -s)"
  ips="$(ips_equipo | tr '\n' ' ')"
  san="DNS:$nombre,DNS:$nombre.local,DNS:localhost,IP:127.0.0.1"
  for ip in $ips; do san+=",IP:$ip"; done
  # Si el certificado actual ya cubre todos los nombres e IP, no se toca.
  if [[ "$forzar" != 1 && -s "$TLS_DIR/servidor.pem" ]]; then
    local actual falta=0
    actual="$(openssl x509 -in "$TLS_DIR/servidor.pem" -noout -ext subjectAltName 2>/dev/null | tr -d ' \n')"
    for ip in $ips; do [[ "$actual" == *"IPAddress:$ip"* ]] || falta=1; done
    [[ "$actual" == *"DNS:$nombre.local"* ]] || falta=1
    if ((falta == 0)) && openssl x509 -in "$TLS_DIR/servidor.pem" -noout -checkend 2592000 >/dev/null 2>&1; then
      rm -rf "$tmp"; TLS_SAN="$san"; return 0
    fi
  fi
  openssl req -newkey rsa:2048 -sha256 -nodes -keyout "$tmp/servidor-key.pem" -out "$tmp/servidor.csr" \
    -subj "/O=ObreVision/CN=$nombre.local" >/dev/null 2>&1 || { rm -rf "$tmp"; return 1; }
  printf 'subjectAltName=%s\nbasicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' \
    "$san" >"$tmp/ext.cnf"
  openssl x509 -req -sha256 -days 1825 -in "$tmp/servidor.csr" -CA "$TLS_DIR/ca.pem" -CAkey "$TLS_DIR/ca-key.pem" \
    -CAcreateserial -out "$tmp/servidor.pem" -extfile "$tmp/ext.cnf" >/dev/null 2>&1 || { rm -rf "$tmp"; return 1; }
  install -m 0640 -o root -g mysql "$tmp/servidor-key.pem" "$TLS_DIR/servidor-key.pem"
  install -m 0644 -o root -g mysql "$tmp/servidor.pem" "$TLS_DIR/servidor.pem"
  chmod 0600 "$TLS_DIR/ca-key.pem"; chown root:root "$TLS_DIR/ca-key.pem"
  chmod 0644 "$TLS_DIR/ca.pem"; chgrp mysql "$TLS_DIR/ca.pem"
  rm -rf "$tmp"
  TLS_SAN="$san"
}

# Deja una copia de la CA (pública) donde el usuario la pueda llevar al PC con Windows.
exportar_ca() {   # carpeta [carpeta2 ...]
  local d
  for d in "$@"; do
    [[ -n "$d" ]] || continue
    mkdir -p "$d" 2>/dev/null || continue
    cp -f "$TLS_DIR/ca.pem" "$d/obrevision-mysql-ca.pem" 2>/dev/null || continue
    chmod 0644 "$d/obrevision-mysql-ca.pem" 2>/dev/null || true
  done
}
