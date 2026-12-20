"""Local-only authenticated PCM echo server for spike A; no audio is stored."""
import argparse
import asyncio
import hmac
import json
import re
import secrets
import time

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed


async def handle(connection, token, expected_origin):
    if connection.request.headers.get("Origin") != expected_origin:
        await connection.close(1008, "Origin refused")
        return
    count = 0
    started = time.monotonic()
    try:
        raw = await asyncio.wait_for(connection.recv(), timeout=5)
        if not isinstance(raw, str) or len(raw) > 1024:
            raise ValueError("invalid hello")
        hello = json.loads(raw)
        if (not isinstance(hello, dict) or hello.get("type") != "hello"
                or hello.get("version") != 1 or not isinstance(hello.get("token"), str)
                or not hello["token"].isascii()
                or not hmac.compare_digest(hello["token"], token)):
            raise ValueError("authentication refused")
        await connection.send(json.dumps({"type": "ready"}))
        async for packet in connection:
            if not isinstance(packet, bytes) or len(packet) != 652:
                await connection.close(1003, "Expected 652-byte PCM frame")
                break
            await connection.send(packet)
            count += 1
    except (ValueError, json.JSONDecodeError, asyncio.TimeoutError):
        await connection.close(1008, "Handshake refused")
    except ConnectionClosed:
        pass
    finally:
        print(json.dumps({"event": "session_end", "frames": count,
                          "duration_seconds": round(time.monotonic() - started, 2)}), flush=True)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extension-id", required=True, help="ID de l'extension Chrome/Edge chargée")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-p]{32}", args.extension_id) or not 1024 <= args.port <= 65535:
        parser.error("ID d'extension ou port invalide")
    token = secrets.token_urlsafe(32)
    origin = f"chrome-extension://{args.extension_id}"
    async with serve(lambda ws: handle(ws, token, origin), "127.0.0.1", args.port,
                     max_size=2048, max_queue=32, compression=None):
        print(f"Écoute sur 127.0.0.1:{args.port}\nJeton (ne pas partager) : {token}", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
