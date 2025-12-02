from gpiozero import DigitalInputDevice
from signal import pause
import time

PIN = 20  # IR receiver OUT -> GPIO26

ir = DigitalInputDevice(PIN, pull_up=True)

# Store (dt_us, level)
edges = []
last_time = None

# Gap (in µs) used to detect "end of frame"
FRAME_GAP_US = 20000  # 20 ms


def decode_nec(durations_us):
    """
    Try to decode a list of durations (µs) as NEC protocol.
    Returns (ok, text) where text is a human-readable string or error.
    """

    # Find header: ~9 ms + ~4.5 ms
    header_index = None
    for i in range(len(durations_us) - 1):
        d1 = durations_us[i]
        d2 = durations_us[i + 1]
        if 8000 < d1 < 10000 and 4000 < d2 < 5000:
            header_index = i
            break

    if header_index is None:
        return False, "No NEC header found"

    bits = []
    idx = header_index + 2  # after header

    # NEC: each bit is ~560µs low + (560 or 1690)µs space
    while idx + 1 < len(durations_us) and len(bits) < 32:
        space = durations_us[idx + 1]  # look at space (high) duration

        if 200 < space < 900:          # ~560 µs -> bit 0
            bits.append(0)
        elif 1200 < space < 2500:      # ~1690 µs -> bit 1
            bits.append(1)
        else:
            break

        idx += 2  # move to next low/high pair

    if len(bits) != 32:
        return False, f"Expected 32 bits, got {len(bits)}"

    # Convert LSB-first bits into 4 bytes
    bytes_ = []
    for byte_i in range(4):
        v = 0
        for bit_i in range(8):
            v |= (bits[byte_i * 8 + bit_i] << bit_i)
        bytes_.append(v)

    addr, addr_inv, cmd, cmd_inv = bytes_

    # Basic sanity check
    if (addr ^ addr_inv) != 0xFF or (cmd ^ cmd_inv) != 0xFF:
        return False, (
            "NEC format failed sanity check: "
            f"addr=0x{addr:02X}, ~addr=0x{addr_inv:02X}, "
            f"cmd=0x{cmd:02X}, ~cmd=0x{cmd_inv:02X}"
        )

    full_code = (addr << 24) | (addr_inv << 16) | (cmd << 8) | cmd_inv
    msg = (
        "NEC decoded:\n"
        f"  Address     : 0x{addr:02X}\n"
        f"  Command     : 0x{cmd:02X}\n"
        f"  Full 32-bit : 0x{full_code:08X}"
    )
    return True, msg


def finish_frame():
    """Called when we detect a long gap -> end of one IR frame."""
    global edges
    if len(edges) < 10:
        edges = []
        return

    durations_us = [dt for (dt, level) in edges]

    print("\n--- Frame captured ---")
    print("Durations (µs):")
    print(durations_us)

    ok, msg = decode_nec(durations_us)
    print(msg)
    print("----------------------\n")

    edges = []


def ir_event():
    global last_time, edges

    now = time.monotonic_ns()

    if last_time is None:
        last_time = now
        return

    dt_us = (now - last_time) // 1000  # ns -> µs
    last_time = now

    level = ir.value  # 1 = high (idle), 0 = active low

    # Gap long enough to consider "end of transmission"
    if dt_us > FRAME_GAP_US and edges:
        finish_frame()

    edges.append((dt_us, level))


ir.when_activated = ir_event
ir.when_deactivated = ir_event

print("Listening for IR on GPIO26...")
print("Press a button on the remote and wait a moment between presses.")
pause()
