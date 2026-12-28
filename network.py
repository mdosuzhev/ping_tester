import os
import re
import sys
import subprocess
import time
from ipaddress import IPv4Address

DEFAULT = '1.1.1.1 1.0.0.1 8.8.8.8 8.8.4.4 9.9.9.9 149.112.112.112 208.67.222.222 208.67.220.220 94.140.14.14 94.140.15.15'.split()
WIN = sys.platform == 'win32'
SYSTEM = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32')


def addresses(raw):
    items = list(dict.fromkeys(raw.replace(',', ' ').split()))
    if not 1 <= len(items) <= 16:
        raise ValueError
    for item in items:
        ip = IPv4Address(item)
        if ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise ValueError
    return items


def run(args, stop, limit):
    if stop.is_set():
        return None
    try:
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              env=dict(os.environ, LC_ALL='C'),
                              creationflags=0x08000000 if WIN else 0) as p:
            deadline = time.monotonic() + limit
            while True:
                if stop.is_set() or time.monotonic() >= deadline:
                    p.kill()
                    p.communicate()
                    return None
                try:
                    output = p.communicate(timeout=.1)[0].decode('ascii', 'ignore')
                    return output if p.returncode in (0, 1, 2) else None
                except subprocess.TimeoutExpired:
                    continue
    except OSError:
        return None


def gateway(stop):
    if WIN:
        script = ("Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' | "
                  "Sort-Object {$_.RouteMetric + $_.InterfaceMetric} | "
                  "Select-Object -First 1 -ExpandProperty NextHop")
        out = run([os.path.join(SYSTEM, 'WindowsPowerShell','v1.0','powershell.exe'),
                   '-NoProfile','-NonInteractive','-Command',script], stop, 5)
    else:
        out = run(['/sbin/route','-n','get','default'], stop, 3)
        match = re.search(r'gateway:\s*([0-9.]+)', out or '')
        out = match[1] if match else None
    try:
        return addresses((out or '').strip())[0]
    except ValueError:
        return None


def parse(out, windows):
    if windows:
        # Windows localizes time but retains TTL on echo replies.
        if not re.search(r'\bTTL\s*=\s*\d+', out, re.I):
            return []
        values = re.findall(r'([=<])\s*(\d+)\s*[^0-9=]*TTL\s*=', out, re.I)
    else:
        values = re.findall(r'time([=<])([0-9.]+) ms', out)
    return [.5 if op == '<' else float(v) for op, v in values]


def probe(ip, stop, progress):
    samples = []
    for i in range(4):
        args = ([os.path.join(SYSTEM,'PING.EXE'),'-4','-n','1','-w','1000',ip]
                if WIN else ['/sbin/ping','-n','-c','1','-W','1000','-t','2',ip])
        out = run(args, stop, 3)
        if out is None or not out.strip():
            return None
        values = parse(out, WIN)
        if not values and (('TTL=' in out.upper() and WIN) or
                           (not WIN and 'packets transmitted' not in out and 'packet transmitted' not in out)):
            return None
        samples.extend(values[:1])
        progress(i+1, samples.copy())
        if i < 3 and stop.wait(.35):
            return None
    return samples


