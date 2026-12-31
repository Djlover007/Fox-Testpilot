"""Lizenzabfrage für Fox-Programme in Python/tkinter (gleiche Schlüssel wie lizenz/src/foxkey.js in Fox-Rechnung).

PUB ist der öffentliche Code aus „Fox Lizenz“ (nicht geheim). Lassen sich Gerätenummer oder Schlüssel nicht
speichern, bleibt das Programm offen: lieber keine Sperre als ein Aussperren.
"""
import base64
import hashlib
import os
import re
import secrets
import sys
import threading
import unicodedata
from pathlib import Path

PUB = "FOXPAkwAxcOHGduYhIfpRkC88DR-xl2gCBl4zrsb3Kb2oVU8"
ABC = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"

# ---------- P-256 ----------
P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        m = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, P) % P
    else:
        m = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (m * m - a[0] - b[0]) % P
    return x, (m * (a[0] - x) - a[1]) % P


def _mul(k, p):
    r = None
    while k:
        if k & 1:
            r = _add(r, p)
        p = _add(p, p)
        k >>= 1
    return r


def _b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _point(pub):
    b = _unb64(pub[4:])
    x = int.from_bytes(b[1:], "big")
    y = pow((x * x * x - 3 * x + B) % P, (P + 1) // 4, P)
    if len(b) != 33 or b[0] not in (2, 3) or (y * y - (x * x * x - 3 * x + B)) % P:
        raise ValueError("ungültiger Code")
    return x, y if y % 2 == b[0] % 2 else P - y


def _hash(app, dev):
    return int.from_bytes(hashlib.sha256(f"FOX1|{app}|{dev}".encode()).digest(), "big")


def device(raw):
    h = hashlib.sha256(("fox-geraet-roh|" + raw).encode()).digest()
    s = "".join(ABC[(h[2 * i] * 256 + h[2 * i + 1]) % len(ABC)] for i in range(11))
    s += ABC[hashlib.sha256(("fox-geraet|" + s).encode()).digest()[0] % len(ABC)]
    return "-".join((s[:4], s[4:8], s[8:]))


def derive(pw):
    """Hauptschlüssel aus dem Fox-Passwort: (geheim, öffentlicher Code)."""
    seed = hashlib.scrypt(unicodedata.normalize("NFKC", pw).encode(), salt=b"fox-lizenz-v1", n=2 ** 16, r=8, p=1, maxmem=2 ** 27, dklen=32)
    d = int.from_bytes(hashlib.sha512(seed).digest(), "big") % (N - 1) + 1
    x, y = _mul(d, G)
    return d, "FOXP" + _b64(bytes([2 + y % 2]) + x.to_bytes(32, "big"))


def sign(d, app, dev):
    while True:
        k = secrets.randbelow(N - 1) + 1
        r = _mul(k, G)[0] % N
        s = pow(k, -1, N) * (_hash(app, dev) + r * d) % N
        if r and s:
            return "FOXL" + _b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def verify(pub, app, dev, key):
    try:
        key = re.sub(r"\s+", "", key or "")
        b = _unb64(key[4:])
        if not key.startswith("FOXL") or len(b) != 64:
            return False
        r, s = int.from_bytes(b[:32], "big"), int.from_bytes(b[32:], "big")
        if not (0 < r < N and 0 < s < N):
            return False
        w = pow(s, -1, N)
        p = _add(_mul(_hash(app, dev) * w % N, G), _mul(r * w % N, _point(pub)))
        return p is not None and p[0] % N == r
    except Exception:  # noqa: BLE001
        return False


# ---------- Gerät und Speicher ----------
def _raw_id(folder):
    f = folder / "geraet.txt"
    try:
        v = f.read_text(encoding="utf-8").strip()
        if v:
            return v
    except OSError:
        pass
    v = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            v = "win-" + winreg.QueryValueEx(k, "MachineGuid")[0]
    except Exception:  # noqa: BLE001
        v = "zufall-" + secrets.token_hex(16)
    folder.mkdir(parents=True, exist_ok=True)
    f.write_text(v, encoding="utf-8")
    return v


def gate(app, name, folder, pub=PUB, _test=None):
    """True, wenn das Programm starten darf. Fragt sonst nach Schlüssel oder Fox-Passwort."""
    folder = Path(folder)
    store = folder / "lizenz.txt"
    try:
        dev = device(_raw_id(folder))
        if verify(pub, app, dev, store.read_text(encoding="utf-8") if store.exists() else ""):
            return True
        import tkinter as tk
    except Exception:  # noqa: BLE001
        return True

    bg, fg, ok = "#141416", "#f5f1ec", []
    root = tk.Tk()
    root.title(name + " freischalten")
    root.configure(bg=bg)
    root.resizable(False, False)
    try:
        root.iconbitmap(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "fox.ico"))
    except Exception:  # noqa: BLE001
        pass
    box = tk.Frame(root, bg=bg, padx=36, pady=28)
    box.pack()
    font = "Segoe UI"

    def label(text, size=10, color="#b9b0a6", bold=False, **kw):
        w = tk.Label(box, text=text, bg=bg, fg=color, font=(font, size, "bold" if bold else "normal"), wraplength=400, **kw)
        w.pack(pady=(0, 8))
        return w

    def button(text, cmd, color):
        w = tk.Button(box, text=text, command=cmd, bg=color, fg="white", activebackground=color, activeforeground="white", disabledforeground="#ddd",
                      relief="flat", font=(font, 11, "bold"), padx=18, pady=8, cursor="hand2")
        return w

    label(name + " freischalten", 17, fg, True)
    label("Deine Gerätenummer")
    e = tk.Entry(box, font=("Consolas", 17, "bold"), justify="center", width=16, relief="flat", readonlybackground=bg, fg=fg)
    e.insert(0, dev)
    e.configure(state="readonly")
    e.pack(pady=(0, 8))

    def copy():
        root.clipboard_clear()
        root.clipboard_append(dev)
        msg.configure(text="Nummer kopiert.")

    button("Nummer kopieren", copy, "#38343a").pack(pady=(0, 16))
    label("Lizenzschlüssel (FOXL…) oder dein Fox-Passwort")
    t = tk.Text(box, height=3, width=46, wrap="char", font=(font, 11), bg="#232226", fg=fg, insertbackground=fg, relief="flat", padx=10, pady=8)
    t.pack(pady=(0, 12))
    msg = tk.Label(box, text="", bg=bg, fg="#ffb27a", font=(font, 10), wraplength=400, height=2)

    def finish(key):
        go.configure(state="normal", text="Freischalten")
        if not key:
            msg.configure(text=f"Das passt nicht. Ist in Fox Lizenz „{name}“ ausgewählt und stimmt die Gerätenummer?")
            return
        try:
            store.write_text(key, encoding="utf-8")
        except OSError as x:
            msg.configure(text=f"Speichern ging nicht: {x}")
            return
        ok.append(1)
        root.destroy()

    def start(_=None):
        v = t.get("1.0", "end").strip()
        if str(go["state"]) == "disabled":
            return "break"
        if not v:
            msg.configure(text="Bitte Schlüssel oder Passwort eingeben.")
            return "break"
        go.configure(state="disabled", text="Prüfe …")
        msg.configure(text="")
        res = []

        def work():
            key = re.sub(r"\s+", "", v)
            try:
                if not key.startswith("FOXL"):
                    d, p = derive(v)
                    key = sign(d, app, dev) if p == pub else ""
                res.append(key if verify(pub, app, dev, key) else "")
            except Exception:  # noqa: BLE001
                res.append("")

        def poll():
            if res:
                finish(res[0])
            else:
                root.after(80, poll)

        threading.Thread(target=work, daemon=True).start()
        poll()
        return "break"

    go = button("Freischalten", start, "#c9560d")
    go.pack(fill="x")
    msg.pack(pady=(10, 0))
    t.bind("<Return>", start)
    root.update_idletasks()
    root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2}+{max(0, (root.winfo_screenheight() - root.winfo_reqheight()) // 3)}")
    t.focus_force()
    if _test:
        _test(root, t, start, msg, dev)
    root.mainloop()
    return bool(ok)


def selbsttest():
    """Läuft beim Bauen: Rechnung stimmt, und das Fenster öffnet und prüft wirklich."""
    import tempfile
    d, pub = derive("Ein langer Satz als Passwort 7")
    assert pub == "FOXPA773ZEF_HeauhOrQTFWLRD1psJAwYWr1ZKJ1mWc3_yjt", pub
    dev = device("abc")
    assert dev == "TRDV-D2SQ-3CTU", dev
    k = sign(d, "test", dev)
    assert verify(pub, "test", dev, k) and not verify(pub, "x", dev, k) and not verify(PUB, "test", dev, k)
    _point(PUB)
    with tempfile.TemporaryDirectory() as tmp:
        def run(value, expect):
            seen = []

            def drive(root, t, start, msg, _dev):
                t.insert("1.0", value(_dev))
                root.after(100, start)

                def look():
                    if msg["text"]:
                        seen.append(msg["text"])
                        root.destroy()
                    else:
                        root.after(100, look)
                root.after(300, look)
            assert gate("test", "Fox Test", tmp, pub, drive) is expect, seen
        run(lambda x: sign(d, "anders", x), False)
        run(lambda x: "falsches Passwort hier", False)
        run(lambda x: "Ein langer Satz als Passwort 7", True)
        assert gate("test", "Fox Test", tmp, pub) is True
    print("Lizenz-Selbsttest ok")
