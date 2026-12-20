"""Integration tests for the experimental local WebSocket endpoint."""
import importlib.util
import json
from pathlib import Path
import unittest

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

spec = importlib.util.spec_from_file_location("spike_server", Path(__file__).resolve().parents[1] / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)
ORIGIN = "chrome-extension://" + "a" * 32


class EchoTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = await serve(lambda ws: server.handle(ws, "test-secret", ORIGIN),
                                  "127.0.0.1", 0, max_size=2048, compression=None)
        self.url = f"ws://127.0.0.1:{self.server.sockets[0].getsockname()[1]}"

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def hello(self, ws, token="test-secret"):
        await ws.send(json.dumps({"type": "hello", "version": 1, "token": token}))

    async def test_echo_preserves_frame(self):
        async with connect(self.url, origin=ORIGIN) as ws:
            await self.hello(ws)
            self.assertEqual(json.loads(await ws.recv()), {"type": "ready"})
            frame = bytes(range(256)) * 2 + bytes(140)
            self.assertEqual(len(frame), 652)
            await ws.send(frame)
            self.assertEqual(await ws.recv(), frame)

    async def test_wrong_origin_rejected(self):
        async with connect(self.url, origin="https://example.com") as ws:
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
            self.assertEqual(ws.close_code, 1008)

    async def test_wrong_token_rejected(self):
        async with connect(self.url, origin=ORIGIN) as ws:
            await self.hello(ws, "wrong")
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
            self.assertEqual(ws.close_code, 1008)

    async def test_non_ascii_token_rejected(self):
        async with connect(self.url, origin=ORIGIN) as ws:
            await self.hello(ws, "é")
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
            self.assertEqual(ws.close_code, 1008)

    async def test_malformed_frame_rejected(self):
        async with connect(self.url, origin=ORIGIN) as ws:
            await self.hello(ws)
            await ws.recv()
            await ws.send(b"short")
            with self.assertRaises(ConnectionClosed):
                await ws.recv()
            self.assertEqual(ws.close_code, 1003)


if __name__ == "__main__":
    unittest.main()
