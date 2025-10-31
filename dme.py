#!/usr/bin/env python3
# dme.py
import socket
import threading
import json
import logging
import os

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

def make_logger(node_id):
    logger = logging.getLogger(f"DME-{node_id}")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)
        fh = logging.FileHandler(os.path.join(LOG_DIR, f"{node_id}.log"))
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger

class DME:
    def __init__(self, node_id, host, port, peers):
        """
        node_id: string id for this node
        host, port: where this middleware listens for messages
        peers: dict mapping node_id -> (host, port) for other nodes
        """
        self.node_id = node_id
        self.host = host
        self.port = port
        self.peers = peers  # other nodes
        self.clock_lock = threading.Lock()
        self.clock = 0
        self.request_ts = None  # timestamp of our REQUEST when requested
        self.replies_needed = set()
        self.deferred = set()
        self.server = None
        self.listener_thread = threading.Thread(target=self._serve, daemon=True)
        self.listener_thread.start()
        self.logger = make_logger(node_id)
        self.logger.info(f"DME {node_id} listening on {host}:{port}")
        self.reply_cond = threading.Condition()

    def _send(self, addr, payload):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(3)
            s.connect(addr)
            s.sendall(json.dumps(payload).encode())
            try:
                data = s.recv(65536).decode()
                if data:
                    return json.loads(data)
            except:
                pass
        except Exception as e:
            self.logger.error(f"Failed to send to {addr}: {e}")
        finally:
            try:
                s.close()
            except:
                pass
        return None

    def _broadcast(self, payload):
        for nid, addr in self.peers.items():
            self._send(addr, payload)

    def _inc_clock(self):
        with self.clock_lock:
            self.clock += 1
            return self.clock

    def _update_clock(self, other_ts):
        with self.clock_lock:
            self.clock = max(self.clock, other_ts) + 1
            return self.clock

    def request_cs(self):
        ts = self._inc_clock()
        self.request_ts = ts
        self.replies_needed = set(self.peers.keys())
        self.logger.info(f"[REQUEST] Node {self.node_id} requesting CS with ts={ts}; waiting replies from {self.replies_needed}")
        payload = {
            "msg_type": "REQUEST",
            "from": self.node_id,
            "ts": ts
        }
        self._broadcast(payload)
        with self.reply_cond:
            while len(self.replies_needed) > 0:
                self.reply_cond.wait(timeout=5)
        self.logger.info(f"[ENTER_CS] Node {self.node_id} entering critical section (ts={ts})")

    def release_cs(self):
        self.logger.info(f"[RELEASE] Node {self.node_id} releasing CS (ts={self.request_ts})")
        payload = {
            "msg_type": "RELEASE",
            "from": self.node_id,
            "ts": self._inc_clock()
        }
        self.request_ts = None
        self._broadcast(payload)
        for nid in list(self.deferred):
            addr = self.peers.get(nid)
            if addr:
                reply = {"msg_type": "REPLY", "from": self.node_id, "ts": self._inc_clock()}
                self._send(addr, reply)
            self.deferred.discard(nid)

    def _serve(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((self.host, self.port))
        s.listen(5)
        self.server = s
        while True:
            conn, addr = s.accept()
            t = threading.Thread(target=self._handle_conn, args=(conn, addr), daemon=True)
            t.start()

    def _handle_conn(self, conn, addr):
        try:
            data = conn.recv(65536).decode()
            if not data:
                return
            msg = json.loads(data)
            mtype = msg.get("msg_type")
            sender = msg.get("from")
            ts = msg.get("ts", 0)
            if mtype == "REQUEST":
                self._update_clock(ts)
                self._handle_request(sender, ts)
                conn.sendall(json.dumps({"status":"ok"}).encode())
            elif mtype == "REPLY":
                self._update_clock(ts)
                self._handle_reply(sender)
                conn.sendall(json.dumps({"status":"ok"}).encode())
            elif mtype == "RELEASE":
                self._update_clock(ts)
                self._handle_release(sender, ts)
                conn.sendall(json.dumps({"status":"ok"}).encode())
            else:
                conn.sendall(json.dumps({"status":"error","msg":"unknown message type"}).encode())
        except Exception as e:
            try:
                conn.sendall(json.dumps({"status":"error","msg":str(e)}).encode())
            except:
                pass
        finally:
            try:
                conn.close()
            except:
                pass

    def _handle_request(self, sender, ts):
        my_ts = self.request_ts
        should_defer = False
        if my_ts is None:
            should_defer = False
        else:
            if (ts, sender) < (my_ts, self.node_id):
                should_defer = False
            else:
                should_defer = True

        if should_defer:
            self.deferred.add(sender)
            self.logger.info(f"[DEFER] deferring reply to {sender} (their ts={ts}, my_ts={my_ts})")
        else:
            addr = self.peers.get(sender)
            if addr:
                reply = {"msg_type":"REPLY", "from": self.node_id, "ts": self._inc_clock()}
                self._send(addr, reply)
            self.logger.info(f"[REPLY] sent REPLY to {sender} (their ts={ts})")

    def _handle_reply(self, sender):
        if sender in self.replies_needed:
            self.replies_needed.discard(sender)
            self.logger.info(f"[REPLY_RECV] got REPLY from {sender}. pending: {self.replies_needed}")
            with self.reply_cond:
                if len(self.replies_needed) == 0:
                    self.reply_cond.notify_all()

    def _handle_release(self, sender, ts):
        if sender in self.deferred:
            self.deferred.discard(sender)
            addr = self.peers.get(sender)
            if addr:
                reply = {"msg_type":"REPLY", "from": self.node_id, "ts": self._inc_clock()}
                self._send(addr, reply)
            self.logger.info(f"[RELEASE] processed RELEASE from {sender}, sent deferred REPLY")
        else:
            self.logger.info(f"[RELEASE] processed RELEASE from {sender}")

    def status(self):
        return {
            "node_id": self.node_id,
            "clock": self.clock,
            "request_ts": self.request_ts,
            "replies_needed": list(self.replies_needed),
            "deferred": list(self.deferred)
        }

