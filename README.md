# Python-Experiment

Calculations GUI

## SteelSeries Aerox 3 RGB on Linux

[**aerox-rgb.py**](aerox-rgb.py) sets all three lighting zones on the **wired Aerox 3** (USB ID `1038:1836`) to any six-digit RGB hex colour and exits. The default is flame orange (`#FF2F00`). It uses Python 3 and Linux hidraw directly. There are no pip dependencies and OpenRGB can stay closed.

The [mouse does not store custom colours](https://support.steelseries.com/hc/en-us/articles/15250138269837-Aerox-Mice-Onboard-Memory). The optional systemd setup reapplies the colour at boot and whenever the mouse is plugged in. It sends only RGB commands, leaving CPI, polling rate, button mappings and brightness unchanged.

### Choose a colour

**Replace `FF2F00` with any six-digit RGB hex code (`RRGGBB`)** in this line near the top of [aerox-rgb.py](aerox-rgb.py). Keep the quotation marks.

```python
DEFAULT_COLOR = "FF2F00"
```

Set it once before installing. The script uses that colour for all three zones when run manually, at boot and on reconnect. To change it after installation, edit the same line in `/usr/local/sbin/aerox-rgb.py` and reconnect the mouse.

### Try it once

These commands target Linux Mint 22.x on amd64 with systemd and udev. Save [the script](aerox-rgb.py) and open a root shell in its directory. Close other RGB controllers during testing.

```bash
/usr/bin/python3 -I ./aerox-rgb.py --dry-run
/usr/bin/python3 -I ./aerox-rgb.py
```

The first command checks the device, USB interface and HID descriptor without sending colour reports. The second sets the LEDs. To try a colour for one run without changing the default, replace `FF2F00` in this command.

```bash
/usr/bin/python3 -I ./aerox-rgb.py --color FF2F00
```

Uppercase and lowercase both work. If you include the leading `#`, quote the value in the shell as `--color '#FF2F00'`.

With two matching mice connected, the script lists the USB ports and stops. Select one with `--port 1-3`, replacing `1-3` with the desired port. The port identifies the socket and can change when moving the mouse.

### Restore the colour automatically

The rule below runs for each matching mouse on **any USB port**. To limit it to port `1-3`, replace `*:1.3/` in the rule with `*/1-3:1.3/`. Use the port reported by the dry run. Each systemd instance receives the exact device path from udev, so it can follow a change from `hidraw20` to `hidraw8`.

The commands save numbered backups of existing files. If upgrading from `aerox-rgb.service`, this replaces its `99-aerox-rgb.rules` trigger. The new template has its own delay and ignores the old service's drop-ins. Keep only one Aerox colour rule enabled.

```bash
(
set -e
install -D -m 0755 --backup=numbered aerox-rgb.py /usr/local/sbin/aerox-rgb.py

install -D -m 0644 --backup=numbered /dev/stdin /etc/systemd/system/aerox-rgb@.service <<'UNIT'
[Unit]
Description=Set SteelSeries Aerox 3 lighting
BindsTo=%i.device
After=%i.device

[Service]
Type=oneshot
ExecStartPre=/usr/bin/sleep 0.1
ExecStart=/usr/bin/python3 -I -S /usr/local/sbin/aerox-rgb.py --syspath %f
SyslogIdentifier=aerox-rgb
TimeoutStartSec=10s
NoNewPrivileges=yes
UNIT

install -D -m 0644 --backup=numbered /dev/stdin /etc/udev/rules.d/99-aerox-rgb.rules <<'RULE'
ACTION=="add", SUBSYSTEM=="hidraw", DEVPATH=="*:1.3/0003:1038:1836.*/hidraw/hidraw*", TAG+="systemd", ENV{SYSTEMD_WANTS}+="aerox-rgb@.service"
RULE

systemd-analyze verify /etc/systemd/system/aerox-rgb@.service
udevadm verify /etc/udev/rules.d/99-aerox-rgb.rules
systemctl daemon-reload
udevadm control --reload-rules
)
```

If an earlier installation includes `--color FF2F00` in the unit's `ExecStart` line, that argument overrides `DEFAULT_COLOR`. Remove the `--color` argument and its value, then run `systemctl daemon-reload` to use the script's default.

### Check a reconnect

Unplug the mouse, reconnect it and check all three LEDs. Then read the current boot's log.

```bash
journalctl -b -u 'aerox-rgb@*.service' -n 20 --no-pager -o short-precise
```

A successful run logs `Sent 3 RGB reports` followed by the selected hex colour and exits. An inactive one-shot service is normal. Udev starts it, so there is no `systemctl enable` step. With no entries, check the USB ID, the port filter and the rule. To watch future reconnects use `journalctl -b -f -n 0 -t aerox-rgb`.

The **100 ms** wait starts after detection. If the log shows success but the LEDs revert to rainbow, try `sleep 0.25` or `sleep 1` in the unit. Run `systemctl daemon-reload` after editing the unit and reconnect. Confirm boot behaviour separately by starting Linux with the mouse attached.

### Uninstall or roll back

For a **fresh installation**, remove the three installed files and reload the configuration.

```bash
rm -f /etc/udev/rules.d/99-aerox-rgb.rules
rm -f /etc/systemd/system/aerox-rgb@.service
rm -f /usr/local/sbin/aerox-rgb.py
systemctl daemon-reload
udevadm control --reload-rules
```

To **undo an upgrade**, restore the latest numbered backup of each replaced file (for example, move `99-aerox-rgb.rules.~1~` back to `99-aerox-rgb.rules`). Remove only the files that were newly added. Leave the original single service and its drop-ins in place. Then run `systemctl daemon-reload` and `udevadm control --reload-rules` and reconnect the mouse.

The report layout follows the [OpenRGB wired Aerox 3 controller](https://github.com/CalcProgrammer1/OpenRGB/blob/b387c49fbfc329152f8b4977105b5cdb3ac41cb9/Controllers/SteelSeriesController/SteelSeriesAerox3Controller/SteelSeriesAerox3Controller.cpp#L85-L117) and the [rivalcfg Aerox 3 profile](https://github.com/flozz/rivalcfg/blob/189ff05f4022d58b9bac5cf388ad4a4b4892fc7f/rivalcfg/devices/aerox3.py#L4-L96).
