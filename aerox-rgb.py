#!/usr/bin/python3 -I
"""Set all three LEDs on a wired SteelSeries Aerox 3 (USB 1038:1836)."""

import argparse
import errno
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time

if sys.platform == "linux":
    import fcntl


# Set any six-digit RGB hex colour (RRGGBB) here for all three zones.
DEFAULT_COLOR = "FF2F00"
VID, PID = 0x1038, 0x1836
NO_DEVICE = "No matching wired Aerox 3 (1038:1836, interface 3) found"
HIDRAW = Path("/sys/class/hidraw")
DEV = Path("/dev")
# The USB interface comes before the HID identifier in the Linux device path.
CONFIG = re.compile(
    r"/(?P<port>[0-9]+-[0-9]+(?:\.[0-9]+)*):1\.3/"
    r"0003:1038:1836\.[0-9A-Fa-f]+/hidraw/hidraw[0-9]+\Z"
)
HIDIOCGRAWINFO = 0x80084803  # _IOR('H', 3, struct hidraw_devinfo) on Linux amd64
DESCRIPTOR = bytes.fromhex(
    "06 c0 ff 09 01 a1 01 06 c1 ff 15 00 26 ff 00 75 "
    "08 09 f0 95 40 81 02 09 f1 95 40 91 02 09 f2 96 02 02 b1 02 c0"
)
TRANSIENT = {errno.EAGAIN, errno.EBUSY, errno.EIO, errno.EPIPE, errno.ETIMEDOUT,
             errno.EPROTO, errno.ENOENT, errno.ENXIO}


def parse_color(value):
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", value):
        raise argparse.ArgumentTypeError(f"expected six hex digits, e.g. {DEFAULT_COLOR}")
    return bytes.fromhex(value.lstrip("#"))


def linux_targets(args):
    """Map exact sysfs paths to labels. Never fall back from an explicit target."""
    if args.syspath is not None:
        paths = [args.syspath]
    elif args.device is not None:
        match = re.fullmatch(r"/dev/(hidraw[0-9]+)", args.device)
        if not match:
            raise ValueError("Use a current /dev/hidrawN node from --list")
        path = (HIDRAW / match[1]).resolve(strict=True)
        if path.name != match[1]:
            raise ValueError("Mismatched hidraw node")
        paths = [path]
    else:
        paths = (link.resolve() for link in HIDRAW.glob("hidraw*"))
    found = {}
    for path in paths:
        match = CONFIG.search(str(path))
        if match and (args.port is None or match["port"] == args.port):
            found[path] = f"/dev/{path.name} (USB {match['port']})"
    return found


def hidapi_targets(hid):
    """Match the vendor-defined lighting collection, never the mouse input."""
    found = {}
    for item in hid.enumerate(VID, PID):
        path = item.get("path")
        if (item.get("vendor_id") == VID and item.get("product_id") == PID
                and item.get("bus_type") == hid.HID_API_BUS_USB
                and item.get("interface_number") == 3
                and item.get("usage_page") == 0xFFC0 and item.get("usage") == 1
                and isinstance(path, bytes) and path):
            found[path] = "wired Aerox 3 (USB 1038:1836, interface 3)"
    return found


def reports(rgb):
    # 0 is the unnumbered HID report ID. Command 0x21 changes one selected zone.
    for zone in range(3):
        offset = 3 + 3 * zone
        packet = bytearray(65)
        packet[:3] = (0, 0x21, 1 << zone)
        packet[offset:offset + 3] = rgb
        yield bytes(packet)


def write_zones(write, rgb):
    for packet in reports(rgb):
        if write(packet) != len(packet):
            raise OSError(errno.EIO, "Incomplete HID report write")


def send_hidapi(hid, path, rgb, dry_run):
    device = hid.device()
    device.open_path(path)
    try:
        # macOS provides raw bytes. Windows reconstructs the descriptor, so
        # use the USB, interface and usage checks above for Windows.
        if sys.platform == "darwin" and bytes(device.get_report_descriptor()) != DESCRIPTOR:
            raise ValueError("Unrecognized Aerox HID descriptor. No reports sent")
        if set(hidapi_targets(hid)) != {path}:
            raise OSError(errno.ENODEV, "HID selection changed during setup")
        if not dry_run:
            write_zones(device.write, rgb)
    finally:
        device.close()


def send(path, rgb, dry_run):
    node = DEV / path.name
    link = HIDRAW / path.name
    if link.resolve(strict=True) != path:
        raise ValueError("Stale HID device path")
    mode = os.O_RDONLY if dry_run else os.O_WRONLY
    fd = os.open(node, mode | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        number = f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}"
        if not stat.S_ISCHR(info.st_mode) or (path / "dev").read_text().strip() != number:
            raise ValueError(f"{node} does not match its sysfs device")
        identity = struct.unpack("=IHH", fcntl.ioctl(fd, HIDIOCGRAWINFO, bytes(8)))
        if identity != (0x0003, VID, PID):
            raise ValueError(f"{node} is not a wired Aerox 3")
        if (path.parents[1] / "report_descriptor").read_bytes() != DESCRIPTOR:
            raise ValueError("Unrecognized Aerox HID descriptor. No reports sent")
        if link.resolve(strict=True) != path:
            raise ValueError("HID device changed during setup")
        if not dry_run:
            write_zones(lambda packet: os.write(fd, packet), rgb)
    finally:
        os.close(fd)


def apply(path, rgb, dry_run=False):
    # Only wait after a transient error. A retry resends complete RGB reports.
    delays = iter((0.05, 0.15, 0.30, 0.40))
    while True:
        try:
            send(path, rgb, dry_run)
            return
        except OSError as exc:
            delay = next(delays, None)
            if delay is None or exc.errno not in TRANSIENT or not path.exists():
                raise
            time.sleep(delay)


def configure(args, hid, path, label):
    if hid is None:
        apply(path, args.color, args.dry_run)
    else:
        send_hidapi(hid, path, args.color, args.dry_run)
    message = "Verified, no writes" if args.dry_run else "Sent 3 RGB reports"
    print(f"{message} for #{args.color.hex().upper()} on {label}", flush=True)


def watch(args, hid, discover):
    """Apply once per observed attachment. Hold no open handles while idle."""
    previous = None
    remaining = 0
    warning = None
    while True:
        try:
            targets = discover()
        except OSError as exc:
            if warning != str(exc):
                warning = str(exc)
                print(f"Cannot enumerate devices: {exc}", file=sys.stderr)
            time.sleep(0.5)
            continue

        if previous not in targets:
            previous, remaining = None, 0
        if len(targets) > 1:
            if warning != "multiple":
                print("Waiting for a single matching mouse", file=sys.stderr)
            warning = "multiple"
        elif targets:
            current, label = next(iter(targets.items()))
            if current != previous:
                previous, remaining = current, 3
                time.sleep(0.1)
            if remaining:
                try:
                    configure(args, hid, current, label)
                except OSError as exc:
                    remaining -= 1
                    action = "Retrying" if remaining else "Reconnect to retry"
                    print(f"aerox-rgb: {exc}. {action}.", file=sys.stderr)
                except ValueError as exc:
                    # A failed identity check must never lead to a blind retry.
                    print(exc, file=sys.stderr)
                    remaining = 0
                else:
                    remaining = 0
            warning = None
        else:
            warning = None
        time.sleep(0.5)


def run(args, hid=None):
    def discover():
        return linux_targets(args) if hid is None else hidapi_targets(hid)

    if args.watch:
        return watch(args, hid, discover)
    targets = discover()
    if args.list_devices:
        print("\n".join(targets.values()) or NO_DEVICE)
        return
    if not targets:
        raise ValueError(NO_DEVICE)
    if len(targets) > 1:
        if hid is None:
            ports = sorted(CONFIG.search(str(p))["port"] for p in targets)
            raise ValueError("Multiple Aerox mice. Choose --port from " + ", ".join(ports))
        raise ValueError("Multiple matching Aerox mice. Connect only one for HIDAPI")
    path, label = next(iter(targets.items()))
    configure(args, hid, path, label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--color", type=parse_color, default=DEFAULT_COLOR,
                        help="RGB hex colour (default %(default)s)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", dest="list_devices", action="store_true",
                      help="list matching USB interfaces without writing")
    mode.add_argument("--dry-run", action="store_true",
                      help="verify the device without sending any reports")
    mode.add_argument("--watch", action="store_true",
                      help="stay running and reapply after detected reconnects")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--port", help="Linux USB port path from --list")
    target.add_argument("--device", help="Linux /dev/hidrawN node for one run")
    target.add_argument("--syspath", type=Path, help="full hidraw sysfs path from systemd")
    args = parser.parse_args()
    if args.watch and (args.device is not None or args.syspath is not None):
        parser.error("--watch needs a dynamic device path. Use --port on Linux")
    hid = None
    if sys.platform in ("darwin", "win32"):
        if any(value is not None for value in (args.port, args.device, args.syspath)):
            parser.error("--device, --port and --syspath are Linux-only")
        try:
            import hid
        except ImportError as exc:
            sys.exit(f"Install hidapi==0.16.0 in this Python environment ({exc})")
        if not all(hasattr(hid, name) for name in ("HID_API_BUS_USB", "enumerate", "device")):
            sys.exit("Expected the hid module from hidapi==0.16.0")
    elif sys.platform != "linux":
        parser.error("Supported platforms are Linux, Windows and macOS")
    try:
        run(args, hid)
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, OSError) as exc:
        sys.exit(f"aerox-rgb: {exc}")


if __name__ == "__main__":
    main()
