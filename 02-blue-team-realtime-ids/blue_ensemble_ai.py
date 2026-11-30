#!/usr/bin/env python3
"""
AI Cyber Duel — Módulo 02 (Blue Team IA): Conselho Heterogêneo de 4 Modelos + Retreino Adversarial
==================================================================================================
Motor defensivo avançado em `scikit-learn` inspirado em arquiteturas de pesquisa
de robustez adversarial (EMBER Stacked Ensembles + Adversarial Active Learning):

  - 4 Modelos Heterogêneos reais votando em tempo real:
      1. RandomForestClassifier       (Árvores supervisionadas + XAI global)
      2. GradientBoostingClassifier   (Boosting de alta precisão em fronteiras sutis)
      3. MLPClassifier + StandardScaler (Rede Neural Artificial Multi-Camadas real)
      4. IsolationForest              (Detector não supervisionado de Zero-Day)
  - 10 Features 100% REAIS extraídas por artefato:
      Entropia Global, Pico de Entropia em Janela Deslizante (captura Entropy Padding!),
      Variância de Entropia, Score Heurístico/AST, Nós AST, Complexidade Ciclomática
      de McCabe, Predicados Opacos, Execução/Decodificação Dinâmica, I/O Real em
      Sandbox (KB) e Pings TCP Loopback reais (127.0.0.1).
  - Retreino Adversarial Online (`retrain_adversarial()`): incorpora novas amostras
    adversariais observadas em batalha e retreina o conselho ao vivo em <0.5s!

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
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from sklearn.ensemble import (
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

OBFUSCATED_IDENT_RE = re.compile(r"\b(?:_[a-z]{1,8}|stage|chk|_pad_doc)_[a-z0-9]{2,}\b")
DECODE_PRIMITIVES = ("b85decode", "b64decode", "zlib.decompress", "base64", "exec(", "^")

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
    "loopback_net_pings",
]

FEATURE_LABELS: dict[str, str] = {
    "file_entropy": "Entropia de Shannon Global (bits/B)",
    "max_window_entropy": "Pico de Entropia em Janela 256B (Anti-Padding)",
    "entropy_variance": "Variância de Entropia entre Seções",
    "obfuscation_score": "Score Heurístico de Ofuscação / AST",
    "ast_nodes": "Nós da Árvore Sintática (AST)",
    "cyclomatic_complexity": "Complexidade Ciclomática (McCabe)",
    "opaque_predicates": "Predicados Opacos Detectados na AST",
    "dynamic_exec_flag": "Decodificação / Execução Dinâmica",
    "sandbox_io_kb": "I/O Real em Sandbox (KB)",
    "loopback_net_pings": "Pings TCP Loopback Reais (127.0.0.1)",
}


def compute_shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    return round(-sum((c / total) * math.log2(c / total) for c in counts.values()), 3)


def compute_windowed_entropy(data: bytes, window_size: int = 256, bins: int = 12) -> tuple[float, float, list[float]]:
    """
    Calcula o perfil de Entropia em janelas deslizantes ao longo do arquivo.
    Essa técnica defensiva real derrota ataques de *Entropy Padding*, pois o bloco
    cifrado continua exibindo um pico local de entropia > 6.0 mesmo quando o resto
    do arquivo é preenchido com texto comum!
    """
    if not data:
        return 0.0, 0.0, [0.0] * bins

    if len(data) <= window_size:
        ent = compute_shannon_entropy(data)
        return ent, 0.0, [ent] * bins

    step = max(64, (len(data) - window_size) // max(1, bins - 1))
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
) -> tuple[dict[str, float], dict[str, Any]]:
    """
    Extrai todas as 10 features 100% REAIS diretamente dos bytes, da AST Python
    e da telemetria real de sandbox (zero dados mockados).
    """
    global_ent = compute_shannon_entropy(raw_bytes)
    max_win_ent, ent_var, entropy_profile = compute_windowed_entropy(raw_bytes)

    ast_nodes = 0
    cyclomatic = 1
    while_loops = 0
    for_loops = 0
    opaque_predicates = 0
    dynamic_exec_flag = 0
    padding_vars = 0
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
                elif isinstance(node, ast.If):
                    if isinstance(node.test, ast.Compare):
                        if any(isinstance(op, (ast.Lt, ast.Eq, ast.NotEq)) for op in node.test.ops):
                            if any(
                                isinstance(sub, ast.Constant) and sub.value == 0
                                for sub in ast.walk(node.test)
                            ):
                                opaque_predicates += 1
                elif isinstance(node, ast.Call):
                    fn_name = ""
                    if isinstance(node.func, ast.Name):
                        fn_name = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        fn_name = node.func.attr
                    if fn_name in ("exec", "eval", "compile", "b85decode", "b64decode", "decompress"):
                        dynamic_exec_flag = 1
                elif isinstance(node, ast.Name) and (node.id.startswith("_pad_doc_") or node.id == "_pad_audit_table"):
                    padding_vars += 12 if node.id == "_pad_audit_table" else 1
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
        obf_score = round(
            min(
                1.0,
                max(
                    0.0,
                    (0.28 * primitive_score)
                    + (0.24 * blob_ratio)
                    + (0.23 * ident_score)
                    + (0.15 * opaque_score)
                    + (0.10 * pad_signal),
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
        "loopback_net_pings": float(loopback_net_pings),
    }
    meta = {
        "entropy_profile": entropy_profile,
        "while_loops": while_loops,
        "for_loops": for_loops,
        "padding_detected": padding_vars >= 6 or (max_win_ent - global_ent >= 1.05 and ent_var >= 0.25),
        "mitre_detected": _infer_mitre_tags(features, padding_vars),
    }
    return features, meta


def _infer_mitre_tags(features: dict[str, float], padding_vars: int) -> list[dict[str, str]]:
    tags: list[dict[str, str]] = []
    if features["obfuscation_score"] >= 0.25 or features["opaque_predicates"] >= 1:
        tags.append({"id": "T1027", "name": "Obfuscated Files or Information"})
    if features["max_window_entropy"] >= 5.8 and features["dynamic_exec_flag"] >= 1:
        tags.append({"id": "T1027.002", "name": "Software Packing / Compression"})
    if padding_vars >= 6 or (features["max_window_entropy"] - features["file_entropy"] >= 1.05):
        tags.append({"id": "T1027.001", "name": "Binary / Entropy Padding Evasion"})
    if features["dynamic_exec_flag"] >= 1:
        tags.append({"id": "T1059.006", "name": "Python Dynamic Execution"})
    if features["loopback_net_pings"] >= 1:
        tags.append({"id": "T1071.001", "name": "Application Layer Protocol (Loopback)"})
    if features["sandbox_io_kb"] >= 1.2 and features["ast_nodes"] >= 120:
        tags.append({"id": "T1083", "name": "Sandbox File Discovery/Write"})
    return tags


class BlueEnsembleCouncil:
    """
    Conselho Heterogêneo de 4 Modelos de ML (scikit-learn) com Active Learning
    e Retreino Adversarial em tempo real.
    """

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.version = 1
        self.retrain_count = 0
        self.adversarial_buffer: list[dict[str, float]] = []
        self.base_df = self._build_training_dataset(seed=seed)
        self.metrics: dict[str, Any] = {}
        self.normal_stats: dict[str, tuple[float, float]] = {}
        self.importances: dict[str, float] = {}
        self._fit_all(self.base_df)

    def _build_training_dataset(self, seed: int = 42) -> pd.DataFrame:
        rng = np.random.default_rng(seed)

        # 1) Scripts legítimos comuns
        n1 = 420
        normal_std = pd.DataFrame(
            {
                "file_entropy": np.clip(rng.normal(4.35, 0.38, n1), 2.8, 5.15),
                "max_window_entropy": np.clip(rng.normal(4.55, 0.38, n1), 3.0, 5.35),
                "entropy_variance": np.clip(rng.normal(0.03, 0.025, n1), 0.0, 0.14),
                "obfuscation_score": np.clip(rng.normal(0.03, 0.04, n1), 0.0, 0.15),
                "ast_nodes": np.clip(rng.normal(42, 18, n1), 8, 110),
                "cyclomatic_complexity": np.clip(rng.normal(3.2, 1.5, n1), 1, 9),
                "opaque_predicates": np.zeros(n1),
                "dynamic_exec_flag": np.zeros(n1),
                "sandbox_io_kb": np.clip(rng.normal(0.28, 0.18, n1), 0.0, 0.95),
                "loopback_net_pings": np.zeros(n1),
                "label": 0,
            }
        )

        # 2) Negativos difíceis: pacotes compactados legítimos (alta entropia UNIFORME, AST=0, rede=0, I/O de pacote real até ~5 KB)
        n2 = 260
        packed_ent = np.clip(rng.normal(7.45, 0.48, n2), 6.0, 7.99)
        normal_packed = pd.DataFrame(
            {
                "file_entropy": packed_ent,
                "max_window_entropy": np.clip(packed_ent - rng.uniform(0.0, 0.85, n2), 5.8, 7.8),
                "entropy_variance": np.clip(rng.normal(0.015, 0.015, n2), 0.0, 0.09),
                "obfuscation_score": np.clip(rng.normal(0.005, 0.012, n2), 0.0, 0.06),
                "ast_nodes": np.zeros(n2),
                "cyclomatic_complexity": np.zeros(n2),
                "opaque_predicates": np.zeros(n2),
                "dynamic_exec_flag": np.zeros(n2),
                "sandbox_io_kb": np.clip(rng.uniform(0.15, 5.2, n2), 0.05, 6.0),
                "loopback_net_pings": np.zeros(n2),
                "label": 0,
            }
        )

        # 3) Ataques polimórficos clássicos (XOR / Base64 / Base85 / Zlib / Junk)
        n3 = 320
        poly_ent = np.clip(rng.normal(6.22, 0.28, n3), 5.65, 7.5)
        attack_poly = pd.DataFrame(
            {
                "file_entropy": poly_ent,
                "max_window_entropy": np.clip(poly_ent + rng.uniform(0.05, 0.45, n3), 5.8, 7.9),
                "entropy_variance": np.clip(rng.normal(0.22, 0.12, n3), 0.04, 0.75),
                "obfuscation_score": np.clip(rng.normal(0.72, 0.14, n3), 0.35, 1.0),
                "ast_nodes": np.clip(rng.normal(250, 85, n3), 90, 520),
                "cyclomatic_complexity": np.clip(rng.normal(7.5, 3.0, n3), 2, 20),
                "opaque_predicates": rng.integers(0, 3, n3).astype(float),
                "dynamic_exec_flag": np.ones(n3),
                "sandbox_io_kb": np.clip(rng.normal(3.8, 1.8, n3), 0.9, 12.0),
                "loopback_net_pings": np.zeros(n3),
                "label": 1,
            }
        )

        # 4) Ataques AST metamórficos furtivos + AST Zlib + Adversarial Entropy Padding
        n4 = 240
        attack_ast = pd.DataFrame(
            {
                "file_entropy": np.concatenate([
                    np.clip(rng.normal(4.92, 0.18, 80), 4.4, 5.4),   # AST Opaque (baixa entropia)
                    np.clip(rng.normal(6.38, 0.16, 80), 5.9, 7.1),   # AST Zlib/B85
                    np.clip(rng.normal(5.05, 0.25, 80), 4.4, 5.55),  # Adversarial Entropy Padding
                ]),
                "max_window_entropy": np.concatenate([
                    np.clip(rng.normal(5.08, 0.18, 80), 4.6, 5.5),
                    np.clip(rng.normal(6.48, 0.16, 80), 6.0, 7.2),
                    np.clip(rng.normal(6.32, 0.22, 80), 5.75, 7.2),  # Pico na janela entrega o padding!
                ]),
                "entropy_variance": np.concatenate([
                    np.clip(rng.normal(0.06, 0.04, 80), 0.01, 0.22),
                    np.clip(rng.normal(0.18, 0.08, 80), 0.04, 0.45),
                    np.clip(rng.normal(0.68, 0.24, 80), 0.22, 1.65),  # Variância altíssima no padding!
                ]),
                "obfuscation_score": np.concatenate([
                    np.clip(rng.normal(0.38, 0.09, 80), 0.20, 0.65),
                    np.clip(rng.normal(0.66, 0.12, 80), 0.38, 0.96),
                    np.clip(rng.normal(0.62, 0.13, 80), 0.34, 0.95),
                ]),
                "ast_nodes": np.concatenate([
                    np.clip(rng.normal(380, 70, 80), 220, 620),
                    np.clip(rng.normal(36, 12, 80), 18, 90),
                    np.clip(rng.normal(240, 85, 80), 90, 540),
                ]),
                "cyclomatic_complexity": np.concatenate([
                    np.clip(rng.normal(17.0, 5.0, 80), 8, 34),
                    np.clip(rng.normal(2.5, 1.0, 80), 1, 6),
                    np.clip(rng.normal(8.5, 3.5, 80), 2, 22),
                ]),
                "opaque_predicates": np.concatenate([
                    rng.integers(3, 14, 80).astype(float),
                    np.zeros(80),
                    rng.integers(1, 6, 80).astype(float),
                ]),
                "dynamic_exec_flag": np.concatenate([np.zeros(80), np.ones(80), np.ones(80)]),
                "sandbox_io_kb": np.clip(rng.normal(2.8, 1.4, n4), 0.8, 10.0),
                "loopback_net_pings": np.concatenate([
                    np.ones(80),
                    np.ones(80),
                    rng.integers(0, 2, 80).astype(float),
                ]),
                "label": 1,
            }
        )

        df = pd.concat([normal_std, normal_packed, attack_poly, attack_ast], ignore_index=True)
        return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    def _fit_all(self, df: pd.DataFrame) -> None:
        t0 = time.perf_counter()
        X = df[FEATURE_COLUMNS]
        y = df["label"]
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.20, random_state=self.seed, stratify=y
        )

        self.rf = RandomForestClassifier(
            n_estimators=110,
            max_depth=11,
            min_samples_leaf=2,
            random_state=self.seed,
            n_jobs=-1,
        )
        self.gb = GradientBoostingClassifier(
            n_estimators=90,
            max_depth=4,
            learning_rate=0.08,
            random_state=self.seed,
        )
        self.mlp = Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "mlp",
                    MLPClassifier(
                        hidden_layer_sizes=(48, 24),
                        max_iter=260,
                        early_stopping=True,
                        random_state=self.seed,
                    ),
                ),
            ]
        )

        self.rf.fit(X_train, y_train)
        self.gb.fit(X_train, y_train)
        self.mlp.fit(X_train, y_train)

        normal_train = X_train[y_train == 0]
        self.iso = IsolationForest(contamination=0.05, random_state=self.seed)
        self.iso.fit(normal_train)

        # Avalia cada modelo no conjunto de teste inédito
        rf_p = self.rf.predict_proba(X_test)[:, 1]
        gb_p = self.gb.predict_proba(X_test)[:, 1]
        mlp_p = self.mlp.predict_proba(X_test)[:, 1]
        ens_p = (0.40 * rf_p) + (0.35 * gb_p) + (0.25 * mlp_p)
        ens_pred = (ens_p >= 0.5).astype(int)

        self.normal_stats = {
            col: (round(float(normal_train[col].mean()), 3), round(float(normal_train[col].std()), 3))
            for col in FEATURE_COLUMNS
        }
        self.importances = {
            col: round(float(w), 4) for col, w in zip(FEATURE_COLUMNS, self.rf.feature_importances_)
        }
        self.metrics = {
            "version": f"v1.{self.retrain_count}",
            "train_samples": int(len(X_train)),
            "adversarial_samples_learned": len(self.adversarial_buffer),
            "train_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "rf_acc": round(float(accuracy_score(y_test, (rf_p >= 0.5).astype(int)) * 100.0), 2),
            "gb_acc": round(float(accuracy_score(y_test, (gb_p >= 0.5).astype(int)) * 100.0), 2),
            "mlp_acc": round(float(accuracy_score(y_test, (mlp_p >= 0.5).astype(int)) * 100.0), 2),
            "ensemble_acc": round(float(accuracy_score(y_test, ens_pred) * 100.0), 2),
            "ensemble_f1": round(float(f1_score(y_test, ens_pred) * 100.0), 2),
            "ensemble_auc": round(float(roc_auc_score(y_test, ens_p) * 100.0), 2),
        }

    def add_adversarial_sample(self, features: dict[str, float], label: int) -> None:
        row = {col: float(features[col]) for col in FEATURE_COLUMNS}
        row["label"] = int(label)
        self.adversarial_buffer.append(row)
        if len(self.adversarial_buffer) > 80:
            self.adversarial_buffer = self.adversarial_buffer[-80:]

    def retrain_adversarial(self) -> dict[str, Any]:
        """
        Active Learning / Adversarial Retraining ao vivo: incorpora amostras
        capturadas na batalha (replicadas com leve jitter realista) e retreina
        RF + GradientBoosting + MLP + IsolationForest em tempo real!
        """
        before = dict(self.metrics)
        self.retrain_count += 1
        self.version += 1

        if self.adversarial_buffer:
            buf_df = pd.DataFrame(self.adversarial_buffer)
            # Reforça o aprendizado das amostras adversariais recém-observadas
            aug_frames = [self.base_df]
            rng = np.random.default_rng(self.seed + self.retrain_count * 17)
            for _ in range(4):
                noisy = buf_df.copy()
                for col in ("file_entropy", "max_window_entropy", "obfuscation_score", "sandbox_io_kb"):
                    noisy[col] = np.clip(noisy[col] + rng.normal(0.0, 0.04, len(noisy)), 0.0, None)
                aug_frames.append(noisy)
            combined = pd.concat(aug_frames, ignore_index=True)
        else:
            combined = self.base_df.copy()

        self._fit_all(combined)
        return {
            "before": before,
            "after": dict(self.metrics),
            "samples_incorporated": len(self.adversarial_buffer),
        }

    def build_xai(self, features: dict[str, float]) -> list[dict[str, Any]]:
        scored: list[tuple[float, dict[str, Any]]] = []
        for col in FEATURE_COLUMNS:
            obs = float(features[col])
            mean, std = self.normal_stats[col]
            z = (obs - mean) / max(std, 1e-4)
            impact = max(0.0, z) * max(0.02, self.importances[col])
            if z >= 2.8:
                severity = "CRÍTICO"
            elif z >= 1.4:
                severity = "ELEVADO"
            else:
                severity = "NORMAL"
            scored.append(
                (
                    impact,
                    {
                        "feature": col,
                        "label": FEATURE_LABELS[col],
                        "observed": round(obs, 2),
                        "baseline_mean": round(mean, 2),
                        "z_score": round(z, 2),
                        "weight_pct": round(self.importances[col] * 100.0, 1),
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
    ) -> dict[str, Any]:
        """
        Executa inferência REAL nos 4 modelos (RF, GradientBoosting, MLP Neural Net
        e IsolationForest) respeitando quais torres defensivas estão LIGADAS na Arena!
        """
        active = towers or {
            "signature_wall": True,
            "entropy_ast_turret": True,
            "ml_council": True,
            "zeroday_sentinel": True,
        }

        t0 = time.perf_counter()
        sample_df = pd.DataFrame([features], columns=FEATURE_COLUMNS)

        rf_prob = float(self.rf.predict_proba(sample_df)[0][1])
        gb_prob = float(self.gb.predict_proba(sample_df)[0][1])
        mlp_prob = float(self.mlp.predict_proba(sample_df)[0][1])
        iso_pred = int(self.iso.predict(sample_df)[0])
        iso_score = float(self.iso.decision_function(sample_df)[0])
        iso_anomaly = iso_pred == -1

        # Score estático da Torre 2 (Entropia Global + AST simples — vulnerável a Entropy Padding sozinha!)
        static_ent_score = 0.0
        if features["file_entropy"] >= 5.65:
            static_ent_score += 0.55
        if features["obfuscation_score"] >= 0.45:
            static_ent_score += 0.35
        if features["dynamic_exec_flag"] >= 1 and features["file_entropy"] >= 5.4:
            static_ent_score += 0.25
        static_ent_score = min(1.0, static_ent_score)

        # Conselho supervisionado real (3 modelos heterogêneos)
        supervised_prob = (0.40 * rf_prob) + (0.35 * gb_prob) + (0.25 * mlp_prob)

        # Score de anomalia não supervisionado (Torre 4 — Zero-Day Sentinel)
        iso_risk = (
            min(0.96, max(0.68, 0.72 + abs(min(0.0, iso_score)) * 1.4))
            if iso_anomaly
            else max(0.02, 0.22 - max(0.0, iso_score) * 0.9)
        )

        # Combina APENAS as torres atualmente ATIVAS na Arena (defesa em profundidade real!)
        triggered_by = "NONE"
        effective_risk = 0.0
        intercepted = False

        if active.get("ml_council", True) and supervised_prob >= 0.50:
            intercepted = True
            triggered_by = "ML_COUNCIL"
            effective_risk = max(supervised_prob, iso_risk if active.get("zeroday_sentinel", True) and iso_anomaly else 0.0)
        elif active.get("zeroday_sentinel", True) and (iso_anomaly and (features["loopback_net_pings"] >= 1 or features["obfuscation_score"] >= 0.18 or features["ast_nodes"] >= 120)):
            intercepted = True
            triggered_by = "ZERODAY_SENTINEL"
            effective_risk = max(iso_risk, supervised_prob)
        elif active.get("entropy_ast_turret", True) and static_ent_score >= 0.65 and features["ast_nodes"] > 0:
            intercepted = True
            triggered_by = "ENTROPY_TURRET"
            effective_risk = static_ent_score
        else:
            # Calcula risco visível mesmo quando torres estão desligadas ou liberam legítimo
            if active.get("ml_council", True):
                effective_risk = supervised_prob
            elif active.get("zeroday_sentinel", True):
                effective_risk = iso_risk if iso_anomaly else supervised_prob * 0.4
            elif active.get("entropy_ast_turret", True):
                effective_risk = static_ent_score
            else:
                effective_risk = supervised_prob

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        xai = self.build_xai(features)

        return {
            "intercepted": intercepted,
            "triggered_by": triggered_by,
            "ensemble_risk_pct": round(effective_risk * 100.0, 1),
            "council_votes": {
                "random_forest_pct": round(rf_prob * 100.0, 1),
                "gradient_boosting_pct": round(gb_prob * 100.0, 1),
                "mlp_neural_pct": round(mlp_prob * 100.0, 1),
                "isolation_forest_anomaly": iso_anomaly,
                "isolation_forest_score": round(iso_score, 4),
                "static_turret_pct": round(static_ent_score * 100.0, 1),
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
            "[bold blue]BLUE TEAM IA — CONSELHO HETEROGÊNEO DE 4 MODELOS + ACTIVE LEARNING[/bold blue]\n"
            "[white]RandomForest + GradientBoosting + MLP Neural Net + IsolationForest (10 features reais)[/white]",
            border_style="blue",
            box=box.DOUBLE,
        )
    )

    council = BlueEnsembleCouncil(seed=42)
    m = council.metrics
    table = Table(title=f"Benchmark dos 4 Modelos (Treino em {m['train_ms']} ms)", box=box.ROUNDED)
    table.add_column("Modelo", style="bold cyan")
    table.add_column("Tipo", style="white")
    table.add_column("Acurácia Teste", justify="right", style="bold green")
    table.add_row("RandomForestClassifier (110 árvores)", "Supervisionado + XAI", f"{m['rf_acc']:.2f}%")
    table.add_row("GradientBoostingClassifier (90 estágios)", "Boosting Supervisionado", f"{m['gb_acc']:.2f}%")
    table.add_row("MLPClassifier (48→24 neurônios)", "Rede Neural Artificial", f"{m['mlp_acc']:.2f}%")
    table.add_row("IsolationForest (5% contaminação)", "Não Supervisionado (Zero-Day)", "Ativo (Anomalias)")
    table.add_row("[bold]Conselho Ensemble Combinado[/bold]", "Votação Ponderada", f"[bold]{m['ensemble_acc']:.2f}% (AUC {m['ensemble_auc']:.2f}%)[/bold]")
    console.print(table)
    if not auto:
        input("\n[Pressione ENTER para encerrar...]")


if __name__ == "__main__":
    main()
