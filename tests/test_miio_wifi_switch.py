"""Testy na udawanym urządzeniu na 127.0.0.1."""

import pathlib
import socket
import struct
import sys
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import miio_wifi_switch as m

TOKEN = bytes(range(16))
PASSWORD = "przykład 123"


class FakeDevice:
    def __init__(self, reject=False, silent=False):
        self.ssid, self.params = "STARA", None
        self.reject, self.silent = reject, silent
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.stop = False
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def close(self):
        self.stop = True
        self.thread.join()
        self.sock.close()

    def serve(self):
        while not self.stop:
            try:
                data, addr = self.sock.recvfrom(4096)
            except OSError:
                continue
            head = struct.pack(">HHIII", 0x2131, 32, 0, 1234, 100)
            if data == m.HELLO:
                self.sock.sendto(head + b"\0" * 16, addr)
                continue
            if data[16:32] != m.md5(data[:16] + TOKEN + data[32:]):
                continue
            msg = m.decrypt(TOKEN, data[32:])
            reply = {"id": msg["id"], "result": {"model": "test.light", "ap": {"ssid": self.ssid}}}
            if msg["method"] == "miIO.config_router":
                self.params = msg["params"]
                reply = {"id": msg["id"], "result": ["ok"]}
                if self.reject:
                    reply = {"id": msg["id"], "error": {"code": -1}}
                elif not self.silent:
                    self.ssid = msg["params"]["ssid"]
            body = m.encrypt(TOKEN, reply)
            self.sock.sendto(head + m.md5(head + TOKEN + body) + body, addr)


class SwitchTest(unittest.TestCase):
    def switch(self, token=TOKEN, ssid="NOWA", passwords=(PASSWORD, PASSWORD), answer="TAK", **kw):
        self.fake = FakeDevice(**kw)
        self.addCleanup(self.fake.close)
        device = m.Device("127.0.0.1", token, self.fake.sock.getsockname()[1], timeout=0.5)
        answers = iter(passwords)
        return m.run(device, ssid, 42, 0.4, lambda _: next(answers), lambda _: answer)

    def test_switch(self):
        self.assertEqual(self.switch(), 0)
        self.assertEqual(self.fake.params, {"ssid": "NOWA", "passwd": PASSWORD, "uid": 42})

    def test_nothing_sent(self):
        for kw in (
            {"token": bytes(16)},
            {"passwords": (PASSWORD, "inne haslo")},
            {"passwords": ("krotkie", "krotkie")},
            {"answer": "nie"},
        ):
            with self.subTest(kw):
                self.assertEqual(self.switch(**kw), 1)
                self.assertIsNone(self.fake.params)

    def test_read_only_and_same_network(self):
        for ssid in (None, "STARA"):
            with self.subTest(ssid):
                self.assertEqual(self.switch(ssid=ssid), 0)
                self.assertIsNone(self.fake.params)

    def test_rejected(self):
        self.assertEqual(self.switch(reject=True), 1)

    def test_not_confirmed(self):
        self.assertEqual(self.switch(silent=True), 2)


if __name__ == "__main__":
    unittest.main()
