#!/usr/bin/env bash
# ObreVision · desinstala el panel (con Quibar) y el visor de la Jetson.
#   sudo bash desinstalar.sh             quita programas, accesos y ajustes (la base de datos y MySQL quedan)
#   sudo bash desinstalar.sh --con-bd    además borra la base obrevision_db (antes deja un respaldo)
set -euo pipefail
[[ $EUID -eq 0 ]] || exec sudo bash "$0" "$@"
HOME_OBV="${OBREVISION_HOME:-/opt/obrevision}"
CON_BD=0; [[ "${1:-}" == --con-bd ]] && CON_BD=1
read -rp "¿Desinstalar ObreVision de esta Jetson? [s/N] " r; [[ "${r,,}" =~ ^s ]] || exit 0
U="$(stat -c %U "$HOME_OBV/app/panel_interactivo" 2>/dev/null || echo "${SUDO_USER:-}")"
HOME_U="$(getent passwd "$U" | cut -d: -f6 2>/dev/null || true)"
pkill -TERM -f 'panel_interactivo/\.venv/bin/python' 2>/dev/null || true
pkill -TERM -f 'panel_vision_artificial/\.venv/bin/python' 2>/dev/null || true
pkill -TERM -f 'panel_asistente_quibar/\.venv/bin/python' 2>/dev/null || true
pkill -TERM -f 'panel_asistente_quibar/motor_llm/llama-server' 2>/dev/null || true
if ((CON_BD)); then
  mkdir -p /var/backups/obrevision
  mysqldump --protocol=socket -uroot --single-transaction --routines --events --hex-blob --databases obrevision_db \
    | gzip >"/var/backups/obrevision/obrevision_db_desinstalar_$(date +%Y%m%d_%H%M%S).sql.gz"
  mysql --protocol=socket -uroot -e "DROP DATABASE IF EXISTS obrevision_db; DROP USER IF EXISTS 'obrevision_app'@'localhost','obrevision_app'@'127.0.0.1','obrevision_ia'@'localhost','obrevision_ia'@'127.0.0.1'"
  echo "Base borrada (respaldo en /var/backups/obrevision)."
fi
rm -f /usr/local/bin/obrevision-* /usr/share/applications/obrevision-*.desktop
[[ -n "$HOME_U" ]] && rm -f "$HOME_U"/.config/autostart/obrevision-panel.desktop "$HOME_U"/Escritorio/obrevision-*.desktop "$HOME_U"/Desktop/obrevision-*.desktop
systemctl disable --now obrevision-jetson-clocks.service 2>/dev/null || true
rm -f /etc/systemd/system/obrevision-jetson-clocks.service /etc/dconf/db/local.d/00-obrevision-kiosco
command -v dconf >/dev/null && dconf update || true
if [[ -f /etc/mysql/mysql.conf.d/zz-obrevision.cnf ]]; then
  mv /etc/mysql/mysql.conf.d/zz-obrevision.cnf /etc/mysql/zz-obrevision.cnf.desinstalado
  systemctl restart mysql 2>/dev/null || true
fi
mv "$HOME_OBV" "$HOME_OBV.desinstalado-$(date +%Y%m%d-%H%M%S)"
echo "Listo. Los programas quedaron en $HOME_OBV.desinstalado-* (bórralo cuando quieras)."
