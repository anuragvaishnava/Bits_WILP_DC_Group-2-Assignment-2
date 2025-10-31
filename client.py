#!/usr/bin/env python3
# client.py
import argparse
import json
import socket
import time
from datetime import datetime
from dme import DME

def send_fileserver_request(host, port, payload, timeout=5):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        s.sendall(json.dumps(payload).encode())
        data = s.recv(65536).decode()
        if data:
            return json.loads(data)
    except Exception as e:
        return {"status":"error", "msg": str(e)}
    finally:
        try:
            s.close()
        except:
            pass

def format_local_entry(node_id, text):
    ts = datetime.now().strftime("%d %b %I:%M%p")
    entry = f"{ts} {node_id}: {text}"
    return entry

def repl_loop(node_id, dme, fileserver_host, fileserver_port):
    print(f"Welcome {node_id}. Commands: view  OR post <text>  OR status  OR exit")
    while True:
        try:
            raw = input(f"{node_id}> ").strip()
        except EOFError:
            break
        if not raw:
            continue
        parts = raw.split(" ", 1)
        cmd = parts[0].lower()
        if cmd == "view":
            resp = send_fileserver_request(fileserver_host, fileserver_port, {"type":"view"})
            if resp.get("status") == "ok":
                print(resp.get("content", ""))
            else:
                print("Error:", resp.get("msg"))
        elif cmd == "post":
            if len(parts) < 2:
                print("Usage: post <text>")
                continue
            text = parts[1].strip().strip('"')
            entry = format_local_entry(node_id, text)
            dme.request_cs()
            try:
                resp = send_fileserver_request(fileserver_host, fileserver_port, {"type":"post", "entry": entry})
                if resp.get("status") == "ok":
                    print("[POSTED]")
                else:
                    print("Post error:", resp)
            finally:
                dme.release_cs()
        elif cmd == "status":
            print(json.dumps(dme.status(), indent=2))
        elif cmd in ("exit", "quit"):
            print("Exiting.")
            break
        else:
            print("Unknown command. Use view OR post <text> OR status OR exit.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--node-id", required=True, help="This node's id (e.g., node2)")
    parser.add_argument("--host", default="0.0.0.0", help="Host to listen for DME messages")
    parser.add_argument("--port", type=int, required=True, help="Port to listen for DME messages")
    parser.add_argument("--peers", required=True, help="JSON file with peers mapping (node_id -> [host,port])")
    parser.add_argument("--fileserver-host", default="127.0.0.1")
    parser.add_argument("--fileserver-port", type=int, default=9000)
    args = parser.parse_args()

    with open(args.peers, "r") as f:
        peers_raw = json.load(f)
    peers = {}
    for nid, hp in peers_raw.items():
        if nid == args.node_id:
            continue
        peers[nid] = tuple(hp)

    dme = DME(node_id=args.node_id, host=args.host, port=args.port, peers=peers)
    repl_loop(args.node_id, dme, args.fileserver_host, args.fileserver_port)
