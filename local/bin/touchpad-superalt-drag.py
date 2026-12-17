#!/usr/bin/env python3
import asyncio
import signal
import sys
import evdev
from evdev import InputDevice, UInput, ecodes as e

TOUCHPAD_NAME_SUBSTR = "Touchpad"
SCALE_X = 0.35
SCALE_Y = 0.35

SUPER_KEYS = {e.KEY_LEFTMETA, e.KEY_RIGHTMETA}
ALT_KEYS = {e.KEY_LEFTALT, e.KEY_RIGHTALT}


def find_devices():
    tp = None
    kbds = []
    for path in evdev.list_devices():
        try:
            dev = InputDevice(path)
        except Exception:
            continue
        caps = dev.capabilities()
        name_low = dev.name.lower()

        if "virtual" in name_low:
            dev.close()
            continue

        if e.EV_ABS in caps and e.EV_KEY in caps:
            keys = caps[e.EV_KEY]
            if e.BTN_TOOL_DOUBLETAP in keys and (
                TOUCHPAD_NAME_SUBSTR.lower() in name_low or tp is None
            ):
                tp = dev
                continue

        if e.EV_KEY in caps:
            keys = set(caps[e.EV_KEY])
            if (keys & SUPER_KEYS) and (keys & ALT_KEYS):
                kbds.append(dev)
                continue

        dev.close()
    return tp, kbds


async def main():
    tp, kbds = find_devices()
    if not tp or not kbds:
        print(f"Устройства не найдены: tp={tp}, kbds={kbds}", file=sys.stderr)
        sys.exit(1)

    print(f"Touchpad: {tp.path} ({tp.name})")
    for k in kbds:
        print(f"Keyboard: {k.path} ({k.name})")

    v_tp = UInput.from_device(tp, name="Virtual Touchpad Proxy")
    v_mouse = UInput(
        {e.EV_KEY: [e.BTN_LEFT], e.EV_REL: [e.REL_X, e.REL_Y]},
        name="Virtual SuperAlt Drag Mouse",
    )

    pressed_keys = set()
    two_fingers = False
    dragging = False

    last_x = last_y = cur_x = cur_y = None
    rem_x = rem_y = 0.0

    def is_mod_active():
        return bool(pressed_keys & SUPER_KEYS) and bool(pressed_keys & ALT_KEYS)

    def start_drag():
        nonlocal dragging, last_x, last_y, rem_x, rem_y
        if dragging:
            return
        dragging = True
        last_x, last_y = cur_x, cur_y
        rem_x = rem_y = 0.0

        v_tp.write(e.EV_KEY, e.BTN_TOOL_DOUBLETAP, 0)
        v_tp.write(e.EV_KEY, e.BTN_TOOL_FINGER, 0)
        v_tp.write(e.EV_KEY, e.BTN_TOUCH, 0)
        v_tp.write(e.EV_ABS, e.ABS_MT_TRACKING_ID, -1)
        v_tp.syn()

        v_mouse.write(e.EV_KEY, e.BTN_LEFT, 1)
        v_mouse.syn()

    def stop_drag():
        nonlocal dragging, last_x, last_y
        if not dragging:
            return
        dragging = False
        last_x = last_y = None

        v_mouse.write(e.EV_KEY, e.BTN_LEFT, 0)
        v_mouse.syn()

    def update_state():
        if is_mod_active() and two_fingers:
            start_drag()
        else:
            stop_drag()

    async def watch_keyboard(kbd: InputDevice):
        try:
            async for ev in kbd.async_read_loop():
                if ev.type == e.EV_KEY:
                    if ev.value in (1, 2):
                        pressed_keys.add(ev.code)
                    elif ev.value == 0:
                        pressed_keys.discard(ev.code)
                    update_state()
        except (OSError, asyncio.CancelledError):
            pressed_keys.clear()
            stop_drag()
        finally:
            try:
                kbd.close()
            except Exception:
                pass

    async def watch_touchpad():
        nonlocal two_fingers, cur_x, cur_y, last_x, last_y, rem_x, rem_y
        tp.grab()
        try:
            async for ev in tp.async_read_loop():
                if ev.type == e.EV_KEY and ev.code == e.BTN_TOOL_DOUBLETAP:
                    two_fingers = ev.value == 1
                    update_state()
                    if dragging:
                        continue

                if ev.type == e.EV_ABS:
                    if ev.code in (e.ABS_X, e.ABS_MT_POSITION_X):
                        cur_x = ev.value
                    elif ev.code in (e.ABS_Y, e.ABS_MT_POSITION_Y):
                        cur_y = ev.value

                if dragging:
                    if ev.type == e.EV_SYN and ev.code == e.SYN_REPORT:
                        if cur_x is not None and cur_y is not None:
                            if last_x is not None and last_y is not None:
                                dx = (cur_x - last_x) * SCALE_X + rem_x
                                dy = (cur_y - last_y) * SCALE_Y + rem_y
                                ix, iy = int(dx), int(dy)
                                rem_x, rem_y = dx - ix, dy - iy
                                if ix != 0 or iy != 0:
                                    if ix != 0:
                                        v_mouse.write(e.EV_REL, e.REL_X, ix)
                                    if iy != 0:
                                        v_mouse.write(e.EV_REL, e.REL_Y, iy)
                                    v_mouse.syn()
                            last_x, last_y = cur_x, cur_y
                else:
                    v_tp.write_event(ev)
        finally:
            stop_drag()
            try:
                tp.ungrab()
            except Exception:
                pass
            v_tp.close()
            v_mouse.close()
            tp.close()

    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    tasks = [asyncio.create_task(watch_touchpad())]
    for k in kbds:
        tasks.append(asyncio.create_task(watch_keyboard(k)))

    await stop_event.wait()
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
