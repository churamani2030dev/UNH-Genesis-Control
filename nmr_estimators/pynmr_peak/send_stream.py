"""Stand-in for PyNMR's neural_net destination: send a JSONL sweep file to the listener (CRLF lines, send-only),
optionally also to the Genesis online fitter (8777, one reply per sweep). --rate sweeps/s (0 = full speed)."""
import gzip, argparse, json, socket, time, threading
a = argparse.ArgumentParser(); a.add_argument("file"); a.add_argument("--port", type=int, default=8780)
a.add_argument("--genesis-port", type=int, default=0); a.add_argument("--rate", type=float, default=0)
a.add_argument("--drop-at", type=int, default=0, help="close and reopen the connection after this many sweeps (test)")
o = a.parse_args()
lines = [l.rstrip("\r\n") for l in (gzip.open(o.file, "rt") if o.file.endswith(".gz") else open(o.file)) if l.strip()]
def conn(p): s = socket.create_connection(("127.0.0.1", p), timeout=5); s.settimeout(None); return s
s = conn(o.port); g = conn(o.genesis_port) if o.genesis_port else None
gf = g.makefile("rb") if g else None; replies = []
if g:
    threading.Thread(target=lambda: [replies.append(json.loads(l)) for l in gf], daemon=True).start()
t0 = time.time()
for i, l in enumerate(lines):
    m = json.loads(l); m.pop("_truth", None); out = (json.dumps(m) + "\r\n").encode()
    try:
        s.sendall(out)
    except OSError:
        print("listener connection lost; reconnecting", flush=True)
        for _ in range(60):
            try:
                s = conn(o.port); break
            except OSError:
                time.sleep(1)
        s.sendall(out)
    if g: g.sendall(out)
    if o.drop_at and i + 1 == o.drop_at:
        s.close(); time.sleep(2); s = conn(o.port); print("reconnected", flush=True)
    if o.rate: time.sleep(max(0, t0 + (i + 1) / o.rate - time.time()))
print(f"sent {len(lines)} sweeps in {time.time()-t0:.1f} s", flush=True)
if g:
    end = time.time() + 60
    while len(replies) < len(lines) and time.time() < end: time.sleep(0.5)
    print(f"Genesis replies: {len(replies)}; ok {sum(1 for r in replies if r.get('P_fit') is not None)}", flush=True)
s.close()
