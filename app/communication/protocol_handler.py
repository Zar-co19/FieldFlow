import json
from PySide6.QtCore import QObject, Signal
from app.config.settings import MAX_LINE_BYTES

class ProtocolHandler(QObject):
    log = Signal(str)
    message_received = Signal(str, object)
    client_connected = Signal(str)
    client_disconnected = Signal(str)
    server_state = Signal(bool)

    def __init__(self):
        super().__init__()
        self._server = None
        self._thread = None
        self._stop = False
        self._clients = {}
        self._lock = __import__('threading').RLock()

    @property
    def running(self):
        return self._server is not None

    def start(self, host="0.0.0.0", port=5000):
        import threading
        if self._thread and self._thread.is_alive(): return
        self._stop = False
        self._thread = threading.Thread(target=self._serve, args=(host, int(port)), daemon=True)
        self._thread.start()

    def stop(self):
        import socket
        self._stop = True
        server = self._server
        if server:
            try: server.close()
            except OSError: pass
        with self._lock:
            clients = list(self._clients.values())
        for sock, _ in clients:
            try: sock.shutdown(socket.SHUT_RDWR)
            except OSError: pass
            try: sock.close()
            except OSError: pass

    def _serve(self, host, port):
        import socket
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server = server
        try:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((host, port)); server.listen(16); server.settimeout(0.5)
            self.log.emit(f"TCP LISTENER READY: {host}:{port}")
            self.server_state.emit(True)
            while not self._stop:
                try: conn, addr = server.accept()
                except socket.timeout: continue
                except OSError: break
                peer = f"{addr[0]}:{addr[1]}"
                with self._lock: self._clients[peer] = (conn, addr)
                self.client_connected.emit(peer)
                self.log.emit(f"TCP CONNECTED: {peer}")
                import threading
                threading.Thread(target=self._read_client, args=(conn, peer), daemon=True).start()
        except OSError as exc:
            if not self._stop: self.log.emit(f"TCP SERVER ERROR: {exc}")
        finally:
            try: server.close()
            except OSError: pass
            self._server = None
            self.server_state.emit(False)
            self.log.emit("TCP LISTENER STOPPED")

    def _read_client(self, conn, peer):
        import socket
        buf = bytearray()
        try:
            conn.settimeout(1.0)
            while not self._stop:
                try: data = conn.recv(4096)
                except socket.timeout: continue
                if not data: break
                buf.extend(data)
                if len(buf) > MAX_LINE_BYTES and b"\n" not in buf:
                    self.log.emit(f"RX REJECTED: line too large from {peer}"); break
                while b"\n" in buf:
                    line, _, tail = buf.partition(b"\n"); buf = bytearray(tail)
                    line = line.strip(b"\r \t")
                    if not line: continue
                    try:
                        obj = json.loads(line.decode("utf-8"))
                        if not isinstance(obj, dict): obj = {"_value": obj}
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self.log.emit(f"RX INVALID JSON from {peer}: {line[:120]!r}"); continue
                    self.message_received.emit(peer, obj)
        except OSError as exc:
            if not self._stop: self.log.emit(f"TCP CLIENT ERROR {peer}: {exc}")
        finally:
            with self._lock: self._clients.pop(peer, None)
            try: conn.close()
            except OSError: pass
            self.client_disconnected.emit(peer)
            self.log.emit(f"TCP DISCONNECTED: {peer}")

    def send_json(self, peer, message):
        raw = (json.dumps(message, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        with self._lock:
            item = self._clients.get(peer)
        if not item:
            self.log.emit(f"TX FAILED: no connected client {peer}"); return False
        sock, _ = item
        try:
            sock.sendall(raw)
            self.log.emit(f"TX {peer}: {message.get('type', 'json')}")
            return True
        except OSError as exc:
            self.log.emit(f"TX ERROR {peer}: {exc}"); return False

    def connected_peers(self):
        with self._lock: return list(self._clients.keys())
