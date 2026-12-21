#!/usr/bin/env bash
# ObreVision · instalador para la Jetson Orin Nano (Ubuntu 24.04, JetPack 7). Uso:  sudo bash INSTALAR_JETSON.sh
# Opciones: --si (sin preguntas) · --revisar · --sin-bd · --solo-app · --ayuda   (detalle: sistema/instalador_jetson/LEEME.md)
set -e
BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$BASE/sistema/instalador_jetson/instalar.sh" "$@"
