hl.on("hyprland.start", function()
    hl.exec_cmd("uwsm app -- hyprlock")
    hl.exec_cmd("uwsm app -- vicinae server --replace")
end)
