#!/usr/bin/env python3
"""
Send NEC IR codes using gpiozero LED and manual 38 kHz bit-banging.

Code in this example:
  Address : 0x80
  Command : 0x1E
  Full 32-bit (NEC format) : 0x807F1EE1
"""

from gpiozero import LED
from time import sleep, perf_counter_ns
import signal
import sys

# === CONFIGURATION ===
IR_GPIO = 20          # GPIO pin connected to IR LED (via resistor / transistor)
CARRIER_FREQ = 38000  # 38 kHz NEC carrier

# Derived timing for carrier
PERIOD_SEC = 1.0 / CARRIER_FREQ
HALF_PERIOD_NS = int(PERIOD_SEC * 0.5 * 1_000_000_000)

# NEC timing constants (microseconds)
LEADER_MARK  = 9000
LEADER_SPACE = 4500
BIT_MARK     = 560
ONE_SPACE    = 1690
ZERO_SPACE   = 560
TRAILER_MARK = 560


class IRNecSender:
    def __init__(self, pin: int):
        # Simple digital output (no PWM)
        self.led = LED(pin, active_high=False)

    def close(self):
        self.led.off()
        self.led.close()

    def mark(self, micros: int):
        """
        Output 38 kHz carrier for `micros` microseconds by bit-banging.
        This is CPU-intensive but runs only for a few milliseconds at a time.
        """
        end_time = perf_counter_ns() + int(micros * 1000)
        while perf_counter_ns() < end_time:
            # Half cycle: ON
            self.led.on()
            t = perf_counter_ns() + HALF_PERIOD_NS
            while perf_counter_ns() < t:
                pass

            # Half cycle: OFF
            self.led.off()
            t = perf_counter_ns() + HALF_PERIOD_NS
            while perf_counter_ns() < t:
                pass

    def space(self, micros: int):
        """LED off for `micros` microseconds (no carrier)."""
        self.led.off()
        if micros > 0:
            sleep(micros / 1_000_000.0)

    def send_byte(self, value: int):
        """Send one byte, LSB-first, with NEC timings."""
        value &= 0xFF
        for i in range(8):
            bit = (value >> i) & 0x1
            self.mark(BIT_MARK)
            if bit:
                self.space(ONE_SPACE)
            else:
                self.space(ZERO_SPACE)

    def send_nec(self, address: int, command: int):
        """Send a full NEC frame: addr, ~addr, cmd, ~cmd."""
        address &= 0xFF
        command &= 0xFF

        inv_address = address ^ 0xFF
        inv_command = command ^ 0xFF

        full_code = ((address << 24) |
                     (inv_address << 16) |
                     (command << 8) |
                     (inv_command))

        print(f"Sending NEC frame:")
        print(f"  Address       = 0x{address:02X}")
        print(f"  Command       = 0x{command:02X}")
        print(f"  Full 32-bit   = 0x{full_code:08X}")

        # Leader
        self.mark(LEADER_MARK)
        self.space(LEADER_SPACE)

        # 4 bytes, LSB-first
        self.send_byte(address)
        self.send_byte(inv_address)
        self.send_byte(command)
        self.send_byte(inv_command)

        # Trailer
        self.mark(TRAILER_MARK)
        self.space(0)


def main():
    sender = IRNecSender(IR_GPIO)

    def cleanup(signum=None, frame=None):
        print("Cleaning up and exiting...")
        sender.close()
        sys.exit(0)

    # Handle Ctrl+C cleanly
    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        # Your code: Address 0x80, Command 0x1E
        address = 0x80
        command = 0x1C

        print("Sending once...")
        sender.send_nec(address, command)
        print("Done.")

        # If you want to loop, comment out the lines above and use:
        # while True:
        #     sender.send_nec(address, command)
        #     sleep(2.0)

    finally:
        cleanup()


if __name__ == "__main__":
    main()
