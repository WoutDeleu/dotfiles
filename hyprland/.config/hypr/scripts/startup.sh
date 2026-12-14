#!/bin/bash

# Wait for Hyprland to be ready
until hyprctl monitors &>/dev/null; do
    sleep 0.5
done

sleep 1

# Dynamic per-monitor workspace assignment (positions are owned by nwg-displays).
# Start the watcher and give it a moment to place workspaces before apps launch.
~/.config/hypr/monitors/monitor-workspaces.sh watch &
sleep 1

# Switch to ws 8 first, then settle on ws 2
# NOTE: config is Lua now, so `hyprctl dispatch` args are evaluated as Lua
# (return hl.dispatch(<arg>)). Use hl.dsp.* dispatchers, not legacy strings.
hyprctl dispatch 'hl.dsp.focus({workspace=8})'
sleep 0.3

# Launch apps on their workspaces (silent = don't switch focus)
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace 1 silent] kitty")'
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace special:magic silent] kitty")'
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace 5 silent] zapzap")'
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace 6 silent] thunderbird")'
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace 7 silent] /opt/helium-browser-bin/helium-wrapper --profile-directory=Default --app-id=kjbdgfilnfhdoflbpgamdcdgpehopbep")'
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace 8 silent] spotifast")'

# Helium may reuse an existing process and ignore the exec workspace rule.
# Track the new window so existing browser windows stay on their workspaces.
browser_windows=$(hyprctl clients -j | jq '[.[].address]') || exit 1
hyprctl dispatch 'hl.dsp.exec_cmd("[workspace special:magic silent] helium-browser --profile-directory=Default --new-window https://sporza.be/ https://www.vrt.be/vrtnws/ https://badvla.tournamentsoftware.com/ https://www.google.com/finance/")' || exit 1
browser_window=""
for ((attempt = 0; attempt < 100; attempt++)); do
    browser_window=$(hyprctl clients -j | jq -r --argjson existing "$browser_windows" '
        [.[] | select(.class == "helium")
        | select(.address as $address | $existing | index($address) | not)]
        | .[0].address // empty
    ') || exit 1
    if [[ -n "$browser_window" ]]; then
        hyprctl dispatch "hl.dsp.window.move({workspace=\"special:magic\", window=\"address:$browser_window\", silent=true})" || exit 1
        break
    fi
    sleep 0.1
done
if [[ -z "$browser_window" ]]; then
    echo "Could not find the new Helium scratchpad window within 10 seconds." >&2
fi

sleep 0.3
hyprctl dispatch 'hl.dsp.focus({workspace=1})'
