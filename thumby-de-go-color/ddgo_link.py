# Thumby De Go & Thumby De Go Color — 16-byte Link Packet Protocol
# Shared verbatim between Original Thumby (thumby.link) and Thumby Color (engine_link).

try:
    import ustruct as struct
except ImportError:
    import struct

MAGIC = 0xD6
PKT_LEN = 16

# Multiplayer session modes
MP_SOLO = 0
MP_VS = 1
MP_COOP = 2

MP_LABELS = ("SOLO", "VS RACE", "CO-OP")

# Packet types
PKT_LOBBY = 1
PKT_VS_STATE = 2
PKT_COOP_HOST = 3
PKT_COOP_GUEST = 4


def _checksum(buf):
    x = 0
    for i in range(PKT_LEN - 1):
        x ^= buf[i]
    return x & 0xFF


def _finalize(raw15):
    b = bytearray(PKT_LEN)
    b[:15] = raw15
    b[15] = _checksum(b)
    return b


def verify(buf):
    if buf is None or len(buf) != PKT_LEN:
        return 0
    if buf[0] != MAGIC:
        return 0
    if _checksum(buf) != buf[15]:
        return 0
    return buf[1]


def pack_lobby(mp_mode, leg_idx, go_flag, ready, sky_pref=0):
    raw = struct.pack(
        "<BBBBBBB8x",
        MAGIC,
        PKT_LOBBY,
        mp_mode & 0xFF,
        leg_idx & 0xFF,
        1 if go_flag else 0,
        1 if ready else 0,
        sky_pref & 0xFF,
    )
    return _finalize(raw)


def unpack_lobby(buf):
    _m, _t, mp_mode, leg_idx, go_flag, ready, sky_pref = struct.unpack("<BBBBBBB8x", buf[:15])
    return {
        "mp_mode": mp_mode,
        "leg_idx": leg_idx,
        "go": bool(go_flag),
        "ready": bool(ready),
        "sky_pref": sky_pref,
    }


def pack_vs_state(pos_cm, speed_kmh, score, leg_idx, mode, horn_on, finished, eb_on, stop_offset_cm, time_left_s):
    sc = max(0, min(65535, int(score)))
    spd = max(0, min(255, int(speed_kmh)))
    off = max(-32000, min(32000, int(stop_offset_cm)))
    tl = max(0, min(255, int(time_left_s)))
    flags = (mode & 0x07)
    if horn_on:
        flags |= 0x08
    if finished:
        flags |= 0x10
    if eb_on:
        flags |= 0x20
    raw = struct.pack(
        "<BBiBHBBhBB",
        MAGIC,
        PKT_VS_STATE,
        int(pos_cm),
        spd,
        sc,
        leg_idx & 0xFF,
        flags,
        off,
        tl,
        0,
    )
    return _finalize(raw)


def unpack_vs_state(buf):
    _m, _t, pos_cm, spd, sc, leg_idx, flags, off, tl, _pad = struct.unpack("<BBiBHBBhBB", buf[:15])
    return {
        "pos_cm": pos_cm,
        "speed_kmh": spd,
        "score": sc,
        "leg_idx": leg_idx,
        "mode": flags & 0x07,
        "horn_on": bool(flags & 0x08),
        "finished": bool(flags & 0x10),
        "eb_on": bool(flags & 0x20),
        "stop_offset_cm": off,
        "time_left_s": tl,
    }


def pack_coop_host(pos_cm, speed_cms, elapsed_s, score, time_left_s, power, brake, ats, mode, leg_idx, sig_asp, whistle_near, horn_on, events_lo):
    spd = max(0, min(65535, int(speed_cms)))
    el = max(0, min(255, int(elapsed_s)))
    sc = max(0, min(65535, int(score)))
    tl = max(0, min(255, int(time_left_s)))
    ctrl = (power & 0x07) | ((brake & 0x0F) << 3) | (0x80 if ats else 0)
    pmode = (mode & 0x07) | ((leg_idx & 0x03) << 3)
    if sig_asp > 0:
        pmode |= 0x20
    if whistle_near:
        pmode |= 0x40
    if horn_on:
        pmode |= 0x80
    raw = struct.pack(
        "<BBiHBHBBBB",
        MAGIC,
        PKT_COOP_HOST,
        int(pos_cm),
        spd,
        el,
        sc,
        tl,
        ctrl,
        pmode,
        events_lo & 0xFF,
    )
    return _finalize(raw)


def unpack_coop_host(buf):
    _m, _t, pos_cm, spd, el, sc, tl, ctrl, pmode, ev_lo = struct.unpack("<BBiHBHBBBB", buf[:15])
    return {
        "pos_cm": pos_cm,
        "speed_cms": spd,
        "elapsed_s": el,
        "score": sc,
        "time_left_s": tl,
        "power": ctrl & 0x07,
        "brake": (ctrl >> 3) & 0x0F,
        "ats": bool(ctrl & 0x80),
        "mode": pmode & 0x07,
        "leg_idx": (pmode >> 3) & 0x03,
        "sig_warn": bool(pmode & 0x20),
        "whistle_near": bool(pmode & 0x40),
        "horn_on": bool(pmode & 0x80),
        "events_lo": ev_lo,
    }


def pack_coop_guest(horn_pressed, horn_held, alert_pressed, eb_pressed, confirm_pressed):
    raw = struct.pack(
        "<BBBBBBB8x",
        MAGIC,
        PKT_COOP_GUEST,
        1 if horn_pressed else 0,
        1 if horn_held else 0,
        1 if alert_pressed else 0,
        1 if eb_pressed else 0,
        1 if confirm_pressed else 0,
    )
    return _finalize(raw)


def unpack_coop_guest(buf):
    _m, _t, hp, hh, ap, ep, cp = struct.unpack("<BBBBBBB8x", buf[:15])
    return {
        "horn_pressed": bool(hp),
        "horn_held": bool(hh),
        "alert_pressed": bool(ap),
        "eb_pressed": bool(ep),
        "confirm_pressed": bool(cp),
    }


class EngineLinkTransport:
    """Thin non-blocking wrapper around Thumby Color's engine_link module."""

    def __init__(self, mod):
        self.mod = mod
        self._buf = bytearray(PKT_LEN)
        self._drop = bytearray(1)
        self._connected_flag = False
        self.last_rx = None
        self.last_rx_age_ms = 0

    def _on_connect(self):
        self._connected_flag = True
        try:
            self.mod.clear_send()
            self.mod.clear_read()
        except Exception:
            pass

    def _on_disconnect(self):
        self._connected_flag = False

    def start(self):
        try:
            self.mod.set_connected_cb(self._on_connect)
            self.mod.set_disconnected_cb(self._on_disconnect)
            self.mod.start()
        except Exception:
            pass

    def stop(self):
        self._connected_flag = False
        try:
            self.mod.stop()
        except Exception:
            pass

    def connected(self):
        try:
            return bool(self.mod.connected())
        except Exception:
            return self._connected_flag

    def is_host(self):
        try:
            return bool(self.mod.is_host())
        except Exception:
            return False

    def send(self, pkt):
        if not self.connected():
            return False
        try:
            self.mod.send(pkt)
            return True
        except Exception:
            return False

    def poll(self):
        """Drain available packets and return the latest valid one (or None)."""
        latest = None
        if not self.connected():
            return None
        try:
            while self.mod.available() >= PKT_LEN:
                self.mod.read_into(self._buf, PKT_LEN)
                if verify(self._buf):
                    latest = bytes(self._buf)
                else:
                    # Resync by discarding a single stray byte
                    self.mod.read_into(self._drop, 1)
        except Exception:
            pass
        return latest


class ThumbyLinkTransport:
    """Thin half-duplex wrapper around Original Thumby's thumby.link module."""

    def __init__(self, mod):
        self.mod = mod
        self._my_turn = True
        self._linked = False
        self._quiet_ticks = 0

    def start(self):
        self._linked = False
        self._my_turn = True
        self._quiet_ticks = 0

    def stop(self):
        self._linked = False

    def connected(self):
        return self._linked

    def send(self, pkt):
        try:
            ok = self.mod.send(pkt)
            if ok:
                self._my_turn = False
            return bool(ok)
        except Exception:
            return False

    def poll(self):
        try:
            data = self.mod.receive()
        except Exception:
            data = None
        if data is not None and verify(data):
            self._linked = True
            self._quiet_ticks = 0
            self._my_turn = True
            return data
        self._quiet_ticks += 1
        if self._quiet_ticks > 60:
            self._linked = False
        return None
