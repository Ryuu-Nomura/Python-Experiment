#!/usr/bin/python3 -I
"""Set all three LEDs on a wired SteelSeries Aerox 3 (USB 1038:1836)."""

import argparse
import errno
import fcntl
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time


# Set any six-digit RGB hex colour (RRGGBB) here for all three zones.
DEFAULT_COLOR = "FF2F00"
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


def select_device(syspath=None, port=None):
    # systemd supplies the exact event path, including the HID instance number.
    # Never fall back to another mouse after a disconnect.
    if syspath is not None:
        if not CONFIG.search(str(syspath)):
            raise ValueError("Expected a wired Aerox 3 configuration interface")
        return syspath

    found = {}
    for link in HIDRAW.glob("hidraw*"):
        path = link.resolve()
        match = CONFIG.search(str(path))
        if match and (port is None or match["port"] == port):
            found[match["port"]] = path
    if not found:
        raise ValueError("No matching wired Aerox 3 (1038:1836, interface 3) found")
    if len(found) != 1:
        raise ValueError("Multiple Aerox mice. Choose --port from " + ", ".join(sorted(found)))
    return next(iter(found.values()))


def reports(rgb):
    # 0 is the unnumbered HID report ID. Command 0x21 changes one selected zone.
    for zone in range(3):
        offset = 3 + 3 * zone
        packet = bytearray(65)
        packet[:3] = (0, 0x21, 1 << zone)
        packet[offset:offset + 3] = rgb
        yield bytes(packet)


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
        if identity != (0x0003, 0x1038, 0x1836):
            raise ValueError(f"{node} is not a wired Aerox 3")
        if (path.parents[1] / "report_descriptor").read_bytes() != DESCRIPTOR:
            raise ValueError("Unrecognized Aerox HID descriptor. No reports sent")
        if link.resolve(strict=True) != path:
            raise ValueError("HID device changed during setup")
        if not dry_run:
            for packet in reports(rgb):
                if os.write(fd, packet) != len(packet):
                    raise OSError(errno.EIO, "Short HID report write")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--color", type=parse_color, default=DEFAULT_COLOR,
                        help="RGB hex colour (default %(default)s)")
    parser.add_argument("--dry-run", action="store_true",
                        help="verify the device without sending any reports")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--port", help="USB port path, e.g. 1-3 or 1-3.2")
    target.add_argument("--syspath", type=Path, help="full hidraw sysfs path from systemd")
    args = parser.parse_args()
    try:
        path = select_device(args.syspath, args.port)
        apply(path, args.color, args.dry_run)
    except (ValueError, OSError) as exc:
        sys.exit(f"aerox-rgb: {exc}")
    message = "Verified, no writes" if args.dry_run else "Sent 3 RGB reports"
    port = CONFIG.search(str(path))["port"]
    print(f"{message} for #{args.color.hex().upper()} on {DEV / path.name} (USB {port})")


if __name__ == "__main__":
    main()
