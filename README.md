# Python-Experiment

Calculations GUI

## SteelSeries Aerox 3 RGB

[Download aerox-rgb.py](https://raw.githubusercontent.com/Ryuu-Nomura/Python-Experiment/main/aerox-rgb.py) · [View the source](aerox-rgb.py) · [Example setup](#example-setup)

Set all three lighting zones to one RGB colour. The [Aerox loses custom colours when it loses power](https://support.steelseries.com/hc/en-us/articles/15250138269837-Aerox-Mice-Onboard-Memory). Run the script once or have the computer restore the colour each time the mouse connects. OpenRGB and SteelSeries GG can stay closed.

This script supports the **wired SteelSeries Aerox 3** (USB ID `1038:1836`). It sends three colour reports and leaves CPI, buttons, polling rate and brightness alone. Other models need their own verified lighting commands. Keep the USB ID, interface and descriptor checks intact.

| Choose your system | How it connects | Automatic restoration |
| --- | --- | --- |
| [Linux with systemd](#steelseries-aerox-3-rgb-on-linux) | Linux hidraw and Python 3, no pip packages | udev starts the script at boot and on USB reconnect. It exits after setting the colour. |
| [Linux without systemd](#linux-without-systemd) | Same Linux driver | Optional watcher in the desktop session |
| [Windows](#windows) | Python 3.10+ and HIDAPI | Optional Startup shortcut at sign-in |
| [macOS](#macos) | Python 3.10+ and HIDAPI | Optional user LaunchAgent at sign-in |

The original Linux version was tested on a physical mouse. The Windows and macOS versions are **experimental** and have been tested with simulated devices.

### Choose a colour

Replace `FF2F00` with any six-digit RGB hex code (`RRGGBB`) near the top of [aerox-rgb.py](aerox-rgb.py). Keep the quotes.

```python
DEFAULT_COLOR = "FF2F00"
```

This one value covers manual runs, boot and reconnects. To try a different colour for one run, append `--color RRGGBB` to a command, replacing `RRGGBB` with your colour. Uppercase and lowercase work. Quote a leading hash, as in `--color '#FF2F00'`.

### Find your settings

Save the script in its own folder. Run commands from that folder unless a step gives an absolute path. Close other RGB controllers during the test.

| Setting | What to use on your machine |
| --- | --- |
| Operating system | Choose the section above. The script detects the OS automatically. |
| HID device | Use `--list` to find candidates. With one matching mouse, omit all device selectors. Use `--dry-run` to verify the interface without sending colour reports. |
| Linux device node | For a single run, replace `/dev/hidrawN` with the current path from `--list`. The number can change on reconnect. |
| Linux USB port | Replace `BUS-PORT` with the value after `USB` in the list. Use it to select a socket when two identical mice are connected. |
| Python and sleep paths | For the Linux system service, use the absolute paths to your system's Python 3 and sleep executables. For Windows and macOS, use the virtual environment created below. |
| Startup delay | The Linux unit waits 100 ms after detection. Increase it if the mouse resets its LEDs during startup. |

### SteelSeries Aerox 3 RGB on Linux

The same script runs across Linux distributions. The examples target x86-64 systems with hidraw. Check which distribution, CPU architecture and service manager the machine uses.

```bash
cat /etc/os-release
uname -m
cat /proc/1/comm
command -v python3
python3 --version
```

If packages are missing, run the matching command in a root shell. Python 3 is required. `usbutils` is optional and supplies `lsusb`.

| Distribution | Installation command |
| --- | --- |
| Debian, Ubuntu, Linux Mint, KDE neon | `DEBIAN_FRONTEND=noninteractive apt-get install -y -f -q python3 usbutils` |
| [Arch Linux](https://archlinux.org/packages/core/x86_64/python/) and [CachyOS](https://wiki.cachyos.org/cachyos_basic/faq/) on an updated system | `pacman -S --needed python usbutils` |
| [Fedora Workstation](https://packages.fedoraproject.org/pkgs/usbutils/usbutils/) | `dnf install python3 usbutils` |
| [openSUSE Leap or Tumbleweed](https://manpages.opensuse.org/Tumbleweed/zypper/zypper.8.en.html) | `zypper install /usr/bin/python3 usbutils` |
| [Alpine Linux](https://pkgs.alpinelinux.org/package/edge/main/x86_64/python3) | `apk add python3 usbutils` |

Check the USB ID with `lsusb -d 1038:1836` if available. These commands use [Linux hidraw](https://docs.kernel.org/hid/hidraw.html) directly. Start as a regular user. If access is denied, inspect the script and run the one-time test in a root shell.

```bash
python3 -I ./aerox-rgb.py --list
python3 -I ./aerox-rgb.py --dry-run &&
python3 -I ./aerox-rgb.py
```

To select a specific mouse, append **one** of `--port BUS-PORT` or `--device /dev/hidrawN` to the test and colour commands. Use the values from your own list. For automatic use, the service receives the live path from udev.

#### Boot and reconnect with systemd

Use this method if PID 1 is `systemd` and udev is running. Otherwise use [Linux without systemd](#linux-without-systemd). The commands below assume a writable installation with Bash and GNU coreutils. In a root Bash shell, check the paths and daemon.

```bash
type -P python3 sleep install systemctl systemd-analyze udevadm journalctl
udevadm control --ping
```

Use trusted, system-owned paths in the unit. Adjust `/usr/bin/python3` and `/usr/bin/sleep` if they differ. If you change the installation directory, use the same path in `install`, `ExecStart` and the removal steps. Keep `%i` and `%f` literal. [systemd supplies the device path](https://www.freedesktop.org/software/systemd/man/255/systemd.device.html) for each new instance.

By default the rule applies to **each matching Aerox**. To restrict it to one socket, replace `*:1.3/` in the rule with `*/BUS-PORT:1.3/` and substitute your port. The commands keep numbered backups. Use only one Aerox lighting rule.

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
if udevadm verify --help >/dev/null 2>&1; then
    udevadm verify /etc/udev/rules.d/99-aerox-rgb.rules
fi
systemctl daemon-reload
udevadm control --reload
)
```

The block checks the rule with [`udevadm verify`](https://www.freedesktop.org/software/systemd/man/255/udevadm.html) when available (systemd 254+). No `systemctl enable` step is needed. When upgrading, this rule replaces the original `aerox-rgb.service` trigger. The template uses its own delay and reads the installed script's `DEFAULT_COLOR`.

#### Verify or undo the system service

Reconnect the mouse, check all three zones, then read the current boot's log.

```bash
journalctl -b -u 'aerox-rgb@*.service' -n 20 --no-pager -o short-precise
```

A successful run logs `Sent 3 RGB reports` and exits. An inactive one-shot service is normal. To watch future connections, run `journalctl -b -f -n 0 -t aerox-rgb`. Test boot separately with the mouse attached.

- **Change the default** in `/usr/local/sbin/aerox-rgb.py`, then reconnect. A previous unit with an explicit `--color` argument overrides the default. Remove that argument and its value to follow the script.
- **If the LEDs reset to rainbow**, increase `sleep 0.1` to `sleep 0.25` or `sleep 1` in the unit. After changing a unit, run `systemctl daemon-reload` and reconnect.
- **If there are no log entries**, check `--list`, the optional port filter and `udevadm control --ping`. Reconnect after reloading the rule.

<details>
<summary>Uninstall or restore a previous Linux installation</summary>

For a fresh installation at the paths above, remove the three installed files as root.

```bash
rm -f /etc/udev/rules.d/99-aerox-rgb.rules
rm -f /etc/systemd/system/aerox-rgb@.service
rm -f /usr/local/sbin/aerox-rgb.py
systemctl daemon-reload
udevadm control --reload
```

To undo an upgrade, restore the latest numbered backup of each replaced file (for example, move `99-aerox-rgb.rules.~1~` back to `99-aerox-rgb.rules`). Remove only newly added files. Leave the original service and its drop-ins in place, then run `systemctl daemon-reload` and `udevadm control --reload` and reconnect.

</details>

#### Linux without systemd

On systems using [OpenRC](https://docs.alpinelinux.org/user-handbook/0.1a/Working/openrc.html), runit or another init system, the manual commands above work when the kernel exposes hidraw and the account can access the device. To handle reconnects, run the optional watcher.

```bash
python3 -I ./aerox-rgb.py --watch
```

Run the watcher as the desktop user, reconnect the mouse and check the LEDs. Press Ctrl+C to stop the test. A successful dry run checks read access, while setting the LEDs requires write access. For desktop autostart, add the command above with absolute paths to Python and the script. Remove the autostart entry to undo it. See [watcher behaviour](#watcher-behaviour).

### Windows

Use [Python 3.10 or newer](https://www.python.org/downloads/windows/) and PowerShell. Keep the script in a permanent folder. Open PowerShell there as the signed-in user. Create a [virtual environment](https://docs.python.org/3/library/venv.html) once and install [hidapi](https://pypi.org/project/hidapi/0.16.0/). If Python is available as `python`, you can substitute it for `py -3`.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install hidapi==0.16.0
.\.venv\Scripts\python.exe -I .\aerox-rgb.py --list
.\.venv\Scripts\python.exe -I .\aerox-rgb.py --dry-run
```

After verification, set the colour once.

```powershell
.\.venv\Scripts\python.exe -I .\aerox-rgb.py
```

<details>
<summary>Start the Windows watcher at sign-in</summary>

1. Run the last command with `--watch` appended. Reconnect the mouse and check all three zones. Stop the test with Ctrl+C.
2. Run this PowerShell command in the same folder. Copy the line it prints, including the quotes around each path.

```powershell
'"{0}" -I "{1}" --watch' -f (Resolve-Path .\.venv\Scripts\pythonw.exe).Path, (Resolve-Path .\aerox-rgb.py).Path
```

3. Press Win+R, enter `shell:startup` and press Enter. In the [Startup folder](https://support.microsoft.com/en-us/windows/experience/startup-boot/configure-startup-applications-in-windows), choose **New > Shortcut**, paste the copied line and name the shortcut **Aerox RGB**.
4. Sign out and back in. The shortcut uses `pythonw.exe` so it runs without a terminal. To undo it, delete that shortcut and sign out. For diagnostics, use `python.exe` in PowerShell.

</details>

### macOS

Use [Python 3.10 or newer](https://www.python.org/downloads/macos/). Open Terminal in the folder containing the script. Keep that folder in a permanent location if using automatic startup. Run these commands as the signed-in user.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install hidapi==0.16.0
.venv/bin/python -I ./aerox-rgb.py --list
.venv/bin/python -I ./aerox-rgb.py --dry-run
```

After verification, set the colour once.

```bash
.venv/bin/python -I ./aerox-rgb.py
```

<details>
<summary>Start the macOS watcher at login</summary>

Keep `aerox-rgb.py` and `.venv` together in a permanent folder such as `~/Aerox RGB`. From that folder, test `.venv/bin/python -I aerox-rgb.py --watch` and stop it with Ctrl+C. Then run this once as the signed-in user, without `sudo`.

```bash
.venv/bin/python -I - <<'PY'
import os, plistlib
from pathlib import Path

root = Path.cwd()
script = root / "aerox-rgb.py"
if os.geteuid() == 0 or not script.is_file():
    raise SystemExit("Run as your normal user in the folder containing aerox-rgb.py")
label = "local.aerox-rgb"
target = Path.home() / "Library/LaunchAgents" / (label + ".plist")
args = [str(root / ".venv/bin/python"), "-I", str(script), "--watch"]
data = plistlib.dumps(dict(Label=label, ProgramArguments=args, RunAtLoad=True))
os.umask(0o077)
target.parent.mkdir(parents=True, exist_ok=True)
try:
    with target.open("xb") as f:
        f.write(data)
except FileExistsError:
    raise SystemExit(f"Left the existing file {target} unchanged")
print(target)
PY
```

Sign out and back in. The [user LaunchAgent](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html) starts the watcher at login. Reconnect the mouse to check the colour. After changing `DEFAULT_COLOR`, sign out and back in to restart the watcher.

To undo this installation, remove only the file this step created with `rm -i "$HOME/Library/LaunchAgents/local.aerox-rgb.plist"`, then sign out and back in.

</details>

### Watcher behaviour

The optional `--watch` process runs until stopped. It checks for the mouse every 500 ms, waits 100 ms after detecting an attachment and sends the colour once. It closes the handle between connections. A disconnect and reconnect entirely between checks can be missed if the OS reuses the same path. In that case unplug for a second and reconnect.

- Run only one automation method at a time. Use Ctrl+C to stop a foreground watcher. Restart it after editing the default colour.
- With multiple matching mice, the watcher pauses until one remains. On Linux, `--port BUS-PORT` selects a socket. Windows and macOS use HIDAPI and select the matching USB interface automatically.
- On Windows and macOS, use the virtual environment's Python with the package named `hidapi`. If pip cannot find a compatible build, [check the available wheels](https://pypi.org/project/hidapi/0.16.0/#files) against your Python version and CPU architecture. If the mouse fails verification, check the model and close other RGB software.

### Example setup

This is one PC's configuration. Use [your local settings](#find-your-settings) for the paths, port, colour and operating system.

| Setting | Example |
| --- | --- |
| OS | Linux Mint 22.3 Zena, x86-64, systemd and udev |
| Mouse | SteelSeries Aerox 3 Wired, `1038:1836`, configuration 1, interface 3 |
| Linux HID node | `/dev/hidraw20` before reconnect, `/dev/hidraw8` afterwards |
| USB port | `1-3` |
| Colour | Flame orange `#FF2F00`, RGB (255, 47, 0) |
| Delay | The original hardware test used 1 second. The template uses 100 ms. |

For this example, either command below targets the same device while its current node is `/dev/hidraw8`. The first selects the current node, the second selects the USB port.

```bash
python3 -I ./aerox-rgb.py --device /dev/hidraw8 --dry-run
python3 -I ./aerox-rgb.py --port 1-3 --color FF2F00
```

### Device compatibility

The [OpenRGB controller](https://github.com/CalcProgrammer1/OpenRGB/blob/b387c49fbfc329152f8b4977105b5cdb3ac41cb9/Controllers/SteelSeriesController/SteelSeriesAerox3Controller/SteelSeriesAerox3Controller.cpp#L85-L117) and [rivalcfg profile](https://github.com/flozz/rivalcfg/blob/189ff05f4022d58b9bac5cf388ad4a4b4892fc7f/rivalcfg/devices/aerox3.py#L4-L96) document this model's RGB commands. Linux and macOS check the raw HID descriptor. The [Windows HIDAPI backend](https://libusb.info/hidapi/group__API.html) reconstructs descriptors, so the script checks USB identity, interface, usage page and usage there. Hardware testing on other operating systems is still needed.
