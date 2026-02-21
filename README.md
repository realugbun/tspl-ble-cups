# tspl-ble-cups

Print to BLE thermal label printers from Linux, without fighting broken USB drivers.

If you have a label printer with Bluetooth that refuses to print under Linux (even though it works fine on Windows or Mac), this is probably the fix.

---

## Does this work for my printer?

### Check the known models list

| Brand | Model |
|-------|-------|
| Nelko | PL70e-BT (confirmed) |
| Nelko | PL70 BT, PL80 BT |
| MUNBYN | ITPP941BT, ITPP130BT |
| JADENS | JD-TS100BT |
| iDPRT | iT4S BT |
| Generic | Any TSPL printer with a Feasycom or ISSC BLE module |

> Confirmed it works on a model not listed? Open a PR to add it.

### My model isn't listed

Turn your printer on and run this to see nearby Bluetooth devices (no packages required):

```bash
timeout 10 bluetoothctl scan on 2>&1 | grep "NEW.*Device"
```

If your printer's name appears in the output, it's worth trying. The BLE module used in these printers is common across many brands and generic models. If it works, open a PR to add it to the table.

---

## Why USB doesn't work

If you've already tried USB and it didn't work, you're not imagining it and it's not your setup. These printers have a firmware bug where Linux can only send **one USB transfer per power cycle**. The first write succeeds; every write after that times out. Replugging USB doesn't help, only power cycling does, and you still only get one write.

This repo works around that entirely by using BLE instead of USB for all communication.

---

## Installation

**What you need:** Linux with Bluetooth, Python 3, and CUPS already installed.

### Step 1 - Clone and configure

```bash
git clone https://github.com/realugbun/tspl-ble-cups
cd tspl-ble-cups
```

Open `ble_backend.py` in a text editor and change the `PRINTER_MAC` line near the top to your printer's MAC address (the one you saw in the scan above):

```python
PRINTER_MAC = "AA:BB:CC:DD:EE:FF"   # change this
```

### Step 2 - Install the vendor Linux driver

This provides the PPD file and the `rastertolabel` filter that converts print jobs into TSPL commands the printer understands. Without it, CUPS has no way to talk to the printer.

Download the `.deb` (or `.rpm`) for your printer model from the manufacturer's website, then install it:

```bash
sudo dpkg -i shippingprinter-printer-driver_*.deb
```

For Nelko printers the driver is available at nelko.com under Support. Other brands have equivalent packages on their support pages.

### Step 3 - Install the BLE backend

```bash
sudo bash install.sh
```

This installs the BLE library (`bleak`), copies the backend into CUPS, and restarts CUPS. Sudo is required because printer backends live in `/usr/lib/cups/backend/`, which is root-owned.

### Step 4 - Add the printer in CUPS

Open **http://localhost:631/** in your browser, go to **Administration** and click **Add Printer**.

- When asked for the connection, choose **AppSocket/HP JetDirect** and enter: `ble://AA:BB:CC:DD:EE:FF` (your printer's MAC)
- Select your printer's PPD/driver from the list (it will be there after installing the vendor driver above)
- Check **Share This Printer** if you want other computers on your network to use it

### Step 5 - Test it

Send a print job from any application. Watch the CUPS job queue at http://localhost:631/ to see it process.

If nothing prints the first time, **power cycle the printer**. Earlier failed USB attempts can leave garbage in the printer's buffer that blocks BLE jobs too. After a power cycle it should work immediately.

---

## Network sharing

Once the printer is added and working locally, other computers (Mac, Windows, Linux) on your network can add it as a network printer via the CUPS IPP URL:

```
http://192.168.x.x:631/printers/MyPrinterName
```

Replace `192.168.x.x` with your Linux machine's IP address.

---

## Troubleshooting

**Nothing prints, but CUPS says the job completed**
Power cycle the printer. Earlier USB experiments leave corrupt data in the printer buffer; a power cycle clears it.

**`[org.bluez.Error.Failed] No discovery started`**
BlueZ needs to have recently scanned. Run `bluetoothctl scan on` for 10 seconds, then try again.

**AppArmor errors on Ubuntu/Debian**
Check `sudo dmesg | grep -i apparmor | grep cups`. If you see denials, add to `/etc/apparmor.d/usr.sbin.cupsd`:
```
capability sys_admin,
capability net_admin,
```
Then: `sudo apparmor_parser -r /etc/apparmor.d/usr.sbin.cupsd`

---

## How it works

These printers contain a Feasycom FSC-BT986 BLE module wired to the printer's internal serial port. The module acts as a transparent bridge: whatever bytes you write to its BLE characteristic come out the printer's UART, exactly as if they came from USB.

This repo is a small CUPS backend (~100 lines of Python) that receives print data from CUPS and forwards it to the printer over BLE. CUPS handles everything else: driver, raster conversion, job queuing, network sharing.

```
Your app -> CUPS -> vendor raster filter -> TSPL -> [this backend] -> BLE -> printer
```

---

## License

MIT
