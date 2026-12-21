# Thumby Color (128x128 RGB565) audio + haptic rumble feedback scheduler
# Tuned for the RP2350 4 kHz magnetic buzzer sweet spot (660-2640 Hz)
# and a dedicated rail-joint channel so track "clack-clack" is always audible.

import ddgo_sim as sim

# Bright, resonant buzzer-friendly frequencies (Hz, duration_ms)
SEQ_DEPART = ((1047, 110), (1319, 110), (1568, 110), (2093, 210))
SEQ_GREAT = ((1319, 100), (1568, 100), (2093, 220))
SEQ_OK = ((1047, 100), (1319, 150))
SEQ_PEN = ((660, 150), (440, 180))
SEQ_ATS = ((2640, 80), (1760, 80))
SEQ_NOTCH = ((2200, 45),)
SEQ_OVER = ((880, 180), (659, 180), (494, 300))

JOINT_FREQ = 1100
JOINT_MS = 45


class Feedback:
    def __init__(self, engine_io=None, engine_audio=None, engine_resources=None):
        self.io = engine_io
        self.audio = engine_audio
        self.resources = engine_resources
        self.seq = None
        self.seq_idx = 0
        self.note_ms = 0
        self.joint_ms = 0
        self.rumble_ms = 0
        self.rumble_strength = 0.0
        self.horn_phase = 0
        self._playing_freq = 0
        self._tone_res = None
        self._joint_res = None
        self._channel = None
        self._joint_ch = None

    def _boost_channel(self, ch):
        if ch is None:
            return
        try:
            if hasattr(ch, "gain"):
                ch.gain = 1.0
            if hasattr(ch, "amplitude"):
                ch.amplitude = 1.0
        except Exception:
            pass

    def _set_tone(self, freq):
        if freq == self._playing_freq:
            return
        self._playing_freq = freq
        if not self.audio:
            return
        try:
            if freq <= 0:
                if hasattr(self.audio, "stop"):
                    self.audio.stop(0)
                return
            if self.resources and hasattr(self.resources, "ToneSoundResource"):
                if self._tone_res is None:
                    self._tone_res = self.resources.ToneSoundResource()
                self._tone_res.frequency = int(freq)
                self._channel = self.audio.play(self._tone_res, 0, True)
                self._boost_channel(self._channel)
            elif hasattr(self.audio, "play_tone"):
                self.audio.play_tone(freq, 0.9)
        except Exception:
            pass

    def _play_joint(self):
        """Dedicated channel 1 click so rail seams are always audible."""
        self.joint_ms = JOINT_MS
        if not self.audio:
            return
        try:
            if self.resources and hasattr(self.resources, "ToneSoundResource"):
                if self._joint_res is None:
                    self._joint_res = self.resources.ToneSoundResource()
                self._joint_res.frequency = JOINT_FREQ
                self._joint_ch = self.audio.play(self._joint_res, 1, True)
                self._boost_channel(self._joint_ch)
        except Exception:
            pass

    def _stop_joint(self):
        if not self.audio:
            return
        try:
            if hasattr(self.audio, "stop"):
                self.audio.stop(1)
        except Exception:
            pass

    def _set_rumble(self, strength):
        if not self.io:
            return
        try:
            if hasattr(self.io, "rumble"):
                self.io.rumble(strength)
        except Exception:
            pass

    def _pulse_rumble(self, strength, ms):
        if strength >= self.rumble_strength or self.rumble_ms <= 0:
            self.rumble_strength = strength
            self.rumble_ms = ms
            self._set_rumble(strength)

    def _start_seq(self, seq):
        self.seq = seq
        self.seq_idx = 0
        self.note_ms = seq[0][1]
        self._set_tone(seq[0][0])

    def update(self, events, horn_held, mode, brake, dt_ms):
        # One-shot event dispatch (sound + haptics)
        if events & sim.EVT_GAMEOVER:
            self._start_seq(SEQ_OVER)
            self._pulse_rumble(0.9, 380)
        elif events & sim.EVT_STOP_GREAT:
            self._start_seq(SEQ_GREAT)
            self._pulse_rumble(0.65, 180)
        elif events & sim.EVT_DEPART:
            self._start_seq(SEQ_DEPART)
            self._pulse_rumble(0.45, 100)
        elif events & sim.EVT_PENALTY:
            self._start_seq(SEQ_PEN)
            self._pulse_rumble(1.0, 280)
        elif events & sim.EVT_ATS:
            self._start_seq(SEQ_ATS)
            self._pulse_rumble(0.7, 130)
        elif events & sim.EVT_WHISTLE_OK:
            self._start_seq(SEQ_GREAT)
            self._pulse_rumble(0.55, 110)
        elif events & sim.EVT_STOP_OK:
            self._start_seq(SEQ_OK)
            self._pulse_rumble(0.45, 100)
        elif events & sim.EVT_EB_ENGAGE:
            self._start_seq(SEQ_PEN)
            self._pulse_rumble(1.0, 240)
        elif (events & sim.EVT_NOTCH) and not self.seq:
            self._start_seq(SEQ_NOTCH)
            self._pulse_rumble(0.45, 50)

        # Always trigger audible + tactile bogie "clack-clack" on its own channel
        if events & sim.EVT_JOINT:
            self._play_joint()
            self._pulse_rumble(0.65, 55)

        if self.joint_ms > 0:
            self.joint_ms -= dt_ms
            if self.joint_ms <= 0:
                self.joint_ms = 0
                self._stop_joint()

        # Advance active melody/effect sequence on channel 0
        if self.seq:
            self.note_ms -= dt_ms
            if self.note_ms <= 0:
                self.seq_idx += 1
                if self.seq_idx < len(self.seq):
                    f, ms = self.seq[self.seq_idx]
                    self.note_ms = ms
                    self._set_tone(f)
                else:
                    self.seq = None
                    self._set_tone(0)
        elif horn_held and mode == sim.MODE_DRIVING:
            self.horn_phase += dt_ms
            self._set_tone(1047 if ((self.horn_phase // 60) & 1) else 880)
            self._pulse_rumble(0.65, 75)
        else:
            if self._playing_freq != 0:
                self._set_tone(0)
                self.horn_phase = 0

        # Firm rumble while actively emergency braking
        if mode == sim.MODE_DRIVING and brake == sim.MAX_BRAKE:
            self._pulse_rumble(0.6, 80)

        # Decay rumble timer
        if self.rumble_ms > 0:
            self.rumble_ms -= dt_ms
            if self.rumble_ms <= 0:
                self.rumble_ms = 0
                self.rumble_strength = 0.0
                self._set_rumble(0.0)
