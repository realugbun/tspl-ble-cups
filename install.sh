#!/usr/bin/env bash
# install.sh — Install the Nelko PL70e-BT BLE CUPS backend
#
# Run as root (or with sudo):
#   sudo bash install.sh [PRINTER_MAC]
#
# Optional first argument overrides the default printer MAC address.
# The default is baked into ble_backend.py — edit it there, or pass it here.

set -euo pipefail

BACKEND_SRC="$(dirname "$0")/ble_backend.py"
BACKEND_DST="/usr/lib/cups/backend/ble"
DEFAULT_MAC="DC:0D:30:02:71:DC"

# ── Sanity checks ─────────────────────────────────────────────────────────────
if [[ $EUID -ne 0 ]]; then
    echo "Error: run this script as root (sudo bash install.sh)" >&2
    exit 1
fi

if [[ ! -f "$BACKEND_SRC" ]]; then
    echo "Error: $BACKEND_SRC not found. Run from the repo directory." >&2
    exit 1
fi

# ── Optional MAC override ─────────────────────────────────────────────────────
PRINTER_MAC="${1:-}"
if [[ -n "$PRINTER_MAC" ]]; then
    echo "Using printer MAC: $PRINTER_MAC"
    # Patch the MAC in a temporary copy
    TMP=$(mktemp)
    sed "s/$DEFAULT_MAC/$PRINTER_MAC/g" "$BACKEND_SRC" > "$TMP"
    BACKEND_SRC="$TMP"
fi

# ── Install bleak ─────────────────────────────────────────────────────────────
echo "Installing bleak (BLE library)..."
# Install system-wide so root (CUPS) can import it
pip3 install --break-system-packages bleak 2>/dev/null \
    || pip3 install bleak

# ── Install backend ───────────────────────────────────────────────────────────
echo "Installing CUPS BLE backend to $BACKEND_DST..."
cp "$BACKEND_SRC" "$BACKEND_DST"
chown root:root "$BACKEND_DST"
chmod 700 "$BACKEND_DST"   # CUPS requires 700 for network backends

[[ -n "${TMP:-}" ]] && rm -f "$TMP"

# ── Restart CUPS ──────────────────────────────────────────────────────────────
echo "Restarting CUPS..."
systemctl restart cups

echo ""
echo "Done! Next steps:"
echo ""
echo "  1. Add the printer in CUPS (http://localhost:631/):"
echo "     - Administration → Add Printer → AppSocket/HP JetDirect"
echo "     - Or use: lpadmin -p Nelko-PL70e -v ble://$DEFAULT_MAC \\"
echo "                        -P /path/to/Nelko-PL70e.ppd -E"
echo ""
echo "  2. Set the DeviceURI in /etc/cups/printers.conf:"
echo "     DeviceURI ble://$DEFAULT_MAC"
echo ""
echo "  3. Test with a manual backend call:"
echo "     echo -e 'SIZE 40 mm,20 mm\r\nGAP 3 mm,0 mm\r\nCLS\r\nTEXT 5,5,\"3\",0,1,1,\"TEST\"\r\nPRINT 1,1\r\n' \\"
echo "       | sudo /usr/lib/cups/backend/ble 1 root test 1 \"\""
echo ""
echo "  If the backend connects but nothing prints, power-cycle the printer"
echo "  to clear any accumulated corrupt state from the buffer."
