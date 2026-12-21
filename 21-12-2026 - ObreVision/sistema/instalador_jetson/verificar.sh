#!/usr/bin/env bash
# ObreVision · revisión de la instalación en la Jetson (no cambia nada).   obrevision-verificar [--resumen]
set -uo pipefail
HOME_OBV="${OBREVISION_HOME:-/opt/obrevision}"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/comun.sh
source "$AQUI/lib/comun.sh"
APPD="$HOME_OBV/app"; P="$APPD/panel_interactivo"; V="$APPD/panel_vision_artificial"
FALLOS=0
mal() { aviso "$*"; FALLOS=$((FALLOS + 1)); }
U="$(stat -c %U "$P" 2>/dev/null || echo "${SUDO_USER:-$USER}")"
HOME_U="$(getent passwd "$U" | cut -d: -f6)"
como_u() {
  if [[ "$(id -un)" == "$U" ]]; then env PYTHONNOUSERSITE=1 "$@"
  elif [[ $EUID -eq 0 ]]; then runuser -u "$U" -- env -i HOME="$HOME_U" PATH=/usr/bin:/bin LANG=C.UTF-8 PYTHONNOUSERSITE=1 "$@"
  else return 99; fi
}

titulo "ObreVision · verificación (usuario del kiosco: $U)"
[[ -d "$P" && -d "$V" ]] && ok "Programas en $APPD" || mal "Falta $P o $V"

# --- Panel
if como_u bash -c "cd '$P' && .venv/bin/python -c 'import gi; gi.require_version(\"WebKit2\",\"4.1\"); from gi.repository import WebKit2 as W; import webview, vosk, mysql.connector; print(W.get_major_version(), W.get_minor_version(), W.get_micro_version())'" >/tmp/obv-v.txt 2>&1; then
  ok "Panel: librerías OK · WebKitGTK $(tr ' ' . </tmp/obv-v.txt | tail -n1)"
else mal "Panel: librerías con problemas ($(tail -n1 /tmp/obv-v.txt))"; fi
voz="$(como_u bash -c "cd '$P' && OBREVISION_ASISTENTE=no .venv/bin/python -c 'from app import tts; s=tts.status(); print(s[\"engine\"], s[\"voice\"])'" 2>/dev/null | tail -n1)"
[[ "$voz" == piper* ]] && ok "Panel: voz $voz (tono de Quibar)" || aviso "Panel: voz '${voz:-ninguna}' (se esperaba Piper es_MX-claude-high)"
compgen -G "$P/modelos/vosk-model*" >/dev/null && ok "Panel: modelo Vosk del modo por voz" || mal "Panel: falta el modelo Vosk"
command -v arecord >/dev/null && { n="$(arecord -l 2>/dev/null | grep -c '^card')"; ((n)) && ok "Micrófonos: $n tarjeta(s) de captura" || aviso "No hay micrófonos conectados (el modo por voz usará el barrido)"; }
render="$(cat "$HOME_U/.config/obrevision/render" 2>/dev/null || true)"
[[ -n "$render" ]] && ok "Dibujado del panel: $render (calibrado)" || aviso "Dibujado del panel sin calibrar (se usa shm): obrevision-calibrar"
if [[ -f "$P/runtime/logs/rendimiento.jsonl" ]]; then
  ult="$(grep -h 'medir-catalogo\|ajuste-' "$P/runtime/logs/rendimiento.jsonl" | tail -n1)"
  [[ -n "$ult" ]] && info "Última medición: $ult"
fi
if [[ -f "$P/runtime/logs/ultimo_inicio.log" ]]; then
  w="$(grep -h 'WebKitGTK' "$P/runtime/logs/ultimo_inicio.log" | tail -n1)"; [[ -n "$w" ]] && info "Último inicio: ${w#* * }"
fi

# --- Asistente Quibar
Q="$APPD/panel_asistente_quibar"
if [[ -f "$Q/iniciar.py" ]]; then
  if como_u bash -c "cd '$Q' && .venv/bin/python -c 'import flask, waitress, sounddevice, pywhispercpp, mysql.connector'" >/dev/null 2>&1; then
    ok "Quibar: librerías OK"
  else mal "Quibar: librerías con problemas (reinstala: sudo bash INSTALAR_JETSON.sh)"; fi
  if [[ -x "$Q/motor_llm/llama-server" ]] && como_u "$Q/motor_llm/llama-server" --version >/dev/null 2>&1; then
    compgen -G "$Q/motor_llm/ggml-cuda*" >/dev/null && ok "Quibar: llama.cpp con CUDA ($(cat "$Q/motor_llm/version.txt" 2>/dev/null))" \
      || aviso "Quibar: llama.cpp en CPU ($(cat "$Q/motor_llm/version.txt" 2>/dev/null)); responde más lento"
  else mal "Quibar: falta llama-server (motor_llm/); responderá solo con fichas"; fi
  faltan="$(como_u bash -c "cd '$Q' && .venv/bin/python descargar_modelos.py --lista" 2>/dev/null | grep -c '^ *FALTA')"
  [[ "$faltan" == 0 ]] && ok "Quibar: modelos completos (Whisper, Qwen2.5, voz)" || mal "Quibar: faltan $faltan modelo(s): cd $Q && .venv/bin/python descargar_modelos.py"
  grep -q '^OBREVISION_ASISTENTE=auto' "$HOME_OBV/obrevision.env" 2>/dev/null && ok "Quibar: se enciende con el panel" \
    || aviso "Quibar: desactivado en $HOME_OBV/obrevision.env (OBREVISION_ASISTENTE)"
else
  aviso "Quibar no está instalado (el refugio avisará que no está disponible)"
fi

# --- Visor
if como_u bash -c "cd '$V' && .venv/bin/python -c 'import tkinter, customtkinter, cv2, ultralytics'" >/dev/null 2>&1; then ok "Visor: librerías OK"
else mal "Visor: librerías con problemas"; fi
gpu="$(como_u bash -c "cd '$V' && .venv/bin/python -c 'import torch;print(torch.__version__, torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"SIN_GPU\")'" 2>/dev/null | tail -n1)"
[[ -n "$gpu" && "$gpu" != *SIN_GPU* ]] && ok "Visor: PyTorch $gpu" || mal "Visor: PyTorch sin GPU ($gpu)"
if [[ -s "$V/assets/models/best.engine" ]]; then
  trt="$(como_u "$V/.venv/bin/python" -c 'import tensorrt;print(tensorrt.__version__)' 2>/dev/null)"
  [[ "$trt" == "$(cat "$V/assets/models/best.engine.trt" 2>/dev/null)" ]] && ok "Visor: motor TensorRT FP16 vigente ($trt)" \
    || aviso "Visor: el motor TensorRT es de otra versión; se usa best.pt (obrevision-tensorrt)"
else aviso "Visor: sin motor TensorRT (usa best.pt; obrevision-tensorrt lo acelera)"; fi
nv="$(find "$V/videos_contingencia" -maxdepth 1 -type f \( -iname '*.mp4' -o -iname '*.mkv' -o -iname '*.avi' -o -iname '*.mov' \) 2>/dev/null | wc -l)"
((nv)) && ok "Visor: $nv video(s) de contingencia" || aviso "Visor: videos_contingencia vacía (se usa si se cae la cámara)"

# --- Credenciales
como_u bash -c "cd '$P' && .venv/bin/python -m app.secure_config interactivo --check" >/dev/null 2>&1 && ok "Panel: credenciales MySQL y PIN" || mal "Panel: sin credenciales (obrevision-credenciales panel)"
como_u bash -c "cd '$V' && .venv/bin/python secure_config.py vision --check" >/dev/null 2>&1 && ok "Visor: credenciales MySQL" || mal "Visor: sin credenciales (obrevision-credenciales visor)"

# --- MySQL
if systemctl is-active --quiet mysql; then
  ok "MySQL activo"
  bind="$(grep -h '^bind-address' /etc/mysql/mysql.conf.d/zz-obrevision.cnf 2>/dev/null | awk '{print $3}')"
  info "MySQL escucha en ${bind:-127.0.0.1}:3306"
  if [[ -s /etc/mysql/obrevision-tls/servidor.pem ]]; then
    san="$(openssl x509 -in /etc/mysql/obrevision-tls/servidor.pem -noout -ext subjectAltName 2>/dev/null | tail -n1 | tr -d ' ')"
    falta=""; for ip in $(ips_equipo); do [[ "$san" == *"IPAddress:$ip"* ]] || falta+=" $ip"; done
    [[ -z "$falta" ]] && ok "Certificado TLS cubre las IP actuales" || mal "La IP cambió ($falta): ejecuta sudo obrevision-red"
  fi
  [[ -f "$HOME_OBV/.obregestor_red" ]] && ok "ObreGestor por red habilitado ($(sed -n 's/^subred=//p' "$HOME_OBV/.obregestor_red"))"
else
  mal "MySQL no está activo (sudo systemctl status mysql)"
fi

# --- Jetson
command -v nvpmodel >/dev/null && info "Energía: $(nvpmodel -q 2>/dev/null | head -n1)"
systemctl is-enabled --quiet obrevision-jetson-clocks 2>/dev/null && ok "jetson_clocks al iniciar" || aviso "jetson_clocks no está activo al iniciar"

echo
if ((FALLOS)); then aviso "$FALLOS problema(s) encontrados."; exit 1; fi
ok "Todo en orden."
