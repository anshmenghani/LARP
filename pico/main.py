"""LARP RP2350 firmware. Endpoint also runs unchanged in the desktop simulator."""
import time
import json

# Index order: front speed, rear speed, articulation position.
NEUTRAL_US = (1500, 1500, 1500)
DIRECTION = (1, -1, 1)
SPEED_SPAN_US = (350, 350)
STEER_US_PER_DEG = 9
MAX_ANGLE = 22
MAX_SPEED = 0.60
MAX_MS = 350
WATCHDOG_MS = 650
TOKEN_MS = 450

if hasattr(time, "ticks_ms"):
    clock, elapsed = time.ticks_ms, time.ticks_diff
else:
    def clock():
        return int(time.monotonic() * 1000)

    def elapsed(now, then):
        return now - then


def numeric(value, low, high):
    return type(value) in (int, float) and low <= value <= high


class Endpoint:
    def __init__(self, output, now=clock):
        self.output = output
        self.now = now
        self.last_id = 0
        self.token = 0
        self.last_rx = now()
        self.started = self.last_rx
        self.duration = 0
        self.lock()

    def stop(self):
        self.duration = 0
        self.output(0, 0, 0)

    def lock(self):
        self.armed = False
        self.stop()

    def tick(self):
        now = self.now()
        if self.armed and elapsed(now, self.last_rx) >= WATCHDOG_MS:
            self.lock()
        elif self.duration and elapsed(now, self.started) >= self.duration:
            self.stop()

    def receive(self, msg):
        self.tick()
        now = self.now()
        ident = None
        try:
            ident, op = msg["id"], msg["op"]
            if type(ident) is not int or ident <= self.last_id:
                raise ValueError("invalid sequence")
            self.last_id = ident
            fields = {"id", "op"}
            if op in ("arm", "move"):
                fields.add("token")
                if (type(msg["token"]) is not int or self.token == 0 or msg["token"] != self.token
                        or elapsed(now, self.last_rx) >= TOKEN_MS):
                    raise ValueError("expired permit")
            if op == "move":
                fields.update(("front", "rear", "steering", "duration_ms"))
            if set(msg) != fields:
                raise ValueError("unexpected fields")
            if op == "lock":
                self.lock()
            elif op == "arm":
                self.stop()
                self.armed = True
            elif op == "move":
                f, r, a, d = (msg[k] for k in ("front", "rear", "steering", "duration_ms"))
                if (not self.armed or not numeric(f, -MAX_SPEED, MAX_SPEED)
                        or not numeric(r, -MAX_SPEED, MAX_SPEED)
                        or not numeric(a, -MAX_ANGLE, MAX_ANGLE)
                        or type(d) is not int or not 1 <= d <= MAX_MS):
                    raise ValueError("disarmed or command outside limits")
                self.output(f, r, a)
                self.started, self.duration = now, d
            elif op == "stop":
                self.stop()
            elif op != "ping":
                raise ValueError("unknown operation")
            self.last_rx = now
            self.token += 1
            return {"id": ident, "ok": True, "armed": self.armed, "token": self.token}
        except (KeyError, TypeError, ValueError) as exc:
            self.lock()
            self.token = 0
            return {"id": ident, "ok": False, "armed": False, "error": str(exc)}


def serve_usb(input_stream, output_stream, output):
    """Use the built-in USB CDC console. Poll individual bytes so partial lines cannot stall PWM expiry."""
    import select
    poll = select.poll()
    poll.register(input_stream, select.POLLIN)
    endpoint = Endpoint(output)
    session = None
    line = []
    discarding = False
    try:
        while True:
            endpoint.tick()
            if not poll.poll(8):
                continue
            ch = input_stream.read(1)
            if not ch:
                return
            if ch == "\r":
                continue
            if ch != "\n":
                if len(line) >= 512:
                    endpoint.lock()
                    session = None
                    discarding = True
                if not discarding:
                    line.append(ch)
                continue
            if discarding or not line:
                line = []
                discarding = False
                continue
            try:
                msg = json.loads("".join(line))
                incoming = msg.pop("session")
                if type(incoming) is not str or len(incoming) != 12:
                    raise ValueError("invalid session")
                if msg == {"op": "hello", "id": 0}:
                    endpoint = Endpoint(output)
                    session = incoming
                    ack = {"id": 0, "ok": True, "armed": False, "protocol": "LARP-USB-1"}
                elif session == incoming:
                    ack = endpoint.receive(msg)
                else:
                    raise ValueError("new handshake required")
                ack["session"] = incoming
            except (ValueError, KeyError, TypeError, AttributeError):
                endpoint.lock()
                session = None
                ack = {"id": None, "ok": False, "armed": False, "error": "invalid USB message"}
            line = []
            output_stream.write(json.dumps(ack) + "\n")
    except OSError:
        return
    finally:
        endpoint.lock()


def boot():
    import machine
    pwm = [machine.PWM(machine.Pin(pin), freq=50, duty_ns=us * 1000)
           for pin, us in enumerate(NEUTRAL_US)]

    def output(front, rear, angle):
        offsets = (front * SPEED_SPAN_US[0], rear * SPEED_SPAN_US[1], angle * STEER_US_PER_DEG)
        for channel, neutral, direction, offset in zip(pwm, NEUTRAL_US, DIRECTION, offsets):
            pulse = int(neutral + direction * offset)
            channel.duty_ns(max(1000, min(2000, pulse)) * 1000)

    output(0, 0, 0)
    import sys
    while True:
        serve_usb(sys.stdin, sys.stdout, output)
        time.sleep_ms(100)


if __name__ == "__main__":
    boot()
