#!/usr/bin/env python3
"""
CUPS BLE Backend for Nelko PL70e-BT (and compatible TSPL/BLE label printers)

Sends TSPL data over BLE GATT UART service (ISSC/Feasycom FSC-BT986 module).

CUPS backend protocol:
  - No args:  list available printers
  - 6+ args:  job_id username title copies options [filename]
               data comes from stdin or filename

Installation:
  sudo cp ble_backend.py /usr/lib/cups/backend/ble
  sudo chmod 700 /usr/lib/cups/backend/ble
  sudo chown root:root /usr/lib/cups/backend/ble

Usage (manual test):
  sudo /usr/lib/cups/backend/ble 1 user test 1 "" < /path/to/label.tspl
"""

import asyncio
import sys

# ── Configuration ────────────────────────────────────────────────────────────
PRINTER_MAC   = "DC:0D:30:02:71:DC"       # Change to your printer's MAC

# ISSC/Feasycom GATT UART service — same UUIDs across all FSC-BT986 modules
WRITE_CHAR    = "49535343-8841-43F4-A8D4-ECBE34729BB3"   # Write-without-response
NOTIFY_CHAR   = "49535343-1E4D-4BD9-BA61-23C647249616"   # Printer → host

BLE_CHUNK_SIZE = 100   # Conservative fallback; MTU negotiation overrides this
INTER_CHUNK_DELAY = 0.01   # 10 ms between chunks (gives printer time to buffer)
POST_SEND_WAIT    = 5.0    # Wait after last chunk for printer to finish
# ─────────────────────────────────────────────────────────────────────────────


def log(msg):
    """CUPS reads stderr for backend status messages."""
    print(f"DEBUG: {msg}", file=sys.stderr, flush=True)


async def ble_print(data: bytes) -> bool:
    from bleak import BleakClient, BleakError

    log(f"Connecting to {PRINTER_MAC}...")
    try:
        async with BleakClient(PRINTER_MAC, timeout=30.0) as client:
            # Request MTU negotiation (bleak 2.x requires explicit call)
            try:
                await client._acquire_mtu()
                mtu = client.mtu_size
                chunk_size = (mtu - 3) if (mtu and mtu > 23) else BLE_CHUNK_SIZE
                log(f"MTU={mtu}, chunk_size={chunk_size}")
            except Exception:
                chunk_size = BLE_CHUNK_SIZE
                log(f"MTU negotiation unavailable, using chunk_size={chunk_size}")

            n_chunks = (len(data) + chunk_size - 1) // chunk_size
            log(f"Sending {len(data)} bytes in {n_chunks} chunks...")

            for i in range(0, len(data), chunk_size):
                chunk = data[i:i + chunk_size]
                await client.write_gatt_char(WRITE_CHAR, chunk, response=False)
                if i % (chunk_size * 10) == 0:
                    log(f"  Progress: {i}/{len(data)} bytes")
                await asyncio.sleep(INTER_CHUNK_DELAY)

            log(f"All {len(data)} bytes sent — waiting {POST_SEND_WAIT}s for print completion...")
            await asyncio.sleep(POST_SEND_WAIT)
            log("Done")
            return True

    except BleakError as e:
        log(f"BLE error: {e}")
        return False
    except Exception as e:
        log(f"Unexpected error: {e}")
        return False


def main():
    # ── List mode (no args) ──────────────────────────────────────────────────
    if len(sys.argv) == 1:
        # CUPS device discovery: <type> <uri> <make> <model> <device-id> <location>
        print(
            f'network ble://{PRINTER_MAC} "Nelko" '
            f'"Nelko PL70e-BT (BLE)" '
            f'"MFG:Nelko;CMD:TSPL;MDL:PL70e-BT;" ""'
        )
        sys.exit(0)

    # ── Print mode (6+ args) ─────────────────────────────────────────────────
    if len(sys.argv) < 6:
        print(
            f"Usage: {sys.argv[0]} job-id user title copies options [filename]",
            file=sys.stderr,
        )
        sys.exit(1)

    job_id   = sys.argv[1]
    username = sys.argv[2]
    title    = sys.argv[3]
    # copies / options available as sys.argv[4,5] if needed
    filename = sys.argv[6] if len(sys.argv) > 6 else None

    log(f"Job {job_id}: {title!r} by {username}")

    if filename:
        with open(filename, "rb") as f:
            data = f.read()
    else:
        data = sys.stdin.buffer.read()

    log(f"Read {len(data)} bytes")

    success = asyncio.run(ble_print(data))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
