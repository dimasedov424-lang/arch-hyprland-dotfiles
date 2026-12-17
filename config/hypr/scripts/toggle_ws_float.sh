#!/usr/bin/env bash
STATE_FILE="/tmp/hypr_global_tile_mode"

if [ -f "$STATE_FILE" ]; then
    rm -f "$STATE_FILE"
    hyprctl keyword windowrule "float on, match:class .*" >/dev/null
    notify-send -u low -t 1500 "Режим окон" "Будущие окна: Плавающие"
else
    touch "$STATE_FILE"
    hyprctl keyword windowrule "float off, match:class .*" >/dev/null
    notify-send -u low -t 1500 "Режим окон" "Будущие окна: Тайлинг"
fi
