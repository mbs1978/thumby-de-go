# Thumby De Go & Thumby De Go Color — 16-byte Link Packet Protocol
# Shared verbatim between Original Thumby (MicroPython 1.19, thumby.link)
# and Thumby Color (MicroPython 1.24, engine_link).
# Uses pure byte arithmetic (no ustruct padding quirks, no slice assignment).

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


def _seal(b):
    b[15] = _checksum(b)
    return b


def _put_u16(b, idx, val):
    v = int(val)
    if v < 0:
        v = 0
    elif v > 65535:
        v = 65535
    b[idx] = v & 0xFF
    b[idx + 1] = (v >> 8) & 0xFF


def _get_u16(b, idx):
    return b[idx] | (b[idx + 1] << 8)


def _put_i16(b, idx, val):
    v = int(val)
    if v < -32768:
        v = -32768
    elif v > 32767:
        v = 32767
    if v < 0:
        v += 65536
    b[idx] = v & 0xFF
    b[idx + 1] = (v >> 8) & 0xFF


def _get_i16(b, idx):
    v = b[idx] | (b[idx + 1] << 8)
    return v - 65536 if v >= 32768 else v


def _put_i32(b, idx, val):
    v = int(val)
    if v < 0:
        v += 0x100000000
    b[idx] = v & 0xFF
    b[idx + 1] = (v >> 8) & 0xFF
    b[idx + 2] = (v >> 16) & 0xFF
    b[idx + 3] = (v >> 24) & 0xFF


def _get_i32(b, idx):
    v = b[idx] | (b[idx + 1] << 8) | (b[idx + 2] << 16) | (b[idx + 3] << 24)
    return v - 0x100000000 if v >= 0x80000000 else v


def verify(buf):
    if buf is None or len(buf) != PKT_LEN:
        return 0
    if buf[0] != MAGIC:
        return 0
    if _checksum(buf) != buf[15]:
        return 0
    return buf[1]


def pack_lobby(mp_mode, leg_idx, go_flag, ready, sky_pref=0):
    b = bytearray(PKT_LEN)
    b[0] = MAGIC
    b[1] = PKT_LOBBY
    b[2] = mp_mode & 0xFF
    b[3] = leg_idx & 0xFF
    b[4] = 1 if go_flag else 0
    b[5] = 1 if ready else 0
    b[6] = sky_pref & 0xFF
    return _seal(b)


def unpack_lobby(buf):
    return {
        "mp_mode": buf[2],
        "leg_idx": buf[3],
        "go": bool(buf[4]),
        "ready": bool(buf[5]),
        "sky_pref": buf[6],
    }


def pack_vs_state(pos_cm, speed_kmh, score, leg_idx, mode, horn_on, finished, eb_on, stop_offset_cm, time_left_s):
    spd = int(speed_kmh)
    if spd < 0:
        spd = 0
    elif spd > 255:
        spd = 255
    tl = int(time_left_s)
    if tl < 0:
        tl = 0
    elif tl > 255:
        tl = 255
    flags = mode & 0x07
    if horn_on:
        flags |= 0x08
    if finished:
        flags |= 0x10
    if eb_on:
        flags |= 0x20

    b = bytearray(PKT_LEN)
    b[0] = MAGIC
    b[1] = PKT_VS_STATE
    _put_i32(b, 2, pos_cm)
    b[6] = spd
    _put_u16(b, 7, score)
    b[9] = leg_idx & 0xFF
    b[10] = flags
    _put_i16(b, 11, stop_offset_cm)
    b[13] = tl
    b[14] = 0
    return _seal(b)


def unpack_vs_state(buf):
    flags = buf[10]
    return {
        "pos_cm": _get_i32(buf, 2),
        "speed_kmh": buf[6],
        "score": _get_u16(buf, 7),
        "leg_idx": buf[9],
        "mode": flags & 0x07,
        "horn_on": bool(flags & 0x08),
        "finished": bool(flags & 0x10),
        "eb_on": bool(flags & 0x20),
        "stop_offset_cm": _get_i16(buf, 11),
        "time_left_s": buf[13],
    }


def pack_coop_host(pos_cm, speed_cms, elapsed_s, score, time_left_s, power, brake, ats, mode, leg_idx, sig_asp, whistle_near, horn_on, events_lo):
    el = int(elapsed_s)
    if el < 0:
        el = 0
    elif el > 255:
        el = 255
    tl = int(time_left_s)
    if tl < 0:
        tl = 0
    elif tl > 255:
        tl = 255
    ctrl = (power & 0x07) | ((brake & 0x0F) << 3) | (0x80 if ats else 0)
    pmode = (mode & 0x07) | ((leg_idx & 0x03) << 3)
    if sig_asp > 0:
        pmode |= 0x20
    if whistle_near:
        pmode |= 0x40
    if horn_on:
        pmode |= 0x80

    b = bytearray(PKT_LEN)
    b[0] = MAGIC
    b[1] = PKT_COOP_HOST
    _put_i32(b, 2, pos_cm)
    _put_u16(b, 6, speed_cms)
    b[8] = el
    _put_u16(b, 9, score)
    b[11] = tl
    b[12] = ctrl
    b[13] = pmode
    b[14] = events_lo & 0xFF
    return _seal(b)


def unpack_coop_host(buf):
    ctrl = buf[12]
    pmode = buf[13]
    return {
        "pos_cm": _get_i32(buf, 2),
        "speed_cms": _get_u16(buf, 6),
        "elapsed_s": buf[8],
        "score": _get_u16(buf, 9),
        "time_left_s": buf[11],
        "power": ctrl & 0x07,
        "brake": (ctrl >> 3) & 0x0F,
        "ats": bool(ctrl & 0x80),
        "mode": pmode & 0x07,
        "leg_idx": (pmode >> 3) & 0x03,
        "sig_warn": bool(pmode & 0x20),
        "whistle_near": bool(pmode & 0x40),
        "horn_on": bool(pmode & 0x80),
        "events_lo": buf[14],
    }


def pack_coop_guest(horn_pressed, horn_held, alert_pressed, eb_pressed, confirm_pressed):
    b = bytearray(PKT_LEN)
    b[0] = MAGIC
    b[1] = PKT_COOP_GUEST
    b[2] = 1 if horn_pressed else 0
    b[3] = 1 if horn_held else 0
    b[4] = 1 if alert_pressed else 0
    b[5] = 1 if eb_pressed else 0
    b[6] = 1 if confirm_pressed else 0
    return _seal(b)


def unpack_coop_guest(buf):
    return {
        "horn_pressed": bool(buf[2]),
        "horn_held": bool(buf[3]),
        "alert_pressed": bool(buf[4]),
        "eb_pressed": bool(buf[5]),
        "confirm_pressed": bool(buf[6]),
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
        latest = None
        if not self.connected():
            return None
        try:
            while self.mod.available() >= PKT_LEN:
                self.mod.read_into(self._buf, PKT_LEN)
                if verify(self._buf):
                    latest = bytes(self._buf)
                else:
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
