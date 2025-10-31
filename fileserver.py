#!/usr/bin/env python3
# fileserver.py
import socket
import threading
import json
import argparse
import os

CHAT_FILE = "chat.txt"
LOCK = threading.Lock()

def handle_client(conn, addr):
    try:
        data = conn.recv(65536).decode()
        if not data:
            return
        req = json.loads(data)
        if req.get("type") == "view":
            with LOCK:
                if not os.path.exists(CHAT_FILE):
                    open(CHAT_FILE, "w").close()
                with open(CHAT_FILE, "r") as f:
                    lines = f.read()
            resp = {"status": "ok", "content": lines}
            conn.sendall(json.dumps(resp).encode())
        elif req.get("type") == "post":
            entry = req.get("entry", "")
            with LOCK:
                with open(CHAT_FILE, "a") as f:
                    f.write(entry.rstrip() + "\n")
            resp = {"status": "ok"}
            conn.sendall(json.dumps(resp).encode())
        else:
            conn.sendall(json.dumps({"status":"error", "msg":"unknown request"}).encode())
    except Exception as e:
        try:
            conn.sendall(json.dumps({"status":"error", "msg":str(e)}).encode())
        except:
            pass
    finally:
        conn.close()

def serve(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((host, port))
    s.listen(5)
    print(f"[FileServer] Listening on {host}:{port}. Shared file: {CHAT_FILE}")
    while True:
        conn, addr = s.accept()
        t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
        t.start()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=9000)
    args = parser.parse_args()
    serve(args.host, args.port)
