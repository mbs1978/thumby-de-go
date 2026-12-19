# Thumby Color (128x128 RGB565) audio + haptic rumble feedback scheduler
# Uses engine_audio / engine_io safely so minor firmware variations never crash.

import ddgo_sim as sim

SEQ_DEPART = ((523, 90), (659, 90), (784, 90), (1047, 170))
SEQ_GREAT = ((659, 80), (784, 80), (1047, 180))
SEQ_OK = ((523, 80), (659, 120))
SEQ_PEN = ((190, 140), (140, 170))
SEQ_ATS = ((1320, 60), (880, 60))
SEQ_NOTCH = ((1250, 22),)
SEQ_OVER = ((330, 180), (262, 180), (196, 280))


class Feedback:
    def __init__(self, engine_io=None, engine_audio=None, engine_resources=None):
        self.io = engine_io
        self.audio = engine_audio
        self.resources = engine_resources
        self.seq = None
        self.seq_idx = 0
        self.note_ms = 0
        self.rumble_ms = 0
        self.rumble_strength = 0.0
        self.horn_phase = 0
        self._playing_freq = 0
        self._tone_res = None
        self._channel = None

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
            elif hasattr(self.audio, "play_tone"):
                self.audio.play_tone(freq, 0.25)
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
            self._pulse_rumble(0.8, 350)
        elif events & sim.EVT_STOP_GREAT:
            self._start_seq(SEQ_GREAT)
            self._pulse_rumble(0.45, 160)
        elif events & sim.EVT_DEPART:
            self._start_seq(SEQ_DEPART)
            self._pulse_rumble(0.3, 90)
        elif events & sim.EVT_PENALTY:
            self._start_seq(SEQ_PEN)
            self._pulse_rumble(0.9, 260)
        elif events & sim.EVT_ATS:
            self._start_seq(SEQ_ATS)
            self._pulse_rumble(0.55, 120)
        elif events & sim.EVT_WHISTLE_OK:
            self._start_seq(SEQ_GREAT)
            self._pulse_rumble(0.35, 90)
        elif events & sim.EVT_STOP_OK:
            self._start_seq(SEQ_OK)
            self._pulse_rumble(0.3, 90)
        elif events & sim.EVT_EB_ENGAGE:
            self._start_seq(SEQ_PEN)
            self._pulse_rumble(0.95, 220)
        elif (events & sim.EVT_NOTCH) and not self.seq:
            self._start_seq(SEQ_NOTCH)
            self._pulse_rumble(0.25, 35)
        elif (events & sim.EVT_JOINT) and not self.seq:
            # Subtle bogie clack-clack!
            self._pulse_rumble(0.22, 28)

        # Advance active tone sequence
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
            self._set_tone(440 if ((self.horn_phase // 55) & 1) else 370)
            self._pulse_rumble(0.35, 65)
        else:
            if self._playing_freq != 0:
                self._set_tone(0)
                self.horn_phase = 0

        # Subtle rumble during active emergency braking
        if mode == sim.MODE_DRIVING and brake == sim.MAX_BRAKE:
            self._pulse_rumble(0.45, 70)

        # Decay rumble timer
        if self.rumble_ms > 0:
            self.rumble_ms -= dt_ms
            if self.rumble_ms <= 0:
                self.rumble_ms = 0
                self.rumble_strength = 0.0
                self._set_rumble(0.0)
