"""Generate an independent scoreboard and run real Icarus RTL simulation.

No regex on RTL is used as proof. An external simulator and stateful Python oracle
must agree on *every* directed and seeded-randomized cycle.
"""
from __future__ import annotations

import hashlib
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from .vectors import Step, make_steps


@dataclass(frozen=True)
class SimulationResult:
    passed: bool
    stage: str
    exit_code: int
    failure_step: int | None
    failure: str | None
    total_steps: int
    stdout: str
    source_sha256: str
    testbench_sha256: str

    def public(self) -> dict:
        return {key: val for key, val in asdict(self).items() if key != "stdout"}


class SimulatorUnavailable(RuntimeError):
    pass


def available() -> bool:
    return bool(shutil.which("iverilog") and shutil.which("vvp"))


def build_testbench(family: str) -> str:
    steps = make_steps(family)
    tb = ["`timescale 1ns/1ps", "module tb;"]
    if family == "fifo":
        tb += [
            "reg clk=0, rst=1, write_en=0, read_en=0;",
            "reg [7:0] wdata=0;",
            "wire [7:0] rdata; wire full,empty; wire [2:0] count;",
            "fifo4 dut(.clk(clk),.rst(rst),.write_en(write_en),.read_en(read_en),",
            " .wdata(wdata),.rdata(rdata),.full(full),.empty(empty),.count(count));",
            "initial begin", "#2; clk=1; #2; clk=0; rst=0; #2;",
        ]
        for i, step in enumerate(steps):
            a, e = step.inputs, step.expected
            tb.append(f"write_en={a['write_en']}; read_en={a['read_en']}; wdata=8'd{a['wdata']}; #1; clk=1; #2;")
            tb.append(f'$display("TRACE step={i} count=%0d full=%0d empty=%0d rdata=%0d",count,full,empty,rdata);')
            tb.append(f"if (count !== 3'd{e['count']} || full !== 1'b{e['full']} || empty !== 1'b{e['empty']}) begin")
            tb.append(f'$display("ASSERT_FAIL step={i} occupancy expected={e["count"]} got=%0d", count); $fatal(1); end')
            if "rdata" in e:
                tb.append(f"if (rdata !== 8'd{e['rdata']}) begin")
                tb.append(f'$display("ASSERT_FAIL step={i} read_data expected={e["rdata"]} got=%0d", rdata); $fatal(1); end')
            tb.append("clk=0; #1;")
    elif family == "arbiter":
        tb += ["reg [1:0] req; wire [1:0] grant;", "arbiter2 dut(.req(req),.grant(grant));", "initial begin"]
        for i, step in enumerate(steps):
            tb.append(f"req=2'd{step.inputs['req']}; #2;")
            tb.append(f'$display("TRACE step={i} req=%0d grant=%0d",req,grant);')
            tb.append(f"if (grant !== 2'd{step.expected['grant']}) begin")
            tb.append(f'$display("ASSERT_FAIL step={i} arbitration expected={step.expected["grant"]} got=%0d", grant); $fatal(1); end')
    elif family == "counter":
        tb += ["reg clk=0, rst=1, clear=0, enable=0;", "wire [7:0] count;",
               "counter8 dut(.clk(clk),.rst(rst),.clear(clear),.enable(enable),.count(count));",
               "initial begin", "#2; clk=1; #2; clk=0; rst=0; #2;"]
        for i, step in enumerate(steps):
            a, e = step.inputs, step.expected
            tb.append(f"rst={a['rst']}; clear={a['clear']}; enable={a['enable']}; #1; clk=1; #2;")
            tb.append(f'$display("TRACE step={i} count=%0d rst=%0d clear=%0d enable=%0d",count,rst,clear,enable);')
            tb.append(f"if (count !== 8'd{e['count']}) begin")
            tb.append(f'$display("ASSERT_FAIL step={i} counter expected={e["count"]} got=%0d", count); $fatal(1); end')
            tb.append("clk=0; #1;")
    else:
        raise ValueError(f"Unknown RTL family: {family}")
    tb += ['  $display("VERITRUST_PASS all vectors");', "  $finish;", "end", "endmodule"]
    return "\n".join(tb) + "\n"


def _execute(argv: list[str], cwd: Path, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    # Fixed argv (never shell=True); files are constrained to a private temp dir.
    # Untrusted HDL may have simulator-side effects: for hostile inputs use an OS
    # sandbox/container without network, write access, or elevated privileges.
    try:
        return subprocess.run(argv, cwd=cwd, text=True, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as e:
        return subprocess.CompletedProcess(argv, -124, "", f"TIMEOUT after {timeout}s: {e}")


def run_simulation(family: str, rtl: str) -> SimulationResult:
    if not available():
        raise SimulatorUnavailable(
            "Icarus Verilog not found. macOS: brew install icarus-verilog; "
            "Ubuntu: sudo apt-get install iverilog; or use the provided Dockerfile."
        )
    if len(rtl.encode("utf-8")) > 65_536:
        raise ValueError("RTL source exceeds 64 KiB limit")
    testbench = build_testbench(family)
    with tempfile.TemporaryDirectory(prefix="veritrust-") as folder:
        cwd = Path(folder)
        (cwd / "design.v").write_text(rtl, encoding="utf-8")
        (cwd / "tb.v").write_text(testbench, encoding="utf-8")
        compile_result = _execute(["iverilog", "-g2012", "-s", "tb", "-o", "sim.vvp", "design.v", "tb.v"], cwd)
        if compile_result.returncode != 0:
            output = (compile_result.stdout + "\n" + compile_result.stderr)[-30_000:]
            return SimulationResult(False, "compile", compile_result.returncode, None, "Compilation failed", len(make_steps(family)), output,
                                    hashlib.sha256(rtl.encode()).hexdigest(), hashlib.sha256(testbench.encode()).hexdigest())
        runtime = _execute(["vvp", "sim.vvp"], cwd)
        output = (runtime.stdout + ("\n" + runtime.stderr if runtime.stderr else ""))[-100_000:]
        match = re.search(r"ASSERT_FAIL step=(\d+) ([^\n]+)", output)
        passed = runtime.returncode == 0 and "VERITRUST_PASS all vectors" in output and not match
        failure = match.group(0) if match else (None if passed else "Simulator returned nonzero status or did not emit PASS")
        return SimulationResult(passed, "simulation", runtime.returncode, int(match.group(1)) if match else None,
                                failure, len(make_steps(family)), output, hashlib.sha256(rtl.encode()).hexdigest(),
                                hashlib.sha256(testbench.encode()).hexdigest())
