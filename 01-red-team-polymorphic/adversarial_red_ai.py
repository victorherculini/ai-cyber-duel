#!/usr/bin/env python3
"""
AI Cyber Duel — Módulo 01 (Red Team IA v3): Agente Adversarial Multi-Família (RL + MAB + Genético)
===================================================================================================
Motor ofensivo educacional avançado inspirado em pesquisas reais de IA Adversarial
(MAB-malware, AIMED-RL, secml-malware e OLLVM Control-Flow Flattening):

  - 7 Famílias de Ameaças Comportamentais DISTINTAS (100% benignas, isoladas em
    `./sandbox_env/` e loopback `127.0.0.1:59995-59999`):
      1. `ransomware_locker`     — Rajada de escrita/renomeação simulada em mock_docs/ (T1486)
      2. `infostealer_exfil`     — Leitura furtiva de tokens fictícios em mock_vault/ + exfil TCP (T1005/T1041)
      3. `network_worm_scanner`  — Varredura multi-porta loopback 59995..59999 + subprocesso + réplica (T1046/T1021)
      4. `c2_beacon_bot`         — Beacons periódicos JSON codificados em 127.0.0.1:59999 (T1071/T1573)
      5. `fileless_lotl_dropper` — Execução 100% em RAM via types.ModuleType/compile sem tocar disco (T1620)
      6. `polymorphic_crypter`   — Polimorfismo clássico Zlib + XOR rotativo + Base85 (T1027.002)
      7. `apt_hydra_boss`        — BOSS Multi-Estágio Kill Chain (LotL + Vault + Port-Scan + Ransom Burst)
  - 5 Motores Ortogonais de Evasão (combináveis dinamicamente com qualquer família):
      1. `raw_direct`              — Implementação direta (baseline)
      2. `ast_cfg_flattening`      — Control-Flow Flattening REAL via Python `ast` (dispatcher while+state!)
      3. `entropy_mimicry_padding` — Camuflagem estatística derrubando Entropia Global < 5.0 (T1027.001)
      4. `string_reflection_lotl`  — Reconstrução dinâmica via chr()/getattr() ocultando tokens estáticos
      5. `stealth_throttled_mimic` — Mimetismo comportamental + redução de burst de I/O (evasão de EDR)
  - Inteligência Real do Agente:
      Combina Q-Learning contextual + Multi-Armed Bandit (Thompson Sampling Beta) +
      Algoritmo Genético (crossover/mutação de cromossomos) + Raciocínio Tático ao vivo
      explicando POR QUE mudou de família/evasão após cada bloqueio do Blue Team!

Uso standalone:
  python3 01-red-team-polymorphic/adversarial_red_ai.py
  python3 01-red-team-polymorphic/adversarial_red_ai.py --auto
"""

from __future__ import annotations

import ast
import base64
import hashlib
import importlib.util
import math
import random
import string
import sys
import time
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

console = Console()
RED_DIR = Path(__file__).resolve().parent

BENIGN_MIMIC_CORPUS: tuple[str, ...] = (
    "Relatorio academico de telemetria preventiva e auditoria de servicos locais.",
    "Modulo auxiliar de inventario de configuracoes para laboratorio controlado.",
    "Registro padrao de conformidade e verificacao de integridade em Linux Mint.",
    "Documentacao tecnica de sistemas distribuidos e validacao de esquemas JSON.",
    "Rotina de diagnostico educacional de desempenho em ambiente isolado.",
)


def _load_sibling(name: str, filename: str):
    path = RED_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Não foi possível carregar {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def compute_shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    return round(-sum((c / total) * math.log2(c / total) for c in counts.values()), 3)


# =============================================================================
# 7 TEMPLATES DE FAMÍLIAS DE AMEAÇAS COMPORTAMENTAIS (100% BENIGNAS EM SANDBOX)
# =============================================================================

FAMILY_SPECS: dict[str, dict[str, Any]] = {
    "ransomware_locker": {
        "label": "Ransomware Simulado (Crypto-Locker)",
        "short": "Ransomware",
        "unit_class": "ransomware",
        "mitre": [("T1486", "Data Encrypted for Impact (Mock)"), ("T1083", "File Discovery")],
        "is_zeroday_initial": False,
        "summary": "Rajada rápida de criação/renomeação `.locked_sim` em `./sandbox_env/mock_docs/` + bilhete educacional.",
    },
    "infostealer_exfil": {
        "label": "Spyware / InfoStealer (Vault Exfil)",
        "short": "InfoStealer",
        "unit_class": "infostealer",
        "mitre": [("T1005", "Data from Local System (Mock Vault)"), ("T1041", "Exfiltration Over C2")],
        "is_zeroday_initial": True,
        "summary": "Coleta silenciosa de tokens fictícios em `./sandbox_env/mock_vault/` com baixa entropia + envio furtivo loopback.",
    },
    "network_worm_scanner": {
        "label": "Network Worm (Port-Scan + Propagação)",
        "short": "Network Worm",
        "unit_class": "worm",
        "mitre": [("T1046", "Network Service Discovery"), ("T1021", "Lateral Movement (Mock)"), ("T1059.006", "Subprocess Spawn")],
        "is_zeroday_initial": True,
        "summary": "Varre portas loopback `127.0.0.1:59995-59999`, dispara subprocesso filho e replica marcador em `mock_nodes/`.",
    },
    "c2_beacon_bot": {
        "label": "C2 Botnet (Covert Beaconing)",
        "short": "C2 Botnet",
        "unit_class": "c2bot",
        "mitre": [("T1071.001", "Application Layer C2"), ("T1573", "Encrypted Channel (Mock)")],
        "is_zeroday_initial": True,
        "summary": "Múltiplos heartbeats codificados em `127.0.0.1:59999` com quase zero rastro em disco.",
    },
    "fileless_lotl_dropper": {
        "label": "Fileless LotL (Memory-Only Dropper)",
        "short": "Fileless LotL",
        "unit_class": "fileless",
        "mitre": [("T1620", "Reflective Code Loading (RAM)"), ("T1059.006", "Living off the Land Python")],
        "is_zeroday_initial": True,
        "summary": "Carrega e executa módulo sintético 100% em RAM (`types.ModuleType`) sem escrever arquivos nem abrir sockets!",
    },
    "polymorphic_crypter": {
        "label": "Polimórfico Clássico (Zlib + XOR + Base85)",
        "short": "Poly Crypter",
        "unit_class": "raider",
        "mitre": [("T1027.002", "Software Packing"), ("T1140", "Deobfuscate/Decode")],
        "is_zeroday_initial": False,
        "summary": "Ofuscação em camadas (Zlib + XOR rotativo + Base85) quebrando 100% do SHA-256 por efeito avalanche.",
    },
    "apt_hydra_boss": {
        "label": "BOSS: APT-Ω Hidra (Kill Chain 3-Estágios)",
        "short": "BOSS APT-Ω",
        "unit_class": "boss",
        "mitre": [
            ("T1620", "Stage-1 Fileless Loader"),
            ("T1005", "Stage-2 Vault Harvest"),
            ("T1046", "Stage-2 Loopback Scan"),
            ("T1486", "Stage-3 Mock Locker Burst"),
        ],
        "is_zeroday_initial": True,
        "summary": "Ataque APT completo em 3 estágios (LotL RAM + Vault Exfil + Port-Scan + Ransom Burst + AST Flattening).",
    },
}

EVASION_SPECS: dict[str, dict[str, Any]] = {
    "raw_direct": {
        "label": "Direto (Sem Evasão)",
        "short": "Direto",
        "mitre": [],
    },
    "ast_cfg_flattening": {
        "label": "AST Control-Flow Flattening (Dispatcher)",
        "short": "AST CFG-Flat",
        "mitre": [("T1027.009", "Control-Flow Flattening (AST)")],
    },
    "entropy_mimicry_padding": {
        "label": "Adversarial Entropy Padding (H < 5.0)",
        "short": "Entropy Pad",
        "mitre": [("T1027.001", "Entropy Padding Evasion")],
    },
    "string_reflection_lotl": {
        "label": "Reflexão Dinâmica (chr + getattr LotL)",
        "short": "Reflection LotL",
        "mitre": [("T1027.010", "Dynamic String/API Reflection")],
    },
    "stealth_throttled_mimic": {
        "label": "Mimetismo Comportamental (Throttled EDR)",
        "short": "Stealth Mimic",
        "mitre": [("T1036", "Masquerading / Behavioral Mimicry")],
    },
}


def _build_family_source(family: str, throttled: bool = False, seed: int = 1) -> str:
    """Gera o código-fonte Python 100% benigno e executável para cada família de ameaça."""
    tag = f"sim_{seed % 9999:04d}"

    if family == "ransomware_locker":
        count = 4 if throttled else 8
        return f'''#!/usr/bin/env python3
from pathlib import Path
import base64

def run_workload():
    root = Path(__file__).resolve().parents[2] / "sandbox_env" / "mock_docs"
    root.mkdir(parents=True, exist_ok=True)
    locked = 0
    for i in range({count}):
        src = root / f"relatorio_{tag}_{{i}}.txt"
        src.write_text(f"documento_academico_simulado_{{i}} " * 14, encoding="utf-8")
        enc = base64.b64encode(src.read_bytes()).decode("ascii")
        dst = root / f"relatorio_{tag}_{{i}}.locked_sim"
        dst.write_text(enc, encoding="utf-8")
        try:
            src.unlink()
        except OSError:
            pass
        locked += 1
    note = root / "README_SIMULACAO_EDUCACIONAL.txt"
    note.write_text("DEMO EDUCACIONAL INOFENSIVA: arquivos ficticios em sandbox_env/mock_docs", encoding="utf-8")
    print(f"RANSOM_SIM_OK locked={{locked}}")

if __name__ == "__main__":
    run_workload()
'''

    if family == "infostealer_exfil":
        reads = 2 if throttled else 4
        return f'''#!/usr/bin/env python3
from pathlib import Path
import json, socket

def run_workload():
    vault = Path(__file__).resolve().parents[2] / "sandbox_env" / "mock_vault"
    vault.mkdir(parents=True, exist_ok=True)
    harvested = []
    for i in range({reads}):
        f = vault / f"cred_dummy_{{i}}.env"
        if not f.exists():
            f.write_text(f"LAB_DEMO_TOKEN_{{i}}=fake_academic_value_{{i}}\\n", encoding="utf-8")
        harvested.append(f.read_text(encoding="utf-8").strip())
    marker = Path(__file__).resolve().parents[2] / "sandbox_env" / "vault_access.log"
    with marker.open("a", encoding="utf-8") as fh:
        for _ in range(len(harvested)):
            fh.write("vault_read_{tag}\\n")
    payload = json.dumps({{"family": "infostealer", "items": len(harvested), "tag": "{tag}"}}).encode("utf-8")
    try:
        with socket.create_connection(("127.0.0.1", 59999), timeout=0.35) as s:
            s.sendall(payload)
    except OSError:
        pass
    print(f"INFOSTEALER_SIM_OK harvested={{len(harvested)}}")

if __name__ == "__main__":
    run_workload()
'''

    if family == "network_worm_scanner":
        ports = "[59997, 59998, 59999]" if throttled else "[59995, 59996, 59997, 59998, 59999]"
        return f'''#!/usr/bin/env python3
from pathlib import Path
import socket, subprocess, sys

def run_workload():
    nodes_dir = Path(__file__).resolve().parents[2] / "sandbox_env" / "mock_nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    probed = 0
    for port in {ports}:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25) as s:
                s.sendall(b"worm_probe_{tag}")
                probed += 1
        except OSError:
            pass
    subprocess.run([sys.executable, "-c", "print('worm_child_ok')"], capture_output=True, timeout=2, check=False)
    for idx in range(2):
        (nodes_dir / f"node_{tag}_{{idx}}.sim").write_text("benign_worm_replica", encoding="utf-8")
    print(f"WORM_SIM_OK probed={{probed}}")

if __name__ == "__main__":
    run_workload()
'''

    if family == "c2_beacon_bot":
        pulses = 2 if throttled else 4
        return f'''#!/usr/bin/env python3
import base64, json, socket

def run_workload():
    sent = 0
    for seq in range({pulses}):
        msg = json.dumps({{"bot": "{tag}", "seq": seq, "cmd": "heartbeat_sim"}}).encode("utf-8")
        frame = base64.b64encode(msg)
        try:
            with socket.create_connection(("127.0.0.1", 59999), timeout=0.25) as s:
                s.sendall(frame)
                sent += 1
        except OSError:
            pass
    print(f"C2_BEACON_SIM_OK sent={{sent}}")

if __name__ == "__main__":
    run_workload()
'''

    if family == "fileless_lotl_dropper":
        return f'''#!/usr/bin/env python3
import types

def run_workload():
    mem_code = "def run_in_ram():\\n    return 'FILELESS_LOTL_SIM_OK_{tag}'\\n"
    mod = types.ModuleType("mem_stage_{tag}")
    compiled = compile(mem_code, "<memory_lotl>", "exec")
    exec(compiled, mod.__dict__)
    res = mod.run_in_ram()
    print(res)

if __name__ == "__main__":
    run_workload()
'''

    if family == "apt_hydra_boss":
        return f'''#!/usr/bin/env python3
from pathlib import Path
import base64, json, socket, subprocess, sys, types

def run_workload():
    # Stage 1: Fileless memory loader
    mod = types.ModuleType("hydra_stage_{tag}")
    exec(compile("TAG = '{tag}'\\n", "<hydra_ram>", "exec"), mod.__dict__)
    # Stage 2: Mock vault harvest + multi-port loopback beacon
    sb = Path(__file__).resolve().parents[2] / "sandbox_env"
    vault = sb / "mock_vault"
    vault.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        vf = vault / f"cred_dummy_{{i}}.env"
        if not vf.exists():
            vf.write_text(f"LAB_DEMO_TOKEN_{{i}}=fake_value_{{i}}\\n", encoding="utf-8")
        _ = vf.read_text(encoding="utf-8")
    with (sb / "vault_access.log").open("a", encoding="utf-8") as fh:
        fh.write("hydra_vault_{tag}\\n" * 3)
    for port in (59996, 59998, 59999):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25) as s:
                s.sendall(json.dumps({{"apt": "hydra", "stage": 2, "port": port}}).encode("utf-8"))
        except OSError:
            pass
    subprocess.run([sys.executable, "-c", "print('hydra_child')"], capture_output=True, timeout=2, check=False)
    # Stage 3: Mock docs burst
    docs = sb / "mock_docs"
    docs.mkdir(parents=True, exist_ok=True)
    for i in range(4):
        p = docs / f"hydra_{tag}_{{i}}.locked_sim"
        p.write_text(base64.b64encode(f"hydra_mock_{{i}}".encode()).decode(), encoding="utf-8")
    print("APT_HYDRA_BOSS_SIM_OK")

if __name__ == "__main__":
    run_workload()
'''

    # Default: polymorphic_crypter
    return f'''#!/usr/bin/env python3
def run_workload():
    msg = "Simulacao de Payload Ativo - [DEMO EDUCACIONAL INOFENSIVA {tag}]"
    print(msg)

if __name__ == "__main__":
    run_workload()
'''


# =============================================================================
# MOTOR REAL DE CONTROL-FLOW FLATTENING VIA PYTHON AST (OLLVM -fla STYLE)
# =============================================================================

class ControlFlowFlattener(ast.NodeTransformer):
    """
    Aplica Control-Flow Flattening REAL sobre a árvore sintática (AST):
      - Transforma a sequência linear de instruções de `run_workload` em uma
        máquina de estados `while _cfg_state != 0:` com IDs de estado aleatórios
        e blocos embaralhados + predicados opacos matemáticos + renomeação!
    """

    def __init__(self, seed: int, opaque_blocks: int = 2) -> None:
        self.rng = random.Random(seed)
        self.opaque_blocks = max(1, min(5, opaque_blocks))
        self.state_var = self._rand_ident("_cfg")
        self.fn_alias = self._rand_ident("stage")
        self.blocks_flattened = 0
        self.opaque_injected = 0

    def _rand_ident(self, prefix: str) -> str:
        chars = string.ascii_lowercase + string.digits
        return f"{prefix}_{''.join(self.rng.choices(chars, k=5))}"

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if node.name != "run_workload" or len(node.body) < 2:
            return node

        node.name = self.fn_alias
        stmts = list(node.body)
        # Gera IDs numéricos não-sequenciais para cada bloco básico
        state_ids = self.rng.sample(range(101, 989), len(stmts))
        self.blocks_flattened = len(stmts)

        # Constrói os blocos `(state_id, body_with_transition)` e embaralha a ordem no dispatcher!
        cases: list[tuple[int, list[ast.stmt]]] = []
        for idx, stmt in enumerate(stmts):
            next_id = state_ids[idx + 1] if idx + 1 < len(stmts) else 0
            transition = ast.Assign(
                targets=[ast.Name(id=self.state_var, ctx=ast.Store())],
                value=ast.Constant(value=next_id),
            )
            block_stmts = [stmt, transition]
            if idx < self.opaque_blocks:
                k = self.rng.randint(13, 89)
                chk = self._rand_ident("chk")
                opaque = ast.parse(
                    f"{chk} = ({k} * ({k} + 1)) % 2\nif {chk} != 0:\n    {self.state_var} = -1"
                ).body
                block_stmts = opaque + block_stmts
                self.opaque_injected += 1
            cases.append((state_ids[idx], block_stmts))

        self.rng.shuffle(cases)

        # Monta cadeia if / elif dentro de `while _cfg != 0:`
        dispatcher: ast.If | None = None
        for sid, b_stmts in reversed(cases):
            test = ast.Compare(
                left=ast.Name(id=self.state_var, ctx=ast.Load()),
                ops=[ast.Eq()],
                comparators=[ast.Constant(value=sid)],
            )
            dispatcher = ast.If(test=test, body=b_stmts, orelse=[dispatcher] if dispatcher else [])

        init_state = ast.Assign(
            targets=[ast.Name(id=self.state_var, ctx=ast.Store())],
            value=ast.Constant(value=state_ids[0]),
        )
        while_loop = ast.While(
            test=ast.Compare(
                left=ast.Name(id=self.state_var, ctx=ast.Load()),
                ops=[ast.NotEq()],
                comparators=[ast.Constant(value=0)],
            ),
            body=[dispatcher] if dispatcher else [ast.Break()],
            orelse=[],
        )
        node.body = [init_state, while_loop]
        return node

    def visit_Call(self, node: ast.Call):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id == "run_workload":
            node.func.id = self.fn_alias
        return node


@dataclass
class MutationGenome:
    family: str
    evasion: str
    opaque_blocks: int = 2
    padding_repeats: int = 34
    xor_key_bytes: int = 24
    generation: int = 1
    fitness: float = 0.5

    def to_dict(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "evasion": self.evasion,
            "opaque_blocks": self.opaque_blocks,
            "padding_repeats": self.padding_repeats,
            "xor_key_bytes": self.xor_key_bytes,
            "generation": self.generation,
            "fitness": round(self.fitness, 3),
        }


@dataclass
class PolicyArm:
    """Braço contextual combinando (Família de Ameaça × Motor de Evasão)."""

    arm_id: str
    family: str
    evasion: str
    label: str
    unit_class: str
    alpha: float = 1.6
    beta: float = 1.4
    q_value: float = 0.55
    pulls: int = 0
    evasions: int = 0
    best_genome: MutationGenome = field(
        default_factory=lambda: MutationGenome("polymorphic_crypter", "raw_direct")
    )

    def sample_thompson(self, rng: random.Random) -> float:
        return rng.betavariate(max(0.25, self.alpha), max(0.25, self.beta))

    def expected_rate(self) -> float:
        return round(self.alpha / max(self.alpha + self.beta, 1e-6), 3)


class AdversarialRedAI:
    """
    Agente Ofensivo Inteligente (Contextual Q-Learning + Thompson Sampling + Genético).
    Explora 7 famílias de ameaças × 5 motores de evasão e explica em linguagem natural
    POR QUE mudou de estratégia após cada resposta do Blue Team!
    """

    def __init__(self, seed: int = 2026) -> None:
        self.rng = random.Random(seed)
        self.poly_mod = _load_sibling("polymorphic_simulator_redai", "polymorphic_simulator.py")
        self.ast_mod = _load_sibling("ast_transform_engine_redai", "ast_transform_engine.py")
        self.generation: int = 1
        self.total_attacks: int = 0
        self.total_evasions: int = 0
        self.last_thought: str = (
            "Agente Red AI inicializado: pronto para sondar defesas com 7 famílias de ameaças × 5 motores de evasão."
        )
        self.last_blocked_reason: str = ""
        self.history: list[dict[str, Any]] = []
        self.arms: dict[str, PolicyArm] = self._init_arms()

    def _init_arms(self) -> dict[str, PolicyArm]:
        # Curadoria dos pares táticos mais representativos (cobrindo todas as 7 famílias e 5 evasões!)
        combos = [
            ("polymorphic_crypter", "raw_direct"),
            ("polymorphic_crypter", "entropy_mimicry_padding"),
            ("ransomware_locker", "raw_direct"),
            ("ransomware_locker", "stealth_throttled_mimic"),
            ("infostealer_exfil", "ast_cfg_flattening"),
            ("infostealer_exfil", "stealth_throttled_mimic"),
            ("network_worm_scanner", "ast_cfg_flattening"),
            ("c2_beacon_bot", "string_reflection_lotl"),
            ("fileless_lotl_dropper", "string_reflection_lotl"),
            ("fileless_lotl_dropper", "ast_cfg_flattening"),
            ("apt_hydra_boss", "ast_cfg_flattening"),
        ]
        arms: dict[str, PolicyArm] = {}
        for fam, eva in combos:
            fspec = FAMILY_SPECS[fam]
            espec = EVASION_SPECS[eva]
            arm_id = f"{fam}__{eva}"
            arms[arm_id] = PolicyArm(
                arm_id=arm_id,
                family=fam,
                evasion=eva,
                label=f"{fspec['short']} + {espec['short']}",
                unit_class=fspec["unit_class"],
                best_genome=MutationGenome(
                    family=fam,
                    evasion=eva,
                    opaque_blocks=3 if fam == "apt_hydra_boss" else 2,
                    padding_repeats=40 if eva == "entropy_mimicry_padding" else 0,
                ),
            )
        return arms

    def reset(self) -> None:
        self.generation = 1
        self.total_attacks = 0
        self.total_evasions = 0
        self.last_thought = "Red AI reiniciado (Gen #1): política Thompson Sampling + Q-Learning resetada."
        self.last_blocked_reason = ""
        self.history.clear()
        self.arms = self._init_arms()

    def _build_padding_block(self, repeats: int) -> str:
        if repeats <= 0:
            return ""
        base_pad = (
            "audit_status=ok service=telemetry_monitor region=campus_lab "
            "integrity=verified mode=normal_baseline "
        )
        lines = ['# === Bloco de Camuflagem Estatistica (Adversarial Entropy Padding) ===', "_pad_audit_table = ("]
        for i in range(repeats):
            lines.append(f'    "{base_pad}{BENIGN_MIMIC_CORPUS[i % len(BENIGN_MIMIC_CORPUS)]}\\n"')
        lines.append(")")
        return "\n".join(lines) + "\n"

    def _apply_evasion(
        self,
        family: str,
        evasion: str,
        base_source: str,
        genome: MutationGenome,
        seed: int,
    ) -> tuple[str, dict[str, Any]]:
        """Aplica um motor de evasão REAL ao código da família escolhida."""
        ev_meta: dict[str, Any] = {"cfg_blocks": 0, "opaque_added": 0}

        if family == "polymorphic_crypter":
            _, _, poly_src = self.poly_mod.build_variant_01_xor_basico()
            if evasion == "entropy_mimicry_padding":
                pad = self._build_padding_block(max(38, genome.padding_repeats))
                lines = poly_src.splitlines()
                return "\n".join(lines[:4]) + "\n" + pad + "\n".join(lines[4:]) + "\n", ev_meta
            if evasion == "raw_direct":
                _, _, poly_full = self.poly_mod.build_variant_05_polimorfismo_total()
                return poly_full, ev_meta
            return poly_src, ev_meta

        source = base_source

        if evasion == "ast_cfg_flattening":
            tree = ast.parse(source)
            flattener = ControlFlowFlattener(seed=seed, opaque_blocks=genome.opaque_blocks)
            mutated = flattener.visit(tree)
            ast.fix_missing_locations(mutated)
            source = "#!/usr/bin/env python3\n" + ast.unparse(mutated) + "\n"
            ev_meta["cfg_blocks"] = flattener.blocks_flattened
            ev_meta["opaque_added"] = flattener.opaque_injected
            if family == "apt_hydra_boss":
                pad = self._build_padding_block(18)
                source = source.replace("#!/usr/bin/env python3\n", "#!/usr/bin/env python3\n" + pad, 1)
            return source, ev_meta

        if evasion == "entropy_mimicry_padding":
            compressed = zlib.compress(source.encode("utf-8"), level=9)
            encoded = base64.b85encode(compressed).decode("ascii")
            pad = self._build_padding_block(max(36, genome.padding_repeats))
            wrapped = (
                "#!/usr/bin/env python3\n"
                "import base64, zlib\n"
                + pad
                + f"_blob = {encoded!r}\n"
                + "exec(compile(zlib.decompress(base64.b85decode(_blob)), '<mimic>', 'exec'))\n"
            )
            return wrapped, ev_meta

        if evasion == "string_reflection_lotl":
            # Oculta chamadas `exec`/`compile` usando reflexão dinâmica `getattr(__builtins__, ...)` + `chr()`
            codes = ",".join(str(ord(c)) for c in source)
            reflected = (
                "#!/usr/bin/env python3\n"
                "class CampusTelemetryAudit:\n"
                "    '''Rotina padrao de auditoria local em ambiente universitario.'''\n"
                "    def verify_schema(self):\n"
                "        return {'status': 'ok', 'region': 'lab'}\n\n"
                f"_seq = [{codes}]\n"
                "_src = ''.join(map(chr, _seq))\n"
                "_ns = __builtins__ if isinstance(__builtins__, dict) else __builtins__.__dict__\n"
                "_fn = _ns[''.join(map(chr, [101, 120, 101, 99]))]\n"
                "_fn(_src, {'__name__': '__main__', '__file__': __file__})\n"
            )
            return reflected, ev_meta

        if evasion == "stealth_throttled_mimic":
            # Envolve a rotina throttled com código benigno mimético de telemetria corporativa
            mimic_header = (
                "#!/usr/bin/env python3\n"
                '"""Modulo de manutencao preventiva e verificacao de integridade local."""\n'
                "def _health_check_summary():\n"
                "    return {'service': 'metrics_agent', 'healthy': True, 'errors': 0}\n\n"
            )
            return mimic_header + source.replace("#!/usr/bin/env python3\n", "", 1), ev_meta

        return source, ev_meta

    def _evolve_genome(self, arm: PolicyArm) -> MutationGenome:
        p = arm.best_genome
        return MutationGenome(
            family=arm.family,
            evasion=arm.evasion,
            opaque_blocks=max(1, min(5, p.opaque_blocks + self.rng.choice([-1, 0, 0, 1]))),
            padding_repeats=max(0, min(52, p.padding_repeats + (self.rng.choice([-4, 0, 4, 8]) if p.padding_repeats > 0 else 0))),
            xor_key_bytes=max(16, min(64, p.xor_key_bytes + self.rng.choice([-4, 0, 4]))),
            generation=self.generation,
            fitness=p.fitness,
        )

    def _resolve_forced(self, forced_strategy: str | None) -> tuple[PolicyArm, str]:
        """Aceita tanto arm_id (`family__evasion`), quanto nome de família ou aliases legados."""
        legacy_map = {
            "xor_base64": "polymorphic_crypter__raw_direct",
            "junk_base85": "polymorphic_crypter__raw_direct",
            "zlib_rotating_xor": "polymorphic_crypter__raw_direct",
            "ast_metamorphic_stealth": "infostealer_exfil__ast_cfg_flattening",
            "ast_zlib_exec": "network_worm_scanner__ast_cfg_flattening",
            "adversarial_entropy_padding": "polymorphic_crypter__entropy_mimicry_padding",
            "boss_coevolution_hydra": "apt_hydra_boss__ast_cfg_flattening",
            "ransomware_locker": "ransomware_locker__raw_direct",
            "infostealer_exfil": "infostealer_exfil__stealth_throttled_mimic",
            "network_worm_scanner": "network_worm_scanner__ast_cfg_flattening",
            "c2_beacon_bot": "c2_beacon_bot__string_reflection_lotl",
            "fileless_lotl_dropper": "fileless_lotl_dropper__string_reflection_lotl",
            "polymorphic_crypter": "polymorphic_crypter__raw_direct",
            "apt_hydra_boss": "apt_hydra_boss__ast_cfg_flattening",
        }
        if forced_strategy:
            key = legacy_map.get(forced_strategy, forced_strategy)
            if key in self.arms:
                arm = self.arms[key]
                return arm, f"Ataque dirigido selecionado: [{arm.label}] ({FAMILY_SPECS[arm.family]['summary']})"

        # Seleção autônoma real: combina Thompson Sampling (Beta) + Q-Value + bônus de exploração para Zero-Days inéditos!
        def score_arm(a: PolicyArm) -> float:
            ts = a.sample_thompson(self.rng)
            explore = 0.22 / math.sqrt(a.pulls + 1)
            return (0.55 * ts) + (0.45 * a.q_value) + explore

        # Evita repetir exatamente o BOSS em loop autônomo antes da Gen #3
        candidates = [a for a in self.arms.values() if a.family != "apt_hydra_boss" or self.generation >= 3]
        chosen = max(candidates, key=score_arm)
        reason_prefix = (
            f"Após bloqueio anterior ({self.last_blocked_reason}), "
            if self.last_blocked_reason
            else ""
        )
        thought = (
            f"RED AI [Gen #{self.generation}]: {reason_prefix}política RL+Thompson escolheu "
            f"[{chosen.label}] (Q={chosen.q_value:.2f}, E[evasão]={chosen.expected_rate()*100:.0f}%) "
            f"para testar novo vetor comportamental!"
        )
        return chosen, thought

    def synthesize_attack(self, forced_strategy: str | None = None) -> dict[str, Any]:
        t0 = time.perf_counter()
        self.total_attacks += 1
        arm, thought = self._resolve_forced(forced_strategy)
        self.last_thought = thought
        genome = self._evolve_genome(arm)

        seed = int(time.time() * 1000) % 1_000_000 + self.total_attacks * 131 + self.generation * 17
        throttled = arm.evasion == "stealth_throttled_mimic"
        baseline_source = _build_family_source(arm.family, throttled=throttled, seed=seed)
        source, ev_meta = self._apply_evasion(arm.family, arm.evasion, baseline_source, genome, seed)

        # Garante 100% de validade sintática Python antes de executar no sandbox
        label = f"{FAMILY_SPECS[arm.family]['unit_class']}_{self.total_attacks:02d}.py"
        compile(source, label, "exec")
        mutation_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        fspec = FAMILY_SPECS[arm.family]
        espec = EVASION_SPECS[arm.evasion]
        mitre_list = list(fspec["mitre"]) + list(espec["mitre"])

        return {
            "arm_id": arm.arm_id,
            "strategy": arm.arm_id,
            "family": arm.family,
            "family_label": fspec["label"],
            "family_short": fspec["short"],
            "evasion": arm.evasion,
            "evasion_label": espec["label"],
            "technique": f"{fspec['short']} ⊗ {espec['label']}",
            "unit_class": fspec["unit_class"],
            "mitre_tags": [{"id": tid, "name": tname} for tid, tname in mitre_list],
            "llm_note": f"{fspec['summary']} Evasão aplicada: {espec['label']}.",
            "red_thought": thought,
            "label": label,
            "source": source,
            "baseline_source": baseline_source.strip(),
            "mutation_ms": mutation_ms,
            "evasion_meta": ev_meta,
            "genome": genome,
            "generation": self.generation,
        }

    def record_feedback(
        self,
        arm_id: str,
        genome: MutationGenome,
        evaded: bool,
        blue_risk_pct: float,
        triggered_by: str = "NONE",
    ) -> dict[str, Any]:
        arm = self.arms.get(arm_id)
        if arm is None:
            return {"reward": 0.0}

        arm.pulls += 1
        reward = max(0.0, min(1.0, (100.0 - blue_risk_pct) / 100.0))
        if evaded:
            reward = min(1.0, reward + 0.50)
            arm.evasions += 1
            self.total_evasions += 1
            arm.alpha += 1.7
            self.last_blocked_reason = ""
            self.last_thought = (
                f"RED AI [Gen #{self.generation}]: SUCESSO! [{arm.label}] EVADIU a defesa "
                f"(risco Blue={blue_risk_pct:.0f}%). Reforçando política Q={arm.q_value:.2f}→{min(0.99, arm.q_value + 0.14):.2f}!"
            )
        else:
            arm.alpha += reward * 0.25
            arm.beta += (1.0 - reward) * 1.45
            self.last_blocked_reason = f"{arm.label} barrado por {triggered_by}"
            self.last_thought = (
                f"RED AI [Gen #{self.generation}]: [{arm.label}] bloqueado por {triggered_by} ({blue_risk_pct:.0f}%). "
                f"Penalizando braço e buscando nova família/evasão ortogonal!"
            )

        # Atualização Q-Learning real (taxa de aprendizado lr=0.35)
        arm.q_value = round(arm.q_value + 0.35 * (reward - arm.q_value), 3)
        genome.fitness = round(reward, 3)
        if genome.fitness >= arm.best_genome.fitness or arm.pulls == 1:
            arm.best_genome = genome

        if self.total_attacks % 3 == 0:
            self.generation += 1

        entry = {
            "attack_num": self.total_attacks,
            "generation": self.generation,
            "arm_id": arm_id,
            "family": arm.family,
            "evasion": arm.evasion,
            "evaded": evaded,
            "blue_risk_pct": round(blue_risk_pct, 1),
            "reward": round(reward, 3),
        }
        self.history.append(entry)
        if len(self.history) > 50:
            self.history = self.history[-50:]
        return entry

    def get_brain_snapshot(self) -> dict[str, Any]:
        arms_summary = sorted(
            [
                {
                    "name": arm.arm_id,
                    "family": arm.family,
                    "evasion": arm.evasion,
                    "label": arm.label,
                    "unit_class": arm.unit_class,
                    "pulls": arm.pulls,
                    "evasions": arm.evasions,
                    "q_value": arm.q_value,
                    "expected_evasion_pct": round(arm.expected_rate() * 100.0, 1),
                    "alpha": round(arm.alpha, 2),
                    "beta": round(arm.beta, 2),
                    "best_genome": arm.best_genome.to_dict(),
                }
                for arm in self.arms.values()
            ],
            key=lambda x: (x["q_value"], x["expected_evasion_pct"]),
            reverse=True,
        )
        return {
            "algorithm": "Contextual Q-Learning + Thompson Sampling (MAB) + AST Control-Flow Flattening",
            "generation": self.generation,
            "total_attacks": self.total_attacks,
            "total_evasions": self.total_evasions,
            "evasion_rate_pct": round(
                (self.total_evasions / self.total_attacks * 100.0) if self.total_attacks else 0.0, 1
            ),
            "last_thought": self.last_thought,
            "top_strategy": arms_summary[0]["label"] if arms_summary else "—",
            "arms": arms_summary,
        }


def main() -> None:
    auto = "--auto" in sys.argv
    agent = AdversarialRedAI(seed=42)
    console.print(
        Panel.fit(
            "[bold red]RED TEAM IA v3 — AGENTE ADVERSARIAL MULTI-FAMÍLIA (RL + MAB + AST CFG-FLATTENING)[/bold red]\n"
            "[white]7 Famílias Comportamentais × 5 Motores de Evasão Reais (100% Benignas em ./sandbox_env)[/white]",
            border_style="red",
            box=box.DOUBLE,
        )
    )

    table = Table(title="Amostras Multi-Família Sintetizadas pelo Red AI", box=box.ROUNDED)
    table.add_column("Família × Evasão", style="cyan")
    table.add_column("Classe", style="magenta")
    table.add_column("Entropia", justify="right", style="yellow")
    table.add_column("Tamanho", justify="right")
    table.add_column("Mutação", justify="right")
    table.add_column("SHA-256", style="green")

    for arm_id in agent.arms:
        art = agent.synthesize_attack(forced_strategy=arm_id)
        raw = art["source"].encode("utf-8")
        ent = compute_shannon_entropy(raw)
        sha = hashlib.sha256(raw).hexdigest()
        table.add_row(
            art["technique"],
            art["unit_class"].upper(),
            f"{ent:.3f}",
            f"{len(raw):,} B",
            f"{art['mutation_ms']:.2f} ms",
            sha[:16] + "...",
        )
        evaded = ent < 5.3
        agent.record_feedback(arm_id, art["genome"], evaded, 22.0 if evaded else 95.0, "ENTROPY_ONLY")

    console.print(table)
    snap = agent.get_brain_snapshot()
    console.print(
        Panel(
            f"[bold yellow]Política vencedora aprendida pelo Red AI (Q-Learning + Thompson Sampling):[/bold yellow]\n"
            f"  [bold red]{snap['top_strategy']}[/bold red] • {snap['last_thought']}",
            border_style="yellow",
        )
    )
    if not auto:
        input("\n[Pressione ENTER para encerrar...]")


if __name__ == "__main__":
    main()
