"""Przełącza urządzenie miIO (Xiaomi, Yeelight) do innej sieci WiFi bez resetu."""

import argparse
import getpass
import hashlib
import json
import re
import socket
import struct
import sys
import time

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

PORT = 54321
HELLO = bytes.fromhex("21310020") + b"\xff" * 28
ERRORS = (OSError, ValueError)


def md5(data):
    return hashlib.md5(data).digest()


def _cipher(token):
    key = md5(token)
    return Cipher(algorithms.AES(key), modes.CBC(md5(key + token)))


def encrypt(token, message):
    data = json.dumps(message, ensure_ascii=False).encode() + b"\0"
    pad = 16 - len(data) % 16
    enc = _cipher(token).encryptor()
    return enc.update(data + bytes([pad]) * pad) + enc.finalize()


def decrypt(token, data):
    if not data:
        raise ValueError("pusta odpowiedź")
    dec = _cipher(token).decryptor()
    plain = dec.update(data) + dec.finalize()
    return json.loads(plain[: -plain[-1]].rstrip(b"\0"))


class Device:
    def __init__(self, host, token, port=PORT, timeout=4):
        self.address = (host, port)
        self.token = token
        self.timeout = timeout
        self.did = None
        self._id = int(time.time()) % 100000

    def call(self, method, params):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(self.timeout)
            sock.sendto(HELLO, self.address)
            hello = sock.recv(1024)
            if len(hello) < 32:
                raise ValueError("niepełne powitanie")
            did, stamp = struct.unpack(">II", hello[8:16])
            if self.did not in (None, did):
                raise ValueError("pod tym adresem jest inne urządzenie")
            self._id += 1
            body = encrypt(
                self.token, {"id": self._id, "method": method, "params": params}
            )
            head = struct.pack(">HHIII", 0x2131, 32 + len(body), 0, did, stamp + 1)
            sock.sendto(head + md5(head + self.token + body) + body, self.address)
            reply = decrypt(self.token, sock.recv(4096)[32:])
            self.did = did
            return reply

    def info(self):
        result = self.call("miIO.info", []).get("result") or {}
        return {
            "model": result.get("model"),
            "firmware": result.get("fw_ver"),
            "ssid": (result.get("ap") or {}).get("ssid"),
        }


def run(device, ssid, uid, wait=60, ask_secret=getpass.getpass, ask=input):
    """Zwraca kod wyjścia: 0 gotowe, 1 bez zmiany, 2 nie potwierdzono."""
    try:
        info = device.info()
    except ERRORS as err:
        print(f"Brak połączenia albo zły token ({err or type(err).__name__}).")
        return 1
    print(f"Urządzenie: {info['model']}, ID {device.did}, firmware {info['firmware']}")
    print(f"Obecna sieć: {info['ssid']}")
    if ssid is None:
        return 0
    if info["ssid"] == ssid:
        print("Urządzenie jest już w tej sieci.")
        return 0

    password = ask_secret(f"Hasło do {ssid} (niewidoczne): ")
    if password != ask_secret("Powtórz hasło: "):
        print("Hasła są różne. Nic nie wysłano.")
        return 1
    if not 8 <= len(password.encode()) <= 63:
        print("Hasło WPA2 ma od 8 do 63 znaków. Nic nie wysłano.")
        return 1
    if ask(f"Przełączyć urządzenie na {ssid}? Wpisz TAK: ").strip() != "TAK":
        print("Przerwane. Nic nie wysłano.")
        return 1

    try:
        reply = device.call(
            "miIO.config_router", {"ssid": ssid, "passwd": password, "uid": uid}
        )
        if reply.get("error"):
            print(f"Urządzenie odrzuciło polecenie: {reply['error']}")
            return 1
        print("Polecenie przyjęte, czekam na powrót urządzenia.")
    except ERRORS:
        print("Brak odpowiedzi, urządzenie mogło się już przełączać. Czekam.")

    end = time.monotonic() + wait
    while time.monotonic() < end:
        time.sleep(min(5, wait / 4))
        try:
            if device.info()["ssid"] == ssid:
                print(f"Gotowe, urządzenie jest w sieci {ssid}.")
                return 0
        except ERRORS:
            continue
    print("Nie potwierdzono przełączenia. Sprawdź urządzenie w routerze,")
    print("mogło dostać inny adres IP.")
    return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="adres IP urządzenia")
    parser.add_argument("--ssid", help="nowa sieć; bez niej tylko odczyt")
    parser.add_argument("--uid", type=int, help="numer konta Xiaomi, do którego jest przypisane urządzenie")
    parser.add_argument("--wait", type=int, default=60, help="ile sekund czekać na powrót (domyślnie 60)")
    args = parser.parse_args()
    if args.ssid and args.uid is None:
        parser.error("przy --ssid podaj też --uid")
    token = getpass.getpass("Token urządzenia (niewidoczny): ").strip()
    if not re.fullmatch("[0-9a-fA-F]{32}", token):
        print("To nie jest token: ma mieć 32 znaki 0-9 a-f.")
        return 1
    return run(Device(args.host, bytes.fromhex(token)), args.ssid, args.uid, args.wait)


if __name__ == "__main__":
    sys.exit(main())
