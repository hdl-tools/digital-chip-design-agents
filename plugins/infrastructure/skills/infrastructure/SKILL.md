---
name: infrastructure
description: >
  EDA tool detection, wrapper deployment, and MCP configuration for digital chip
  design environments. Use when setting up a new workstation, verifying tool
  availability before a domain flow, or generating per-tool install scripts with
  TCL modulefiles.
version: 1.0.0
author: chuanseng-ng
license: MIT
allowed-tools: Read, Write, Bash
---

# Skill: Infrastructure Setup

<!-- BEGIN SHARED:runtime-path-handoff (synced from tools/agent_shared_sections.md - edit there, then run tools/sync_agent_sections.py) -->
## Runtime Path Handoff (strict tasks)
For a task explicitly scoped to strict operation by the host, apply this even
if the environment has been lost or altered. Use the independent
`--require-strict` flag on every supported memory entrypoint. Apply this
contract **before any stage, delegation, memory access or tool execution**,
including on resume. It takes precedence over legacy default-path examples
below. A read-only reference request does not activate a workflow.

1. The host supplies the exact absolute original checkout (`<SRC>`), the
   existing task-owned memory directory (`<MEM>`), the trusted Python
   executable (`<PY>`) and the absolute task workspace (`<WORK>`). Preserve
   `CHIP_DESIGN_SOURCE_ROOT=<SRC>`, `CHIP_DESIGN_MEMORY_ROOT=<MEM>` and
   `CHIP_DESIGN_MEMORY_STRICT=1` in the tool environment.
2. Execute the following argument vector (substitute actual values; preserve
   spaces and Unicode, do not concatenate unquoted shell paths):
   `["<PY>", "-I", "-B", "-X", "utf8", "<SRC>/plugins/infrastructure/skills/memory-keeper/memory_root.py", "--require-strict", "--context", "--memory-root", "<MEM>"]`.
   Require exit 0 and parse the JSON; compare `source_root`, `memory_root`,
   `python` and `strict: true` to the supplied context. Missing configuration,
   mismatches, missing original files or a failed resolver mean STOP, not
   global/seed fallback. Do not initialize, migrate or seed memory implicitly.
3. All repository references (`plugins/`, `tools/`, `docs/` and seed
   documentation) resolve under `<SRC>`, never the domain plugin cache or
   current working directory. Use absolute original script paths and the
   verified interpreter; never change into the source tree to make a
   relative memory path work. Use `<MEM>` for every live memory read/write,
   and `<WORK>` for project state (including `design_state.json`). Keep
   original sources read-only and use only approved task output locations.
4. Pass the verified absolute context and task workspace to every delegated
   agent (including both meta-pipeline dispatch directions), and propagate
   the same environment to each subprocess. Each child independently repeats
   the context check before acting; a prompt alone does not establish
   environment inheritance. For memory_root.py, distill.py, experience_search.py,
   qor_trends.py and mcp-memory.py, invoke the verified interpreter with
   `-I -B -X utf8` and absolute script path, then pass both
   `--require-strict --memory-root <MEM>` independently of the environment.
   If the harness cannot supply or preserve this binding, STOP.
   Do not launch an extra lifecycle to obtain dependencies.
5. Optional memory MCP is allowed only with separately verified source and
   scoped memory binding. The bundled MCP template is legacy-only unless
   configured with the exact absolute interpreter, source script, strict flag,
   explicit memory root and the three environment bindings above. Do not
   register an unbound server or allow external/global memory writes in strict tasks.
   The host must enforce isolation and ownership; this check is not a
   filesystem sandbox. A stage requiring unapproved installation, source
   mutation or global state is BLOCKED in this route.

Non-strict upstream operation remains available under its original resolver
contract; these strict task checks do not enable or change the default flow.
<!-- END SHARED:runtime-path-handoff -->

## Invocation

- **If invoked by a user** presenting a setup task: immediately spawn the
  `chip-design-infrastructure:infrastructure-orchestrator` agent and pass the full
  user request and any available context. Do not execute stages directly.
- **If invoked by the `infrastructure-orchestrator` mid-flow**: do not spawn a new
  agent. Treat this file as read-only — return the requested stage rules,
  sign-off criteria, or loop-back guidance to the calling orchestrator.

Spawning the orchestrator from within an active orchestrator run causes recursive
delegation and must never happen.

## Purpose
Detect open-source and proprietary EDA tools, generate an installation script for
missing tools, deploy output-filtering shell wrappers that emit compact JSON instead
of raw 10,000–50,000-line logs, configure MCP server templates, and validate the
complete environment before any domain orchestrator begins work.

---

## Supported EDA Tools

### Open-Source
- **Verilator** (`verilator`) — fast RTL simulator and linter
- **Slang** (`slang`) — SystemVerilog compiler and language server
- **Surelog** (`surelog`) — SystemVerilog pre-processor and parser
- **sv2v** (`sv2v`) — SystemVerilog to Verilog converter
- **Icarus Verilog** (`iverilog`) — Verilog simulator
- **Yosys** (`yosys`) — open synthesis framework
- **ABC** (`abc`) — logic synthesis and verification tool
- **OpenROAD** (`openroad`) — RTL-to-GDS flow
- **LibreLane / OpenLane2** (`openlane`) — open-source ASIC flow
- **KLayout** (`klayout`) — GDS/OASIS viewer and DRC engine
- **Magic** (`magic`) — layout editor, DRC and extraction (Sky130 sign-off DRC)
- **Netgen** (`netgen`) — LVS netlist comparison (Sky130 sign-off LVS)
- **OpenSTA** (`sta`) — gate-level static timing analysis
- **SymbiYosys** (`sby`) — formal hardware verification
- **gem5** (`gem5`) — full-system micro-architectural simulator
- **Bambu HLS** (`bambu-hls`) — high-level synthesis from C/C++
- **nextpnr** (`nextpnr`) — FPGA place-and-route
- **openFPGALoader** (`openFPGALoader`) — FPGA programming tool
- **cocotb** (Python package `cocotb`) — Python-based RTL co-simulation
- **LLVM** (`llvm-config`) — compiler infrastructure
- **GCC** (`gcc`) — GNU compiler collection
- **OpenOCD** (`openocd`) — on-chip debugger
- **xschem** (`xschem`) — schematic capture and simulation netlist tool
- **GTKWave** (`gtkwave`) — waveform viewer for VCD/FST simulation output
- **uv** (`uv`) — fast Python package and project manager (required for cocotb installs)

#### Roles and dialects (open-source)

`role` groups tools that do the same job. `dialect` names the command-line option and
source-language vocabulary a tool accepts. Two tools with the same `role` and a
different `dialect` are **not** substitutable — a command line built for one is not
valid for the other.

| Tool command | `role` | `dialect` |
|---|---|---|
| `verilator` | `rtl_simulator` | `verilator` |
| `iverilog` | `rtl_simulator` | `icarus` |
| `yosys` | `synthesis` | `yosys` |
| `openroad` | `physical_design` | `openroad` |
| `openlane` | `physical_design` | `openlane` |
| `sta` | `sta` | `opensta` |
| `sby` | `formal` | `symbiyosys` |
| `klayout` | `drc_lvs` | `klayout` |
| `magic` | `drc_lvs` | `magic` |
| `netgen` | `drc_lvs` | `netgen` |
| `bambu-hls` | `hls` | `bambu` |
| `gem5` | `arch_simulator` | `gem5` |
| `nextpnr` | `fpga_pnr` | `nextpnr` |

Every other open-source tool — `slang`, `surelog`, `sv2v`, `abc`, `openFPGALoader`,
`cocotb`, `llvm-config`, `gcc`, `openocd`, `xschem`, `gtkwave`, `uv`, `python3` — has
no same-role peer here and is recorded `"role": null, "dialect": null`. Never invent a
role to fill the field: a `null` cannot produce a false conflict.

### Proprietary (detect only — never install)

| Tool | Command (alt) | `role` | `dialect` | Version probe (license-free) |
|---|---|---|---|---|
| Synopsys VCS | `vcs` | `rtl_simulator` | `synopsys` | `vcs -ID` — parse the `Compiler version` line only |
| Cadence Xcelium | `xrun` (`xmsim`) | `rtl_simulator` | `cadence` | `xrun -version` — parse the `TOOL:<tab>xrun(64)<tab><version>` line |
| Mentor QuestaSim | `vsim` (`questa`, `questasim`, `vlog`, `vcom`) | `rtl_simulator` | `siemens` | none — UNVERIFIED |
| Synopsys URG | `urg` | `coverage_report` | `synopsys` | `urg -version` — parse the `URG Version` line |
| Cadence IMC | `imc` | `coverage_report` | `cadence` | none — UNVERIFIED |
| Synopsys Design Compiler | `dc_shell` (`dc_shell-t`) | `synthesis` | `synopsys` | `dc_shell -version` — parse the `dc_shell version` line |
| Cadence Genus | `genus` | `synthesis` | `cadence` | `genus -version` — parse the `Program Name:` line |
| Synopsys Fusion Compiler | `fc_shell` | `synthesis` | `synopsys` | none — UNVERIFIED |
| Synopsys Library Compiler | `lc_shell` | `library_prep` | `synopsys` | `lc_shell -version` — parse the `lc_shell version` line |
| Cadence Innovus | `innovus` | `physical_design` | `cadence` | `innovus -version` — parse the `@(#)CDS: Innovus v` line |
| Synopsys IC Compiler 2 | `icc2_shell` | `physical_design` | `synopsys` | none — UNVERIFIED |
| Synopsys IC Compiler II Library Manager | `icc2_lm_shell` | `library_prep` | `synopsys` | `icc2_lm_shell -version` — parse the `lm_shell version` line |
| Synopsys PrimeTime | `pt_shell` (`pt_shell64`) | `sta` | `synopsys` | `pt_shell -version` — parse the `pt_shell version` line |
| Cadence Tempus | `tempus` | `sta` | `cadence` | none — UNVERIFIED (optional; absent on some hosts — use PrimeTime) |
| Synopsys Formality | `fm_shell` (`formality`) | `lec` | `synopsys` | `fm_shell -version` — parse the `Formality (R) Version` line |
| Cadence Conformal LEC | `lec` | `lec` | `cadence` | `lec -version` — parse the `Tool:` line (`Tool:<tab>lec<tab><version>`) |
| Cadence JasperGold | `jg` | `formal` | `cadence` | none — UNVERIFIED |
| Synopsys VC Formal | `vcf` | `formal` | `synopsys` | none — UNVERIFIED |
| Siemens Questa Formal | `qformal` | `formal` | `siemens` | none — UNVERIFIED |
| Synopsys TetraMAX | `tmax` | `atpg` | `synopsys` | none — UNVERIFIED |
| Cadence Modus Test | `modus` | `atpg` | `cadence` | none — UNVERIFIED |
| Siemens Tessent | `tessent` | `atpg` | `siemens` | none — UNVERIFIED |
| Synopsys SpyGlass | `spyglass` | `lint_cdc` | `synopsys` | none — UNVERIFIED |
| Siemens Questa CDC | `qverify` | `lint_cdc` | `siemens` | none — UNVERIFIED (`vsim` on PATH does not show it is installed) |
| Xilinx Vitis HLS | `vitis_hls` | `hls` | `xilinx` | none — UNVERIFIED |
| Cadence Stratus | `stratus` | `hls` | `cadence` | none — UNVERIFIED |
| Siemens Catapult | `catapult` | `hls` | `siemens` | none — UNVERIFIED |
| Xilinx Vivado | `vivado` | `fpga_pnr` | `xilinx` | none — UNVERIFIED |
| Intel Quartus | `quartus_sh` | `fpga_pnr` | `intel` | none — UNVERIFIED |
| Microchip Libero | `libero` | `fpga_pnr` | `microchip` | none — UNVERIFIED |
| ARM Artisan | `artisan` | `mem_compiler` | `arm` | none — UNVERIFIED |
| Synopsys SiliconSmart | `siliconsmart` | `characterisation` | `synopsys` | none — UNVERIFIED |
| Cadence Liberate | `liberate` | `characterisation` | `cadence` | none — UNVERIFIED |
| Synopsys StarRC | `StarXtract` | `extraction` | `synopsys` | none — UNVERIFIED |
| Synopsys StarRC grdgenxo | `grdgenxo` | `extraction_tech` | `synopsys` | `grdgenxo -v` — parse the `Version` line of the StarRC banner |
| Cadence Quantus | `quantus` | `extraction` | `cadence` | `quantus -version` — parse the `Version        :` line |
| Cadence Quantus Techgen | `Techgen` | `extraction_tech` | `cadence` | `Techgen -version` — parse the `Version        :` line |
| Cadence Voltus | `voltus` | `power_analysis` | `cadence` | none — UNVERIFIED (optional; absent on some hosts — use RedHawk for IR/EM, PrimePower for power) |
| Cadence Joules | `joules` | `power_analysis` | `cadence` | `joules -version` — parse the `Program Name:` line |
| Ansys RedHawk | `redhawk` | `ir_em` | `ansys` | `redhawk -v` — parse the release (`2025 R2.2`) at the start of the first line |
| Ansys Totem | `totem` | `ir_em` | `ansys` | `totem -v` — parse the release at the start of the first line |
| Siemens Calibre | `calibre` | `drc_lvs` | `siemens` | `calibre -version` — parse the `//  Calibre v` line |
| Cadence Pegasus/PVS | `pvs` | `drc_lvs` | `cadence` | `pvs -version` — parse the `Version        :` line |
| Arm Compiler 6 | `armcc` | `embedded_compiler` | `arm` | none — UNVERIFIED |
| SEGGER J-Link GDB Server | `JLinkGDBServer` | `debug_probe` | `segger` | none — UNVERIFIED |
| Lauterbach TRACE32 | `t32marm` | `debug_probe` | `lauterbach` | none — UNVERIFIED |
| Arm Development Studio | `armds` | `debug_probe` | `arm` | none — UNVERIFIED |

**Commercial PD/signoff probes, measured 2026-10-25 on a second EDA host** (stdin `/dev/null`,
each probe in its own process group, 120 s budget, light load): `lc_shell -version` 30 s,
`icc2_lm_shell -version` 41 s (`lm_shell version X-2025.06`), `grdgenxo -v` 4 s (StarRC banner
`Version X-2025.06-SP1`), `quantus -version` 32 s and `Techgen -version` 2 s (`Version        :
23.1.1-p051`), `fm_shell -version` 38 s, `lec -version` 20 s (`Tool:	lec	24.10-p100`),
`pvs -version` 36 s (`Version        : 24.12-s015`), `calibre -version` 62 s (`//  Calibre
v2026.1_17.11`), `redhawk -v` 5 s and `totem -v` 53 s (`2025 R2.2 ...`), `genus -version` 75 s
(`Version: 23.14-s090_1`), `joules -version` 30 s (`Version: 23.14-s077_1`), `innovus -version`
**123 s** (`@(#)CDS: Innovus v23.14-s088_1`) and `pt_shell -version` **≈120 s** — all exit 0
with the named line, and recorded in the table above. **On that host `dc_shell -version`
printed `dc_shell version    -  X-2025.06-SP3` but exited 1** (twice), so parse the line and
do not gate on the exit code. `StarXtract -v` printed `Version: X-2025.06-SP1` and also exited 1
(twice); it stays UNVERIFIED until a clean probe is found. `icc2_shell -version` and
`fc_shell -version` printed nothing within 120 s and stay UNVERIFIED. An earlier pass at
load average ~10 with a 60 s budget timed out on `pt_shell`, `genus`, `innovus` and `joules` as
well — which is why rule 4 below now budgets 180 s. **A vendor launcher is a shell script that execs a
child (`pt_shell` → `pt_shell_exec`); `timeout` kills only the script and the child survives
holding a licence.** Run every probe in its own process group (`setsid`) and kill the group
(`kill -- -<pgid>`) on timeout, then confirm with `ps` that no `*_exec` child remains.

**Two command fixes.** Cadence Conformal's batch command is `lec` (the product was listed as
`conformal`, which is not a binary), and StarRC's is `StarXtract` (`starrc` is not a binary);
both resolve under their install `bin/` on the second host. `tempus`, `voltus`, `icv` and
`redhawk_sc` are absent there: Tempus and Voltus are kept as optional rows, and a flow that
needs signoff STA, power or IR/EM uses PrimeTime / PrimePower and RedHawk/Totem instead.
`magic` and `netgen` are commonly not on the host PATH at all but inside the LibreLane container
image; detect them there when the flow runs LibreLane.

**`vcs -ID` also prints a FLEXlm host ID.** Parse and store the `Compiler version`
value only — never write the host ID into `tool-status.json`.

**A probe flag is listed only once confirmed on a real install** — a guessed flag can open
an interactive shell or check out a license. The flags above were each measured: exit 0
with the named line present, in 1–26 s, no license queue. `dc_shell -version` prints an
unrelated ASLR advisory first, so parse the line containing `version`, never the first line
of output. `genus -version` was measured the same way: 26 s cold, 12 s warm, which is why
rule 4 below sets the probe timeout at 180 s (originally 10 s, then 60 s): `innovus` and
`pt_shell` took about 2 minutes on the second host.

**The two original `UNVERIFIED` rows were unverified upstream, not an oversight** (Innovus has
since been measured on a second host; see the commercial-probe paragraph above). Neither
could be confirmed on the reference host, and in both cases the obstacle was the install
rather than the flag: `innovus -version` exits 0 reporting an expired build authorisation,
and `vsim -version` exits 0 failing to load `libXext.so.6`. A site with a working install of
either should confirm the flag and contribute it here.

**The remaining `UNVERIFIED` rows above have no probe evidence at all, which is worth
recording precisely so a later contributor does not re-measure it blind:**
`voltus -version` and `tempus -version` each exit 0 but with `cds_plat.dat` absent, the
same shape as the `innovus` failure. `joules`, `conformal`, `starrc`, `liberate`, and `jg`
did not resolve to a binary under `<root>/linux/<version>/bin/` on the reference host at
all. Three of the exit-0 cases print no version line, which is exactly why rule 4's WARN
conditions below treat "exits 0, no version line" as its own case rather than a pass.

**`urg` and `imc` read the coverage databases their simulator writes, and nothing else.** `urg`
ships in the VCS tree (`$VCS_HOME/bin/urg`); `urg -version` was measured on the reference host:
exit 0 in under 1 s, `URG Version Y-2026.03`, no license checkout. `imc` is **not** reliably
installed with Xcelium: it ships under `$XCELIUM_HOME/tools/bin` on some installs and with
vManager/IMC on others, and is often off PATH even when `xrun` is on it. On the reference host
the Xcelium 24.03 tree holds only `tools/bin/launch_rmi_imc.sh` and no `imc` binary anywhere,
which is why `imc` has no measured probe. `tool_discovery` rule 4 searches for it off PATH and
records a missing one as a coverage-reporting gap, not as a coverage failure.
The two share the role `coverage_report` and are not substitutable: each reads only its own
simulator's database (`.vdb` vs `cov_work/**/*.ucd`), so a VCS database cannot be reported by
`imc`, nor an Xcelium one by `urg`.

Note on Formality: the primary command is `fm_shell`. `formality` is the legacy GUI wrapper
and is absent from recent installs, so it is listed as the alternate.

Same `role` with a different `dialect` means the two tools are not interchangeable
however similar their purpose. `environment_validation` reports such coexistence.

**Single-member roles are intentional, not an oversight** — each is a role whose only
plausible peers are already claimed by their primary role, so the role can never produce a
dialect-conflict WARN today:
- `lint_cdc` holds `spyglass` (synopsys) and `qverify` (siemens, Questa CDC): two dialects whose
  constraint and waiver files are not interchangeable. `jg` also does clock-domain-crossing
  work but is recorded under `formal` — a tool carries one `role` in `tool-status.json`. Questa
  CDC runs under `qverify`, not the simulator `vsim`, so the two are separate rows.
- `mem_compiler` holds only `artisan`. Synopsys's memory compiler shares a binary with
  `siliconsmart`, which is recorded under `characterisation` — the job that binary performs.
- `extraction` holds `StarXtract` (synopsys) and `quantus` (cadence): two dialects, and their
  tech files (`nxtgrd` vs `qrcTech`) are not interchangeable either. `extraction_tech` holds the
  two tech-file generators, `grdgenxo` and `Techgen`, kept apart from the extractors because they
  run once per PDK, not once per design.
- `library_prep` holds `lc_shell` and `icc2_lm_shell`, both synopsys: `.lib`→`.db` and the NDM
  reference library. The Cadence flows read `.lib`/LEF directly and need no peer.
- `ir_em` holds `redhawk` and `totem` (ansys). Voltus would be its cadence peer but is filed under
  `power_analysis`, the job it is used for here.
- `power_analysis` has three single-command peers plus three commandless ones (below); none
  of `voltus`, `primepower`, `joules`, or `powerpro` has a second same-dialect alternative.
- `embedded_compiler` holds only `armcc` with a command; Green Hills and IAR are its
  commandless peers.

**Products named in domain skills with no documented command, so not detectable by this
table** (the table is keyed on `which <command>`; a row with no command cannot be probed):
Synopsys Platform Architect (`arch_simulator`/`synopsys`), ARM Performance Models
(`arch_simulator`/`arm`), Cadence Virtual System Platform (`arch_simulator`/`cadence`),
Green Hills MULTI (`embedded_compiler`/`greenhills`), IAR Embedded Workbench
(`embedded_compiler`/`iar`), Synopsys Synplify (`synthesis`/`synopsys`), Siemens Aprisa
(`physical_design`/`siemens`), Synopsys PrimePower (it runs inside `pt_shell`, so detecting
PrimeTime is detecting it) and Siemens Questa PowerPro (both `power_analysis`; Cadence Joules
now has its `joules` row above), Synopsys VC Static (`lint_cdc`/`synopsys`). A command name
is not guessed here any more than a probe flag is above; each is instead given its `role`
and `dialect` at the point of use in its domain skill.

---

### Licensed tools on a small shared host (measured)

Measured over a two-week commercial RTL→GDS campaign (DC-NXT, Genus, ICC2, Innovus, StarRC,
Techgen, PrimeTime, Formality, Conformal, RedHawk, Magic/KLayout in a container) on one VMware
guest with 8 vCPU and 15 GB, with several agents sharing it. The host crashed or powered off
repeatedly; every rule below came from a lost or invalid run.

- **One heavy tool at a time, enforced by a lock, not by a check.** Two `pgrep`-based "is
  anything running?" gates raced twice and let two licensed tools start together. A host-wide
  `flock` held for the tool's whole life fixed it: `exec 9>>$LOCK; flock -x 9`, then run the
  tool as a child so the lock is released only when it and everything it spawned exit. Wrap
  every licensed launch in it (`licensed_lock.sh <cmd>`), and let it also wait, by exact process
  name (`pgrep -x`), for tools started by callers that do not use the lock yet
- **Gate each start on load and memory, then cap and kill as a group** (`safe_run.sh <log>
  <cmd>`): wait until the 1-minute load average is below 6 and `MemAvailable` is at least the
  tool's need; run under `systemd-run --user --scope -p MemoryMax=<cap> -p MemorySwapMax=0`,
  `nice -n 10`, `setsid`; set `OMP_NUM_THREADS` and the tool's own CPU option to **2 or fewer**
  (the guest hard-locked under full vCPU load); on timeout kill the **process group** (a bare
  `timeout` leaves the `*_exec` child holding the licence). Caps that worked: synthesis, LEC and
  STA 6 GB; RedHawk 9 GB; Innovus finish needed about 7 GB; Magic DRC 11 GB alone
- **Light tools may share; heavy ones may not.** PrimeTime (1.0-1.3 GB) and StarRC (0.4-0.5 GB)
  ran with a relaxed gate (no other licensed tool, `MemAvailable` >= 2 GB) while a container DRC
  was resident. Concurrent KLayout/Magic (4-10 GB) made Innovus 5-10x slower and hung one
  command for 38 min
- **Start-up is slow on a loaded VM.** ICC2 sessions took 30-65 min to start at load 20-55
  (47 s idle), Innovus start plus exit 10-25 min, the first PrimeTime start waited 10 min on the
  load gate, and a licence-queue job waited hours behind other agents' jobs. Stage runtimes
  measured on such a host include the wait; record the wall time and the load, and do not
  compare runtimes across runs taken at different loads
- **Long jobs outlive the session that launched them.** Launch with `setsid`/`nohup` and write a
  done-marker file at the end; wait on the marker, not on a log line (an `until grep "end
  <stage>"` loop matched a stale line from an earlier run) and not on a process name
  (`pgrep -f <pattern>` matched the waiting loop's own command line, and `pkill -f` with a
  pattern in its own command line killed the calling shell). A chain driver must read each
  stage's own result line: a stage script that ends in `exit` returns 0 even when its repair
  loop did not converge
- **Field solvers are the long poles.** `grdgenxo` took 40-63 min and `Techgen` about 4 h per
  corner, single-threaded; give them timeouts of hours, and queue them so they do not hold the
  load gate shut for the interactive tools (a Techgen run at 490 % CPU blocked ICC2 for over an
  hour)
- **Probe and ping licences without starting a tool**: `lmutil lmstat -a` against the Cadence
  server reported "No socket connection" per feature although checkouts succeeded; use the
  vendor's checkout test (`ckout_test`) for a yes/no answer

---

## MCP Architecture — Two Tiers

### Tier 1: Batch MCP servers (short, self-contained runs)
Use these for tools whose output fits inside a single request/response cycle (seconds to
a few minutes).  Each call spawns the wrapper script, captures its compact JSON output,
and returns it.

| MCP config | Tool | Typical duration |
|------------|------|-----------------|
| `mcp-yosys.json` | Yosys synthesis | seconds–minutes |
| `mcp-openroad.json` | Single OpenROAD stage | minutes |
| `mcp-opensta.json` | OpenSTA batch report | seconds–minutes |
| `mcp-klayout.json` | KLayout DRC/LVS | minutes |
| `mcp-verilator.json` | Verilator lint (`mode: "lint"`) or a compiled sim binary (`mode: "sim"`) | seconds–minutes |
| `mcp-bambu.json` | Bambu HLS synthesis | minutes |
| `mcp-gem5.json` | gem5 short benchmark run | minutes (set TOOL_TIMEOUT_S) |
| `mcp-symbiflow.json` | SymbiYosys bounded proof | minutes–hours (set TOOL_TIMEOUT_S) |

The adapter is `plugins/infrastructure/tools/mcp-adapter.py`. Each server runs the one wrapper
named by `--wrapper`, except `verilator`: `mode: "lint"` runs `wrap-verilator-lint.sh` from the
same directory as the configured `wrap-verilator-sim.sh`, because the sim wrapper's first
argument is a compiled simulation binary. The 8 batch servers therefore use 9 of the 25 wrapper scripts.
The other five are invoked directly, not through MCP: `wrap-vcs-compile.sh` and
`wrap-xrun-compile.sh` (proprietary compiles), `wrap-urg.sh` (Synopsys URG coverage merge/report,
parsed from `<report>/dashboard.txt`), `wrap-imc.sh` (Cadence IMC batch coverage merge/report,
parsed from stdout) and `wrap-cocotb-results.sh`, which runs no tool at all: it sums one or more
cocotb `results.xml` files, because the cocotb makefile's exit code is not a verdict (cocotb 1.9.2
`make` was observed exiting 0 with failing tests under both VCS and Xcelium).

Eleven PD/signoff wrappers are also invoked directly, never through MCP, because each run is
long and leaves its real result in report files: `wrap-dc.sh`, `wrap-genus.sh` (synthesis),
`wrap-innovus.sh`, `wrap-icc2.sh` (`WRAP_ICC2_TOOL=fc_shell` for Fusion Compiler) (place and
route), `wrap-pt.sh` (PrimeTime STA and PrimePower), `wrap-starrc.sh` (StarRC; the result is the
`NETLIST_FILE:` the command file names, which must be fresh and non-empty), `wrap-fm.sh`,
`wrap-lec.sh` (Formality / Conformal equivalence; an inconclusive or aborted compare fails),
`wrap-redhawk.sh` (`WRAP_REDHAWK_TOOL=totem`; recognises only a `WRAP_RESULT
worst_ir_drop_pct=<v>` line the run script prints after reading its own report),
`wrap-magic.sh` (`Total DRC errors found: N`) and `wrap-netgen.sh` (`Circuits match uniquely`,
also read from the LVS output file). Their result markers are the documented report formats and
were **not yet parsed from real logs**; a measured-notes change follows the first real runs.
Each refuses to start its tool with no arguments and gives it `/dev/null` as stdin, so a
vendor shell cannot sit waiting for interactive input.

### Tier 2: Interactive session MCP servers (stateful, query-based)
Use these when an agent iterates many times over an already-loaded design (e.g. ECO timing
loops).  The process stays alive between calls — no re-loading per query.

| MCP config | Tool | Exposed tools |
|------------|------|---------------|
| `mcp-openroad-session.json` | OpenROAD Tcl session | `load_design`, `query_timing`, `query_drc`, `get_design_area`, `get_power`, `run_tcl`, `close_design` |
| `mcp-opensta-session.json` | OpenSTA Tcl session | `load_design`, `report_timing`, `report_slack_histogram`, `check_timing`, `run_tcl`, `close_design` |

The adapter is `plugins/infrastructure/tools/mcp-session-adapter.py`.

### Full-flow tools — do NOT use MCP
These tools run for 30 min–2+ hours and produce structured output files on disk.
Agents must launch them via Bash and read the output files directly.

| Tool | Launch command | Read these files |
|------|---------------|-----------------|
| LibreLane / OpenLane 2 | `openlane config.json` | `runs/<design>/<tag>/metrics.json` |
| ORFS / OpenROAD Flow Scripts | `make DESIGN_CONFIG=... finish` | `reports/<platform>/<design>/metrics.json` |
| gem5 full-system simulation | `gem5 config.py ...` | `m5out/stats.txt`, `m5out/simout` |

### Execution Hierarchy (per domain agent)
1. **Tier 2 session MCP** — if the tool supports a session and the design is already loaded
2. **Tier 1 batch MCP** — if the tool has a batch MCP server configured
3. **Wrapper script** — if MCP is not configured; wrapper emits compact JSON
4. **Direct execution** — last resort; raw logs consume significant context

Domain agents must check whether the relevant MCP server is connected — registered in the
project's `.mcp.json` or with `claude mcp add`; Claude Code does not read MCP servers from
`.claude/settings.json` — before falling back to the wrapper or direct execution. Wrappers are
found with the agent's "Wrapper and MCP Location" lookup: a checkout, then the Claude Code plugin
cache, then the runtime tree every installer writes to
`<data>/chip-design-agents/digital/runtime`.

---

## Stage: tool_discovery

### Domain Rules
1. Run `which <command>` and `<command> --version` (or `-version`) for every open-source tool
2. **Python interpreter detection** — run once at the start of tool_discovery, before checking any Python packages. Detection order (first match wins):

   **Step A — Module system probe (runs before PATH check)**:
   a. Classify the module system and prove it is invocable using the detection rules and the
      invocation ladder in `module_discovery` below. Do not re-derive either here, and never treat
      `$MODULESHOME` alone as proof that `module` can be run.
   b. If a listing was obtained (`module_listing` is `"LISTED"`), search it for entries matching
      `python` or `python3` (case-insensitive).
   c. If one or more Python module entries are found: select one per **Module version selection** in
      `module_discovery` below — never by a plain sort — then load it via
      `module load <python-module>` and run `which python3` to resolve `PYTHON_EXEC`. The non-release
      exclusion matters more here than anywhere else: an interpreter chosen here stays loaded for the
      whole run, so a `_test` or `-debug` build selected at this step becomes the Python every later
      stage resolves against. Set `python_env.type = "module"` and record `python_env.module_name` with the loaded module name. **Keep the module loaded for the entire orchestrator run** — do not unload it; subsequent stages (tool_installation, wrapper_deployment, environment_validation) all depend on `PYTHON_EXEC` being resolvable. The generated `load-modules.sh` handles persistent loading for future shell sessions.
   d. Proceed to Step B where `module_system` is `"none"`, where the ladder was exhausted
      (`module_listing` is `"UNAVAILABLE"`), or where the listing holds no Python module entries.
      A detected-but-unlistable module system is **not** the same as no module system: it still
      falls through to the PATH interpreter here, but the WARN it owes is emitted by
      `module_discovery` and is not suppressed because this step recovered an interpreter.

   **Step B — PATH-based fallback**. The first `python3` on PATH is a candidate, not the answer:
   on an EDA host it is frequently an interpreter a vendor ships inside its own install tree.
   Measured on the reference host: `command -v python3` resolved to Siemens Calibre's bundled
   Python 3.8.16 (`/home/EDA/mentor/calibre2026/.../bin/python3`), shadowing `/usr/bin/python3`
   (3.6), while `/usr/bin/python3.11` and `/usr/bin/python3.12` were the usable interpreters.
   e. **Enumerate candidates** from a non-interactive `bash` (never `which` in the user's shell,
      which also reports aliases): every `python3` and `python3.N` (`N` = 6..20) resolvable on PATH
      (`command -v -a` per name, or a walk of each PATH directory), plus the same names in
      `/usr/bin`, `/usr/local/bin` and `$HOME/.local/bin`. Resolve each with `realpath`, drop
      duplicates, and record each candidate's `"$c" -c 'import sys; print(sys.version.split()[0])'`.
      If no candidate exists at all: record `python3` as `MISSING` in `tool-status.json` and FAIL
      immediately (required for all wrapper scripts and Python packages).
   f. **Classify every candidate** (first match wins):
      - `bundled` → the resolved path lies inside an EDA vendor install tree — a path segment
        equal to `synopsys`, `cadence`, `mentor`, `siemens`, `ansys`, `xilinx` or `intel`
        (case-insensitive), a path under `$VCS_HOME`, `$XCELIUM_HOME`, `$CALIBRE_HOME`,
        `$MGC_HOME` or any other `$<VENDOR>_HOME`, or a directory that also holds a vendor tool
        binary from the Proprietary table above. **A `bundled` interpreter is never selected as
        `PYTHON_EXEC`** for cocotb, pip or a venv: it carries the vendor's pinned version and
        site-packages, can be replaced by a tool upgrade, and installing into it modifies a
        vendor tree. Record it in `python_env.candidates[]` with `"type": "bundled"` so the
        rejection is visible
      - `system` → under `/usr/bin` or `/usr/local/bin`
      - `custom` → any other path (pyenv, conda, custom prefix)
   g. **Pick the floor.** The floor is the `Requires-Python` of the cocotb version this project
      will use (`tool_installation` rule 11 says how that version is chosen), read from the
      package metadata (the PyPI JSON `info.requires_python`, or the `METADATA` of
      `"$c" -m pip download cocotb==<v> --no-deps`), never assumed. Measured from PyPI on
      2026-10-23: cocotb 1.8.x and 1.9.x declare `>=3.6`, 2.0.x `>=3.6.2`, 2.1.0 `>=3.9`. With no
      cocotb requested, the floor is 3.8.
   h. **Select** the newest non-`bundled` candidate whose version meets the floor, comparing
      versions numerically per segment (3.12 > 3.9), never as text. Between a `system` and a
      `custom` candidate of the same version, prefer `system`. Store it as `PYTHON_EXEC`. If no
      non-`bundled` candidate meets the floor, record `python3` as `MISSING` and FAIL with the
      candidate list — never fall back to a `bundled` one.
   i. **Prefer a project-local venv** for cocotb and every other pip-installed package. If
      `<project>/.venv/bin/python` (or the venv the project's own makefile names) already exists,
      runs, meets the floor and its `base_exec` (`<venv>/pyvenv.cfg` `home`) is not `bundled`:
      select it, set `PYTHON_EXEC` to it and `python_env.type = "venv"`, and record the base in
      `python_env.base_exec`. Otherwise keep the interpreter from step h and set
      `python_env.venv_planned: true`; `tool_installation` rule 6 generates the script that
      creates the venv from it. This stage never creates one (rule 8). Never install into system
      or user site-packages (`sudo pip`, `pip install --user`): every other project on the host
      then inherits this project's pins.

   **Step C — Finalize**:
   j. Set `PYTHON_BIN_DIR = $(dirname "$PYTHON_EXEC")` regardless of how `PYTHON_EXEC` was resolved.
   k. Record under a top-level key `python_env` in `tool-status.json`:
      ```json
      {
        "python_env": {
          "exec": "<absolute path>",
          "type": "module | system | custom | venv",
          "bin_dir": "<absolute dir>",
          "module_name": "<module name, or null if not module-based>",
          "base_exec": "<interpreter the venv was created from, or null>",
          "floor": "<minimum Python version the selection had to meet>",
          "venv_planned": false,
          "candidates": [
            { "path": "<resolved path>", "version": "3.8.16", "type": "module | system | custom | bundled" }
          ]
        }
      }
      ```
      `python_env.type` values: `module` (Step A), `system` / `custom` (Step B, no venv), `venv`
      (Step B i). `bundled` appears **only** in `candidates[].type` — a bundled interpreter is
      never the selected one, so `python_env.type` is never `bundled`.
   l. Capture `"$PYTHON_EXEC" --version` and store it as a regular entry in the `tools` array (with `"tool": "python3"`, `"command": "python3"`, `"status": "FOUND"`, `"version": "<output>"`, `"path": "<PYTHON_EXEC>"`). This makes `python3` visible to `module_discovery` for module-status upgrades (`FOUND_PREFER_MODULE`).

3. **Exception — Python packages**:
   - **cocotb**: detection depends on the Python interpreter type determined in rule 2:
     - If `python_env.type` is `"custom"`, `"module"` or `"venv"`: check `"$PYTHON_BIN_DIR/cocotb-config" --version` first; if that exits zero, record FOUND with the returned version string. Only if absent or non-zero, fall back to `cocotb-config --version` (PATH-based).
     - If `python_env.type == "system"`: use `cocotb-config --version` (PATH-based) only.
     - Report MISSING if all attempted checks fail.
   - **openlane**: run `"$PYTHON_EXEC" -m pip show openlane 2>/dev/null`; if exit code 0 and `Name: openlane` appears in output, record FOUND and extract the `Version:` field; otherwise MISSING.
   - **uv**: if `python_env.type` is `"custom"`, `"module"` or `"venv"`: check `"$PYTHON_BIN_DIR/uv" --version` first; fall back to `uv --version` (PATH). If `python_env.type == "system"`: use `uv --version` only.
4. **Proprietary tools**: check PATH using `command -v <primary-executable>` in a non-interactive
   `bash` (primary and alternate names are in the Proprietary table above) — never `which` in the
   user's login shell, which reports a user alias such as `alias vcs 'vcs -full64'` as if it were
   the tool; record the resolved binary (`$VCS_HOME/linux64/bin/vcs`), not the alias. Never
   attempt install; record as `PROPRIETARY_ONLY` if found, `MISSING` otherwise.
   `imc` is searched beyond PATH, in the order `wrap-imc.sh` uses: `$IMC_HOME/bin`,
   `$XCELIUM_HOME/tools/bin`, `$XCELIUM_HOME/bin`, `$XCELIUM_HOME/tools.lnx86/bin`, the same three
   under the install root of `command -v xrun`, then `$VMANAGER_HOME/bin`; a binary found there is
   `PROPRIETARY_ONLY` with that `path` (`tools/bin/launch_rmi_imc.sh` is not `imc`). Where a
   simulator is found but its coverage reporter is not — `xrun` without `imc`, `vcs` without
   `urg` — append `{ "simulator": "<command>", "missing_tool": "<command>", "consequence":
   "coverage databases can be collected but not merged or reported" }` to the top-level
   `coverage_reporting_gaps` list in `tool-status.json` and emit a WARN with that text. This is a
   **coverage-reporting gap, not a coverage FAIL**: simulation and coverage collection still work,
   and the gap only blocks a coverage number for that simulator. For a tool found in PATH that has a
   version probe in that table, run the probe with a 180 s timeout, in its own process group
   (`setsid`, kill the group on expiry), parse the documented
   line, and store the parsed string in `version`. Do not use a short timeout: a Cadence
   Common UI tool starts a full shell to answer `-version` and takes tens of seconds on a
   cold NFS cache (`genus -version` measured 26 s cold, 12 s warm). For `vcs`, store the
   `Compiler version` value only — discard the FLEXlm host ID.

   Leave `version` empty and emit a WARN naming the tool and the reason when the table
   lists no probe, when the probe times out, when it exits non-zero, **or when it exits 0
   without printing the documented line**. Record a version only when that line was actually
   found: exit 0 does not mean a version was printed.

   Measured on the reference host by invoking each tool directly: `innovus -version` answers
   0 with an expired build authorisation, `voltus -version` answers 0 with "cannot find a
   proper installation", and `vsim -version` answers 0 having failed to load a shared
   library. `voltus` and `vsim` have no probe in the table above, so this stage reaches an
   empty `version` for them through the no-probe condition. `innovus` has since gained a probe
   (measured on a working second host), so on a host like the reference one it is the **last**
   condition that catches it: exit 0 without the `@(#)CDS: Innovus v` line. They are cited as
   evidence that a broken install answers 0 whatever the vendor — which is why the last
   condition has to guard every tool that carries a probe, whose installs can break the same
   way. A version probe never fails the stage.
5. Record each tool as one of: `FOUND`, `MISSING`, or `PROPRIETARY_ONLY`
6. Capture the exact version string for every tool found in PATH — `FOUND` tools via
   rule 1, and `PROPRIETARY_ONLY` tools that have a version probe in the Proprietary
   table via rule 4
7. Set `role` and `dialect` on every entry in the `tools` array from the Proprietary and
   Roles-and-dialects tables above; use `null` for both where the tool appears in neither
8. Never attempt installation in this stage
9. Write results to `tool-status.json` before advancing

### QoR Metrics to Evaluate
- `tools_detected`: count of FOUND tools (target ≥ 10 for a functional open-source flow)
- `tools_missing`: count of MISSING open-source tools
- `proprietary_found`: count of PROPRIETARY_ONLY tools detected in PATH
- `proprietary_versioned`: count of PROPRIETARY_ONLY tools with a non-empty `version`

`dialect_conflicts` is not this stage's metric, although it reads the `role` and `dialect`
recorded here: `environment_validation` rule 7 computes it and declares it.

### Output Required
- `tool-status.json` — contains two top-level keys:
  - `python_env`: `{ "exec": "", "type": "module|system|custom|venv", "bin_dir": "", "module_name": "", "base_exec": null, "floor": "", "candidates": [] }` — populated by rule 2; `candidates[].type` may also be `bundled`
  - `coverage_reporting_gaps`: `[{ "simulator": "", "missing_tool": "", "consequence": "" }]` — populated by rule 4; `[]` when every found simulator has its reporter
  - `tools`: array of `{ "tool": "", "command": "", "status": "FOUND|MISSING|PROPRIETARY_ONLY", "version": "", "path": "", "role": null, "dialect": null }`

`role` and `dialect` are always present on every entry — a string from the tables above,
or `null`. `version` is non-empty for every `FOUND` tool and for every `PROPRIETARY_ONLY`
tool whose probe succeeded.

`tool` and `command` both hold the **command** — the executable name `which` is run against,
as listed in backticks in the Open-Source and Proprietary tables above. `module-status.json`
records the same value (`"tool": "<command>"`), which is what lets `module_discovery` match its
entries back into this file. Product names belong in prose and in the first column of the
Proprietary table; **never in a field a rule matches on**. A rule that names a product cannot
find its entry wherever the two differ — OpenSTA's command is `sta`, Formality's is `fm_shell` —
and "no entry found" is not the same answer as "tool missing".

This applies to `tool-status.json` and `module-status.json` only. The Wrapper JSON Output Schema
below deliberately uses a different convention — `"tool": "<tool-name>"`, a wrapper label such as
`opensta` or `verilator-sim` — because that field identifies which wrapper produced the record, not
an entry to match. Do not "correct" the wrappers to emit commands.

Note: module-based availability (`FOUND_PREFER_MODULE`, `MISSING_LOAD_MODULE`) and the `module_names`/`versions_available` fields are added in the next stage (`module_discovery`).

---

## Stage: module_discovery

### Domain Rules

#### Module system detection

A set environment variable is not proof that `module` can be run. Classify first, then **prove
invocability** with the ladder below — the ladder decides, not the classification.

1. `modulecmd` is in PATH ⇒ `module_system: "tclmod"`. Record in `module_system_detail` whether
   `$MODULESHOME` is also set.
2. `$MODULESHOME` is set and `modulecmd` is **not** in PATH ⇒ `module_system: "custom"`. Read this
   as *not confirmed Environment Modules*, never as *proven bespoke*: a classic install can have
   `modulecmd` off PATH, and rung 3 below is what tells the two apart.
3. Neither ⇒ `module_system: "none"`, `module_listing: "UNAVAILABLE"`,
   `module_listing_error: "no module system present"`; emit the "none" WARN below, skip the
   remaining rules, write `module-status.json`, advance to `tool_installation`.

#### Module invocation ladder
`module` is frequently a **shell function or alias**, not a binary, so it is absent from a
non-interactive shell even on a host where a module system is plainly installed. Probe the
invocation; never infer it from an env var. Try these in order, stop at the first rung that
**succeeds** by the test below, and record that rung verbatim in `module_invocation`.

| # | Invocation | When, and what it proves |
|---|---|---|
| 1 | `module avail` | the orchestrator's own shell may already define `module`, if it was started as an interactive or login shell |
| 2 | `modulecmd bash avail` | only where `modulecmd` is in PATH; a listing here confirms `tclmod` |
| 3 | `. "$MODULESHOME/init/bash"; module avail` | classic Environment Modules ships `init/bash`; a listing here **upgrades** `custom` to `tclmod`, and `module_system_detail` records that `modulecmd` was merely off PATH |
| 4 | `. "$MODULESHOME/module.sh"; module avail` | a site wrapper's sh init. Measured on the reference host: `module` becomes a shell function and `module avail` exits 0 in 159.5 s with 3813 lines, 3812 of them entry-shaped. Classification stays `custom` |
| 5 | `MODULESHOME="$MODULESHOME" "$MODULESHOME/module" avail` | last resort, where the wrapper is itself an executable script. Export in addition any path variable the wrapper's own init script sets, which a site wrapper commonly uses in place of `$MODULESHOME` |

- **A rung succeeds only where it exits 0 *and* its output holds at least one entry-shaped line.
  Either test alone is insufficient; a failed rung means advance to the next, never conclude the
  host has no modules.** Both halves are measured. Rung 5 on the reference host exits **1** and
  prints `Usage: [-n] subcommand [arguments ...]` — and that usage text itself contains the lines
  `modulename/scope`, `modulename/version` and `modulename/scope/version`, so an output-shape test
  on its own reads a failed rung as a successful listing of three modules named `modulename`. The
  converse case — exit 0 with no listing — is the failure mode already documented for version
  probes in `tool_discovery` rule 4, where a broken install answers 0 whatever the vendor.
- **Wrap the shell, not the command.** `timeout` execs a binary and cannot wrap a shell function:
  measured, `timeout 60 module avail` returns 127 with `timeout: failed to run command 'module'`
  on a host where rung 4 had just succeeded. Run every rung as
  `timeout 300 bash -c '<rung>; module avail </dev/null 2>&1'`.
- **Budget 300 s, not the 180 s used for version probes.** The listing walks every modulefile tree:
  159.5 s measured on a warm NFS cache, emitting `ls: cannot access ...` noise from stale paths on
  the way. A short budget records a working module system as unprobeable.
- **Always redirect stdin from `/dev/null`.** A wrapper that prompts would otherwise block the
  whole run and produce no output to diagnose.
- Where every rung is exhausted: set `module_listing: "UNAVAILABLE"` and put the last rung's
  stderr in `module_listing_error`. Only an exhausted ladder is a WARN — an individual failed rung
  is not.

#### Listing entry format
Entries hold **two or more** `/`-separated segments and may carry a trailing parenthesised
annotation. Measured on the reference host: `klayout/adi/0.29.0`, `verilator/adi/3.922`,
`klayout/adi/0.27.11 (adi default)`. Take the version as the **last** `/`-separated segment after
removing any trailing `(...)` annotation, and keep the entry string without that annotation in
`module_names`. Never assume `<name>/<version>` — that records `adi` as the version of
`klayout/adi/0.29.0`.

**The annotation is data, not noise.** An entry whose annotation contains `default`
(case-insensitive) is the module system's own default for that tool — on the reference host
`klayout/adi/0.27.11 (adi default)` marks it. Record which entry carried it; the selection rule below
prefers it over any version this stage computes.

Match the mapping table against the entry read as a list of `/`-delimited tokens, case-insensitively:
a pattern matches only where it covers **whole tokens** — one token, or a contiguous run of them for
a pattern that itself contains `/`. **Never match an arbitrary substring.** Measured against a
real 3812-entry listing, substring matching produced two classes of false positive: a module whose
name merely *ends* with a mapped command (an optimisation tool named `...slang` matched `slang`),
and a module whose name or version string merely *contains* one (a verification tool whose version
ends `_python2`, and a GUI tool bundle whose name contains `python3`, both matched `python3`). The
second class is the damaging one: `tool_discovery` Step A loads the selected matched Python module
and keeps it loaded for the whole orchestrator run, and the top-ranking substring match was
that GUI bundle rather than an interpreter. Whole-token matching drops both classes and leaves the
12 genuine tools.

#### Module version selection
Wherever this skill chooses a version for a tool — `tool_discovery` rule 2 Step A c and rule 9 below
— it uses this rule. Do not restate it at the call sites and do not substitute a plain sort:
**"highest lexicographic" and "newest" are different answers**, and on a real tree the lexicographic
one is wrong: measured on the reference host, a 13-version Python tree spanning 3.6.x–3.14.x has
newest `3.14.6` and lexicographic maximum `3.9.7` — the fourth-oldest — because `"9" > "1"` at the
second segment.

The result is *the version this host should use*, which is **not** always the newest one: where the
module system marks a default, that default wins, and a site default is commonly an older, qualified
build. On the same host the annotated default differed from the newest available for every tool
checked, by several versions for some. That is intended, not a bug to work around.

**Selection order.** Take the first that applies:

1. the entry the listing annotates as the system's `default`, where it marks one — that is the site's
   own answer and outranks anything computed here;
2. otherwise the highest **release** version by the comparator below;
3. otherwise the highest version at all — only where every candidate is non-release.

**Non-release versions** are those with any segment equal to `dev`, `test`, `debug`, `rc`, `alpha`,
`beta`, `snapshot` or `nightly`, case-insensitively. They stay in `versions_available` — they exist
and a user may want one — but they are never selected automatically while a release exists. This
matters because such builds sit in the same trees as releases: the reference host carries
`3.12.2_test`, `3.6.2-debug` and `5.24-dev` alongside normal versions. Note the list is deliberately
short: a site revision tag such as `3.12.2.R10`, or a patch letter such as `3.9.7n`, is a **release**
and is ordered by the comparator like any other.

**Comparator.** Split each version on `.`, `-` and `_`, then compare segment by segment:

- both segments numeric — compare as integers, so `3.14.6` > `3.9.7`;
- a segment of digits followed by letters (`7n`, `03b`) — compare its numeric prefix first, then its
  letter suffix as text, so `3.9.7n` > `3.9.7`;
- one numeric and one not — the numeric ranks higher;
- neither numeric — compare as text.

Where every shared segment is equal, the version with **more** segments ranks higher — both
`3.12.2.1` > `3.12.2` and `3.12.2.R10` > `3.12.2`, since an extra segment denotes a revision *of* the
shorter version. Do not special-case a non-numeric extra segment to rank lower: the case that
motivates it, `5.24` over `5.24-dev`, is already handled by the non-release exclusion above, and
inside the release pool the only remaining extras are post-release revision tags, for which longer
genuinely is newer.

This set is the one that breaks every naive form, and is worth checking any implementation against —
`3.9.7`, `3.9.7n`, `3.12.2`, `3.12.2.1`, `3.12.2.R10`, `3.14.6`, `5.048`, `5.24-dev`: text comparison
picks `3.9.7`, splitting on `.` and comparing as integers raises on `R10`, and comparing by segment
count alone picks `5.24-dev` unless the non-release exclusion has already removed it.

Record the outcome per tool in `module-status.json` as `selected`, `selected_basis` and `candidates`,
so a wrong pick is visible in the artifact rather than only in the loaded environment.

#### WARN taxonomy
| Condition | Severity | `description` / `fix` |
|---|---|---|
| `module_system: "none"` | WARN, proceed | `"no module system found - $MODULESHOME unset and modulecmd not in PATH; no tools surveyed via modules"` / `"no action needed if every required tool is in PATH"` |
| `module_system` is not `"none"` and `module_listing: "UNAVAILABLE"` | WARN, proceed | `"<module_system> module system detected (<module_system_detail>) but no invocation produced a listing (<module_listing_error>) - tools_via_modules is empty because the listing failed, not because no modules exist"` / `"re-run from a shell where module resolves, or source $MODULESHOME/module.sh (bash) or $MODULESHOME/module.csh (tcsh) first, then re-run module_discovery"` |
| the row above **and** a critical-path tool (`yosys`, `verilator`, `openroad`, `sta`) is `MISSING` in `tool-status.json` | WARN **and escalate** | that description with `" - critical tool(s) <list> are MISSING and could not be checked against the module listing"` appended; `failure_class: "tool_error"`, `suggested_next_step: "escalate"` |

An empty `tools_via_modules` is evidence that the host offers no modules **only** when
`module_listing` is `"LISTED"`. Never report an exhausted ladder as "no modules found": the two
are indistinguishable in the artifact unless `module_listing` is read.

The fix text names both init scripts because the probes all run under `bash -c` regardless of the
user's login shell, but a user re-running by hand may be in either `bash` or `tcsh`.

#### Module-to-tool mapping table

| Tool command | Module name patterns to match (case-insensitive substring) |
|---|---|
| `vcs` | `vcs`, `synopsys-vcs`, `synopsys/vcs` |
| `xrun` | `xcelium`, `cadence-xcelium`, `cadence/xcelium` |
| `dc_shell` | `design-compiler`, `synopsys/dc`, `dc_shell` |
| `innovus` | `innovus`, `cadence/innovus`, `cadence-innovus` |
| `vsim` | `questa`, `questasim`, `mentor/questa` |
| `qverify` | `questa_cdc`, `questa-cdc`, `qverify`, `questa_static`, `questa-static` |
| `urg` | `vcs`, `synopsys-vcs`, `synopsys/vcs` |
| `imc` | `imc`, `vmanager`, `xcelium`, `cadence/xcelium` |
| `pt_shell` | `primetime`, `synopsys/pt`, `pt_shell` |
| `fm_shell` | `formality`, `synopsys/formality`, `fm_shell` |
| `genus` | `genus`, `cadence-genus`, `cadence/genus` |
| `fc_shell` | `fusion-compiler`, `synopsys/fc`, `fc_shell` |
| `icc2_shell` | `ic-compiler`, `icc2`, `synopsys/icc2` |
| `tempus` | `tempus`, `cadence-tempus`, `cadence/tempus` |
| `lec` | `conformal`, `cadence-conformal`, `cadence/conformal` |
| `jg` | `jaspergold`, `cadence-jg`, `cadence/jg` |
| `vcf` | `vc-formal`, `vcf`, `synopsys/vcf` |
| `qformal` | `questa-formal`, `qformal`, `mentor/qformal` |
| `tmax` | `tetramax`, `tmax`, `synopsys/tmax` |
| `modus` | `modus`, `cadence-modus`, `cadence/modus` |
| `tessent` | `tessent`, `siemens-tessent`, `siemens/tessent` |
| `spyglass` | `spyglass`, `synopsys-spyglass`, `synopsys/spyglass` |
| `vitis_hls` | `vitis`, `vitis-hls`, `xilinx/vitis` |
| `stratus` | `stratus`, `cadence-stratus`, `cadence/stratus` |
| `catapult` | `catapult`, `siemens-catapult`, `siemens/catapult` |
| `vivado` | `vivado`, `xilinx/vivado` |
| `quartus_sh` | `quartus`, `intel/quartus` |
| `libero` | `libero`, `microchip/libero` |
| `artisan` | `artisan`, `arm-artisan`, `arm/artisan` |
| `siliconsmart` | `siliconsmart`, `synopsys/siliconsmart` |
| `liberate` | `liberate`, `cadence-liberate`, `cadence/liberate` |
| `StarXtract` | `starrc`, `synopsys-starrc`, `synopsys/starrc` |
| `grdgenxo` | `starrc`, `synopsys-starrc`, `synopsys/starrc` |
| `quantus` | `quantus`, `cadence-quantus`, `cadence/quantus` |
| `Techgen` | `quantus`, `cadence-quantus`, `cadence/quantus` |
| `lc_shell` | `library-compiler`, `synopsys/lc`, `lc_shell` |
| `icc2_lm_shell` | `ic-compiler`, `icc2`, `synopsys/icc2`, `fusion-compiler` |
| `joules` | `joules`, `cadence-joules`, `cadence/joules` |
| `redhawk` | `redhawk`, `ansys/redhawk` |
| `totem` | `totem`, `ansys/totem` |
| `calibre` | `calibre`, `mentor/calibre`, `siemens/calibre` |
| `pvs` | `pvs`, `pegasus`, `cadence/pvs` |
| `magic` | `magic` |
| `netgen` | `netgen` |
| `voltus` | `voltus`, `cadence-voltus`, `cadence/voltus` |
| `armcc` | `armcc`, `arm-compiler`, `arm/armcc` |
| `JLinkGDBServer` | `jlink`, `segger`, `segger/jlink` |
| `t32marm` | `trace32`, `lauterbach`, `lauterbach/trace32` |
| `armds` | `armds`, `arm-ds`, `arm/armds` |
| `verilator` | `verilator` |
| `yosys` | `yosys` |
| `openroad` | `openroad` |
| `klayout` | `klayout` |
| `iverilog` | `icarus`, `iverilog` |
| `sta` | `opensta` |
| `gcc` | `gcc` |
| `llvm-config` | `llvm` |
| `xschem` | `xschem` |
| `gtkwave` | `gtkwave` |
| `uv` | `uv` |
| `python3` | `python`, `python3` |
| `slang` | `slang` |
| `surelog` | `surelog` |
| `sv2v` | `sv2v` |
| `sby` | `symbiyosys`, `sby`, `yosyshq/sby` |
| `bambu-hls` | `bambu`, `bambu-hls`, `panda-bambu` |
| `nextpnr` | `nextpnr` |
| `openFPGALoader` | `openfpgaloader` |
| `openocd` | `openocd` |

#### Rules
1. Classify the module system using the detection rules above
2. Obtain a listing using the invocation ladder above; record `module_invocation` and
   `module_listing`, and on exhaustion `module_listing_error`
3. If `module_listing` is `"UNAVAILABLE"`: emit the matching WARN from the taxonomy above —
   escalating first where a critical-path tool is `MISSING` — write `module-status.json` with
   `tools_via_modules: []`, and advance. Skip rules 4-9: no tool can be matched against a listing
   that was never obtained, and an unmatched tool is not evidence that no module provides it
4. For each entry in the listing, test against the mapping table (case-insensitive)
5. For each matched tool, collect all available version strings per the entry-format rules above
6. Write `module-status.json` before advancing
7. For each tool marked `FOUND` in `tool-status.json` that also has a module available: change status to `FOUND_PREFER_MODULE`, add `module_names` and `versions_available` fields, include in `load-modules.sh` — module takes precedence over PATH version
8. For each tool marked `MISSING` in `tool-status.json` that has modules available: change status to `MISSING_LOAD_MODULE`, add `module_names` and `versions_available` fields
9. Generate `load-modules.sh` for all `FOUND_PREFER_MODULE` and `MISSING_LOAD_MODULE` tools; choose each tool's version per **Module version selection** above; comment out alternative versions inline, and state the basis in the selected line's trailing comment
10. Never auto-run `load-modules.sh` — print: "Review and source `load-modules.sh` to load EDA modules, then re-run the flow"

#### Extended `tool-status.json` schema
Fields added by this stage to each entry in the `tools` array (backward-compatible additions):
```json
{
  "tool": "",
  "command": "",
  "status": "FOUND | FOUND_PREFER_MODULE | MISSING | MISSING_LOAD_MODULE | PROPRIETARY_ONLY",
  "version": "",
  "path": "",
  "role": null,
  "dialect": null,
  "module_names": [],
  "versions_available": []
}
```

Note: The top-level `python_env` object is **preserved unchanged** during this stage — only entries in the `tools` array are modified. The `python3` tool entry is treated like any other: if `python_env.type == "module"`, its `tools` array status is upgraded from `FOUND` to `FOUND_PREFER_MODULE` and it is included in `load-modules.sh`. The
`version`, `role` and `dialect` fields written by `tool_discovery` are also preserved
unchanged — this stage adds module fields and may change `status`, nothing else.

### QoR Metrics to Evaluate
- `module_system_detected`: bool — true when `module_system` is not `"none"`; a custom wrapper counts
- `module_listing_ok`: bool — true when `module_listing` is `"LISTED"`. `tools_found_via_modules: 0` is only meaningful when this is true; where it is false the count says nothing about what the host offers
- `tools_found_via_modules`: count of tools with status `MISSING_LOAD_MODULE` or `FOUND_PREFER_MODULE`

### Stage Output Summary
Print a human-readable table before advancing:
```text
Module system     : custom - $MODULESHOME=<site path>, no modulecmd in PATH, no init/bash
Module listing    : LISTED via `. "$MODULESHOME/module.sh"; module avail` (3813 entries, 160s)
Tools in PATH     : 12
Tools via modules : 5
  vcs        — selected synopsys/vcs/2021.01 (highest_release, 2 candidates); also 2020.03
  xrun       — selected cadence/xcelium/20.09 (site_default, 1 candidate)
  dc_shell   — selected synopsys/dc/2022.03 (site_default, 3 candidates); also 2021.06, 2020.09
  innovus    — selected cadence/innovus/21.1 (highest_release, 2 candidates); also 20.12
  pt_shell   — selected synopsys/primetime/2022.06 (site_default, 2 candidates); also 2021.06
```

Always print the basis and the candidate count. A `site_default` that is several versions behind the
newest available is normal and intended; `highest_prerelease` is not, and is the one to notice.

Where the invocation ladder was exhausted, the second line reads
`Module listing    : UNAVAILABLE (<module_listing_error>)` and the `Tools via modules` count is
printed as `not surveyed` — never as `0`, which reads as a surveyed host that offers nothing.

### Output Required
- `module-status.json` — module system details and per-tool module listings
- Updated `tool-status.json` — statuses and module fields added for matched tools
- `load-modules.sh` — generated when any tool has status `FOUND_PREFER_MODULE` or `MISSING_LOAD_MODULE`; omitted when **no tool qualifies**, which includes but is not limited to `module_system: "none"`. Never infer the omission from `module_system` alone: a detected system whose `module_listing` is `"UNAVAILABLE"` also yields no qualifying tools, and that is the WARN case above, not a clean skip

`module-status.json` schema:
```json
{
  "module_system": "tclmod | custom | none",
  "module_system_detail": "<evidence: $MODULESHOME value, whether modulecmd was in PATH, what was found under $MODULESHOME>",
  "module_system_version": "",
  "module_listing": "LISTED | UNAVAILABLE",
  "module_invocation": "<the ladder rung that produced the listing, verbatim, or null>",
  "module_listing_error": null,
  "tools_via_modules": [
    {
      "tool": "<command>",
      "module_names": ["synopsys/vcs/2020.03", "synopsys/vcs/2021.01"],
      "versions_available": ["2020.03", "2021.01"],
      "selected": "synopsys/vcs/2021.01",
      "selected_basis": "site_default | highest_release | highest_prerelease",
      "candidates": 2
    }
  ]
}
```

`module_system` says what is installed; `module_listing` says whether `tools_via_modules` can be
trusted. The two are independent: a `tclmod` host can be `UNAVAILABLE`, and a `custom` host can
be `LISTED`. `module_system: "none"` always pairs with `module_listing: "UNAVAILABLE"` and
`module_listing_error: "no module system present"`, so one field answers trustworthiness in every
case.

`load-modules.sh` format:
```bash
#!/usr/bin/env bash
# Generated by module_discovery — source this file to load EDA tool modules
# Usage: source load-modules.sh

module load synopsys/vcs/2021.01       # selected: highest_release; alternatives: 2020.03
module load cadence/xcelium/20.09
# module load cadence/innovus/21.1     # uncomment if needed
```

---

## Stage: tool_installation

### Domain Rules
1. **Never auto-run installs** — only generate per-tool install scripts
2. If `python3` is missing: FAIL immediately and escalate — required for all wrapper scripts
3. Generate one `install-<toolname>.sh` for every tool with status `MISSING`; skip tools with status `FOUND`, `FOUND_PREFER_MODULE`, `MISSING_LOAD_MODULE`, or `PROPRIETARY_ONLY`
4. Each script follows the Per-Tool Script Structure below
5. Use the Package Name Mapping Table to emit correct install commands for the detected OS/PM
6. **Python package install scripts** (`openlane`, `cocotb`, `uv`): read `python_env.exec` from `tool-status.json` and substitute it for `<PYTHON_EXEC>` (and `python_env.bin_dir` for `<PYTHON_BIN_DIR>`). At the top of each Python package install script, emit:
    ```bash
    PYTHON_EXEC="<value of python_env.exec>"
    # Verify this is the intended interpreter before running
    ```
    Use `"$PYTHON_EXEC" -m pip install <package>` as the install command. Never use bare `pip install` when `python_env.type` is `"custom"`, `"module"` or `"venv"`, and never `pip install --user` or `sudo pip`.
    Where `python_env.venv_planned` is `true`, generate `install-missing-tools/install-python-venv.sh`
    instead of installing into the base interpreter: it runs `"<python_env.exec>" -m venv <project>/.venv`
    (or `uv venv --python "<python_env.exec>" <project>/.venv`), appends `.venv/` to the project's
    `.gitignore` if absent, installs the Python packages with `<project>/.venv/bin/python -m pip install`,
    and ends by printing the new interpreter path, which `tool_discovery` then selects as
    `python_env.type = "venv"` on the re-run. Like every install script it is generated, never run.
7. Proprietary tools: no script generated — record a note in the sign-off summary only
8. Modulefile format: always TCL classic (no file extension); always generate modulefiles
   unconditionally — a modulefile that may need adapting is more useful than none. Which case
   the user is in decides the WARN, one message per `module_system` value:
   - `tclmod`: no WARN — Environment Modules reads TCL classic
   - `module_system == "none"` or `module_system == "custom"` — see the WARN text under the
     Per-Tool Script Structure below. Both still get the modulefile
9. Each script ends with registration guidance, conditioned on `module_system`:
   - `tclmod`: register `$EDA_MODULEFILES_ROOT` in `$MODULEPATH` if not already present
   - `custom`: say that a site wrapper registers modulefiles its own way — it may not read
     `$MODULEPATH` at all — so the mechanism must be taken from the site's own documentation.
     Do not emit the `$MODULEPATH` line as the instruction
   - `none`: say there is no module system to register with yet; the `$MODULEPATH` line
     applies once Environment Modules is installed
10. Write all `install-<toolname>.sh` scripts to the `install-missing-tools/` directory; create the directory if it does not exist; do **not** create the directory or any scripts if no tools are `MISSING` and no venv is planned
11. **Pick the cocotb version from what runs the tests, then check it against the testbench.**
    Read the CI workflow that actually runs the regression (`.github/workflows/*.yml`,
    `.gitlab-ci.yml`, `Jenkinsfile`) and take the cocotb constraint from its install line. A lock
    or requirements file (`uv.lock`, `poetry.lock`, `requirements*.txt`) that disagrees with that
    line is reported as a WARN naming both, never silently preferred: measured on the target
    project, `uv.lock` pinned cocotb 2.0.1 while CI installed `cocotb>=1.8.0,<2.0`, and the
    testbench used the 1.x API. Then grep the testbench for API generation before writing the
    pin: `units=` (Timer/Clock), `cocotb.fork`, `TestFactory`, `cocotb.result.TestFailure` are 1.x
    idioms removed or deprecated in 2.x; `unit=` and `COCOTB_TEST_MODULES` are 2.x. A testbench
    whose idioms contradict the chosen version is an `input_setup` WARN with both the version and
    the matching lines, not something to resolve by editing the testbench. The chosen version
    sets the Python floor in `tool_discovery` rule 2 Step B g
12. **Environment scripts must work from csh/tcsh too.** A venv's `activate.csh` aborts in a
    non-interactive csh with `prompt: Undefined variable` (measured on the target host), because
    it reads `$prompt`, which only an interactive csh defines. Any generated script or makefile
    recipe that sources it must first run `if (! $?prompt) set prompt=""`; prefer not activating
    at all and invoking `<project>/.venv/bin/python` (and `<project>/.venv/bin/cocotb-config`) by
    absolute path, which needs no shell-specific activation. The same scripts export a UTF-8
    locale (`LANG`/`LC_ALL` = `C.UTF-8`, or `en_US.UTF-8` where `locale -a` lacks it): cocotb's
    logging raises `UnicodeEncodeError` on a non-ASCII test docstring under the `C`/POSIX locale
    (observed)

### QoR Metrics to Evaluate
- `install_scripts_generated`: count of `install-<toolname>.sh` scripts written to
  `install-missing-tools/` — one per `MISSING` tool, plus one `install-python-venv.sh` when
  `python_env.venv_planned` is `true`; so it equals `tools_missing` (+1 for a planned venv), and
  is `0` when nothing is missing and no venv is planned

### Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| `python3` not found | Escalate immediately — all wrapper scripts depend on it |
| `openroad` (OpenROAD): build required | Refer to https://github.com/The-OpenROAD-Project/OpenROAD |
| `bambu-hls` (Bambu HLS): Linux only | Wrap with `status: WARN` on macOS/Windows |

### Install Directory Layout

```text
$EDA_TOOLS_ROOT/                         (default: /tools)
  <toolname>/<version>/                  e.g. /tools/verilator/5.028/
    bin/
    lib/
    share/

$EDA_MODULEFILES_ROOT/                   (default: /tools/toolmgr/env/modulefiles)
  <toolname>/<version>                   e.g. /tools/toolmgr/env/modulefiles/verilator/5.028
```

Both roots are read from env vars at script runtime with the defaults above.

### Per-Tool Script Structure

Each `install-<toolname>.sh` — file: `$EDA_MODULEFILES_ROOT/<toolname>/<version>` (TCL, no extension):

```bash
#!/usr/bin/env bash
# install-<toolname>.sh — generated by infrastructure-orchestrator
# Installs <Tool Full Name> to $EDA_TOOLS_ROOT/<toolname>/<version>
# and generates a TCL modulefile at $EDA_MODULEFILES_ROOT/<toolname>/<version>
set -euo pipefail

TOOL_NAME="<toolname>"
TOOL_VERSION="<detected-or-latest>"
EDA_TOOLS_ROOT="${EDA_TOOLS_ROOT:-/tools}"
EDA_MODULEFILES_ROOT="${EDA_MODULEFILES_ROOT:-/tools/toolmgr/env/modulefiles}"
INSTALL_DIR="${EDA_TOOLS_ROOT}/${TOOL_NAME}/${TOOL_VERSION}"

# --- Install ---
# Build-from-source: pass --prefix="${INSTALL_DIR}" to configure/cmake
# Package manager: use apt-get/brew/pacman (see mapping table below)

# --- Generate TCL modulefile ---
MODFILE_DIR="${EDA_MODULEFILES_ROOT}/${TOOL_NAME}"
mkdir -p "${MODFILE_DIR}"

cat > "${MODFILE_DIR}/${TOOL_VERSION}" <<EOF
#%Module1.0
proc ModulesHelp { } {
    puts stderr "<Tool Full Name> ${TOOL_VERSION}"
}
module-whatis "<Tool Full Name> ${TOOL_VERSION} — <one-line description>"

set prefix ${INSTALL_DIR}
prepend-path PATH            \$prefix/bin
prepend-path LD_LIBRARY_PATH \$prefix/lib
prepend-path MANPATH         \$prefix/share/man
# add PYTHONPATH, PKG_CONFIG_PATH, or tool-specific setenv as needed
EOF

echo "Modulefile written: ${MODFILE_DIR}/${TOOL_VERSION}"

# --- Register modulefiles root (if not already set) ---
# tclmod only — see rule 9 for custom and none:
# export MODULEPATH=${EDA_MODULEFILES_ROOT}:${MODULEPATH}
# Add the above line to ~/.bashrc or /etc/profile.d/eda-modules.sh
```

Still generate the modulefile block in every case, and emit a WARN in the stage output when:
- `module_system == "none"`: `"no module system detected — automatic module loading is
  unavailable; the generated modulefile is usable once Environment Modules is installed"`
- `module_system == "custom"`: `"generated modulefiles are TCL classic; the detected module
  system is a site wrapper, not confirmed Environment Modules, and may not read them — see
  module_system_detail in module-status.json for what module_discovery found, and adapt the
  modulefile to the site's format if module load fails"`

**Modulefile content rules:**
- Minimum env vars in every modulefile: `PATH`, `LD_LIBRARY_PATH`
- Add where applicable: `MANPATH`, `PKG_CONFIG_PATH`, `PYTHONPATH`
- Tool-specific root vars (set these when present). Rows are keyed by the command — the
  `tool` value in `tool-status.json` — never the product name, which is in parentheses for the
  reader. For a Python package that value is the package name, so the cocotb row matches
  `cocotb`, not its detection probe `cocotb-config`:
  - `verilator` (Verilator) → `VERILATOR_ROOT`
  - `yosys` (Yosys) → `YOSYS_DATDIR`
  - `llvm-config` (LLVM) → `LLVM_DIR`
  - `cocotb` (cocotb, Python package) → `COCOTB_SHARE_DIR`

### Package Name Mapping Table

| Tool command | apt package(s) | brew formula | pacman pkg | fallback / notes |
|---|---|---|---|---|
| `verilator` | `verilator` | `verilator` | `verilator` | — |
| `slang` | build-from-source | — | — | https://github.com/MikePopoloski/slang |
| `surelog` | build-from-source | — | — | https://github.com/chipsalliance/Surelog |
| `sv2v` | build-from-source | — | — | https://github.com/zachjs/sv2v |
| `iverilog` | `iverilog` | `icarus-verilog` | `iverilog` | — |
| `yosys` | `yosys` | `yosys` | `yosys` | — |
| `abc` | build-from-source | `berkeley-abc` | — | https://github.com/berkeley-abc/abc |
| `openroad` | build-from-source | — | — | https://github.com/The-OpenROAD-Project/OpenROAD |
| `openlane` | `<PYTHON_EXEC> -m pip install openlane` | `<PYTHON_EXEC> -m pip install openlane` | `<PYTHON_EXEC> -m pip install openlane` | Python package; substitute `<PYTHON_EXEC>` with `python_env.exec` from `tool-status.json` |
| `klayout` | `klayout` | `klayout` | `klayout` (AUR) | — |
| `sta` | build-from-source | — | — | https://github.com/The-OpenROAD-Project/OpenSTA |
| `sby` | `symbiyosys` | — | — | https://github.com/YosysHQ/sby |
| `gem5` | build-from-source | — | — | https://github.com/gem5/gem5 |
| `bambu-hls` | vendor download (Linux only) | — | — | https://github.com/ferrandi/PandA-bambu; WARN on macOS/Windows |
| `nextpnr` | `nextpnr-ice40 nextpnr-ecp5` | `nextpnr` | `nextpnr` | — |
| `openFPGALoader` | `openfpgaloader` | — | — | https://github.com/trabucayre/openFPGALoader |
| `cocotb` | `<PYTHON_EXEC> -m pip install cocotb` | `<PYTHON_EXEC> -m pip install cocotb` | `<PYTHON_EXEC> -m pip install cocotb` | Python package; use `<PYTHON_BIN_DIR>/cocotb-config` or `cocotb-config` to detect |
| `llvm-config` | `llvm-dev` | `llvm` | `llvm` | — |
| `gcc` | `build-essential` | `gcc` | `gcc` | — |
| `openocd` | `openocd` | `open-ocd` | `openocd` | — |
| `xschem` | `xschem` | build-from-source | — | https://github.com/StefanSchippers/xschem |
| `gtkwave` | `gtkwave` | `gtkwave` | `gtkwave` | — |
| `uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` (standalone) or `<PYTHON_EXEC> -m pip install uv` | `uv` (brew) or `<PYTHON_EXEC> -m pip install uv` | `<PYTHON_EXEC> -m pip install uv` | Prefer standalone astral.sh installer; pip fallback when custom/module Python is active |

### Output Required
- One `install-<toolname>.sh` per MISSING tool written to `install-missing-tools/` (no single combined script)

---

## Stage: wrapper_deployment

### Domain Rules
1. Deploy all 25 wrapper scripts in the resolved tools directory (`plugins/infrastructure/tools/`
   in a checkout; otherwise the plugin cache copy, then the installer's runtime tree — the
   agent's "Wrapper and MCP Location" lookup). Outside a checkout, deploy in place there; never
   copy wrappers into the user's design project
2. Run `chmod +x` on every wrapper; if permission denied: FAIL and escalate with
   `sudo chmod +x` instructions
3. Every wrapper must emit JSON conforming to the schema below regardless of exit code
4. Test each wrapper with `--version` or `--help` after deploy; tolerate MISSING tools
   (wrappers must handle tool-not-found gracefully with `status: "FAIL"`). A `--version`
   run prints no design result, so it returns `status: "WARN"` with `verified: false` —
   that is the expected outcome and confirms the wrapper runs and emits valid JSON.
   `wrap-verilator-sim.sh` takes a simulation binary, not tool arguments, so it answers
   `--version` / `--help` itself with the same `WARN`. `wrap-cocotb-results.sh` runs no tool and
   takes `results.xml` paths, so it answers `--version` / `--help` itself the same way. The 11
   PD/signoff wrappers (`wrap-dc.sh` … `wrap-netgen.sh`) also answer a lone `--version` /
   `--help` themselves once the tool is found, without starting it: a vendor shell checks out a
   licence and took about 2 minutes to answer `-version` (`innovus`, `pt_shell`). A `FAIL`
   from this test therefore always means a missing tool or a broken wrapper, never a
   mis-invocation. `wrap-imc.sh` FAILs with `tool not found: imc` on a host where Xcelium is
   installed without IMC — measured on the reference host, whose Xcelium 24.03 tree carries
   only `tools/bin/launch_rmi_imc.sh` and no `imc` binary; that is a missing tool, record it as
   such
7. Resolve every tool from a non-interactive `bash` (`command -v <tool>`, or the vendor
   `$<VENDOR>_HOME/.../bin/<tool>` path), never from the user's interactive shell. A user alias
   such as `alias vcs 'vcs -full64'` exists only in the interactive shell, so a command line
   that worked by hand can fail in a wrapper or a makefile, and the reverse. Wrappers are bash
   scripts and never see aliases; write the flag the alias added (`-full64`) explicitly into
   the command line instead
5. Never suppress the tool's original exit code
6. Never report `PASS` without a result: a wrapper that finds nothing it recognises in the
   tool's output reports `WARN` with `verified: false`, even when the tool exited 0

### Wrapper JSON Output Schema
Every wrapper script must print exactly this JSON structure to stdout:
```json
{
  "tool": "<tool-name>",
  "exit_code": 0,
  "status": "PASS|FAIL|WARN",
  "verified": true,
  "summary": {},
  "errors": [],
  "warnings": [],
  "raw_log": "/tmp/<tool>-XXXXXX.log"
}
```

Fields:
- `status`, evaluated in this order:
  1. `FAIL` if exit_code != 0, the output contains an error, a tool-specific fail marker is
     present, or the tool was not found
  2. `WARN` if exit_code == 0 but the wrapper found no result it recognises in the output
     (`verified: false`); the first entry in `warnings` says so
  3. `WARN` if a result was found and the output contains warnings
  4. `PASS` if a result was found and there are no warnings
- `verified`: `true` when `status` rests on something the wrapper observed — a result parsed
  from the output, or a failure. `false` when the tool exited 0 without a recognisable result,
  or did not run. **A result with `verified: false` is not a pass**: read `raw_log`, or the
  tool's own report file, before assigning a stage status
- `summary`: tool-specific metrics (cells, timing, coverage, etc.). A metric the wrapper could
  not find is omitted or `null`, never `0`
- `raw_log`: absolute path to temp file containing full unfiltered output

The MCP adapter (`mcp-adapter.py`) returns `status: "FAIL"` with `verified: false` when a
wrapper prints nothing, prints something that is not JSON, or prints JSON without a valid
`status`: the wrapper contract is to emit this JSON on every run, so anything else means the
wrapper itself produced no result.

### QoR Metrics to Evaluate
- `wrappers_deployed`: count of wrapper scripts with executable bit set (target: 25)

### Output Required
- 25 executable wrapper scripts in `plugins/infrastructure/tools/`

---

## Stage: mcp_configuration

### Domain Rules
1. Emit MCP config snippets for the 10 tool servers (8 batch + 2 session). Also resolve the
   path in `mcp-memory.json`, the optional `chip-design-memory` server that provides the
   `query_experiences` tool the orchestrators' "semantic experience lookup" uses. It is not a
   tool server and is not counted, so `plugins/infrastructure/mcp/` holds 11 files.
2. All batch configs use `"command": "python3"` with `mcp-adapter.py` — never point
   directly to the wrapper script as the command; wrapper scripts are not MCP servers
3. Session configs use `mcp-session-adapter.py` with `--tool openroad` or `--tool opensta`.
   `mcp-memory.json` runs `mcp-memory.py` directly, with no `--wrapper` or `--tool`
4. Resolve the absolute adapter, wrapper and `mcp-memory.py` paths at runtime using `realpath`
   or `pwd` — never leave the placeholder `/absolute/path/to/` in the emitted snippets. The
   installers fill it in only in their runtime-tree copy
   (`<data>/chip-design-agents/digital/runtime/plugins/infrastructure/mcp/`, pointing at that
   tree); the checkout's files keep the placeholder
5. Print each snippet with explicit instruction: "Register this server with Claude Code: merge
   the `mcpServers` block into the project's `.mcp.json`, or run
   `claude mcp add-json <name> '<server object>'`". Claude Code reads MCP servers from
   `.mcp.json` (project scope) or the entries `claude mcp add` writes — never from
   `.claude/settings.json`, so a server pasted there never starts
6. Write the snippet files to `plugins/infrastructure/mcp/` in a checkout; outside one, print
   them only
7. Do not modify `.mcp.json` or run `claude mcp add` automatically — the user registers servers

### MCP Config Templates
The `command` is always `python3`, and the first argument is the MCP server script — never a
`wrap-*.sh` (rule 2). The files in `plugins/infrastructure/mcp/` are the reference for each
tool's `--description` and `env`; edit their paths, not their shape.

Batch (Tier 1) — `mcp-adapter.py` runs the wrapper named by `--wrapper`:
```json
{
  "mcpServers": {
    "<tool>": {
      "type": "stdio",
      "command": "python3",
      "args": [
        "/absolute/path/to/plugins/infrastructure/tools/mcp-adapter.py",
        "--wrapper", "/absolute/path/to/plugins/infrastructure/tools/wrap-<tool>.sh",
        "--tool", "<tool>",
        "--description", "<what the tool returns>"
      ],
      "env": {
        "TOOL_TIMEOUT_S": "300"
      }
    }
  }
}
```

Session (Tier 2) — `mcp-session-adapter.py` keeps the tool process alive:
```json
{
  "mcpServers": {
    "openroad-session": {
      "type": "stdio",
      "command": "python3",
      "args": [
        "/absolute/path/to/plugins/infrastructure/tools/mcp-session-adapter.py",
        "--tool", "openroad"
      ],
      "env": {
        "SESSION_TIMEOUT_S": "120"
      }
    }
  }
}
```

Memory (optional) — `mcp-memory.py` is the server itself:
```json
{
  "mcpServers": {
    "chip-design-memory": {
      "type": "stdio",
      "command": "python3",
      "args": [
        "/absolute/path/to/plugins/infrastructure/tools/mcp-memory.py"
      ],
      "env": {}
    }
  }
}
```

### QoR Metrics to Evaluate
- `mcp_servers_configured`: count of tool-server snippet files written (target: 10;
  `mcp-memory.json` is optional and not counted)

### Output Required
Batch MCP configs (Tier 1):
- `plugins/infrastructure/mcp/mcp-yosys.json`
- `plugins/infrastructure/mcp/mcp-openroad.json`
- `plugins/infrastructure/mcp/mcp-opensta.json`
- `plugins/infrastructure/mcp/mcp-klayout.json`
- `plugins/infrastructure/mcp/mcp-verilator.json`
- `plugins/infrastructure/mcp/mcp-bambu.json`
- `plugins/infrastructure/mcp/mcp-gem5.json`
- `plugins/infrastructure/mcp/mcp-symbiflow.json`

Session MCP configs (Tier 2):
- `plugins/infrastructure/mcp/mcp-openroad-session.json`
- `plugins/infrastructure/mcp/mcp-opensta-session.json`

Optional memory server config (not a tool server, not counted):
- `plugins/infrastructure/mcp/mcp-memory.json`

Adapter scripts (required — MCP servers will not start without these):
- `plugins/infrastructure/tools/mcp-adapter.py`
- `plugins/infrastructure/tools/mcp-session-adapter.py`

Printed MCP config snippets for each tool with resolved absolute paths

---

## Stage: environment_validation

### Domain Rules

**Critical-path tools** are the `tool-status.json` entries whose `tool` is `yosys`, `verilator`,
`openroad` or `sta` — Yosys, Verilator, OpenROAD and OpenSTA. Every rule below that tests them
matches **on that key, never on the product name**: OpenSTA's command is `sta`, so a rule looking
for `"OpenSTA"` matches no entry and cannot conclude the tool is missing. On a FAIL gate that is a
silent pass.

1. **Python environment check** — before any other check: read `python_env` from `tool-status.json`:
   - If `python_env.type == "module"`: run `which python3` to verify the module is still loaded. If it fails, FAIL immediately with: `"Python environment not active — source load-modules.sh (module: <python_env.module_name>) and re-run environment_validation."`
   - If `python_env.type == "custom"` or `"system"`: run `which python3` and verify the path matches `python_env.exec`; emit WARN if it differs.
   - If `python_env.type == "venv"`: verify `python_env.exec` exists and runs, and that it is the
     interpreter the regression's makefile or script will invoke (cocotb resolves Python from the
     environment that runs `make`); a `python3` on PATH that is not the venv's is a WARN naming
     both paths. FAIL if `python_env.exec` no longer exists.
2. Re-run tool presence checks using **exactly** the detection `tool_discovery` rules 2–3 perform —
   including their PATH fallbacks, and including their `python_env.type` branches. A stage that
   detects the same tool by a different method will disagree with `tool_discovery` on real installs,
   and the disagreement is silent:
   - `openlane`: `"$PYTHON_EXEC" -m pip show openlane` — unchanged, rule 3 has no fallback for it
   - `cocotb`, `uv`: where `python_env.type` is `custom`, `module` or `venv`, try
     `"$PYTHON_BIN_DIR/<tool>"` first and **fall back to the PATH command**; where it is `system`,
     use the PATH command only — rule 3 never builds a `$PYTHON_BIN_DIR` probe in that case, so
     neither may this rule.

   Record for each package which path resolved it, as `resolved_via` in `tool-manifest.json`. Where
   a package resolved **via the PATH fallback** while `python_env.type` is `custom`, `module` or `venv`,
   emit a WARN — the tool exists, so this is never an absence:
   - description: `"<tool> resolved on PATH at <path>, outside the active Python environment's bin dir (<python_env.bin_dir>) — it may target a different interpreter than <python_env.exec>"`
   - fix: `"confirm <tool> operates on the intended interpreter, or reinstall it into the active environment with \"$PYTHON_EXEC\" -m pip install <tool>"`

   This is the hazard the probe is for, and it is common: `tool_installation` prefers the standalone
   astral.sh installer for `uv`, which installs into its own prefix rather than `$PYTHON_BIN_DIR`.
   Measured on the reference host, `uv` resolves from a shared `bin` directory unrelated to the
   active interpreter's prefix, which is exactly this case.
   Never emit it for `python_env.type == "system"`, where PATH *is* the active environment.

   Compare results against `tool-status.json` — written by `tool_discovery`, updated in place by
   `module_discovery`, and the only tool record that exists when this rule runs. Never compare
   against `tool-manifest.json`: that is this stage's own output, so on any run there is nothing to
   compare against. This stage reads `tool-status.json` and does not write it; a disagreement is a
   WARN, never a status downgrade.
3. Verify all 25 wrapper scripts exist and have executable bit set
4. Verify MCP snippet files are present in `plugins/infrastructure/mcp/` (all 10 tool-server snippets; `mcp-memory.json` is optional and its absence is not a FAIL) and that `mcp-adapter.py` + `mcp-session-adapter.py` are present in `plugins/infrastructure/tools/`
5. FAIL if any critical-path tool (`yosys`, `verilator`, `openroad`, `sta`) is still `MISSING`.
   Escalate — do not loop back to `tool_installation`: that stage only *generates*
   `install-<toolname>.sh` and never executes it (`tool_installation` rule 1), so no retry can
   change a tool's status. Report the missing commands and tell the user to review and run the
   generated scripts in `install-missing-tools/`, then re-run `environment_validation`.
6. For each tool with status `MISSING_LOAD_MODULE` in `tool-status.json`: emit a WARN issue with description `"<tool> not in PATH — available via module"` and fix `"source load-modules.sh, then re-run environment_validation"`
7. **Dialect-conflict check** — group by `role` every tool whose status is `FOUND`,
   `FOUND_PREFER_MODULE`, `PROPRIETARY_ONLY` or `MISSING_LOAD_MODULE`, ignoring entries whose
   `role` is `null`. A `MISSING_LOAD_MODULE` tool counts: it is one the user will load and
   build a command line for, which is exactly what this check warns about. Only `MISSING`
   is excluded. Emit **one** WARN issue per `role` that holds two or more distinct `dialect`
   values **and** at least one `PROPRIETARY_ONLY` tool.
   One WARN per role, never one per pair: a role with five members yields ten pairs saying
   the same thing, and that volume is what makes a warning ignorable.
   - description: `"role <role> is held by tools of differing dialects: <tool_a> (<dialect_a>), <tool_b> (<dialect_b>), … — command lines are not portable between them"`
   - fix: `"pick one dialect per role for this flow and build command lines from that vendor's option set; do not reuse a command line across dialects"`

   List every member tool in the one description, so the reader sees the whole conflicting
   set. Report the number of such **roles** — not pairs, not tools — as `dialect_conflicts`.
   This is WARN only: it never FAILs the stage and never blocks `environment.signoff`.
   Coexistence is normal — what is not normal is assuming substitutability. Requiring at
   least one proprietary tool in the group keeps the WARN rare enough to be read; two
   open-source simulators are on nearly every host.
8. If any critical-path tool (`yosys`, `verilator`, `openroad`, `sta`) has status `MISSING_LOAD_MODULE`: emit WARN and set `suggested_next_step: "escalate"` with message `"Critical tool <tool> requires module load before downstream flows can run. Source load-modules.sh and re-run environment_validation."`
9. **Simulator compile-and-run smoke test (opt-in)** — gated by `design_state.pipeline_config.simulator_smoke_test`
   (boolean; absent or `false` is the default). Compiling consumes a license seat that
   `tool_discovery`/`tool_installation` never touch, so this never runs unless explicitly enabled.
   - **Disabled (default):** emit WARN — description `"simulator invocation not verified"`, fix
     `"set design_state.pipeline_config.simulator_smoke_test = true to compile-check detected
     simulators"`. Never FAIL for this.
   - **Enabled:** for every `tool-status.json` entry whose `role` is `rtl_simulator` and status is
     `FOUND` or `FOUND_PREFER_MODULE`, compile the one-line smoke module below through that tool's
     wrapper and run it — `wrap-vcs-compile.sh` for `vcs`, `wrap-xrun-compile.sh` for `xrun`,
     `wrap-verilator-lint.sh` for `verilator` (lint only: Verilator needs no license, so it is
     not run). `vsim` and
     `iverilog` have no wrapper: record `UNVERIFIED` with no command, same as an unprobed
     proprietary tool. Read the wrapper's own `status`, never the exit code alone — the reason
     this check exists at all: `innovus -version`, `vsim -version` and `voltus -version` all exit
     0 on this host while reporting an expired license, a missing shared library, or a platform
     install error.
     - `status: "FAIL"`, or the run step exits non-zero or never prints `SMOKE PASSED` → FAIL this
       stage: the tool cannot compile or run a trivial module.
     - `status: "WARN"`, `verified: false`, with a license-queue or timeout signal in `warnings`
       → WARN, not FAIL, so a license-starved site can still sign off.
     - `status: "PASS"`, or `"WARN"` with `verified: true` → smoke test passed.
   - **Compile and run, under a timeout.** A version probe (`vcs -ID`, `xrun -version`) checks
     out no license, and a compile alone checks out only the compile license: VCS checks out a
     separate runtime feature when `simv` starts. So the smoke module prints a marker —
     `module adice_smoke_test; initial begin $display("SMOKE PASSED"); $finish; end endmodule` —
     and the probe runs it: for `vcs`, compile through `wrap-vcs-compile.sh`, then run `./simv`
     and require `SMOKE PASSED` in its output; for `xrun`, one `wrap-xrun-compile.sh` invocation
     compiles, elaborates and simulates, so require `SMOKE PASSED` in its `raw_log`. Run every
     step under `timeout 300` in a non-interactive `bash`. **A license queue hangs rather than
     fails**: Xcelium launched by cocotb passes `-licqueue`, so with no free seat the job waits
     indefinitely — measured on the target host. A `timeout` expiry is recorded as the
     license-queue/timeout WARN above, never left running
   Record each probed simulator as `{tool, status, verified, ran}` under
   `simulator_smoke_test.results` in `tool-manifest.json`; `ran` is `true` only where the run
   step printed `SMOKE PASSED`.
10. **Bound regression parallelism before any regression launches** — where a simulator smoke test
    ran (rule 9), compute and record `regression_resources.max_parallel_jobs` as
    `min(cores, floor(free_RAM_GB / per_job_peak_GB), license_seats)`, recording each term:
    `cores` from `nproc`; `free_RAM_GB` from `MemAvailable` in `/proc/meminfo`; `per_job_peak_GB`
    from the peak RSS of the smoke run (`/usr/bin/time -v` `Maximum resident set size`) scaled
    by the user's estimate for the real design, or the user's stated figure — never a guess
    left unrecorded; `license_seats` as free seats from `lmstat -a -c <license file>` (Synopsys
    `VCSRuntime_Net`/Cadence `Xcelium_Single_Core` feature lines: issued minus in use) or the
    user's stated number. A term that cannot be measured is recorded `null` with the reason, and
    the bound then uses only the measured terms plus a WARN. Domain orchestrators read this value
    and never exceed it
11. **Check the build and results filesystem** — for the directory the regression will use as
    `SIM_BUILD` (and the coverage database directory), record the filesystem and its free space
    (`df -P <dir>`) as `regression_resources.sim_build_dir` / `sim_build_free_GB`. WARN when free
    space is below `max_parallel_jobs × per-job build size` measured from the smoke run's build
    directory (`du -s`), or below 10 GB where that is unknown, and name a filesystem with more free
    space when one is visible (a `/nobackup`- or scratch-style mount). A regression that fills its
    disk fails tests in ways that look like simulator crashes
12. **One heavy PD/STA job at a time on a small host.** Record `MemTotal` from `/proc/meminfo`
    as `regression_resources.host_ram_gb`. On a host with **≤ 16 GB**, emit a WARN that heavy
    physical-design and signoff tools (`innovus`, `icc2_shell`, `fc_shell`, `genus`,
    `dc_shell -topographical_mode`, `pt_shell` multi-scenario, `StarXtract`, `quantus`,
    `redhawk`, `calibre`, KLayout DRC, an OpenROAD/LibreLane flow) must run **one at a time**;
    domain orchestrators read `regression_resources.max_heavy_pd_jobs` (`1` there, otherwise
    `floor(free_RAM_GB / 16)` with a minimum of 1 unless the user states a measured peak RSS) and
    never launch two together. A second heavy job on such a host gets OOM-killed mid-run, and the
    killed run looks like a tool crash
13. Print final sign-off summary: tools detected, tools via modules, wrappers deployed, MCP servers configured, simulator smoke test result, parallel-job bound and its limiting term, sim_build free space, coverage-reporting gaps

### QoR Metrics to Evaluate
- `dialect_conflicts`: count of **roles** (not pairs) held by detected tools of two or more
  differing `dialect` values where at least one is `PROPRIETARY_ONLY` — computed by rule 7.
  WARN only; it never blocks sign-off
- `simulator_smoke_tests_run`: count of `rtl_simulator`-role tools actually compile-and-run
  checked by rule 9 when `pipeline_config.simulator_smoke_test` is enabled; `0` when disabled or
  none were `FOUND`. A per-tool compile or run FAIL is reported through rule 9's stage FAIL path,
  not through this count.

The rest of this stage's verdict is in `tool-manifest.json` (Output Required) rather than in
QoR counts: Python env liveness, wrapper executable bits, MCP file presence and the
critical-path check.

### Sign-off Checklist
- [ ] `tool-status.json` written with all tools surveyed (includes `python_env` object)
- [ ] `module-status.json` written (even if `module_system` is `"none"`)
- [ ] `install-<toolname>.sh` scripts generated for all MISSING tools in `install-missing-tools/` (auto-run is user's choice)
- [ ] `load-modules.sh` generated if any module-available tools found (auto-run is user's choice)
- [ ] `tool-manifest.json` written by this stage, matching the schema in Output Required
- [ ] All 25 wrappers deployed and executable
- [ ] Simulator compile-and-run smoke test run under a timeout and recorded, or explicitly WARNed as unverified (gated by `design_state.pipeline_config.simulator_smoke_test`)
- [ ] Where the smoke test ran: `regression_resources.max_parallel_jobs` recorded with each term, and sim_build free space checked
- [ ] Every coverage-reporting gap from `tool-status.json` repeated in the summary
- [ ] `mcp-adapter.py` and `mcp-session-adapter.py` present in `plugins/infrastructure/tools/`
- [ ] All 10 tool-server MCP config snippets written with resolved absolute paths and printed
- [ ] No critical-path tools with status `MISSING` or `MISSING_LOAD_MODULE`
- [ ] `role` and `dialect` recorded on every entry in `tool-status.json`, and every
      same-role/different-dialect coexistence involving a proprietary tool reported

### Output Required
- Printed environment validation report
- `tool-manifest.json` — written by this stage. There is no prior manifest to update: no earlier
  stage produces one, so this stage creates it.

`tool-manifest.json` is a **validation receipt, not a tool list.** It records what this stage
measured and *references* per-tool state rather than copying it — `tool-status.json` already carries
every per-tool field (`tool`, `command`, `status`, `version`, `path`, `role`, `dialect`,
`module_names`, `versions_available`) and `python_env`, and `module_discovery` sets the precedent
that a later stage updates that file in place rather than forking a parallel copy. A manifest that
restated those fields would be a second source of truth for the same facts.

What this stage establishes that `tool-status.json` cannot express is `python_env` **liveness** (the
recorded module may no longer be loaded, the recorded `exec` may no longer match), wrapper
executable bits, MCP artifact presence, the computed dialect-conflict set, and the sign-off verdict:

```json
{
  "run_id": "",
  "timestamp": "<ISO-8601>",
  "host": "",
  "tool_status_source": "tool-status.json",
  "python_env_live": {
    "type": "module | system | custom | venv",
    "exec_expected": "",
    "exec_actual": "",
    "matches": false
  },
  "python_packages": [
    {
      "tool": "",
      "resolved_via": "python_env_bin_dir | path | pip_show",
      "path": ""
    }
  ],
  "wrappers": { "expected": 25, "executable": 0, "missing": [] },
  "mcp": { "snippets_expected": 10, "snippets_present": 0, "adapters_present": false, "missing": [] },
  "dialect_conflicts": [
    { "role": "", "members": [ { "tool": "", "dialect": "" } ] }
  ],
  "simulator_smoke_test": { "enabled": false, "results": [] },
  "regression_resources": {
    "cores": null,
    "free_ram_gb": null,
    "per_job_peak_gb": null,
    "license_seats": null,
    "max_parallel_jobs": null,
    "limiting_term": null,
    "sim_build_dir": null,
    "sim_build_free_gb": null,
    "host_ram_gb": null,
    "max_heavy_pd_jobs": null
  },
  "critical_path": { "required": ["yosys", "verilator", "openroad", "sta"], "missing": [] },
  "signoff": false
}
```

`python_packages[].resolved_via` is the record behind rule 2's WARN: it is what makes "found, but
outside the active environment" auditable after the run instead of print-only. `dialect_conflicts`
lists the members per role, not just the count rule 7 reports, so the conflict can be read back
without re-deriving it. `regression_resources` holds rules 10–12's measurements, each term `null` with a reason where it
could not be measured. `simulator_smoke_test.results` is a list of `{tool, status, verified, ran}` —
one entry per `rtl_simulator`-role tool rule 9 probed — so a license-queue WARN is distinguishable
from a tool that was never probed because the gate was disabled.
