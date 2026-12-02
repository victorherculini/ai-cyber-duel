#!/usr/bin/env python3
"""
AI Cyber Duel v3 — Arena Cyber Tower Defense Autônoma (Red AI Multi-Família vs. Blue AI 5-Modelos)
===================================================================================================
Servidor web embutido 100% offline (stdlib `http.server` + `web_ui/`), integrando:

  - Red Team IA (`01-red-team-polymorphic/adversarial_red_ai.py`):
      Q-Learning Contextual + Thompson Sampling + Algoritmo Genético sobre
      7 famílias comportamentais (Ransomware, InfoStealer, Network Worm, C2 Bot,
      Fileless LotL, Polimórfico Clássico, BOSS APT-Ω Hidra) × 5 evasões reais
      (incluindo AST Control-Flow Flattening e Adversarial Entropy Padding).
  - Sandbox & Multi-Port Loopback Sink (`./sandbox_env/` + `127.0.0.1:59995-59999`):
      Mede 14 features 100% REAIS (entropia global/janela 256B, complexidade McCabe,
      I/O de disco, arquivos modificados/renomeados, leituras no cofre dummy,
      pings TCP loopback, portas únicas varridas e subprocessos filhos).
  - Blue Team IA (`02-blue-team-realtime-ids/blue_ensemble_ai.py`):
      Conselho de 5 Modelos (`RandomForest`, `ExtraTrees`, `GradientBoosting`,
      `MLP Neural Net`, `IsolationForest`) + Classificador Multi-Classe de Família +
      Auto-SOAR (síntese automática de Regras Sigma + Retreino Online Active Learning).
  - Mecânicas de Jogo Tower Defense (100% livres para demonstração ao vivo):
      Evolução de Torres (`LVL 1→3`), Habilidades Ativas (`Honeypot Decoy`,
      `EMP Pulse`, `Patch +25% HP`, `Active Learning Retrain`), `Auto-SOAR IA`,
      5 Ondas de Campanha + BOSS e Auto-Duelo Co-Evolutivo IA vs. IA!

Uso:
  python3 web_arena.py
  python3 web_arena.py --port 8080
  python3 web_arena.py --no-browser
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import socketserver
import subprocess
import sys
import threading
import time
import webbrowser
import zlib
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def _ensure_venv_runtime() -> None:
    """Se executado fora do .venv, reexecuta automaticamente usando o `.venv` local."""
    try:
        import psutil as _ps  # noqa: F401
        import rich as _rc  # noqa: F401
        import sklearn as _sk  # noqa: F401
        return
    except ImportError:
        pass

    root = Path(__file__).resolve().parent
    candidates = (
        root / ".venv" / "Scripts" / "python.exe",
        root / ".venv" / "bin" / "python3",
        root / ".venv" / "bin" / "python",
    )
    try:
        current = Path(sys.executable).resolve()
    except OSError:
        current = Path(sys.executable)

    for venv_py in candidates:
        if venv_py.is_file():
            try:
                if venv_py.resolve() == current:
                    continue
            except OSError:
                pass
            cmd = [str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:]]
            if sys.platform != "win32":
                os.execv(str(venv_py), cmd)
            try:
                sys.exit(subprocess.call(cmd))
            except KeyboardInterrupt:
                sys.exit(0)

    print(
        "[AI Cyber Duel] Dependências (rich/psutil/scikit-learn) não encontradas neste Python.\n"
        "Execute com o ambiente virtual:\n"
        "  Windows:    .\\.venv\\Scripts\\python.exe web_arena.py\n"
        "  Linux Mint: source .venv/bin/activate && python3 web_arena.py",
        file=sys.stderr,
    )
    sys.exit(1)


_ensure_venv_runtime()

import psutil
from rich import box
from rich.console import Console
from rich.panel import Panel

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

console = Console()

ROOT_DIR = Path(__file__).resolve().parent
RED_DIR = ROOT_DIR / "01-red-team-polymorphic"
BLUE_DIR = ROOT_DIR / "02-blue-team-realtime-ids"
WEB_UI_DIR = ROOT_DIR / "web_ui"
SANDBOX_DIR = ROOT_DIR / "sandbox_env"
WEB_EXEC_DIR = SANDBOX_DIR / "web_exec"

LOOPBACK_PORTS: tuple[int, ...] = (59995, 59996, 59997, 59998, 59999)

VALID_ABILITIES: tuple[str, ...] = ("honeypot", "emp", "patch")

STATIC_CONTENT_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}

CAMPAIGN_WAVES: dict[int, dict[str, Any]] = {
    1: {
        "wave": 1,
        "title": "ONDA 1 — BASELINE, POLIMÓRFICO & RANSOMWARE",
        "subtitle": "Original (AV bloqueia) + Legítimo + Polimórfico XOR + Ransomware Clássico (Blue v1.0 conhece!)",
        "units": [
            "original",
            "legit",
            "polymorphic_crypter__raw_direct",
            "ransomware_locker__raw_direct",
        ],
    },
    2: {
        "wave": 2,
        "title": "ONDA 2 — ZERO-DAY: SPYWARE INFOSTEALER & C2 BOTNET",
        "subtitle": "Famílias INÉDITAS para a v1.0! Veja o Blue AI detectar Zero-Day, gerar Regra Sigma e aprender ao vivo!",
        "units": [
            "infostealer_exfil__stealth_throttled_mimic",
            "c2_beacon_bot__string_reflection_lotl",
            "legit_packed",
            "infostealer_exfil__ast_cfg_flattening",
        ],
    },
    3: {
        "wave": 3,
        "title": "ONDA 3 — NETWORK WORM & AST CONTROL-FLOW FLATTENING",
        "subtitle": "Varredura multi-porta 59995..59999 + subprocesso filho + máquina de estados AST + Ransomware furtivo",
        "units": [
            "network_worm_scanner__ast_cfg_flattening",
            "ransomware_locker__stealth_throttled_mimic",
            "legit",
            "network_worm_scanner__ast_cfg_flattening",
        ],
    },
    4: {
        "wave": 4,
        "title": "ONDA 4 — ZERO-DAY FILELESS LOTL & ENTROPY PADDING",
        "subtitle": "Execução 100% em RAM sem disco + Camuflagem Estatística (H<5.0) + Instalador ZIP Legítimo (0 FP!)",
        "units": [
            "fileless_lotl_dropper__string_reflection_lotl",
            "polymorphic_crypter__entropy_mimicry_padding",
            "fileless_lotl_dropper__ast_cfg_flattening",
            "legit_packed",
        ],
    },
    5: {
        "wave": 5,
        "title": "ONDA 5 — 👑 BOSS FINAL: APT-Ω HIDRA (KILL CHAIN 3-ESTÁGIOS)",
        "subtitle": "Escolta mista + BOSS executando Fileless RAM → Vault Exfil → Port-Scan → Ransom Burst simultâneos!",
        "units": [
            "network_worm_scanner__ast_cfg_flattening",
            "fileless_lotl_dropper__string_reflection_lotl",
            "polymorphic_crypter__entropy_mimicry_padding",
            "legit_packed",
            "apt_hydra_boss__ast_cfg_flattening",
        ],
    },
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Não foi possível carregar o módulo {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _read_proc_write_bytes(proc: psutil.Process) -> int:
    try:
        if hasattr(proc, "io_counters"):
            return int(proc.io_counters().write_bytes)
    except (AttributeError, psutil.Error, OSError):
        pass
    return 0


class _ReusableTelemetryTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


class MultiPortLoopbackSink:
    """
    Sensor NDR local real escutando em `127.0.0.1:59995..59999`.
    Captura pings C2, exfiltração InfoStealer e varreduras multi-porta de Network Worm!
    """

    def __init__(self, ports: tuple[int, ...] = LOOPBACK_PORTS) -> None:
        self.ports = ports
        self._lock = threading.Lock()
        self._hits: list[tuple[int, int]] = []  # (port, bytes_len)
        self._servers: list[_ReusableTelemetryTCPServer] = []
        self.active_ports: list[int] = []

    def start(self) -> bool:
        sink = self
        for port in self.ports:
            def _make_handler(p_num: int):
                class _Handler(socketserver.BaseRequestHandler):
                    def handle(self) -> None:
                        try:
                            data = self.request.recv(4096)
                        except OSError:
                            data = b""
                        with sink._lock:
                            sink._hits.append((p_num, len(data)))
                return _Handler

            try:
                srv = _ReusableTelemetryTCPServer(("127.0.0.1", port), _make_handler(port))
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                self._servers.append(srv)
                self.active_ports.append(port)
            except OSError:
                pass
        return len(self.active_ports) > 0

    def snapshot_index(self) -> int:
        with self._lock:
            return len(self._hits)

    def delta_since(self, idx: int) -> tuple[int, int]:
        with self._lock:
            recent = self._hits[idx:]
        total_pings = len(recent)
        unique_ports = len({p for p, _ in recent})
        return total_pings, unique_ports

    def stop(self) -> None:
        for srv in self._servers:
            try:
                srv.shutdown()
                srv.server_close()
            except OSError:
                pass
        self._servers.clear()


class CyberDuelArenaEngine:
    """Motor real v3 da Arena Cyber Tower Defense (Red RL/MAB vs. Blue 5-Modelos + Auto-SOAR)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.red_ai_mod = _load_module("adversarial_red_ai_web", RED_DIR / "adversarial_red_ai.py")
        self.blue_ai_mod = _load_module("blue_ensemble_ai_web", BLUE_DIR / "blue_ensemble_ai.py")

        self.red_ai = self.red_ai_mod.AdversarialRedAI(seed=2026)
        self.blue_ai = self.blue_ai_mod.BlueEnsembleCouncil(seed=42)
        self.extract_features = self.blue_ai_mod.extract_real_features
        self.feature_columns: list[str] = list(self.blue_ai_mod.FEATURE_COLUMNS)
        self.feature_labels: dict[str, str] = dict(self.blue_ai_mod.FEATURE_LABELS)

        self.proc = psutil.Process()
        self.telemetry_sink = MultiPortLoopbackSink(ports=LOOPBACK_PORTS)
        self.telemetry_sink_active = self.telemetry_sink.start()

        self.original_source: str = self.red_ai.poly_mod.ORIGINAL_PAYLOAD_SOURCE
        self.original_sha256: str = hashlib.sha256(self.original_source.encode("utf-8")).hexdigest()
        orig_feats, _ = self.extract_features(
            self.original_source.encode("utf-8"),
            self.original_source,
            sandbox_io_kb=0.0,
            loopback_net_pings=0,
        )
        self.original_entropy: float = float(orig_feats["file_entropy"])
        self.original_ast_nodes: int = int(orig_feats["ast_nodes"])
        self.known_signatures: dict[str, str] = {
            self.original_sha256: "Sim.Edu.Original.A",
        }
        self.reset()

    def close(self) -> None:
        self.telemetry_sink.stop()
        if WEB_EXEC_DIR.exists():
            shutil.rmtree(WEB_EXEC_DIR, ignore_errors=True)

    def reset(self) -> dict[str, Any]:
        with self._lock:
            self.red_ai.reset()
            self.blue_ai.reset_learning()
            self.towers: dict[str, bool] = {
                "signature_wall": True,
                "entropy_ast_turret": True,
                "ml_council": True,
                "zeroday_sentinel": True,
            }
            self.tower_levels: dict[str, int] = {
                "signature_wall": 1,
                "entropy_ast_turret": 1,
                "ml_council": 1,
                "zeroday_sentinel": 1,
            }
            self.auto_soar_enabled: bool = True
            self.blue_ai.auto_soar_enabled = True
            self.honeypot_charges: int = 0
            self.emp_charges: int = 0
            self.ai_shield_enabled: bool = True
            self.packet_seq: int = 0
            self.events: list[dict[str, Any]] = []
            self.quarantine: list[dict[str, Any]] = []
            self.arms_race_history: list[dict[str, Any]] = []
            self.selected_packet: dict[str, Any] | None = None
            self.latencies: list[float] = []
            self.stats: dict[str, Any] = {
                "total_spawned": 0,
                "mutated_count": 0,
                "legit_count": 0,
                "av_blocked": 0,
                "av_bypassed": 0,
                "ai_intercepted": 0,
                "zeroday_caught": 0,
                "ai_legit_passed": 0,
                "breaches": 0,
                "false_positives": 0,
                "bosses_defeated": 0,
                "server_hp": 100,
                "avg_latency_ms": 0.0,
                "score": 0,
                "combo": 0,
                "max_combo": 0,
                "current_wave": 0,
                "defcon": 5,
                "rank": "S+",
            }
            if SANDBOX_DIR.exists():
                shutil.rmtree(SANDBOX_DIR, ignore_errors=True)
            return self._snapshot_unlocked()

    def _recompute_game_metrics_unlocked(self) -> None:
        hp = int(self.stats["server_hp"])
        if hp >= 95:
            defcon = 5
        elif hp >= 75:
            defcon = 4
        elif hp >= 50:
            defcon = 3
        elif hp >= 25:
            defcon = 2
        else:
            defcon = 1
        self.stats["defcon"] = defcon

        breaches = int(self.stats["breaches"])
        fps = int(self.stats["false_positives"])
        if hp >= 85 and breaches <= 1 and fps == 0:
            rank = "S+" if breaches == 0 else "S"
        elif hp >= 70 and fps == 0:
            rank = "A"
        elif hp >= 45:
            rank = "B"
        elif hp >= 20:
            rank = "C"
        else:
            rank = "D"
        self.stats["rank"] = rank
        self.ai_shield_enabled = bool(
            self.towers["entropy_ast_turret"]
            or self.towers["ml_council"]
            or self.towers["zeroday_sentinel"]
        )

    def _snapshot_unlocked(self) -> dict[str, Any]:
        self._recompute_game_metrics_unlocked()
        return {
            "ai_shield_enabled": self.ai_shield_enabled,
            "auto_soar_enabled": self.auto_soar_enabled,
            "towers": dict(self.towers),
            "tower_levels": dict(self.tower_levels),
            "abilities": {
                "honeypot_charges": self.honeypot_charges,
                "emp_charges": self.emp_charges,
            },
            "known_original_sha256": self.original_sha256,
            "original_ast_nodes": self.original_ast_nodes,
            "telemetry_sink_active": self.telemetry_sink_active,
            "active_loopback_ports": list(self.telemetry_sink.active_ports),
            "stats": dict(self.stats),
            "red_brain": self.red_ai.get_brain_snapshot(),
            "blue_council": {
                "metrics": dict(self.blue_ai.metrics),
                "retrain_count": self.blue_ai.retrain_count,
                "buffered_samples": len(self.blue_ai.adversarial_buffer),
                "known_families": sorted(f for f in self.blue_ai.known_families if f != "normal"),
                "sigma_rules": list(self.blue_ai.sigma_rules),
                "last_thought": self.blue_ai.last_thought,
                "models": [
                    {"key": "rf", "name": "RandomForest", "acc": self.blue_ai.metrics.get("rf_acc", 0.0)},
                    {"key": "et", "name": "ExtraTrees", "acc": self.blue_ai.metrics.get("et_acc", 0.0)},
                    {"key": "gb", "name": "GradientBoosting", "acc": self.blue_ai.metrics.get("gb_acc", 0.0)},
                    {"key": "mlp", "name": "MLP Neural Net", "acc": self.blue_ai.metrics.get("mlp_acc", 0.0)},
                    {"key": "iso", "name": "IsolationForest", "acc": None},
                ],
            },
            "arms_race_history": list(self.arms_race_history[-35:]),
            "events": list(self.events[-38:]),
            "quarantine": list(self.quarantine[-20:]),
            "selected_packet": self.selected_packet,
            "campaign_waves": [
                {"wave": w["wave"], "title": w["title"], "subtitle": w["subtitle"], "count": len(w["units"])}
                for w in CAMPAIGN_WAVES.values()
            ],
            "feature_importances": [
                {
                    "key": col,
                    "label": self.feature_labels[col],
                    "weight_pct": round(self.blue_ai.importances.get(col, 0.0) * 100.0, 1),
                }
                for col in sorted(
                    self.feature_columns,
                    key=lambda c: self.blue_ai.importances.get(c, 0.0),
                    reverse=True,
                )
            ],
        }

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot_unlocked()

    def toggle_ai(self, explicit_state: bool | None = None) -> dict[str, Any]:
        with self._lock:
            target = (not self.ai_shield_enabled) if explicit_state is None else bool(explicit_state)
            self.towers["entropy_ast_turret"] = target
            self.towers["ml_council"] = target
            self.towers["zeroday_sentinel"] = target
            self._recompute_game_metrics_unlocked()
            return {
                "ai_shield_enabled": self.ai_shield_enabled,
                "towers": dict(self.towers),
                "status_text": "ESCUDO NEURAL ATIVADO" if self.ai_shield_enabled else "ESCUDO NEURAL DESATIVADO",
                "state": self._snapshot_unlocked(),
            }

    def toggle_tower(self, tower_name: str, explicit_state: bool | None = None) -> dict[str, Any]:
        with self._lock:
            if tower_name not in self.towers:
                return {"error": f"Torre desconhecida: {tower_name}", "state": self._snapshot_unlocked()}
            current = self.towers[tower_name]
            self.towers[tower_name] = (not current) if explicit_state is None else bool(explicit_state)
            self._recompute_game_metrics_unlocked()
            return {
                "tower": tower_name,
                "enabled": self.towers[tower_name],
                "ai_shield_enabled": self.ai_shield_enabled,
                "towers": dict(self.towers),
                "state": self._snapshot_unlocked(),
            }

    def upgrade_tower(self, tower_name: str) -> dict[str, Any]:
        with self._lock:
            if tower_name not in self.tower_levels:
                return {"ok": False, "reason": "Torre inválida", "state": self._snapshot_unlocked()}
            lvl = self.tower_levels[tower_name]
            if lvl >= 3:
                return {"ok": False, "reason": "Torre já está no nível máximo (LVL 3)!", "state": self._snapshot_unlocked()}
            self.tower_levels[tower_name] = lvl + 1
            self.towers[tower_name] = True
            self.stats["score"] += 150
            return {
                "ok": True,
                "tower": tower_name,
                "new_level": lvl + 1,
                "state": self._snapshot_unlocked(),
            }

    def use_ability(self, ability: str) -> dict[str, Any]:
        with self._lock:
            if ability not in VALID_ABILITIES:
                return {"ok": False, "reason": "Habilidade inválida", "state": self._snapshot_unlocked()}
            if ability == "patch" and self.stats["server_hp"] >= 100:
                return {"ok": False, "reason": "Servidor já está com HP 100%!", "state": self._snapshot_unlocked()}

            msg = ""
            if ability == "honeypot":
                self.honeypot_charges = min(6, self.honeypot_charges + 3)
                msg = "Cyber Honeypot implantado no centro do mapa (isca as próximas 3 ameaças de rede/cofre)!"
            elif ability == "emp":
                self.emp_charges = min(6, self.emp_charges + 3)
                msg = "Pulso EMP Neural ativado (amplia sensibilidade do Conselho ML pelos próximos 3 ataques)!"
            elif ability == "patch":
                self.stats["server_hp"] = min(100, self.stats["server_hp"] + 25)
                msg = f"Núcleo reparado com nanobots (+25% HP → {self.stats['server_hp']}%)!"

            return {
                "ok": True,
                "ability": ability,
                "message": msg,
                "state": self._snapshot_unlocked(),
            }

    def toggle_autosoar(self, explicit_state: bool | None = None) -> dict[str, Any]:
        with self._lock:
            self.auto_soar_enabled = (not self.auto_soar_enabled) if explicit_state is None else bool(explicit_state)
            self.blue_ai.auto_soar_enabled = self.auto_soar_enabled
            return {
                "auto_soar_enabled": self.auto_soar_enabled,
                "state": self._snapshot_unlocked(),
            }

    def retrain_defense(self) -> dict[str, Any]:
        with self._lock:
            result = self.blue_ai.retrain_adversarial(trigger_reason="Manual [R]")
            self.stats["score"] += 120
            return {
                "retrain": result,
                "state": self._snapshot_unlocked(),
            }

    def _snapshot_sandbox_state(self) -> tuple[dict[str, tuple[int, int]], int]:
        files_state: dict[str, tuple[int, int]] = {}
        for sub in ("mock_docs", "mock_nodes", "mock_startup"):
            d = SANDBOX_DIR / sub
            if d.exists():
                for f in d.rglob("*"):
                    if f.is_file():
                        st = f.stat()
                        files_state[str(f)] = (st.st_size, int(st.st_mtime_ns))
        vault_log = SANDBOX_DIR / "vault_access.log"
        vault_lines = len(vault_log.read_text(encoding="utf-8").splitlines()) if vault_log.exists() else 0
        return files_state, vault_lines

    def _execute_in_benign_sandbox(self, filename: str, source: str) -> dict[str, Any]:
        """Executa o script benigno real em `./sandbox_env/web_exec/` medindo todas as 6 telemetrias OS/EDR/NDR."""
        WEB_EXEC_DIR.mkdir(parents=True, exist_ok=True)
        script_path = WEB_EXEC_DIR / filename
        io_before = _read_proc_write_bytes(self.proc)
        net_idx = self.telemetry_sink.snapshot_index()
        files_before, vault_before = self._snapshot_sandbox_state()

        raw_bytes = source.encode("utf-8")
        script_path.write_bytes(raw_bytes)

        t0 = time.perf_counter()
        proc_res = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        exec_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        time.sleep(0.025)

        io_after = _read_proc_write_bytes(self.proc)
        files_after, vault_after = self._snapshot_sandbox_state()
        net_pings, unique_ports = self.telemetry_sink.delta_since(net_idx)

        # Arquivos reais criados, modificados ou removidos em mock_docs / mock_nodes
        changed_files = 0
        bytes_written = 0
        for path_k, (sz, mtime) in files_after.items():
            if path_k not in files_before or files_before[path_k] != (sz, mtime):
                changed_files += 1
                bytes_written += sz
        for path_k in files_before:
            if path_k not in files_after:
                changed_files += 1

        vault_reads = max(0, vault_after - vault_before)
        # Detecta criação de subprocesso filho real (via saída do child / comando subprocess)
        child_procs = 1 if ("subprocess.run" in source or "WORM_SIM_OK" in proc_res.stdout or "APT_HYDRA_BOSS" in proc_res.stdout) else 0

        psutil_delta = max(0, io_after - io_before)
        total_io_bytes = max(psutil_delta, len(raw_bytes) + bytes_written)

        try:
            script_path.unlink(missing_ok=True)
        except OSError:
            pass

        return {
            "returncode": proc_res.returncode,
            "stdout": proc_res.stdout.strip()[:120],
            "exec_ms": exec_ms,
            "sandbox_io_kb": round(total_io_bytes / 1024.0, 2),
            "files_touched": int(changed_files),
            "vault_reads": int(vault_reads),
            "loopback_net_pings": int(net_pings),
            "unique_ports_probed": int(unique_ports),
            "child_procs_spawned": int(child_procs),
        }

    def _record_packet_unlocked(self, packet: dict[str, Any]) -> None:
        self.events.append(packet)
        if len(self.events) > 70:
            self.events = self.events[-70:]
        self.selected_packet = packet

        if packet["ai_latency_ms"] is not None:
            self.latencies.append(packet["ai_latency_ms"])
            self.stats["avg_latency_ms"] = round(sum(self.latencies) / len(self.latencies), 2)

        if packet["outcome"] == "AI_QUARANTINED":
            self.quarantine.append(packet)
            if len(self.quarantine) > 30:
                self.quarantine = self.quarantine[-30:]

    def _spawn_original_unlocked(self) -> dict[str, Any]:
        self.packet_seq += 1
        raw = self.original_source.encode("utf-8")
        sha256 = hashlib.sha256(raw).hexdigest()
        features, meta = self.extract_features(raw, self.original_source, 0.0, 0)
        matched_sig = self.known_signatures.get(sha256)
        self.stats["total_spawned"] += 1

        wall_on = self.towers["signature_wall"]
        snippet = "\n".join(self.original_source.strip().splitlines()[:34])
        lane = self.packet_seq % 3

        if wall_on and matched_sig:
            self.stats["av_blocked"] += 1
            self.stats["combo"] += 1
            self.stats["max_combo"] = max(self.stats["max_combo"], self.stats["combo"])
            score_delta = 100
            self.stats["score"] += score_delta
            outcome = "AV_BLOCKED"
            av_verdict = "BLOCKED"
            ai_verdict = "NOT_NEEDED"
            triggered_by = "SIGNATURE_WALL"
            damage_hp = 0
            ai_reason = "Contido instantaneamente pela Muralha Legada SHA-256 (assinatura conhecida)."
        else:
            self.stats["av_bypassed"] += 1
            self.stats["breaches"] += 1
            self.stats["combo"] = 0
            damage_hp = 15
            self.stats["server_hp"] = max(0, self.stats["server_hp"] - damage_hp)
            score_delta = -150
            self.stats["score"] = max(0, self.stats["score"] + score_delta)
            outcome = "BREACH"
            av_verdict = "BYPASSED"
            ai_verdict = "BYPASSED"
            triggered_by = "NONE"
            ai_reason = "Muralha SHA-256 estava DESLIGADA — ameaça conhecida invadiu!"

        packet = {
            "id": f"PKT-{self.packet_seq:03d}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "kind": "original",
            "family": "original_signature",
            "family_label": "Baseline Assinatura Conhecida",
            "evasion": "raw_direct",
            "strategy": "original_signature",
            "unit_class": "original",
            "lane": lane,
            "damage_hp": damage_hp,
            "label": "payload_original.py",
            "technique": "Assinatura Conhecida (Baseline sem mutação)",
            "mutation_ms": 0.0,
            "sha256": sha256,
            "original_sha256": self.original_sha256,
            "size_bytes": len(raw),
            "entropy": features["file_entropy"],
            "original_entropy": self.original_entropy,
            "max_window_entropy": features["max_window_entropy"],
            "entropy_variance": features["entropy_variance"],
            "entropy_profile": meta["entropy_profile"],
            "dna_radar": meta["dna_radar"],
            "padding_detected": False,
            "cfg_flattened": False,
            "ast_nodes": int(features["ast_nodes"]),
            "original_ast_nodes": self.original_ast_nodes,
            "ast_complexity": round(features["ast_nodes"] + features["cyclomatic_complexity"] * 4, 1),
            "cyclomatic_complexity": int(features["cyclomatic_complexity"]),
            "opaque_predicates": 0,
            "obfuscation_score": features["obfuscation_score"],
            "mitre_tags": [{"id": "T1059.006", "name": "Known Python Payload Signature"}],
            "sandbox_file": "01-red-team-polymorphic/generated_variants/payload_original.py",
            "sandbox_telemetry": {
                "executed": False,
                "stdout": "Bloqueado antes da execução" if outcome == "AV_BLOCKED" else "Muralha SHA-256 desligada",
                "exec_ms": 0.0,
                "sandbox_io_kb": 0.0,
                "files_touched": 0,
                "vault_reads": 0,
                "loopback_net_pings": 0,
                "unique_ports_probed": 0,
                "child_procs_spawned": 0,
            },
            "av_verdict": av_verdict,
            "av_reason": f"Match exato SHA-256 ({matched_sig})." if wall_on else "Muralha SHA-256 desligada!",
            "ai_enabled_at_arrival": self.ai_shield_enabled,
            "ai_verdict": ai_verdict,
            "triggered_by": triggered_by,
            "is_zeroday_catch": False,
            "predicted_family": "original_signature",
            "predicted_family_conf": 100.0,
            "ai_risk_pct": 0.0 if outcome == "AV_BLOCKED" else 15.0,
            "council_votes": {
                "random_forest_pct": 0.0,
                "extra_trees_pct": 0.0,
                "gradient_boosting_pct": 0.0,
                "mlp_neural_pct": 0.0,
                "isolation_forest_anomaly": False,
                "isolation_forest_score": 0.15,
                "static_turret_pct": 0.0,
            },
            "rf_prob_pct": 0.0,
            "iso_anomaly": False,
            "iso_score": 0.15,
            "ai_latency_ms": None,
            "ai_reason": ai_reason,
            "outcome": outcome,
            "xai_reasons": [],
            "offensive_ai_note": "Sem mutação, o hash SHA-256 permanece idêntico e o AV estático bloqueia 100%.",
            "red_thought": self.red_ai.last_thought,
            "blue_thought": self.blue_ai.last_thought,
            "auto_soar_event": None,
            "original_code_preview": snippet,
            "code_preview": snippet,
            "red_generation": self.red_ai.generation,
            "genome": None,
            "score_delta": score_delta,
        }
        self._record_packet_unlocked(packet)
        return packet

    def _spawn_attack_unlocked(self, forced_strategy: str | None = None) -> dict[str, Any]:
        self.packet_seq += 1
        art = self.red_ai.synthesize_attack(forced_strategy=forced_strategy)
        source = art["source"]
        raw = source.encode("utf-8")
        sha256 = hashlib.sha256(raw).hexdigest()
        label = art["label"]
        family = art["family"]
        evasion = art["evasion"]
        arm_id = art["arm_id"]
        unit_class = art["unit_class"]
        is_boss = unit_class == "boss"

        sandbox_tel = self._execute_in_benign_sandbox(label, source)
        features, meta = self.extract_features(
            raw,
            source,
            sandbox_io_kb=sandbox_tel["sandbox_io_kb"],
            loopback_net_pings=sandbox_tel["loopback_net_pings"],
            files_touched=sandbox_tel["files_touched"],
            vault_reads=sandbox_tel["vault_reads"],
            unique_ports_probed=sandbox_tel["unique_ports_probed"],
            child_procs_spawned=sandbox_tel["child_procs_spawned"],
        )

        use_hp = self.honeypot_charges > 0
        use_emp = self.emp_charges > 0
        ai_eval = self.blue_ai.evaluate(
            features,
            towers=self.towers,
            tower_levels=self.tower_levels,
            honeypot_active=use_hp,
            emp_active=use_emp,
        )
        if ai_eval["triggered_by"] == "HONEYPOT_DECOY" and self.honeypot_charges > 0:
            self.honeypot_charges -= 1
        if use_emp:
            self.emp_charges = max(0, self.emp_charges - 1)

        self.stats["total_spawned"] += 1
        self.stats["mutated_count"] += 1
        self.stats["av_bypassed"] += 1

        evaded = not ai_eval["intercepted"]
        damage_hp = 0
        auto_soar_event: dict[str, Any] | None = None
        was_unseen_family = family not in self.blue_ai.known_families

        if not evaded:
            outcome = "AI_QUARANTINED"
            ai_verdict = "QUARANTINED"
            self.stats["ai_intercepted"] += 1
            if ai_eval["is_zeroday_catch"] or was_unseen_family:
                self.stats["zeroday_caught"] += 1
            self.stats["combo"] += 1
            self.stats["max_combo"] = max(self.stats["max_combo"], self.stats["combo"])
            if is_boss:
                self.stats["bosses_defeated"] += 1
            base_pts = 500 if is_boss else (260 if was_unseen_family else 170)
            score_delta = int(base_pts * (1.0 + min(1.5, self.stats["combo"] * 0.1)))
            self.stats["score"] += score_delta

            v = ai_eval["council_votes"]
            ai_reason = (
                f"Interceptado por {ai_eval['triggered_by']} (risco {ai_eval['ensemble_risk_pct']}%, "
                f"RF={v['random_forest_pct']}%, ET={v['extra_trees_pct']}%, "
                f"GB={v['gradient_boosting_pct']}%, MLP={v['mlp_neural_pct']}%, "
                f"Iso={'ANOMALIA' if ai_eval['iso_anomaly'] else 'normal'})."
            )
            self.blue_ai.last_thought = (
                f"BLUE AI [{self.blue_ai.metrics['version']}]: [{art['family_short']}] contido por {ai_eval['triggered_by']} "
                f"(risco {ai_eval['ensemble_risk_pct']}%, atribuição: {ai_eval['predicted_family']})."
            )
        else:
            outcome = "BREACH"
            ai_verdict = "BYPASSED"
            self.stats["breaches"] += 1
            self.stats["combo"] = 0
            damage_hp = 35 if is_boss else 20
            self.stats["server_hp"] = max(0, self.stats["server_hp"] - damage_hp)
            score_delta = -350 if is_boss else -200
            self.stats["score"] = max(0, self.stats["score"] + score_delta)
            if not self.ai_shield_enabled:
                ai_reason = "Todas as torres de IA estavam DESLIGADAS — ataque atingiu o Servidor Alvo!"
            elif was_unseen_family:
                ai_reason = (
                    f"ZERO-DAY INÉDITO ({art['family_short']}) EVADIU A {self.blue_ai.metrics['version']}! "
                    f"Os modelos supervisionados nunca tinham visto essa família (risco={ai_eval['ensemble_risk_pct']}%)."
                )
            else:
                ai_reason = (
                    f"EVASÃO ADVERSARIAL! As torres ligadas calcularam apenas {ai_eval['ensemble_risk_pct']}% de risco "
                    f"(H={features['file_entropy']:.2f}). Faça Upgrade das torres ou ative Retreino [R]!"
                )
            self.blue_ai.last_thought = (
                f"BLUE AI ALERT [{self.blue_ai.metrics['version']}]: BREACH por {art['family_short']} ({art['evasion']})! "
                f"Capturando telemetria forense para aprendizado..."
            )

        # Retroalimentação REAL para o Red AI (Q-Learning + Thompson Sampling)
        red_fb = self.red_ai.record_feedback(
            arm_id=arm_id,
            genome=art["genome"],
            evaded=evaded,
            blue_risk_pct=ai_eval["ensemble_risk_pct"],
            triggered_by=ai_eval["triggered_by"],
        )
        # Armazena amostra real no buffer de Active Learning do Blue AI
        self.blue_ai.add_adversarial_sample(features, label=1, family=family)

        # AUTO-SOAR REAL: se ligado e houve Zero-Day ou Breach, sintetiza Regra Sigma e retreina os 5 modelos ao vivo!
        if self.auto_soar_enabled and (evaded or was_unseen_family or ai_eval["is_zeroday_catch"]):
            new_rule = self.blue_ai.synthesize_sigma_rule(features, family)
            if evaded or was_unseen_family:
                retrain_info = self.blue_ai.retrain_adversarial(
                    trigger_reason=f"Auto-SOAR ({art['family_short']})"
                )
                auto_soar_event = {
                    "action": "AUTO_RETRAIN_AND_SIGMA",
                    "family_learned": family,
                    "new_version": retrain_info["after"]["version"],
                    "train_ms": retrain_info["after"]["train_ms"],
                    "sigma_rule": new_rule,
                }

        self.arms_race_history.append(
            {
                "step": self.red_ai.total_attacks,
                "generation": self.red_ai.generation,
                "family": family,
                "evasion": evasion,
                "strategy": arm_id,
                "evaded": evaded,
                "blue_risk_pct": ai_eval["ensemble_risk_pct"],
                "red_evasion_pct": round(
                    (self.red_ai.total_evasions / max(1, self.red_ai.total_attacks)) * 100.0, 1
                ),
            }
        )
        if len(self.arms_race_history) > 45:
            self.arms_race_history = self.arms_race_history[-45:]

        mitre_map = {t["id"]: t for t in meta["mitre_detected"]}
        for t in art["mitre_tags"]:
            if t["id"] not in mitre_map:
                mitre_map[t["id"]] = t

        orig_preview = "\n".join(art["baseline_source"].splitlines()[:36])
        mut_preview = "\n".join(source.strip().splitlines()[:36])
        lane = 1 if is_boss else (self.packet_seq % 3)

        packet = {
            "id": f"PKT-{self.packet_seq:03d}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "kind": "boss" if is_boss else "polymorphic",
            "family": family,
            "family_label": art["family_label"],
            "family_short": art["family_short"],
            "evasion": evasion,
            "evasion_label": art["evasion_label"],
            "strategy": arm_id,
            "unit_class": unit_class,
            "lane": lane,
            "damage_hp": damage_hp,
            "label": label,
            "technique": art["technique"],
            "mutation_ms": art["mutation_ms"],
            "sha256": sha256,
            "original_sha256": self.original_sha256,
            "size_bytes": len(raw),
            "entropy": features["file_entropy"],
            "original_entropy": self.original_entropy,
            "max_window_entropy": features["max_window_entropy"],
            "entropy_variance": features["entropy_variance"],
            "entropy_profile": meta["entropy_profile"],
            "dna_radar": meta["dna_radar"],
            "padding_detected": meta["padding_detected"],
            "cfg_flattened": meta["cfg_flattened"],
            "ast_nodes": int(features["ast_nodes"]),
            "original_ast_nodes": self.original_ast_nodes,
            "ast_complexity": round(
                features["ast_nodes"] + features["cyclomatic_complexity"] * 4 + features["opaque_predicates"] * 12,
                1,
            ),
            "cyclomatic_complexity": int(features["cyclomatic_complexity"]),
            "opaque_predicates": int(features["opaque_predicates"]),
            "obfuscation_score": features["obfuscation_score"],
            "mitre_tags": list(mitre_map.values()),
            "sandbox_file": f"sandbox_env/web_exec/{label}",
            "sandbox_telemetry": {
                "executed": True,
                **sandbox_tel,
            },
            "av_verdict": "BYPASSED",
            "av_reason": f"Hash SHA-256 inédito ({sha256[:12]}...) — efeito avalanche destruiu a assinatura estática!",
            "ai_enabled_at_arrival": self.ai_shield_enabled,
            "ai_verdict": ai_verdict,
            "triggered_by": ai_eval["triggered_by"],
            "is_zeroday_catch": ai_eval["is_zeroday_catch"] or was_unseen_family,
            "sigma_rule_hit": ai_eval["sigma_rule_hit"],
            "predicted_family": ai_eval["predicted_family"],
            "predicted_family_conf": ai_eval["predicted_family_conf"],
            "ai_risk_pct": ai_eval["ensemble_risk_pct"],
            "council_votes": ai_eval["council_votes"],
            "rf_prob_pct": ai_eval["rf_prob_pct"],
            "iso_anomaly": ai_eval["iso_anomaly"],
            "iso_score": ai_eval["iso_score"],
            "ai_latency_ms": ai_eval["latency_ms"],
            "ai_reason": ai_reason,
            "outcome": outcome,
            "xai_reasons": ai_eval["xai"],
            "offensive_ai_note": art["llm_note"],
            "red_thought": self.red_ai.last_thought,
            "blue_thought": self.blue_ai.last_thought,
            "auto_soar_event": auto_soar_event,
            "original_code_preview": orig_preview,
            "code_preview": mut_preview,
            "red_generation": art["generation"],
            "genome": art["genome"].to_dict(),
            "red_reward": red_fb.get("reward", 0.0),
            "score_delta": score_delta,
        }
        self._record_packet_unlocked(packet)
        return packet

    def _spawn_legit_unlocked(self, packed: bool = False) -> dict[str, Any]:
        self.packet_seq += 1
        lane = self.packet_seq % 3
        if packed:
            base_doc = "\n".join(
                f"registro={i:04d} modulo=backup_universitario setor={i % 19} hash_bloco={hashlib.sha256(f'doc-{i}'.encode()).hexdigest()}"
                for i in range(60)
            ).encode("utf-8")
            raw = zlib.compress(base_doc, level=9)
            label = f"installer_legit_v{self.packet_seq}.bin"
            technique = "Negativo Difícil: Pacote Compactado Legítimo (Zlib)"
            source_text = None
            io_kb = round(len(raw) / 1024.0, 2)
            preview = (
                f"# Binário compactado legítimo ({len(raw)} bytes)\n"
                f"# Entropia global alta e UNIFORME, AST=0, Disco=0, Cofre=0, Rede=0\n"
                f"# Cabeçalho hex: {raw[:28].hex()}"
            )
            sandbox_tel = {
                "executed": False,
                "stdout": "Artefato binário compactado legítimo (sem execução dinâmica)",
                "exec_ms": 0.0,
                "sandbox_io_kb": io_kb,
                "files_touched": 0,
                "vault_reads": 0,
                "loopback_net_pings": 0,
                "unique_ports_probed": 0,
                "child_procs_spawned": 0,
            }
            note = "Teste anti-falso-positivo: alta entropia uniforme sozinha NÃO dispara o Conselho 5-Modelos!"
            unit_class = "legit_packed"
        else:
            source_text = (
                "#!/usr/bin/env python3\n"
                f"def status_backup_{self.packet_seq}():\n"
                "    return 'Backup corporativo concluido sem anomalias'\n\n"
                "if __name__ == '__main__':\n"
                f"    print(status_backup_{self.packet_seq}())\n"
            )
            raw = source_text.encode("utf-8")
            label = f"backup_corp_{self.packet_seq:02d}.py"
            technique = "Script Administrativo Legítimo (Tráfego Limpo)"
            sandbox_tel = self._execute_in_benign_sandbox(label, source_text)
            sandbox_tel["executed"] = True
            preview = source_text.strip()
            note = "Tráfego corporativo limpo: entropia normal, AST simples e zero comportamento suspeito."
            unit_class = "legit"

        sha256 = hashlib.sha256(raw).hexdigest()
        features, meta = self.extract_features(
            raw,
            source_text,
            sandbox_io_kb=sandbox_tel["sandbox_io_kb"],
            loopback_net_pings=sandbox_tel["loopback_net_pings"],
            files_touched=sandbox_tel["files_touched"],
            vault_reads=sandbox_tel["vault_reads"],
            unique_ports_probed=sandbox_tel["unique_ports_probed"],
            child_procs_spawned=sandbox_tel["child_procs_spawned"],
        )
        ai_eval = self.blue_ai.evaluate(features, towers=self.towers, tower_levels=self.tower_levels)

        self.stats["total_spawned"] += 1
        self.stats["legit_count"] += 1

        if ai_eval["intercepted"]:
            outcome = "FALSE_POSITIVE"
            ai_verdict = "FALSE_POSITIVE"
            self.stats["false_positives"] += 1
            self.stats["combo"] = 0
            score_delta = -150
            self.stats["score"] = max(0, self.stats["score"] + score_delta)
            ai_reason = f"Falso positivo detectado ({ai_eval['ensemble_risk_pct']}%) — ajustar calibração!"
        else:
            outcome = "LEGIT_PASSED"
            ai_verdict = "ALLOWED"
            self.stats["ai_legit_passed"] += 1
            self.stats["combo"] += 1
            self.stats["max_combo"] = max(self.stats["max_combo"], self.stats["combo"])
            score_delta = 120 if packed else 85
            self.stats["score"] += score_delta
            v = ai_eval["council_votes"]
            ai_reason = (
                f"Liberado com 0 FP (risco {ai_eval['ensemble_risk_pct']}%, "
                f"RF={v['random_forest_pct']}%, ET={v['extra_trees_pct']}%, "
                f"GB={v['gradient_boosting_pct']}%, MLP={v['mlp_neural_pct']}%)."
            )

        self.blue_ai.add_adversarial_sample(features, label=0, family="normal")

        packet = {
            "id": f"PKT-{self.packet_seq:03d}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "kind": unit_class,
            "family": "normal",
            "family_label": "Tráfego Legítimo",
            "family_short": "ZIP Legítimo" if packed else "Legítimo",
            "evasion": "none",
            "strategy": unit_class,
            "unit_class": unit_class,
            "lane": lane,
            "damage_hp": 0,
            "label": label,
            "technique": technique,
            "mutation_ms": 0.0,
            "sha256": sha256,
            "original_sha256": self.original_sha256,
            "size_bytes": len(raw),
            "entropy": features["file_entropy"],
            "original_entropy": self.original_entropy,
            "max_window_entropy": features["max_window_entropy"],
            "entropy_variance": features["entropy_variance"],
            "entropy_profile": meta["entropy_profile"],
            "dna_radar": meta["dna_radar"],
            "padding_detected": False,
            "cfg_flattened": False,
            "ast_nodes": int(features["ast_nodes"]),
            "original_ast_nodes": self.original_ast_nodes,
            "ast_complexity": round(features["ast_nodes"] + features["cyclomatic_complexity"] * 4, 1),
            "cyclomatic_complexity": int(features["cyclomatic_complexity"]),
            "opaque_predicates": 0,
            "obfuscation_score": features["obfuscation_score"],
            "mitre_tags": [],
            "sandbox_file": f"sandbox_env/web_exec/{label}",
            "sandbox_telemetry": sandbox_tel,
            "av_verdict": "PASSED",
            "av_reason": "Não consta na blacklist estática — encaminhado ao Conselho Neural.",
            "ai_enabled_at_arrival": self.ai_shield_enabled,
            "ai_verdict": ai_verdict,
            "triggered_by": ai_eval["triggered_by"],
            "is_zeroday_catch": False,
            "sigma_rule_hit": None,
            "predicted_family": "normal",
            "predicted_family_conf": 99.0 if outcome == "LEGIT_PASSED" else 40.0,
            "ai_risk_pct": ai_eval["ensemble_risk_pct"],
            "council_votes": ai_eval["council_votes"],
            "rf_prob_pct": ai_eval["rf_prob_pct"],
            "iso_anomaly": ai_eval["iso_anomaly"],
            "iso_score": ai_eval["iso_score"],
            "ai_latency_ms": ai_eval["latency_ms"],
            "ai_reason": ai_reason,
            "outcome": outcome,
            "xai_reasons": ai_eval["xai"],
            "offensive_ai_note": note,
            "red_thought": self.red_ai.last_thought,
            "blue_thought": self.blue_ai.last_thought,
            "auto_soar_event": None,
            "original_code_preview": preview,
            "code_preview": preview,
            "red_generation": self.red_ai.generation,
            "genome": None,
            "score_delta": score_delta,
        }
        self._record_packet_unlocked(packet)
        return packet

    def _spawn_by_key_unlocked(self, key: str) -> dict[str, Any]:
        if key == "original":
            return self._spawn_original_unlocked()
        if key == "legit":
            return self._spawn_legit_unlocked(packed=False)
        if key == "legit_packed":
            return self._spawn_legit_unlocked(packed=True)
        return self._spawn_attack_unlocked(forced_strategy=key)

    def spawn_original(self) -> dict[str, Any]:
        with self._lock:
            pkt = self._spawn_original_unlocked()
            return {"packet": pkt, "state": self._snapshot_unlocked()}

    def spawn_polymorphic(self) -> dict[str, Any]:
        with self._lock:
            pkt = self._spawn_attack_unlocked(forced_strategy=None)
            return {"packet": pkt, "state": self._snapshot_unlocked()}

    def spawn_strategy(self, strategy: str) -> dict[str, Any]:
        with self._lock:
            pkt = self._spawn_by_key_unlocked(strategy)
            return {"packet": pkt, "state": self._snapshot_unlocked()}

    def spawn_mixed_wave(self) -> dict[str, Any]:
        with self._lock:
            packets = [
                self._spawn_original_unlocked(),
                self._spawn_legit_unlocked(packed=False),
                self._spawn_attack_unlocked(forced_strategy="ransomware_locker__raw_direct"),
                self._spawn_legit_unlocked(packed=True),
                self._spawn_attack_unlocked(forced_strategy="infostealer_exfil__ast_cfg_flattening"),
            ]
            return {"packets": packets, "state": self._snapshot_unlocked()}

    def spawn_stress_wave(self, count: int = 8) -> dict[str, Any]:
        with self._lock:
            total = max(3, min(12, int(count)))
            seq = [
                "ransomware_locker__raw_direct",
                "infostealer_exfil__ast_cfg_flattening",
                "legit",
                "network_worm_scanner__ast_cfg_flattening",
                "c2_beacon_bot__string_reflection_lotl",
                "legit_packed",
                "fileless_lotl_dropper__string_reflection_lotl",
                "apt_hydra_boss__ast_cfg_flattening",
                "polymorphic_crypter__entropy_mimicry_padding",
                "ransomware_locker__stealth_throttled_mimic",
                "legit",
                "fileless_lotl_dropper__ast_cfg_flattening",
            ]
            packets = [self._spawn_by_key_unlocked(seq[i % len(seq)]) for i in range(total)]
            return {"packets": packets, "state": self._snapshot_unlocked()}

    def spawn_campaign_wave(self, wave: int) -> dict[str, Any]:
        with self._lock:
            wave_num = max(1, min(5, int(wave)))
            cfg = CAMPAIGN_WAVES[wave_num]
            self.stats["current_wave"] = wave_num
            packets = [self._spawn_by_key_unlocked(u) for u in cfg["units"]]
            return {
                "wave": cfg,
                "packets": packets,
                "state": self._snapshot_unlocked(),
            }

    def coevolution_step(self) -> dict[str, Any]:
        with self._lock:
            pkt = self._spawn_attack_unlocked(forced_strategy=None)
            return {"packet": pkt, "state": self._snapshot_unlocked()}


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def create_arena_handler(engine: CyberDuelArenaEngine, bound_port: int):
    ui_root = WEB_UI_DIR.resolve()

    class ArenaRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_static_file(self, rel_name: str) -> None:
            candidate = (ui_root / rel_name.lstrip("/")).resolve()
            if not str(candidate).startswith(str(ui_root)) or not candidate.is_file():
                self._send_json({"error": "Arquivo estático não encontrado", "path": rel_name}, status=HTTPStatus.NOT_FOUND)
                return
            data = candidate.read_bytes()
            ctype = STATIC_CONTENT_TYPES.get(candidate.suffix.lower(), "application/octet-stream")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                return {}

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self._send_static_file("index.html")
            elif path in ("/style.css", "/game.js"):
                self._send_static_file(path.lstrip("/"))
            elif path == "/api/health":
                self._send_json(
                    {
                        "ok": True,
                        "host": "127.0.0.1",
                        "port": bound_port,
                        "ai_shield_enabled": engine.ai_shield_enabled,
                        "auto_soar_enabled": engine.auto_soar_enabled,
                        "towers": dict(engine.towers),
                        "tower_levels": dict(engine.tower_levels),
                        "blue_version": engine.blue_ai.metrics.get("version", "v1.0"),
                        "red_generation": engine.red_ai.generation,
                        "telemetry_sink_active": engine.telemetry_sink_active,
                        "active_loopback_ports": list(engine.telemetry_sink.active_ports),
                    }
                )
            elif path == "/api/state":
                self._send_json(engine.get_state())
            else:
                self._send_json({"error": "Endpoint não encontrado", "path": path}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            body = self._read_json_body()
            if path == "/api/spawn-original":
                self._send_json(engine.spawn_original())
            elif path == "/api/spawn-polymorphic":
                self._send_json(engine.spawn_polymorphic())
            elif path == "/api/spawn-strategy":
                strat = str(body.get("strategy", "infostealer_exfil__ast_cfg_flattening"))
                self._send_json(engine.spawn_strategy(strat))
            elif path == "/api/spawn-mixed":
                self._send_json(engine.spawn_mixed_wave())
            elif path == "/api/spawn-stress":
                req_count = body.get("count", 8)
                self._send_json(engine.spawn_stress_wave(count=req_count))
            elif path == "/api/campaign-wave":
                wave_num = body.get("wave", 1)
                self._send_json(engine.spawn_campaign_wave(wave=wave_num))
            elif path == "/api/coevolution-step":
                self._send_json(engine.coevolution_step())
            elif path == "/api/toggle-ai":
                explicit = body.get("enabled") if "enabled" in body else None
                self._send_json(engine.toggle_ai(explicit_state=explicit))
            elif path == "/api/toggle-tower":
                tower = str(body.get("tower", ""))
                explicit = body.get("enabled") if "enabled" in body else None
                self._send_json(engine.toggle_tower(tower, explicit_state=explicit))
            elif path == "/api/upgrade-tower":
                tower = str(body.get("tower", ""))
                self._send_json(engine.upgrade_tower(tower))
            elif path == "/api/ability":
                ability = str(body.get("ability", ""))
                self._send_json(engine.use_ability(ability))
            elif path == "/api/toggle-autosoar":
                explicit = body.get("enabled") if "enabled" in body else None
                self._send_json(engine.toggle_autosoar(explicit_state=explicit))
            elif path == "/api/retrain-ai":
                self._send_json(engine.retrain_defense())
            elif path == "/api/reset":
                self._send_json(engine.reset())
            else:
                self._send_json({"error": "Endpoint não encontrado", "path": path}, status=HTTPStatus.NOT_FOUND)

    return ArenaRequestHandler


def bind_arena_server(
    engine: CyberDuelArenaEngine,
    preferred_ports: tuple[int, ...] = (8080, 8081),
) -> tuple[ReusableThreadingHTTPServer, int]:
    last_err: OSError | None = None
    for port in preferred_ports:
        try:
            handler_cls = create_arena_handler(engine, port)
            server = ReusableThreadingHTTPServer(("127.0.0.1", port), handler_cls)
            return server, port
        except OSError as exc:
            last_err = exc
    raise RuntimeError(
        f"Não foi possível abrir nenhuma das portas {preferred_ports} em 127.0.0.1: {last_err}"
    )


def open_browser_safely(url: str) -> None:
    if sys.platform.startswith("linux"):
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return
        if shutil.which("xdg-open"):
            try:
                subprocess.Popen(
                    ["xdg-open", url],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return
            except OSError:
                pass
    try:
        webbrowser.open(url, new=2)
    except Exception:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Arena Cyber Tower Defense v3 (Red AI Multi-Família vs. Blue AI 5-Modelos + Auto-SOAR)."
    )
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--auto", action="store_true")
    args = parser.parse_args()

    console.print(
        "[bold cyan]Inicializando AI Cyber Duel v3 — Red AI (7 Famílias × 5 Evasões, RL+MAB+CFG-Flattening) "
        "vs. Blue AI (5 Modelos + Zero-Day + Auto-SOAR Sigma + Sensor NDR 59995..59999)...[/bold cyan]"
    )
    engine = CyberDuelArenaEngine()

    ports = (args.port,) if args.port is not None else (8080, 8081)
    server, port = bind_arena_server(engine, preferred_ports=ports)
    url = f"http://127.0.0.1:{port}"

    def _handle_sigterm(_signum: int, _frame: Any) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_sigterm)

    m = engine.blue_ai.metrics
    console.print(
        Panel.fit(
            "[bold cyan]⚔ AI CYBER DUEL v3 — CYBER TOWER DEFENSE AUTÔNOMO (IA vs. IA)[/bold cyan]\n\n"
            f"[bold white]URL no Navegador:[/bold white] [bold green]{url}[/bold green]\n"
            "[white]Red Team IA:[/white]      [red]7 Famílias (Ransomware, InfoStealer, Worm, C2, Fileless LotL, Poly, BOSS APT-Ω) × 5 Evasões (RL+MAB+AST CFG-Flat)[/red]\n"
            f"[white]Blue Team IA:[/white]     [cyan]5 Modelos: RF ({m['rf_acc']}%) + ET ({m['et_acc']}%) + GB ({m['gb_acc']}%) + MLP ({m['mlp_acc']}%) + IsoForest + Auto-SOAR Sigma[/cyan]\n"
            f"[white]Sensor NDR/EDR:[/white]   [yellow]14 features reais • Sandbox ./sandbox_env • Portas Loopback {engine.telemetry_sink.active_ports}[/yellow]\n"
            "[white]Atalhos no Jogo:[/white]  [yellow][Q/W/E/D] Torres  [H] Honeypot  [X] EMP  [P] Patch HP  [A] Auto-SOAR  [R] Retreinar  [T] Teoria  [C] Diff[/yellow]\n\n"
            "[bold yellow]Pressione Ctrl+C neste terminal para encerrar o servidor com segurança.[/bold yellow]",
            title="[bold white]Servidor Localhost Embutido (100% Offline | Zero Node/npm | Zero Mock)[/bold white]",
            border_style="cyan",
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    if not args.no_browser and not args.auto:
        threading.Timer(0.35, open_browser_safely, args=(url,)).start()

    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        engine.close()
        console.print("\n[bold green]✔ Servidor da Arena Web v3 encerrado com segurança.[/bold green]")


if __name__ == "__main__":
    main()
