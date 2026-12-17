#!/bin/bash
set -e

echo "==> Обновление системы и установка базовых пакетов..."
sudo pacman -Syu --needed --noconfirm git base-devel
sudo pacman -S --needed --noconfirm - < pkglist.txt

echo "==> Установка yay..."
if ! command -v yay &> /dev/null; then
    git clone https://archlinux.org /tmp/yay
    (cd /tmp/yay && makepkg -si --noconfirm)
    rm -rf /tmp/yay
fi

echo "==> Установка пакетов из AUR..."
if [ -s aurlist.txt ]; then
    yay -S --needed --noconfirm - < aurlist.txt
fi

echo "==> Копирование конфигов, тем и обоев..."
mkdir -p ~/.config ~/.local/bin ~/.local/share/systemd/user ~/.themes ~/.icons ~/Pictures/Wallpapers
cp -rn ~/.config ~/.config.bak 2>/dev/null || true

cp -r config/* ~/.config/
cp -r local/bin/. ~/.local/bin/ 2>/dev/null || true
cp -r local/share/systemd/user/. ~/.local/share/systemd/user/ 2>/dev/null || true
cp -r themes/. ~/.themes/ 2>/dev/null || true
cp -r icons/. ~/.icons/ 2>/dev/null || true
cp -r wallpapers/. ~/Pictures/Wallpapers/ 2>/dev/null || true
[ -f zshrc ] && cp zshrc ~/.zshrc
chmod +x ~/.local/bin/* 2>/dev/null || true

echo "==> Включение сервисов..."
systemctl --user daemon-reload
sudo systemctl enable sddm

echo "Готово! Перезагрузите систему."
