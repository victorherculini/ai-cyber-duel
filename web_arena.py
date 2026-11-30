#!/usr/bin/env python3
"""
AI Cyber Duel — Arena Tática Interativa (Cyber Tower Defense: Red AI vs. Blue AI)
=================================================================================
Servidor web embutido com zero fricção (stdlib `http.server` + ativos estáticos
offline em `web_ui/`), integrando os dois motores reais de IA do projeto:

  - Red Team IA (`01-red-team-polymorphic/adversarial_red_ai.py`):
      Multi-Armed Bandit (Thompson Sampling Beta) + Algoritmo Genético real
      evoluindo 7 estratégias benignas (XOR/Base64, Junk/Base85, Zlib Rotativo,
      AST Metamórfico Furtivo, AST+Zlib, Adversarial Entropy Padding e BOSS Hidra).
  - Sandbox Real (`./sandbox_env/web_exec/` + `127.0.0.1:59999`):
      Executa cada artefato Python benigno em subprocesso real medindo stdout,
      I/O de disco (`psutil` + arquivos no sandbox) e pings TCP loopback reais.
  - Blue Team IA (`02-blue-team-realtime-ids/blue_ensemble_ai.py`):
      Conselho Heterogêneo de 4 Modelos reais em `scikit-learn`
      (`RandomForest` + `GradientBoosting` + `MLPClassifier` + `IsolationForest`)
      sobre 10 features reais (incluindo Pico de Entropia em Janela Deslizante
      256B anti-padding + Complexidade Ciclomática + tags MITRE ATT&CK) com
      Retreino Adversarial Online (Active Learning) em tempo real!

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
        "title": "ONDA 1 — RECONHECIMENTO & BASELINE",
        "subtitle": "Original conhecido (AV bloqueia) + Legítimo + 1º Polimórfico XOR (evade AV!)",
        "units": ["original", "legit", "xor_base64"],
    },
    2: {
        "wave": 2,
        "title": "ONDA 2 — ENXAME POLIMÓRFICO CLÁSSICO",
        "subtitle": "XOR-16B, Junk Code Base85 e Zlib+XOR Rotativo testando o Efeito Avalanche",
        "units": ["xor_base64", "junk_base85", "zlib_rotating_xor", "legit"],
    },
    3: {
        "wave": 3,
        "title": "ONDA 3 — FANTASMAS METAMÓRFICOS AST",
        "subtitle": "Reescrita AST de baixa entropia (~4.9) + Instalador Compactado Legítimo (0 FP!)",
        "units": ["ast_metamorphic_stealth", "ast_zlib_exec", "ast_metamorphic_stealth", "legit_packed"],
    },
    4: {
        "wave": 4,
        "title": "ONDA 4 — ATAQUE ADVERSARIAL ENTROPY PADDING",
        "subtitle": "Camuflagem estatística derruba entropia global — só Janela Deslizante + Conselho ML detectam!",
        "units": ["adversarial_entropy_padding", "adversarial_entropy_padding", "ast_metamorphic_stealth", "legit_packed"],
    },
    5: {
        "wave": 5,
        "title": "ONDA 5 — BOSS FINAL: HIDRA CO-EVOLUTIVA",
        "subtitle": "Ataque multi-camada (AST + Padding + Loopback) com escolta — defesa em profundidade máxima!",
        "units": ["junk_base85", "ast_metamorphic_stealth", "adversarial_entropy_padding", "legit_packed", "boss_coevolution_hydra"],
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


class LoopbackTelemetrySink:
    """Receptor TCP real em 127.0.0.1:59999 para capturar pings enviados por variantes AST/Boss."""

    def __init__(self, port: int = 59999) -> None:
        self.port = port
        self._lock = threading.Lock()
        self._pings = 0
        self._last_payload_bytes = 0
        self._server: _ReusableTelemetryTCPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> bool:
        sink = self

        class _Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                data = self.request.recv(4096)
                with sink._lock:
                    sink._pings += 1
                    sink._last_payload_bytes = len(data)

        try:
            self._server = _ReusableTelemetryTCPServer(("127.0.0.1", self.port), _Handler)
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            return True
        except OSError:
            self._server = None
            return False

    def count(self) -> int:
        with self._lock:
            return self._pings

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except OSError:
                pass
            self._server = None


class CyberDuelArenaEngine:
    """
    Motor real da Arena Cyber Tower Defense:
      - Red AI: AdversarialRedAI (Thompson Sampling MAB + Evolução Genética)
      - Blue AI: BlueEnsembleCouncil (RF + GradientBoosting + MLP Neural + IsolationForest)
      - Execução real em `./sandbox_env/web_exec/` + Receptor TCP 127.0.0.1:59999
    """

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
        self.telemetry_sink = LoopbackTelemetrySink(port=59999)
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
            self.towers: dict[str, bool] = {
                "signature_wall": True,
                "entropy_ast_turret": True,
                "ml_council": True,
                "zeroday_sentinel": True,
            }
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
            if WEB_EXEC_DIR.exists():
                shutil.rmtree(WEB_EXEC_DIR, ignore_errors=True)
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
        if hp >= 90 and breaches == 0 and fps == 0:
            rank = "S+"
        elif hp >= 75 and breaches <= 1 and fps == 0:
            rank = "A"
        elif hp >= 50:
            rank = "B"
        elif hp >= 25:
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
            "towers": dict(self.towers),
            "known_original_sha256": self.original_sha256,
            "original_ast_nodes": self.original_ast_nodes,
            "telemetry_sink_active": self.telemetry_sink_active,
            "stats": dict(self.stats),
            "red_brain": self.red_ai.get_brain_snapshot(),
            "blue_council": {
                "metrics": dict(self.blue_ai.metrics),
                "retrain_count": self.blue_ai.retrain_count,
                "buffered_samples": len(self.blue_ai.adversarial_buffer),
                "models": [
                    {"key": "rf", "name": "RandomForest (110 árvores)", "acc": self.blue_ai.metrics.get("rf_acc", 0.0)},
                    {"key": "gb", "name": "GradientBoosting (90 estágios)", "acc": self.blue_ai.metrics.get("gb_acc", 0.0)},
                    {"key": "mlp", "name": "MLP Neural Net (48→24)", "acc": self.blue_ai.metrics.get("mlp_acc", 0.0)},
                    {"key": "iso", "name": "IsolationForest (Zero-Day)", "acc": None},
                ],
            },
            "arms_race_history": list(self.arms_race_history[-30:]),
            "events": list(self.events[-35:]),
            "quarantine": list(self.quarantine[-18:]),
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

    def retrain_defense(self) -> dict[str, Any]:
        with self._lock:
            result = self.blue_ai.retrain_adversarial()
            self.stats["score"] += 120
            return {
                "retrain": result,
                "state": self._snapshot_unlocked(),
            }

    def _execute_in_benign_sandbox(self, filename: str, source: str) -> dict[str, Any]:
        WEB_EXEC_DIR.mkdir(parents=True, exist_ok=True)
        script_path = WEB_EXEC_DIR / filename
        io_before = _read_proc_write_bytes(self.proc)
        pings_before = self.telemetry_sink.count()

        docs_before = 0
        for sub in ("mock_docs", "mock_startup"):
            d = SANDBOX_DIR / sub
            if d.exists():
                docs_before += sum(f.stat().st_size for f in d.rglob("*") if f.is_file())

        raw_bytes = source.encode("utf-8")
        script_path.write_bytes(raw_bytes)

        t0 = time.perf_counter()
        proc_res = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        exec_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        time.sleep(0.025)

        io_after = _read_proc_write_bytes(self.proc)
        docs_after = 0
        for sub in ("mock_docs", "mock_startup"):
            d = SANDBOX_DIR / sub
            if d.exists():
                docs_after += sum(f.stat().st_size for f in d.rglob("*") if f.is_file())

        psutil_delta = max(0, io_after - io_before)
        sandbox_delta = max(0, docs_after - docs_before)
        total_io_bytes = max(psutil_delta, len(raw_bytes) + sandbox_delta)
        net_pings = max(0, self.telemetry_sink.count() - pings_before)

        try:
            script_path.unlink(missing_ok=True)
        except OSError:
            pass

        return {
            "returncode": proc_res.returncode,
            "stdout": proc_res.stdout.strip()[:120],
            "exec_ms": exec_ms,
            "sandbox_io_kb": round(total_io_bytes / 1024.0, 2),
            "loopback_net_pings": int(net_pings),
        }

    def _record_packet_unlocked(self, packet: dict[str, Any]) -> None:
        self.events.append(packet)
        if len(self.events) > 65:
            self.events = self.events[-65:]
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
        snippet = "\n".join(self.original_source.strip().splitlines()[:32])
        lane = self.packet_seq % 3

        if wall_on and matched_sig:
            self.stats["av_blocked"] += 1
            self.stats["combo"] += 1
            self.stats["max_combo"] = max(self.stats["max_combo"], self.stats["combo"])
            score_delta = 100
            self.stats["score"] += score_delta
            packet = {
                "id": f"PKT-{self.packet_seq:03d}",
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "kind": "original",
                "strategy": "original_signature",
                "unit_class": "original",
                "lane": lane,
                "damage_hp": 0,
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
                "padding_detected": False,
                "ast_nodes": int(features["ast_nodes"]),
                "original_ast_nodes": self.original_ast_nodes,
                "ast_complexity": round(features["ast_nodes"] + features["cyclomatic_complexity"] * 4, 1),
                "cyclomatic_complexity": int(features["cyclomatic_complexity"]),
                "opaque_predicates": int(features["opaque_predicates"]),
                "obfuscation_score": features["obfuscation_score"],
                "mitre_tags": [{"id": "T1059.006", "name": "Known Python Payload Signature"}],
                "sandbox_file": "01-red-team-polymorphic/generated_variants/payload_original.py",
                "sandbox_telemetry": {
                    "executed": False,
                    "stdout": "Bloqueado na Muralha SHA-256 antes da execução",
                    "exec_ms": 0.0,
                    "sandbox_io_kb": 0.0,
                    "loopback_net_pings": 0,
                },
                "av_verdict": "BLOCKED",
                "av_reason": f"Match exato na blacklist SHA-256 ({matched_sig}).",
                "ai_enabled_at_arrival": self.ai_shield_enabled,
                "ai_verdict": "NOT_NEEDED",
                "triggered_by": "SIGNATURE_WALL",
                "ai_risk_pct": 0.0,
                "council_votes": {
                    "random_forest_pct": 0.0,
                    "gradient_boosting_pct": 0.0,
                    "mlp_neural_pct": 0.0,
                    "isolation_forest_anomaly": False,
                    "isolation_forest_score": 0.0,
                    "static_turret_pct": 0.0,
                },
                "rf_prob_pct": 0.0,
                "iso_anomaly": False,
                "iso_score": 0.0,
                "ai_latency_ms": None,
                "ai_reason": "Contido na Muralha Legada SHA-256 antes de atingir as torres de IA.",
                "outcome": "AV_BLOCKED",
                "xai_reasons": [],
                "offensive_ai_note": "Sem mutação automática, o hash SHA-256 permanece fixo e o AV estático bloqueia 100%.",
                "original_code_preview": snippet,
                "code_preview": snippet,
                "red_generation": self.red_ai.generation,
                "genome": None,
                "score_delta": score_delta,
            }
        else:
            # Se o apresentador desligou propositalmente a Muralha SHA-256!
            self.stats["av_bypassed"] += 1
            self.stats["breaches"] += 1
            self.stats["combo"] = 0
            self.stats["server_hp"] = max(0, self.stats["server_hp"] - 15)
            score_delta = -150
            self.stats["score"] = max(0, self.stats["score"] + score_delta)
            packet = {
                "id": f"PKT-{self.packet_seq:03d}",
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "kind": "original",
                "strategy": "original_signature",
                "unit_class": "original",
                "lane": lane,
                "damage_hp": 15,
                "label": "payload_original.py",
                "technique": "Assinatura Conhecida (Muralha SHA-256 DESLIGADA)",
                "mutation_ms": 0.0,
                "sha256": sha256,
                "original_sha256": self.original_sha256,
                "size_bytes": len(raw),
                "entropy": features["file_entropy"],
                "original_entropy": self.original_entropy,
                "max_window_entropy": features["max_window_entropy"],
                "entropy_variance": features["entropy_variance"],
                "entropy_profile": meta["entropy_profile"],
                "padding_detected": False,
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
                    "stdout": "Muralha SHA-256 estava desligada",
                    "exec_ms": 0.0,
                    "sandbox_io_kb": 0.0,
                    "loopback_net_pings": 0,
                },
                "av_verdict": "BYPASSED",
                "av_reason": "Torre 1 (Muralha SHA-256) está DESATIVADA no tabuleiro!",
                "ai_enabled_at_arrival": self.ai_shield_enabled,
                "ai_verdict": "BYPASSED",
                "triggered_by": "NONE",
                "ai_risk_pct": 12.0,
                "council_votes": {
                    "random_forest_pct": 10.0,
                    "gradient_boosting_pct": 8.0,
                    "mlp_neural_pct": 12.0,
                    "isolation_forest_anomaly": False,
                    "isolation_forest_score": 0.12,
                    "static_turret_pct": 0.0,
                },
                "rf_prob_pct": 10.0,
                "iso_anomaly": False,
                "iso_score": 0.12,
                "ai_latency_ms": 0.4,
                "ai_reason": "Amostra baseline conhecida passou porque a Muralha SHA-256 foi desativada (defesa em profundidade exige todas as camadas!).",
                "outcome": "BREACH",
                "xai_reasons": [],
                "offensive_ai_note": "Mesmo assinaturas clássicas ainda precisam do antivírus de primeira camada para conter ameaças conhecidas.",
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
        strategy = art["strategy"]
        unit_class = art["unit_class"]
        is_boss = unit_class == "boss"

        sandbox_tel = self._execute_in_benign_sandbox(label, source)
        features, meta = self.extract_features(
            raw,
            source,
            sandbox_io_kb=sandbox_tel["sandbox_io_kb"],
            loopback_net_pings=sandbox_tel["loopback_net_pings"],
        )
        ai_eval = self.blue_ai.evaluate(features, towers=self.towers)

        self.stats["total_spawned"] += 1
        self.stats["mutated_count"] += 1
        self.stats["av_bypassed"] += 1

        evaded = not ai_eval["intercepted"]
        damage_hp = 0
        if not evaded:
            outcome = "AI_QUARANTINED"
            ai_verdict = "QUARANTINED"
            self.stats["ai_intercepted"] += 1
            self.stats["combo"] += 1
            self.stats["max_combo"] = max(self.stats["max_combo"], self.stats["combo"])
            if is_boss:
                self.stats["bosses_defeated"] += 1
            base_pts = 450 if is_boss else 160
            score_delta = int(base_pts * (1.0 + min(1.5, self.stats["combo"] * 0.1)))
            self.stats["score"] += score_delta
            tower_names = {
                "ML_COUNCIL": "Conselho ML (RF + GradientBoosting + MLP Neural)",
                "ZERODAY_SENTINEL": "Sentinela Zero-Day (IsolationForest + EDR)",
                "ENTROPY_TURRET": "Torreta Estática Entropia/AST",
            }
            catcher = tower_names.get(ai_eval["triggered_by"], "Escudo Neural IA")
            ai_reason = (
                f"Interceptado por {catcher} (risco {ai_eval['ensemble_risk_pct']}%, "
                f"RF={ai_eval['council_votes']['random_forest_pct']}%, "
                f"GB={ai_eval['council_votes']['gradient_boosting_pct']}%, "
                f"MLP={ai_eval['council_votes']['mlp_neural_pct']}%, "
                f"Iso={'ANOMALIA' if ai_eval['iso_anomaly'] else 'normal'})."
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
                ai_reason = "Todas as torres de IA estavam DESATIVADAS — o pacote polimórfico atingiu o Servidor Alvo!"
            else:
                ai_reason = (
                    f"EVASÃO REAL! As torres atualmente ligadas calcularam apenas {ai_eval['ensemble_risk_pct']}% de risco "
                    f"(entropia global={features['file_entropy']:.2f}). Ligue o Conselho ML ou Sentinela Zero-Day!"
                )

        # Retroalimentação REAL para ambos os agentes de IA!
        red_fb = self.red_ai.record_feedback(
            strategy=strategy,
            genome=art["genome"],
            evaded=evaded,
            blue_risk_pct=ai_eval["ensemble_risk_pct"],
        )
        # Guarda amostra real no buffer de Active Learning do Blue Team
        self.blue_ai.add_adversarial_sample(features, label=1)

        self.arms_race_history.append(
            {
                "step": self.red_ai.total_attacks,
                "generation": self.red_ai.generation,
                "strategy": strategy,
                "evaded": evaded,
                "blue_risk_pct": ai_eval["ensemble_risk_pct"],
                "red_evasion_pct": round(
                    (self.red_ai.total_evasions / max(1, self.red_ai.total_attacks)) * 100.0, 1
                ),
            }
        )
        if len(self.arms_race_history) > 40:
            self.arms_race_history = self.arms_race_history[-40:]

        # Mescla tags MITRE reais detectadas + estratégia
        mitre_map = {t["id"]: t for t in meta["mitre_detected"]}
        for tid in art["mitre_tags"]:
            if tid not in mitre_map:
                mitre_map[tid] = {"id": tid, "name": "ATT&CK Technique"}

        orig_preview = "\n".join(art["baseline_source"].splitlines()[:34])
        mut_preview = "\n".join(source.strip().splitlines()[:34])
        lane = 1 if is_boss else (self.packet_seq % 3)

        packet = {
            "id": f"PKT-{self.packet_seq:03d}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "kind": "boss" if is_boss else "polymorphic",
            "strategy": strategy,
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
            "padding_detected": meta["padding_detected"],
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
                "stdout": sandbox_tel["stdout"],
                "exec_ms": sandbox_tel["exec_ms"],
                "sandbox_io_kb": sandbox_tel["sandbox_io_kb"],
                "loopback_net_pings": sandbox_tel["loopback_net_pings"],
            },
            "av_verdict": "BYPASSED",
            "av_reason": (
                f"Hash SHA-256 inédito ({sha256[:12]}...) — efeito avalanche destruiu a assinatura estática!"
            ),
            "ai_enabled_at_arrival": self.ai_shield_enabled,
            "ai_verdict": ai_verdict,
            "triggered_by": ai_eval["triggered_by"],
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
            "original_code_preview": orig_preview,
            "code_preview": mut_preview,
            "red_generation": art["generation"],
            "genome": art["genome"].to_dict(),
            "red_reward": red_fb["reward"],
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
                f"# Entropia global alta e UNIFORME, AST=0, Ofuscação=0, Pings TCP=0\n"
                f"# Cabeçalho hex: {raw[:28].hex()}"
            )
            sandbox_tel = {
                "executed": False,
                "stdout": "Artefato binário compactado legítimo (sem execução dinâmica)",
                "exec_ms": 0.0,
                "sandbox_io_kb": io_kb,
                "loopback_net_pings": 0,
            }
            note = "Teste anti-falso-positivo: alta entropia uniforme sozinha NÃO dispara o Conselho ML!"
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
        )
        ai_eval = self.blue_ai.evaluate(features, towers=self.towers)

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
            score_delta = 110 if packed else 80
            self.stats["score"] += score_delta
            ai_reason = (
                f"Liberado sem falso positivo (risco {ai_eval['ensemble_risk_pct']}%, "
                f"RF={ai_eval['council_votes']['random_forest_pct']}%, "
                f"GB={ai_eval['council_votes']['gradient_boosting_pct']}%, "
                f"MLP={ai_eval['council_votes']['mlp_neural_pct']}%)."
            )

        self.blue_ai.add_adversarial_sample(features, label=0)

        packet = {
            "id": f"PKT-{self.packet_seq:03d}",
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "kind": unit_class,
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
            "padding_detected": False,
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
            "av_reason": "Não consta na blacklist estática — encaminhado ao perímetro neural.",
            "ai_enabled_at_arrival": self.ai_shield_enabled,
            "ai_verdict": ai_verdict,
            "triggered_by": ai_eval["triggered_by"],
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
        if key in self.red_ai.arms:
            return self._spawn_attack_unlocked(forced_strategy=key)
        return self._spawn_attack_unlocked(forced_strategy=None)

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
                self._spawn_attack_unlocked(forced_strategy=None),
                self._spawn_legit_unlocked(packed=True),
                self._spawn_attack_unlocked(forced_strategy="adversarial_entropy_padding"),
            ]
            return {"packets": packets, "state": self._snapshot_unlocked()}

    def spawn_stress_wave(self, count: int = 8) -> dict[str, Any]:
        with self._lock:
            total = max(3, min(12, int(count)))
            sequence = [
                "xor_base64",
                "ast_metamorphic_stealth",
                "legit",
                "adversarial_entropy_padding",
                "zlib_rotating_xor",
                "legit_packed",
                "ast_zlib_exec",
                "boss_coevolution_hydra",
                "junk_base85",
                "adversarial_entropy_padding",
                "legit",
                "ast_metamorphic_stealth",
            ]
            packets = [self._spawn_by_key_unlocked(sequence[i % len(sequence)]) for i in range(total)]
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
        """Executa 1 turno completo de Co-Evolução Autônoma Red AI (Thompson Sampling) vs. Blue AI."""
        with self._lock:
            pkt = self._spawn_attack_unlocked(forced_strategy=None)
            return {
                "packet": pkt,
                "state": self._snapshot_unlocked(),
            }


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
                        "towers": dict(engine.towers),
                        "blue_version": engine.blue_ai.metrics.get("version", "v1.0"),
                        "red_generation": engine.red_ai.generation,
                        "telemetry_sink_active": engine.telemetry_sink_active,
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
                strat = str(body.get("strategy", "adversarial_entropy_padding"))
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
        description="Arena Cyber Tower Defense (Red AI vs. Blue AI) em 127.0.0.1:8080 (fallback 8081)."
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Porta específica em 127.0.0.1 (padrão: tenta 8080 com fallback para 8081).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Inicia o servidor sem abrir o navegador automaticamente.",
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Alias compatível com apresentar.py (não abre abas extras em modo automatizado).",
    )
    args = parser.parse_args()

    console.print(
        "[bold cyan]Inicializando Arena Cyber Tower Defense — Red AI (Thompson Sampling + Genético) "
        "vs. Blue AI (RF + GradientBoosting + MLP Neural + IsolationForest)...[/bold cyan]"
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
            "[bold cyan]⚔ AI CYBER DUEL — ARENA CYBER TOWER DEFENSE (IA vs. IA)[/bold cyan]\n\n"
            f"[bold white]URL no Navegador:[/bold white] [bold green]{url}[/bold green]\n"
            "[white]Red Team IA:[/white]      [red]Thompson Sampling (MAB) + Algoritmo Genético (7 estratégias + BOSS + Entropy Padding)[/red]\n"
            f"[white]Blue Team IA:[/white]     [cyan]Conselho 4 Modelos: RF ({m['rf_acc']}%) + GB ({m['gb_acc']}%) + MLP ({m['mlp_acc']}%) + IsolationForest • Active Learning[/cyan]\n"
            "[white]Telemetria Real:[/white]  [yellow]AST + Janela Deslizante 256B + Sandbox ./sandbox_env + Loopback 127.0.0.1:59999[/yellow]\n"
            "[white]Atalhos na Tela:[/white]  [yellow][1-7] Ataques/Ondas  [Q/W/E/D] 4 Torres  [R] Retreinar IA  [T] Teoria  [C] Diff  [F] Tela Cheia  [M] Som[/yellow]\n\n"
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
        console.print("\n[bold green]✔ Servidor da Arena Web encerrado com segurança.[/bold green]")


if __name__ == "__main__":
    main()
