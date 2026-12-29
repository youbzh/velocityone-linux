#!/usr/bin/env bash
# Read-only local inventory. Review output before sharing.
set -u
uname -sr
for unit in velocityone-v22.service; do
  systemctl show "$unit" -p ActiveState -p FragmentPath -p DropInPaths
done
for dir in /usr/local/lib /usr/local/bin /etc/udev/rules.d /etc/systemd/system "$HOME/.local/bin" "$HOME/X-Plane 12/Resources/joystick configs"; do
  [[ -d "$dir" ]] || continue
  find "$dir" -maxdepth 2 \( -iname '*velocity*' -o -iname '*turtle*' -o -iname '*protopedal*' -o -iname '*xplane*' -o -iname 'V1-*' \) -print
done
grep -Ei 'velocityone|V1 Virtual' /proc/bus/input/devices
pgrep -x evtest >/dev/null && echo 'evtest running'
for path in "$HOME/X-Plane 12" "$HOME/.steam/steam/steamapps/common/X-Plane 12" "$HOME/Sauvegardes_V1"; do
  if [[ -d "$path" ]]; then echo "$path"; fi
done
