#!/usr/bin/env python3
"""
AI Cyber Duel — Módulo 02 (Blue Team IA v3): Conselho de 5 Modelos + Zero-Day Real + Auto-SOAR Sigma
====================================================================================================
Motor defensivo autônomo em `scikit-learn` inspirado em arquiteturas reais de EDR/SOAR:

  - 5 Modelos Heterogêneos REAIS votando juntos:
      1. RandomForestClassifier          (Árvores supervisionadas + XAI)
      2. ExtraTreesClassifier            (Árvores extremamente aleatórias — robustez adversarial)
      3. GradientBoostingClassifier      (Boosting de alta precisão)
      4. Pipeline(StandardScaler, MLPClassifier(64, 32)) (Rede Neural Artificial profunda)
      5. IsolationForest                 (Detector não supervisionado de Zero-Day)
  - Classificador Multi-Classe de Atribuição de Família (`RandomForestClassifier`):
      Identifica se a ameaça é Ransomware, InfoStealer, Network Worm, C2 Bot,
      Fileless LotL, Polimórfico Clássico ou Zero-Day Inédito!
  - 14 Features 100% REAIS (8 estáticas/AST/entropia + 6 comportamentais EDR/NDR reais em sandbox):
      Entropia Global, Pico de Entropia Janela 256B, Variância de Entropia, Score de Ofuscação,
      Nós AST, Complexidade Ciclomática McCabe (captura Control-Flow Flattening!), Predicados
      Opacos, Reflexão/Execução Dinâmica (captura Fileless LotL!), I/O Real em Sandbox,
      Arquivos Tocados em Disco, Leituras no Cofre Dummy, Pings TCP Loopback, Portas Únicas
      Varridas e Subprocessos Filhos Disparados.
  - Conhecimento Inicial ASSIMÉTRICO Realistica (SEM TRAPAÇA!):
      Na `v1.0`, o Blue AI conhece apenas ameaças legadas (Polimórfico clássico + Ransomware
      barulhento). Famílias Zero-Day (Fileless LotL, InfoStealer furtivo, Network Worm, C2 Bot)
      desafiam de verdade a `v1.0` — disparando detecção não-supervisionada ou evasões reais,
      que acionam o **Auto-SOAR**: síntese automática de **Regras Comportamentais Sigma** +
      **Retreino Adversarial Online (Active Learning)** elevando o Blue AI para `v1.1`, `v1.2`...

Uso standalone:
  python3 02-blue-team-realtime-ids/blue_ensemble_ai.py
  python3 02-blue-team-realtime-ids/blue_ensemble_ai.py --auto
"""

from __future__ import annotations

import ast
import math
import re
import sys
import time
from collections import Counter
from typing import Any

import numpy as np
import pandas as pd
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    IsolationForest,
    RandomForestClassifier,
)
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

console = Console()

OBFUSCATED_IDENT_RE = re.compile(r"\b(?:_[a-z]{1,8}|stage|chk|_cfg|_pad_audit)_[a-z0-9]{2,}\b")
DECODE_PRIMITIVES = ("b85decode", "b64decode", "zlib.decompress", "base64", "exec(", "^", "ModuleType", "__builtins__")

FEATURE_COLUMNS: list[str] = [
    "file_entropy",
    "max_window_entropy",
    "entropy_variance",
    "obfuscation_score",
    "ast_nodes",
    "cyclomatic_complexity",
    "opaque_predicates",
    "dynamic_exec_flag",
    "sandbox_io_kb",
    "files_touched",
    "vault_reads",
    "loopback_net_pings",
    "unique_ports_probed",
    "child_procs_spawned",
]

FEATURE_LABELS: dict[str, str] = {
    "file_entropy": "Entropia de Shannon Global (bits/B)",
    "max_window_entropy": "Pico Entropia Janela 256B (Anti-Padding)",
    "entropy_variance": "Variância de Entropia entre Seções",
    "obfuscation_score": "Score Heurístico de Ofuscação/AST",
    "ast_nodes": "Nós da Árvore Sintática (AST)",
    "cyclomatic_complexity": "Complexidade Ciclomática McCabe (CFG)",
    "opaque_predicates": "Predicados Opacos na AST",
    "dynamic_exec_flag": "Execução/Reflexão Dinâmica em RAM (LotL)",
    "sandbox_io_kb": "I/O Real em Sandbox (KB)",
    "files_touched": "Arquivos Modificados/Renomeados (Ransom)",
    "vault_reads": "Acessos ao Cofre Dummy (InfoStealer)",
    "loopback_net_pings": "Beacons TCP Loopback Reais (C2/Exfil)",
    "unique_ports_probed": "Portas Loopback Varridas (Worm Scan)",
    "child_procs_spawned": "Subprocessos Filhos Criados (EDR)",
}


def compute_shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    return round(-sum((c / total) * math.log2(c / total) for c in counts.values()), 3)


def compute_windowed_entropy(data: bytes, window_size: int = 256, bins: int = 12) -> tuple[float, float, list[float]]:
    if not data:
        return 0.0, 0.0, [0.0] * bins
    if len(data) <= window_size:
        ent = compute_shannon_entropy(data)
        return ent, 0.0, [ent] * bins

    step = max(48, (len(data) - window_size) // max(1, bins - 1))
    windows: list[float] = []
    pos = 0
    while pos + window_size <= len(data) and len(windows) < bins:
        windows.append(compute_shannon_entropy(data[pos : pos + window_size]))
        pos += step
    if len(windows) < bins:
        windows.append(compute_shannon_entropy(data[-window_size:]))
    while len(windows) < bins:
        windows.append(windows[-1])

    arr = np.array(windows, dtype=float)
    return round(float(arr.max()), 3), round(float(arr.var()), 4), [round(float(v), 2) for v in windows[:bins]]


def extract_real_features(
    raw_bytes: bytes,
    source_text: str | None,
    sandbox_io_kb: float,
    loopback_net_pings: int,
    files_touched: int = 0,
    vault_reads: int = 0,
    unique_ports_probed: int = 0,
    child_procs_spawned: int = 0,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Extrai todas as 14 features 100% REAIS + Perfil de Entropia + DNA Comportamental 6-Eixos."""
    global_ent = compute_shannon_entropy(raw_bytes)
    max_win_ent, ent_var, entropy_profile = compute_windowed_entropy(raw_bytes)

    ast_nodes = 0
    cyclomatic = 1
    while_loops = 0
    for_loops = 0
    opaque_predicates = 0
    dynamic_exec_flag = 0
    padding_vars = 0
    reflection_hits = 0
    obf_score = 0.0

    if source_text:
        try:
            tree = ast.parse(source_text)
            for node in ast.walk(tree):
                ast_nodes += 1
                if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp)):
                    cyclomatic += 1
                elif isinstance(node, ast.BoolOp):
                    cyclomatic += max(0, len(node.values) - 1)

                if isinstance(node, ast.While):
                    while_loops += 1
                elif isinstance(node, ast.For):
                    for_loops += 1
                elif isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
                    if any(isinstance(op, (ast.Lt, ast.Eq, ast.NotEq)) for op in node.test.ops):
                        if any(isinstance(sub, ast.Constant) and sub.value == 0 for sub in ast.walk(node.test)):
                            opaque_predicates += 1
                elif isinstance(node, ast.Call):
                    fn_name = ""
                    if isinstance(node.func, ast.Name):
                        fn_name = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        fn_name = node.func.attr
                    if fn_name in ("exec", "eval", "compile", "b85decode", "b64decode", "decompress", "ModuleType"):
                        dynamic_exec_flag = 1
                    if fn_name in ("chr", "getattr", "__import__"):
                        reflection_hits += 1
                elif isinstance(node, ast.Name):
                    if node.id.startswith("_pad_doc_") or node.id == "_pad_audit_table":
                        padding_vars += 12 if node.id == "_pad_audit_table" else 1
                    if node.id == "__builtins__":
                        reflection_hits += 2
                        dynamic_exec_flag = 1
        except SyntaxError:
            pass

        lines = source_text.splitlines()
        total_lines = max(1, len(lines))
        primitive_hits = sum(1 for tok in DECODE_PRIMITIVES if tok in source_text)
        primitive_score = min(1.0, primitive_hits / 4.0)
        encoded_lines = sum(
            1 for ln in lines if len(ln.strip().strip('"')) >= 55 and " " not in ln.strip().strip('"')
        )
        blob_ratio = min(1.0, (encoded_lines / total_lines) * 2.4)
        obf_idents = len(set(OBFUSCATED_IDENT_RE.findall(source_text)))
        ident_score = min(1.0, obf_idents / 5.0)
        opaque_score = min(1.0, opaque_predicates / 3.0)
        pad_signal = min(1.0, padding_vars / 10.0)
        refl_signal = min(1.0, reflection_hits / 3.0)
        obf_score = round(
            min(
                1.0,
                max(
                    0.0,
                    (0.24 * primitive_score)
                    + (0.20 * blob_ratio)
                    + (0.20 * ident_score)
                    + (0.14 * opaque_score)
                    + (0.10 * pad_signal)
                    + (0.12 * refl_signal),
                ),
            ),
            3,
        )

    features = {
        "file_entropy": global_ent,
        "max_window_entropy": max_win_ent,
        "entropy_variance": ent_var,
        "obfuscation_score": obf_score,
        "ast_nodes": float(ast_nodes),
        "cyclomatic_complexity": float(cyclomatic if source_text else 0),
        "opaque_predicates": float(opaque_predicates),
        "dynamic_exec_flag": float(dynamic_exec_flag),
        "sandbox_io_kb": round(float(sandbox_io_kb), 2),
        "files_touched": float(files_touched),
        "vault_reads": float(vault_reads),
        "loopback_net_pings": float(loopback_net_pings),
        "unique_ports_probed": float(unique_ports_probed),
        "child_procs_spawned": float(child_procs_spawned),
    }

    # DNA Comportamental 6-Eixos (0..100) para o Radar Hexagonal do Inspetor Forense!
    dna_radar = {
        "Entropia": round(min(100.0, max(0.0, ((max_win_ent - 3.5) / 4.5) * 100.0)), 1),
        "AST/CFG": round(min(100.0, (cyclomatic * 4.2) + (opaque_predicates * 15.0) + (obf_score * 35.0)), 1),
        "Disco": round(min(100.0, (files_touched * 12.5) + (sandbox_io_kb * 4.5)), 1),
        "Cofre": round(min(100.0, vault_reads * 26.0), 1),
        "Rede": round(min(100.0, (loopback_net_pings * 24.0) + (unique_ports_probed * 18.0)), 1),
        "RAM/LotL": round(min(100.0, (dynamic_exec_flag * 62.0) + (reflection_hits * 18.0) + (child_procs_spawned * 35.0)), 1),
    }

    meta = {
        "entropy_profile": entropy_profile,
        "while_loops": while_loops,
        "for_loops": for_loops,
        "reflection_hits": reflection_hits,
        "padding_detected": padding_vars >= 6 or (max_win_ent - global_ent >= 0.80 and ent_var >= 0.16),
        "cfg_flattened": while_loops >= 1 and cyclomatic >= 9 and opaque_predicates >= 1,
        "dna_radar": dna_radar,
        "mitre_detected": _infer_mitre_tags(features, padding_vars, reflection_hits),
    }
    return features, meta


def _infer_mitre_tags(features: dict[str, float], padding_vars: int, reflection_hits: int) -> list[dict[str, str]]:
    tags: list[dict[str, str]] = []
    if features["files_touched"] >= 4:
        tags.append({"id": "T1486", "name": "Data Encrypted / Locker Burst"})
    if features["vault_reads"] >= 1:
        tags.append({"id": "T1005", "name": "Local Vault Credential Harvest"})
    if features["unique_ports_probed"] >= 2:
        tags.append({"id": "T1046", "name": "Loopback Port Discovery (Worm)"})
    if features["child_procs_spawned"] >= 1:
        tags.append({"id": "T1059.006", "name": "Python Subprocess Execution"})
    if features["loopback_net_pings"] >= 1:
        tags.append({"id": "T1071.001", "name": "C2 / Exfil Over Loopback TCP"})
    if features["dynamic_exec_flag"] >= 1 and features["files_touched"] == 0:
        tags.append({"id": "T1620", "name": "Fileless Reflective RAM Loader"})
    if padding_vars >= 6 or (features["max_window_entropy"] - features["file_entropy"] >= 0.80):
        tags.append({"id": "T1027.001", "name": "Adversarial Entropy Padding"})
    if features["cyclomatic_complexity"] >= 10 and features["opaque_predicates"] >= 1:
        tags.append({"id": "T1027.009", "name": "AST Control-Flow Flattening"})
    if reflection_hits >= 2:
        tags.append({"id": "T1027.010", "name": "Dynamic Reflection LotL"})
    return tags


class BlueEnsembleCouncil:
    """
    Conselho Heterogêneo de 5 Modelos (`RF`, `ExtraTrees`, `GradientBoosting`,
    `MLPClassifier`, `IsolationForest`) + Atribuição Multi-Classe + Auto-SOAR Sigma.

    Começa na `v1.0` com conhecimento REALISTA (conhece apenas tráfego normal, ZIPs
    legítimos, polimórfico clássico e ransomware barulhento). Quando encontra famílias
    Zero-Day inéditas (Fileless LotL, InfoStealer, Worm, C2 Bot, AST Flattening),
    aprende de verdade via Active Learning + Regras Sigma auto-sintetizadas!
    """

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.version = 1
        self.retrain_count = 0
        self.auto_soar_enabled: bool = True
        self.known_families: set[str] = {"normal", "polymorphic_crypter", "ransomware_locker"}
        self.sigma_rules: list[dict[str, Any]] = []
        self.adversarial_buffer: list[dict[str, Any]] = []
        self.last_thought: str = (
            "Blue AI v1.0 inicializado: 5 modelos treinados em baseline (Normal, ZIP 0-FP, Polimórfico e Ransomware). "
            "Pronto para caçar Zero-Days e sintetizar regras Sigma ao vivo!"
        )
        self.base_df = self._build_initial_baseline_dataset(seed=seed)
        self.metrics: dict[str, Any] = {}
        self.normal_stats: dict[str, tuple[float, float]] = {}
        self.importances: dict[str, float] = {}
        self._fit_all(self.base_df)

    def reset_learning(self) -> None:
        """Restaura o Blue AI para v1.0 (sem conhecimento prévio dos Zero-Days)."""
        self.version = 1
        self.retrain_count = 0
        self.known_families = {"normal", "polymorphic_crypter", "ransomware_locker"}
        self.sigma_rules = []
        self.adversarial_buffer = []
        self.last_thought = (
            "Blue AI resetado para v1.0: conhece apenas baseline clássico. "
            "Zero-Days precisarão ser detectados por anomalia e aprendidos via Active Learning!"
        )
        self._fit_all(self.base_df)

    def _build_initial_baseline_dataset(self, seed: int = 42) -> pd.DataFrame:
        rng = np.random.default_rng(seed)

        def make_frame(n: int, **kw) -> pd.DataFrame:
            return pd.DataFrame(kw)

        # 1) Scripts administrativos legítimos (incluindo scripts Python maiores até ~240 nós AST e 2.2 KB I/O)
        n1 = 420
        normal_std = make_frame(
            n1,
            file_entropy=np.clip(rng.normal(4.50, 0.42, n1), 2.8, 5.25),
            max_window_entropy=np.clip(rng.normal(4.68, 0.42, n1), 3.0, 5.45),
            entropy_variance=np.clip(rng.normal(0.035, 0.03, n1), 0.0, 0.16),
            obfuscation_score=np.clip(rng.normal(0.04, 0.05, n1), 0.0, 0.22),
            ast_nodes=np.clip(rng.normal(95, 52, n1), 10, 250),
            cyclomatic_complexity=np.clip(rng.normal(4.5, 2.4, n1), 1, 12),
            opaque_predicates=np.zeros(n1),
            dynamic_exec_flag=np.zeros(n1),
            sandbox_io_kb=np.clip(rng.normal(0.75, 0.55, n1), 0.0, 2.4),
            files_touched=np.zeros(n1),
            vault_reads=np.zeros(n1),
            loopback_net_pings=np.zeros(n1),
            unique_ports_probed=np.zeros(n1),
            child_procs_spawned=np.zeros(n1),
            family=["normal"] * n1,
            label=np.zeros(n1, dtype=int),
        )

        # 2) Negativos difíceis: instaladores ZIP/Zlib legítimos (entropia altíssima uniforme, AST=0, 0 FP!)
        n2 = 240
        p_ent = np.clip(rng.normal(7.45, 0.45, n2), 6.0, 7.99)
        normal_packed = make_frame(
            n2,
            file_entropy=p_ent,
            max_window_entropy=np.clip(p_ent - rng.uniform(0.0, 0.85, n2), 5.8, 7.8),
            entropy_variance=np.clip(rng.normal(0.015, 0.015, n2), 0.0, 0.09),
            obfuscation_score=np.clip(rng.normal(0.005, 0.01, n2), 0.0, 0.05),
            ast_nodes=np.zeros(n2),
            cyclomatic_complexity=np.zeros(n2),
            opaque_predicates=np.zeros(n2),
            dynamic_exec_flag=np.zeros(n2),
            sandbox_io_kb=np.clip(rng.uniform(0.15, 5.2, n2), 0.05, 6.0),
            files_touched=np.zeros(n2),
            vault_reads=np.zeros(n2),
            loopback_net_pings=np.zeros(n2),
            unique_ports_probed=np.zeros(n2),
            child_procs_spawned=np.zeros(n2),
            family=["normal"] * n2,
            label=np.zeros(n2, dtype=int),
        )

        # 3) Ameaça conhecida #1: Polimórfico clássico (XOR / Base85 / Zlib + alta entropia)
        n3 = 260
        poly_ent = np.clip(rng.normal(6.24, 0.28, n3), 5.70, 7.45)
        known_poly = make_frame(
            n3,
            file_entropy=poly_ent,
            max_window_entropy=np.clip(poly_ent + rng.uniform(0.0, 0.40, n3), 5.80, 7.80),
            entropy_variance=np.clip(rng.normal(0.24, 0.12, n3), 0.05, 0.75),
            obfuscation_score=np.clip(rng.normal(0.74, 0.12, n3), 0.42, 1.0),
            ast_nodes=np.clip(rng.normal(240, 75, n3), 90, 500),
            cyclomatic_complexity=np.clip(rng.normal(7.0, 2.5, n3), 2, 16),
            opaque_predicates=rng.integers(0, 3, n3).astype(float),
            dynamic_exec_flag=np.ones(n3),
            sandbox_io_kb=np.clip(rng.normal(3.6, 1.6, n3), 0.9, 11.0),
            files_touched=np.zeros(n3),
            vault_reads=np.zeros(n3),
            loopback_net_pings=np.zeros(n3),
            unique_ports_probed=np.zeros(n3),
            child_procs_spawned=np.zeros(n3),
            family=["polymorphic_crypter"] * n3,
            label=np.ones(n3, dtype=int),
        )

        # 4) Ameaça conhecida #2: Ransomware barulhento clássico (muitos arquivos renomeados em disco)
        n4 = 240
        known_ransom = make_frame(
            n4,
            file_entropy=np.clip(rng.normal(4.85, 0.22, n4), 4.3, 5.4),
            max_window_entropy=np.clip(rng.normal(5.05, 0.22, n4), 4.5, 5.6),
            entropy_variance=np.clip(rng.normal(0.05, 0.03, n4), 0.0, 0.18),
            obfuscation_score=np.clip(rng.normal(0.14, 0.08, n4), 0.0, 0.35),
            ast_nodes=np.clip(rng.normal(150, 35, n4), 80, 260),
            cyclomatic_complexity=np.clip(rng.normal(6.0, 2.0, n4), 3, 12),
            opaque_predicates=np.zeros(n4),
            dynamic_exec_flag=np.zeros(n4),
            sandbox_io_kb=np.clip(rng.normal(6.5, 2.4, n4), 2.5, 16.0),
            files_touched=rng.integers(6, 14, n4).astype(float),
            vault_reads=np.zeros(n4),
            loopback_net_pings=np.zeros(n4),
            unique_ports_probed=np.zeros(n4),
            child_procs_spawned=np.zeros(n4),
            family=["ransomware_locker"] * n4,
            label=np.ones(n4, dtype=int),
        )

        df = pd.concat([normal_std, normal_packed, known_poly, known_ransom], ignore_index=True)
        return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    def _fit_all(self, df: pd.DataFrame) -> None:
        t0 = time.perf_counter()
        X = df[FEATURE_COLUMNS]
        y = df["label"]
        y_fam = df["family"]
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.20, random_state=self.seed, stratify=y
        )

        self.rf = RandomForestClassifier(n_estimators=100, max_depth=11, min_samples_leaf=2, random_state=self.seed, n_jobs=-1)
        self.et = ExtraTreesClassifier(n_estimators=100, max_depth=12, min_samples_leaf=2, random_state=self.seed + 3, n_jobs=-1)
        self.gb = GradientBoostingClassifier(n_estimators=85, max_depth=4, learning_rate=0.08, random_state=self.seed)
        self.mlp = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("mlp", MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=240, early_stopping=True, random_state=self.seed)),
            ]
        )
        self.family_clf = RandomForestClassifier(n_estimators=80, max_depth=10, random_state=self.seed + 7, n_jobs=-1)

        self.rf.fit(X_train, y_train)
        self.et.fit(X_train, y_train)
        self.gb.fit(X_train, y_train)
        self.mlp.fit(X_train, y_train)
        self.family_clf.fit(X, y_fam)

        normal_train = X_train[y_train == 0]
        self.iso = IsolationForest(contamination=0.04, random_state=self.seed)
        self.iso.fit(normal_train)

        rf_p = self.rf.predict_proba(X_test)[:, 1]
        et_p = self.et.predict_proba(X_test)[:, 1]
        gb_p = self.gb.predict_proba(X_test)[:, 1]
        mlp_p = self.mlp.predict_proba(X_test)[:, 1]
        ens_p = (0.28 * rf_p) + (0.22 * et_p) + (0.28 * gb_p) + (0.22 * mlp_p)
        ens_pred = (ens_p >= 0.5).astype(int)

        self.normal_stats = {
            col: (round(float(normal_train[col].mean()), 3), round(float(normal_train[col].std()), 3))
            for col in FEATURE_COLUMNS
        }
        self.importances = {col: round(float(w), 4) for col, w in zip(FEATURE_COLUMNS, self.rf.feature_importances_)}
        self.metrics = {
            "version": f"v1.{self.retrain_count}",
            "train_samples": int(len(X_train)),
            "adversarial_samples_learned": len(self.adversarial_buffer),
            "known_families_count": len(self.known_families) - 1,
            "sigma_rules_count": len(self.sigma_rules),
            "train_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "rf_acc": round(float(accuracy_score(y_test, (rf_p >= 0.5).astype(int)) * 100.0), 2),
            "et_acc": round(float(accuracy_score(y_test, (et_p >= 0.5).astype(int)) * 100.0), 2),
            "gb_acc": round(float(accuracy_score(y_test, (gb_p >= 0.5).astype(int)) * 100.0), 2),
            "mlp_acc": round(float(accuracy_score(y_test, (mlp_p >= 0.5).astype(int)) * 100.0), 2),
            "ensemble_acc": round(float(accuracy_score(y_test, ens_pred) * 100.0), 2),
            "ensemble_f1": round(float(f1_score(y_test, ens_pred) * 100.0), 2),
            "ensemble_auc": round(float(roc_auc_score(y_test, ens_p) * 100.0), 2),
        }

    def _check_sigma_rules(self, features: dict[str, float]) -> dict[str, Any] | None:
        """Verifica se alguma Regra Comportamental Sigma auto-sintetizada dispara."""
        for rule in self.sigma_rules:
            matched = True
            for cond in rule["conditions"]:
                if float(features.get(cond["feature"], 0.0)) < float(cond["min_val"]):
                    matched = False
                    break
            if matched:
                rule["hits"] += 1
                return rule
        return None

    def synthesize_sigma_rule(self, features: dict[str, float], family: str) -> dict[str, Any] | None:
        """
        Auto-SOAR: analisa a telemetria real de uma ameaça inédita (Zero-Day ou Breach)
        e gera automaticamente uma Regra Comportamental Sigma ativa para conter variantes futuras!
        """
        if any(r["family"] == family for r in self.sigma_rules):
            return None

        conditions: list[dict[str, Any]] = []
        if features["vault_reads"] >= 1:
            conditions.append({"feature": "vault_reads", "min_val": 1.0})
        if features["unique_ports_probed"] >= 2:
            conditions.append({"feature": "unique_ports_probed", "min_val": 2.0})
        if features["child_procs_spawned"] >= 1:
            conditions.append({"feature": "child_procs_spawned", "min_val": 1.0})
        if features["loopback_net_pings"] >= 2:
            conditions.append({"feature": "loopback_net_pings", "min_val": 2.0})
        if features["files_touched"] >= 3:
            conditions.append({"feature": "files_touched", "min_val": 3.0})
        if features["dynamic_exec_flag"] >= 1 and features["ast_nodes"] >= 30:
            conditions.append({"feature": "dynamic_exec_flag", "min_val": 1.0})
            conditions.append({"feature": "ast_nodes", "min_val": 30.0})
        if features["max_window_entropy"] - features["file_entropy"] >= 0.70:
            conditions.append({"feature": "max_window_entropy", "min_val": round(features["max_window_entropy"] - 0.35, 2)})
            conditions.append({"feature": "entropy_variance", "min_val": 0.12})
        if features["cyclomatic_complexity"] >= 10 and features["opaque_predicates"] >= 1:
            conditions.append({"feature": "cyclomatic_complexity", "min_val": 9.0})
            conditions.append({"feature": "opaque_predicates", "min_val": 1.0})

        if not conditions:
            return None

        # Mantém as 2 condições mais específicas para evitar falsos positivos em tráfego normal!
        conditions = conditions[:2]
        rule_id = f"SIGMA-{len(self.sigma_rules) + 1:02d}"
        expr = " AND ".join(f"{c['feature']} >= {c['min_val']}" for c in conditions)
        rule = {
            "id": rule_id,
            "family": family,
            "title": f"Auto-Detect {family.replace('_', ' ').title()}",
            "expression": expr,
            "conditions": conditions,
            "hits": 0,
            "created_version": f"v1.{self.retrain_count + 1}",
        }
        self.sigma_rules.append(rule)
        return rule

    def add_adversarial_sample(self, features: dict[str, float], label: int, family: str = "normal") -> None:
        row: dict[str, Any] = {col: float(features[col]) for col in FEATURE_COLUMNS}
        row["label"] = int(label)
        row["family"] = family if label == 1 else "normal"
        self.adversarial_buffer.append(row)
        if label == 1:
            self.known_families.add(family)
        if len(self.adversarial_buffer) > 120:
            self.adversarial_buffer = self.adversarial_buffer[-120:]

    def retrain_adversarial(self, trigger_reason: str = "Manual [R]") -> dict[str, Any]:
        """
        Active Learning Online: incorpora amostras adversariais reais da batalha
        (com data augmentation controlado para generalização real) e retreina os 5 modelos!
        """
        before = dict(self.metrics)
        self.retrain_count += 1
        self.version += 1

        if self.adversarial_buffer:
            buf_df = pd.DataFrame(self.adversarial_buffer)
            aug_frames = [self.base_df]
            rng = np.random.default_rng(self.seed + self.retrain_count * 29)
            # Replicação ponderada com leve jitter realista para ensinar os novos Zero-Days aos 5 modelos
            for _ in range(12):
                noisy = buf_df.copy()
                for col in ("file_entropy", "max_window_entropy", "obfuscation_score", "sandbox_io_kb"):
                    noisy[col] = np.clip(noisy[col] + rng.normal(0.0, 0.05, len(noisy)), 0.0, None)
                aug_frames.append(noisy)
            combined = pd.concat(aug_frames, ignore_index=True)
        else:
            combined = self.base_df.copy()

        self._fit_all(combined)
        self.last_thought = (
            f"BLUE AI [{self.metrics['version']}] ({trigger_reason}): 5 modelos retreinados em {self.metrics['train_ms']} ms "
            f"com +{len(self.adversarial_buffer)} amostras reais! Famílias dominadas: {len(self.known_families) - 1}/7, "
            f"Regras Sigma ativas: {len(self.sigma_rules)}."
        )
        return {
            "before": before,
            "after": dict(self.metrics),
            "samples_incorporated": len(self.adversarial_buffer),
            "sigma_rules": list(self.sigma_rules),
        }

    def build_xai(self, features: dict[str, float]) -> list[dict[str, Any]]:
        scored: list[tuple[float, dict[str, Any]]] = []
        for col in FEATURE_COLUMNS:
            obs = float(features[col])
            mean, std = self.normal_stats[col]
            z = (obs - mean) / max(std, 0.05)
            impact = max(0.0, z) * max(0.03, self.importances.get(col, 0.03))
            severity = "CRÍTICO" if z >= 2.8 else ("ELEVADO" if z >= 1.4 else "NORMAL")
            scored.append(
                (
                    impact,
                    {
                        "feature": col,
                        "label": FEATURE_LABELS[col],
                        "observed": round(obs, 2),
                        "baseline_mean": round(mean, 2),
                        "z_score": round(z, 2),
                        "weight_pct": round(self.importances.get(col, 0.0) * 100.0, 1),
                        "severity": severity,
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:5]]

    def evaluate(
        self,
        features: dict[str, float],
        towers: dict[str, bool] | None = None,
        tower_levels: dict[str, int] | None = None,
        honeypot_active: bool = False,
        emp_active: bool = False,
    ) -> dict[str, Any]:
        """
        Inferência REAL nos 5 modelos + Classificador de Família + Regras Sigma,
        respeitando Torres ligadas, níveis de Upgrade (LVL 1..3), Honeypot e EMP!
        """
        active = towers or {
            "signature_wall": True,
            "entropy_ast_turret": True,
            "ml_council": True,
            "zeroday_sentinel": True,
        }
        levels = tower_levels or {
            "signature_wall": 1,
            "entropy_ast_turret": 1,
            "ml_council": 1,
            "zeroday_sentinel": 1,
        }

        t0 = time.perf_counter()
        sample_df = pd.DataFrame([features], columns=FEATURE_COLUMNS)

        rf_prob = float(self.rf.predict_proba(sample_df)[0][1])
        et_prob = float(self.et.predict_proba(sample_df)[0][1])
        gb_prob = float(self.gb.predict_proba(sample_df)[0][1])
        mlp_prob = float(self.mlp.predict_proba(sample_df)[0][1])
        iso_pred = int(self.iso.predict(sample_df)[0])
        iso_score = float(self.iso.decision_function(sample_df)[0])
        iso_anomaly = iso_pred == -1

        fam_probs = self.family_clf.predict_proba(sample_df)[0]
        fam_idx = int(np.argmax(fam_probs))
        pred_family = str(self.family_clf.classes_[fam_idx])
        pred_family_conf = round(float(fam_probs[fam_idx] * 100.0), 1)

        # Conselho supervisionado de 4 modelos heterogêneos
        supervised_prob = (0.28 * rf_prob) + (0.22 * et_prob) + (0.28 * gb_prob) + (0.22 * mlp_prob)

        # Limiar adaptativo melhora com upgrade da Torre ML Council (LVL 1: 0.52, LVL 2: 0.44, LVL 3: 0.36) + EMP!
        ml_lvl = int(levels.get("ml_council", 1))
        ml_threshold = max(0.32, 0.56 - (ml_lvl - 1) * 0.08 - (0.08 if emp_active else 0.0))

        # Torre 2 (Entropia/AST estática — ganha janela deslizante somente no LVL 3!)
        ent_lvl = int(levels.get("entropy_ast_turret", 1))
        static_score = 0.0
        if features["file_entropy"] >= 5.65:
            static_score += 0.55
        if features["obfuscation_score"] >= 0.45:
            static_score += 0.35
        if ent_lvl >= 2 and features["cyclomatic_complexity"] >= 10 and features["opaque_predicates"] >= 1:
            static_score += 0.45
        if ent_lvl >= 3 and (features["max_window_entropy"] - features["file_entropy"] >= 0.70):
            static_score += 0.70
        static_score = min(1.0, static_score)

        # Torre 4 (Zero-Day Sentinel: IsolationForest + correlação EDR/NDR — nível amplia sensibilidade!)
        zd_lvl = int(levels.get("zeroday_sentinel", 1))
        behavioral_signals = (
            (1 if features["vault_reads"] >= 1 else 0)
            + (1 if features["unique_ports_probed"] >= 2 else 0)
            + (1 if features["child_procs_spawned"] >= 1 else 0)
            + (1 if features["loopback_net_pings"] >= 2 else 0)
            + (1 if features["files_touched"] >= 3 else 0)
            + (1 if features["dynamic_exec_flag"] >= 1 and features["ast_nodes"] >= 30 else 0)
        )
        # No LVL 1 exige anomalia mais forte (permite que Zero-Days ultra-furtivos desafiem a v1.0!)
        zd_cutoff = -0.045 if zd_lvl == 1 else (-0.015 if zd_lvl == 2 else 0.01)
        zeroday_triggered = bool(iso_anomaly and iso_score <= zd_cutoff and behavioral_signals >= (2 if zd_lvl == 1 else 1))
        iso_risk = (
            min(0.95, max(0.66, 0.72 + abs(min(0.0, iso_score)) * 1.6))
            if iso_anomaly
            else max(0.02, 0.20 - max(0.0, iso_score) * 0.9)
        )

        # Regra Sigma auto-sintetizada pelo Auto-SOAR!
        sigma_hit = self._check_sigma_rules(features) if active.get("ml_council", True) or active.get("zeroday_sentinel", True) else None

        # Honeypot isca ameaças de rede/cofre (InfoStealer, Worm, C2)!
        honeypot_caught = bool(
            honeypot_active
            and (features["vault_reads"] >= 1 or features["loopback_net_pings"] >= 1 or features["unique_ports_probed"] >= 2)
        )

        triggered_by = "NONE"
        intercepted = False
        effective_risk = supervised_prob
        is_zeroday_catch = False

        if honeypot_caught:
            intercepted = True
            triggered_by = "HONEYPOT_DECOY"
            effective_risk = max(0.92, supervised_prob, iso_risk)
        elif sigma_hit is not None:
            intercepted = True
            triggered_by = f"SIGMA_SOAR:{sigma_hit['id']}"
            effective_risk = max(0.94, supervised_prob, iso_risk)
        elif active.get("ml_council", True) and supervised_prob >= ml_threshold:
            intercepted = True
            triggered_by = "ML_COUNCIL"
            effective_risk = max(supervised_prob, iso_risk if active.get("zeroday_sentinel", True) and iso_anomaly else 0.0)
        elif active.get("zeroday_sentinel", True) and zeroday_triggered:
            intercepted = True
            triggered_by = "ZERODAY_SENTINEL"
            is_zeroday_catch = True
            effective_risk = max(iso_risk, supervised_prob)
        elif active.get("entropy_ast_turret", True) and static_score >= 0.65 and features["ast_nodes"] > 0:
            intercepted = True
            triggered_by = "ENTROPY_TURRET"
            effective_risk = static_score
        else:
            if active.get("ml_council", True):
                effective_risk = supervised_prob
            elif active.get("zeroday_sentinel", True):
                effective_risk = iso_risk if iso_anomaly else supervised_prob * 0.45
            elif active.get("entropy_ast_turret", True):
                effective_risk = static_score

        if pred_family == "normal" and (intercepted or behavioral_signals >= 1):
            pred_family = "zero_day_unknown"
            pred_family_conf = round(max(62.0, effective_risk * 100.0), 1)

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        xai = self.build_xai(features)

        return {
            "intercepted": intercepted,
            "triggered_by": triggered_by,
            "is_zeroday_catch": is_zeroday_catch,
            "sigma_rule_hit": sigma_hit["id"] if sigma_hit else None,
            "predicted_family": pred_family,
            "predicted_family_conf": pred_family_conf,
            "ensemble_risk_pct": round(effective_risk * 100.0, 1),
            "council_votes": {
                "random_forest_pct": round(rf_prob * 100.0, 1),
                "extra_trees_pct": round(et_prob * 100.0, 1),
                "gradient_boosting_pct": round(gb_prob * 100.0, 1),
                "mlp_neural_pct": round(mlp_prob * 100.0, 1),
                "isolation_forest_anomaly": iso_anomaly,
                "isolation_forest_score": round(iso_score, 4),
                "static_turret_pct": round(static_score * 100.0, 1),
            },
            "rf_prob_pct": round(rf_prob * 100.0, 1),
            "iso_anomaly": iso_anomaly,
            "iso_score": round(iso_score, 4),
            "latency_ms": latency_ms,
            "xai": xai,
        }


def main() -> None:
    auto = "--auto" in sys.argv
    console.print(
        Panel.fit(
            "[bold blue]BLUE TEAM IA v3 — CONSELHO 5 MODELOS + ZERO-DAY REAL + AUTO-SOAR SIGMA[/bold blue]\n"
            "[white]RandomForest + ExtraTrees + GradientBoosting + MLP Neural Net + IsolationForest (14 features reais)[/white]",
            border_style="blue",
            box=box.DOUBLE,
        )
    )
    council = BlueEnsembleCouncil(seed=42)
    m = council.metrics
    table = Table(title=f"Benchmark dos 5 Modelos — Baseline {m['version']} ({m['train_ms']} ms)", box=box.ROUNDED)
    table.add_column("Modelo", style="bold cyan")
    table.add_column("Papel na Defesa", style="white")
    table.add_column("Acurácia Teste", justify="right", style="bold green")
    table.add_row("RandomForestClassifier (100 árvores)", "Supervisionado + XAI", f"{m['rf_acc']:.2f}%")
    table.add_row("ExtraTreesClassifier (100 árvores)", "Robustez Adversarial", f"{m['et_acc']:.2f}%")
    table.add_row("GradientBoostingClassifier (85 estágios)", "Fronteiras Sutis", f"{m['gb_acc']:.2f}%")
    table.add_row("MLPClassifier (64→32 neurônios)", "Rede Neural Profunda", f"{m['mlp_acc']:.2f}%")
    table.add_row("IsolationForest (4% contaminação)", "Caçador de Zero-Day", "Ativo (Anomalias)")
    table.add_row(
        "[bold]Conselho 5 Modelos + Atribuição Multi-Classe[/bold]",
        "Votação + Auto-SOAR Sigma",
        f"[bold]{m['ensemble_acc']:.2f}% (AUC {m['ensemble_auc']:.2f}%)[/bold]",
    )
    console.print(table)
    if not auto:
        input("\n[Pressione ENTER para encerrar...]")


if __name__ == "__main__":
    main()
