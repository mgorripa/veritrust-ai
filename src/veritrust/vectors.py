"""Deterministic oracle models and stimulus generation independent of the RTL."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    inputs: dict[str, int]
    expected: dict[str, int]


def fifo_steps(seed: int = 2718) -> list[Step]:
    # We deliberately exercise empty, full, simultaneous operations, and wraparound.
    directed = (
        [(0, 1, 0), (1, 0, 10), (1, 0, 20), (1, 0, 30),
         (1, 0, 40), (1, 0, 99), (1, 1, 50), (0, 1, 0),
         (0, 1, 0), (0, 1, 0), (0, 1, 0), (0, 1, 0),
         (1, 1, 62), (1, 0, 65), (1, 1, 66)]
    )
    rng = random.Random(seed)
    stimulus = directed + [
        (int(rng.random() < .62), int(rng.random() < .59), rng.randrange(256))
        for _ in range(95)
    ]
    queue: list[int] = []
    steps: list[Step] = []
    for write, read, value in stimulus:
        old_size = len(queue)
        do_read = bool(read and old_size > 0)
        do_write = bool(write and (old_size < 4 or do_read))
        output: dict[str, int] = {}
        if do_read:
            output["rdata"] = queue.pop(0)
        if do_write:
            queue.append(value)
        output.update(count=len(queue), full=int(len(queue) == 4), empty=int(len(queue) == 0))
        steps.append(Step({"write_en": write, "read_en": read, "wdata": value}, output))
    return steps


def arbiter_steps(seed: int = 318) -> list[Step]:
    rng = random.Random(seed)
    reqs = [0, 1, 2, 3] * 5 + [rng.randrange(4) for _ in range(80)]
    return [Step({"req": req}, {"grant": 1 if req & 1 else (2 if req & 2 else 0)}) for req in reqs]


def counter_steps(seed: int = 314) -> list[Step]:
    rng = random.Random(seed)
    controls = [(0, 1, 1), (0, 0, 1), (0, 1, 0), (0, 0, 0),
                (1, 0, 0), (0, 0, 1), (1, 1, 1), (0, 1, 1)]
    controls += [
        (int(rng.random() < .08), int(rng.random() < .16), int(rng.random() < .75))
        for _ in range(130)
    ]
    value = 0
    steps: list[Step] = []
    for rst, clear, enable in controls:
        if rst or clear:
            value = 0
        elif enable:
            value = (value + 1) % 256
        steps.append(Step({"rst": rst, "clear": clear, "enable": enable}, {"count": value}))
    return steps


def make_steps(family: str) -> list[Step]:
    return {"fifo": fifo_steps, "arbiter": arbiter_steps, "counter": counter_steps}[family]()
