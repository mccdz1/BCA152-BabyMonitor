"""Guide a short local Lab 6 microphone test. Read only, no audio or log files."""

import argparse
import re
import sys
import time

import serial
from serial.tools import list_ports

LINE = re.compile(
    rb"\((\d+)\) LAB6: RMS .*?\| (matched pair|speech filtered|support|below threshold) \|"
)
PHASES = [
    ("Quiet", "Stay quiet.", 10),
    ("Speech", "Speak normally near the mic.", 15),
    ("Claps", "Clap three to five times.", 8),
    ("Cry", "Play the recorded baby cry at moderate volume.", 15),
    ("Quiet after playback", "Stop playback. Stay quiet.", 10),
]


def scores(port, seconds, waiting=False):
    end = time.monotonic() + seconds
    times = []
    detected = blocked = 0
    while time.monotonic() < end:
        line = port.readline()
        if b"LAB6: Live Alerts ON" in line or b"LAB6: Cry Test ON" in line:
            raise RuntimeError("Turn off Live Alerts and Cry Test before testing.")
        if any(
            s in line
            for s in (b"Inference failed", b"Flat signal", b"Sample queue", b"Microphone read interrupted")
        ):
            raise RuntimeError("Check the PlatformIO monitor and microphone signal.")
        match = LINE.search(line)
        if not match:
            continue
        if waiting:
            return
        stamp = int(match[1])
        if times and not 0 < stamp - times[-1] <= 1500:
            raise RuntimeError("Missing scores or a reboot. Repeat this phase.")
        times.append(stamp)
        detected += match[2] == b"matched pair"
        blocked += match[2] == b"speech filtered"
    if waiting or len(times) < seconds - 1:
        raise RuntimeError("Missing mic scores. Check USB, Wi-Fi and RainMaker.")
    return len(times), detected, blocked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="Lab 6 USB serial port")
    args = parser.parse_args()
    if not args.port:
        usb = [p.device for p in list_ports.comports() if p.vid is not None]
        if len(usb) != 1:
            parser.error("Connect just the Lab 6 S3 or specify --port.")
        args.port = usb[0]
    print("Leave Live Alerts and Cry Test off. Have a recorded cry ready.")
    print("Waiting for Lab 6 microphone scores…")
    with serial.Serial(args.port, 115200, timeout=0.15) as port:
        scores(port, 45, waiting=True)
        for name, prompt, seconds in PHASES:
            if name != "Quiet after playback":
                input(f"{name} · {prompt} Press Return when ready for the countdown. ")
                print("Stay quiet for five seconds…", flush=True)
                port.reset_input_buffer()
                scores(port, 5)
            print(f"NOW · {prompt} ({seconds} seconds)", flush=True)
            n, hit, rejected = scores(port, seconds)
            expected = name == "Cry"
            status = (
                "PASS"
                if bool(hit) == expected
                else "MISS"
                if expected
                else "FALSE MATCH"
            )
            print(
                f"{name} · {status} · {hit} matches and {rejected} filtered in {n} windows"
            )
            if name == "Cry":
                # Allow the two-second pairing window to clear before measuring quiet.
                print("Stop playback now.", flush=True)
                scores(port, 4)
    print("These results count matching windows. Notification delivery is separate.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, serial.SerialException, KeyboardInterrupt) as exc:
        sys.exit(str(exc) or "Stopped.")
