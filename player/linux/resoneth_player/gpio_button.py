"""Optional libgpiod 2.x input. Kernel debounce; one action on release."""
import asyncio
import re
import time
from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class ButtonConfig:
    chip: str = "/dev/gpiochip0"
    line: int = 17
    active_high: bool = True
    debounce_ms: int = 50

    @classmethod
    def from_config(cls, config):
        if config is None or config is False:
            return None
        if not isinstance(config, dict):
            raise ValueError("Invalid GPIO button configuration")
        button = cls(**config)
        if (not isinstance(button.chip, str)
                or not re.fullmatch(r"/dev/gpiochip[0-9]+", button.chip)
                or type(button.line) is not int or button.line < 0
                or type(button.active_high) is not bool
                or type(button.debounce_ms) is not int
                or not 1 <= button.debounce_ms <= 1000):
            raise ValueError("Invalid GPIO button configuration")
        return button


class Press:
    def __init__(self, active):
        self.armed = not active
        self.accepted = False

    def edge(self, active, allowed):
        if active:
            if self.armed:
                self.accepted = allowed
                self.armed = False
            return False
        fire = self.accepted and allowed
        self.accepted = False
        self.armed = True
        return fire


async def readable(fd):
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def ready():
        if not future.done():
            future.set_result(None)

    loop.add_reader(fd, ready)
    try:
        await future
    finally:
        loop.remove_reader(fd)


async def watch_button(agent, config):
    # Lazy import: headless players and CI do not need GPIO bindings.
    import gpiod
    from gpiod.line import Bias, Direction, Edge, Value

    settings = gpiod.LineSettings(
        direction=Direction.INPUT,
        edge_detection=Edge.BOTH,
        bias=Bias.AS_IS,
        active_low=not config.active_high,
        debounce_period=timedelta(milliseconds=config.debounce_ms),
    )
    action = None
    with gpiod.request_lines(config.chip, {config.line: settings},
                             consumer="resoneth-button") as request:
        press = Press(request.get_value(config.line) == Value.ACTIVE)
        sequence = 0
        generation = agent.button_generation
        print("GPIO button ready", flush=True)
        try:
            while True:
                await readable(request.fd)
                events = request.read_edge_events()
                for event in events:
                    # Drop buffered or lost edges, and any press spanning a Core guard.
                    fresh = (0 <= time.monotonic_ns() - event.timestamp_ns <= 250_000_000
                             and event.timestamp_ns >= agent.button_changed_ns)
                    contiguous = event.line_seqno == sequence + 1
                    sequence = event.line_seqno
                    if not fresh or not contiguous:
                        press = Press(request.get_value(config.line) == Value.ACTIVE)
                        continue
                    active = event.event_type == gpiod.EdgeEvent.Type.RISING_EDGE
                    allowed = agent.button_allowed() and (action is None or action.done())
                    if active and press.armed:
                        generation = agent.button_generation
                    elif generation != agent.button_generation:
                        allowed = False
                    if press.edge(active, allowed):
                        action = asyncio.create_task(agent.button_toggle(generation))
        finally:
            if action is not None:
                action.cancel()
                await asyncio.gather(action, return_exceptions=True)


async def run_button(agent):
    try:
        config = ButtonConfig.from_config(agent.config.get("gpio_button"))
        if config is not None:
            await watch_button(agent, config)
    except (ImportError, OSError, ValueError, TypeError, AttributeError, RuntimeError):
        # Misconfigured, unsupported or busy GPIO must not stop music or reconnect.
        print("GPIO button unavailable; check config, libgpiod 2.x and permissions", flush=True)
