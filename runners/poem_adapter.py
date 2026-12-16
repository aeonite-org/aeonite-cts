"""Process protocol shared by the public POEM CTS adapters."""

from __future__ import annotations

import json
import os
import select
import signal
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass


MAX_LINE_BYTES = 32_768


class Mismatch(ValueError):
    """A normative observation differs from the snapshot."""


def expect(label: str, actual: object, expected: object) -> None:
    # JSON comparison preserves types and list order while ignoring object order.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise Mismatch(f"{label} differs from snapshot expectation")


def remaining(deadline: float) -> float:
    until = deadline - time.monotonic()
    if until <= 0:
        raise TimeoutError("case deadline exceeded")
    return until


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate adapter JSON key")
    return fields


def invalid_constant(value: str) -> None:
    raise ValueError(f"invalid adapter JSON constant: {value}")


@dataclass(frozen=True)
class Invocation:
    command: list[str]
    cwd: str | None
    env: dict[str, str]
    timeout: float

    @contextmanager
    def start(self, case_id: str):
        deadline = time.monotonic() + self.timeout
        try:
            process = subprocess.Popen(
                self.command, cwd=self.cwd, env=self.env, start_new_session=True,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            )
        except OSError as exc:
            # The OS filename may be the caller's executable or working directory.
            raise OSError(exc.errno, f"could not start adapter: {exc.strerror or 'OS error'}") from exc
        try:
            yield Adapter(process, case_id, deadline)
        finally:
            # Also clean up helpers that kept an adapter pipe or listener open.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.stdin.close()
            process.stdout.close()
            process.wait()


class Adapter:
    def __init__(self, process: subprocess.Popen, case_id: str, deadline: float):
        self.process = process
        self.case_id = case_id
        self.deadline = deadline
        self.pending = bytearray()
        self.input_fd = process.stdin.fileno()
        self.output_fd = process.stdout.fileno()
        os.set_blocking(self.input_fd, False)

    def send(self, operation: str, fixture: dict) -> None:
        payload = json.dumps({
            "lane": "poem", "case_id": self.case_id, "operation": operation,
            "fixture": fixture, "policy": {},
        }).encode("ascii") + b"\n"
        while payload:
            if not select.select([], [self.input_fd], [], remaining(self.deadline))[1]:
                raise TimeoutError("adapter did not read input before deadline")
            try:
                payload = payload[os.write(self.input_fd, payload):]
            except BlockingIOError:
                continue

    def close_input(self) -> None:
        self.process.stdin.close()

    def read(self, size: int) -> bytes:
        if not select.select([self.output_fd], [], [], remaining(self.deadline))[0]:
            raise TimeoutError("adapter did not complete output before deadline")
        return os.read(self.output_fd, size)

    def receive(self) -> dict:
        scanned = 0
        while (end := self.pending.find(b"\n", scanned)) < 0:
            scanned = len(self.pending)
            if scanned == MAX_LINE_BYTES:
                raise ValueError("adapter envelope exceeds byte limit")
            chunk = self.read(min(4096, MAX_LINE_BYTES - scanned))
            if not chunk:
                raise ValueError("adapter closed stdout before a complete envelope")
            self.pending.extend(chunk)
        line = self.pending[:end]
        del self.pending[:end + 1]
        output = json.loads(
            line.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=invalid_constant,
        )
        if (
            not isinstance(output, dict) or output.get("ok") is not True
            or output.get("errors") != [] or not isinstance(output.get("warnings"), list)
            or not isinstance(output.get("result"), dict)
        ):
            raise ValueError("adapter must report a successful observation envelope")
        return output["result"]

    def finish(self) -> None:
        if self.pending or self.read(1):
            raise ValueError("adapter emitted extra stdout after its final envelope")
        try:
            status = self.process.wait(timeout=remaining(self.deadline))
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("adapter did not exit before deadline") from exc
        if status:
            raise ValueError("adapter exited unsuccessfully")


def run_cases(invocation: Invocation, cases: list[tuple], transport_errors: tuple = ()) -> list[dict]:
    results = []
    adapter_errors = (OSError, ValueError, RecursionError, subprocess.SubprocessError) + transport_errors
    for case_id, probe, args in cases:
        try:
            with invocation.start(case_id) as adapter:
                probe(adapter, *args)
        except Mismatch as exc:
            results.append({"caseId": case_id, "status": "mismatch", "detail": str(exc)})
        except adapter_errors as exc:
            results.append({"caseId": case_id, "status": "adapter-error", "detail": str(exc)})
        else:
            results.append({"caseId": case_id, "status": "pass"})
    return results
