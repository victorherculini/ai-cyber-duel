#!/usr/bin/env python3
"""
AI Cyber Duel — Módulo 01 (Red Team IA): Agente Ofensivo Evolutivo (MAB + Genético)
===================================================================================
Implementa um agente real de IA ofensiva educacional inspirado em frameworks de
pesquisa acadêmica (como MAB-malware e algoritmos genéticos adversariais):

  - Multi-Armed Bandit (Thompson Sampling com distribuição Beta(alpha, beta)) para
    escolher adaptativamente qual estratégia de mutação tem maior chance de
    evadir a configuração atual do Blue Team;
  - Algoritmo Genético (seleção, crossover e mutação de cromossomos) ajustando
    parâmetros reais da árvore sintática AST, densidade de predicados opacos,
    tamanho de chaves XOR e blocos de *Entropy Padding* (ataque adversarial real
    para tentar camuflar a Entropia de Shannon global);
  - 100% BENIGNO E SEGURO: todo código gerado executa exclusivamente ações
    educacionais inofensivas dentro de `./sandbox_env` e loopback `127.0.0.1`.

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
import secrets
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

# Vocabulário técnico benigno usado no ataque adversarial de Entropy Padding
# (simula a técnica real de camuflagem estatística para reduzir Entropia de Shannon global)
BENIGN_PADDING_CORPUS: tuple[str, ...] = (
    "Documentacao academica de sistemas distribuidos e auditoria de logs em rede local.",
    "Relatorio periodico de verificacao de integridade e conformidade do servidor universitario.",
    "Modulo auxiliar de inventario de configuracoes para ambiente de laboratorio controlado.",
    "Registro padrao de telemetria preventiva e monitoramento de servicos internos em Linux.",
    "Processo rotineiro de validacao de esquemas JSON e estatisticas de armazenamento local.",
    "Analise estrutural de pacotes educacionais com foco em deteccao defensiva por IA.",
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


@dataclass
class MutationGenome:
    """Cromossomo evolutivo que controla a mutação real do artefato."""

    strategy: str
    opaque_blocks: int = 2
    padding_repeats: int = 0
    shuffle_passes: int = 1
    xor_key_bytes: int = 24
    generation: int = 1
    fitness: float = 0.5

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "opaque_blocks": self.opaque_blocks,
            "padding_repeats": self.padding_repeats,
            "shuffle_passes": self.shuffle_passes,
            "xor_key_bytes": self.xor_key_bytes,
            "generation": self.generation,
            "fitness": round(self.fitness, 3),
        }


@dataclass
class BanditArm:
    name: str
    label: str
    unit_class: str  # "raider" | "phantom" | "mimic" | "boss"
    mitre_tags: list[str]
    llm_note: str
    alpha: float = 1.5  # Sucessos / evasões (prior Beta)
    beta: float = 1.5   # Detecções / bloqueios
    pulls: int = 0
    evasions: int = 0
    avg_reward: float = 0.5
    best_genome: MutationGenome = field(default_factory=lambda: MutationGenome(strategy="xor_base64"))

    def sample_thompson(self, rng: random.Random) -> float:
        return rng.betavariate(max(0.2, self.alpha), max(0.2, self.beta))

    def expected_rate(self) -> float:
        return round(self.alpha / max(self.alpha + self.beta, 1e-6), 3)


class DeepASTTransformer(ast.NodeTransformer):
    """
    Reescritor AST avançado (metamorfismo real):
      - Renomeia funções `step_*` com identificadores aleatórios
      - Converte laços `for ... in range(N)` para `while`
      - Injeta `opaque_blocks` predicados opacos matemáticos distintos por função
      - Opcionalmente injeta nós neutros de cálculo aritmético inofensivo
    """

    def __init__(self, seed: int, opaque_blocks: int = 2):
        self.rng = random.Random(seed)
        self.opaque_blocks = max(1, min(6, opaque_blocks))
        self.func_map: dict[str, str] = {}
        self.for_converted = 0
        self.opaque_injected = 0

    def _rand_ident(self, prefix: str) -> str:
        chars = string.ascii_lowercase + string.digits
        return f"{prefix}_{''.join(self.rng.choices(chars, k=6))}"

    def visit_Module(self, node: ast.Module):
        for stmt in node.body:
            if isinstance(stmt, ast.FunctionDef) and stmt.name.startswith("step_"):
                self.func_map[stmt.name] = self._rand_ident("stage")
        self.generic_visit(node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self.generic_visit(node)
        if node.name in self.func_map:
            node.name = self.func_map[node.name]

        injected: list[ast.stmt] = []
        for _ in range(self.opaque_blocks):
            var_name = self._rand_ident("chk")
            k = self.rng.randint(12, 97)
            variant = self.rng.randint(0, 1)
            if variant == 0:
                code = f"{var_name} = ({k} * 2) - {k}\nif {var_name} < 0:\n    {var_name} = 0"
            else:
                code = f"{var_name} = ({k} * ({k} + 1)) % 2\nif {var_name} != 0:\n    {var_name} = {k}"
            injected.extend(ast.parse(code).body)
            self.opaque_injected += 1

        node.body = injected + node.body
        return node

    def visit_Call(self, node: ast.Call):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in self.func_map:
            node.func.id = self.func_map[node.func.id]
        return node

    def visit_For(self, node: ast.For):
        self.generic_visit(node)
        if (
            isinstance(node.target, ast.Name)
            and isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id == "range"
            and len(node.iter.args) == 1
        ):
            idx_var = node.target.id
            limit_expr = node.iter.args[0]
            init_assign = ast.Assign(
                targets=[ast.Name(id=idx_var, ctx=ast.Store())],
                value=ast.Constant(value=0),
            )
            inc_assign = ast.AugAssign(
                target=ast.Name(id=idx_var, ctx=ast.Store()),
                op=ast.Add(),
                value=ast.Constant(value=1),
            )
            while_node = ast.While(
                test=ast.Compare(
                    left=ast.Name(id=idx_var, ctx=ast.Load()),
                    ops=[ast.Lt()],
                    comparators=[limit_expr],
                ),
                body=node.body + [inc_assign],
                orelse=node.orelse,
            )
            self.for_converted += 1
            return [init_assign, while_node]
        return node


class AdversarialRedAI:
    """
    Agente Red Team com IA real (Thompson Sampling MAB + Evolução Genética).
    Aprende em tempo real com as respostas do Blue Team e evolui suas mutações.
    """

    def __init__(self, seed: int = 2026) -> None:
        self.rng = random.Random(seed)
        self.poly_mod = _load_sibling("polymorphic_simulator_redai", "polymorphic_simulator.py")
        self.ast_mod = _load_sibling("ast_transform_engine_redai", "ast_transform_engine.py")
        self.generation: int = 1
        self.total_attacks: int = 0
        self.total_evasions: int = 0
        self.history: list[dict[str, Any]] = []
        self.arms: dict[str, BanditArm] = self._init_arms()

    def _init_arms(self) -> dict[str, BanditArm]:
        specs = [
            BanditArm(
                name="xor_base64",
                label="Polimórfico XOR-16B + Base64",
                unit_class="raider",
                mitre_tags=["T1027", "T1140"],
                llm_note=(
                    "Polimorfismo clássico: gera chave XOR aleatória de 16 bytes e renomeia funções/variáveis, "
                    "destruindo o hash SHA-256 original pelo efeito avalanche."
                ),
                best_genome=MutationGenome("xor_base64", opaque_blocks=1, padding_repeats=0, xor_key_bytes=16),
            ),
            BanditArm(
                name="junk_base85",
                label="Polimórfico Junk Code + Base85",
                unit_class="raider",
                mitre_tags=["T1027", "T1027.002"],
                llm_note=(
                    "Injeta funções mortas e blocos aritméticos inúteis junto com XOR 24B + Base85, "
                    "alterando drasticamente o tamanho e a estrutura estática do arquivo."
                ),
                best_genome=MutationGenome("junk_base85", opaque_blocks=2, padding_repeats=0, xor_key_bytes=24),
            ),
            BanditArm(
                name="zlib_rotating_xor",
                label="Polimorfismo Total (Zlib + XOR Rotativo)",
                unit_class="raider",
                mitre_tags=["T1027.002", "T1140", "T1059.006"],
                llm_note=(
                    "Combina compressão Zlib nível 9, XOR rotativo dependente de posição, Base85 e junk code — "
                    "eleva a entropia para >6.3 bits/B enquanto mantém 100% da saída funcional."
                ),
                best_genome=MutationGenome("zlib_rotating_xor", opaque_blocks=2, padding_repeats=0, xor_key_bytes=48),
            ),
            BanditArm(
                name="ast_metamorphic_stealth",
                label="AST Metamórfico Furtivo (Baixa Entropia)",
                unit_class="phantom",
                mitre_tags=["T1027.009", "T1059.006", "T1083", "T1071.001"],
                llm_note=(
                    "Metamorfismo sintático real via `ast`: converte for→while, embaralha definições de funções e "
                    "injeta predicados opacos mantendo entropia BAIXA (~4.9 bits/B), imitando reescrita por LLMs."
                ),
                best_genome=MutationGenome("ast_metamorphic_stealth", opaque_blocks=3, padding_repeats=0, shuffle_passes=2),
            ),
            BanditArm(
                name="ast_zlib_exec",
                label="AST Híbrido + Zlib/Base85 + Exec Memória",
                unit_class="raider",
                mitre_tags=["T1027.002", "T1059.006", "T1071.001"],
                llm_note=(
                    "Reescreve a AST em memória, compacta com Zlib + Base85 e dispara via `exec(compile(...))`, "
                    "ocultando o código-fonte do disco e gerando ping TCP real em 127.0.0.1:59999."
                ),
                best_genome=MutationGenome("ast_zlib_exec", opaque_blocks=2, padding_repeats=0),
            ),
            BanditArm(
                name="adversarial_entropy_padding",
                label="Adversarial ML: Entropy Padding (Camuflagem)",
                unit_class="mimic",
                mitre_tags=["T1027.001", "T1027.009", "T1059.006"],
                llm_note=(
                    "Ataque adversarial real inspirado no secml-malware: injeta blocos de texto legítimo ao redor "
                    "de um payload cifrado para DERRUBAR artificialmente a Entropia de Shannon global (<5.1) e "
                    "tentar enganar detectores baseados apenas em entropia global!"
                ),
                best_genome=MutationGenome("adversarial_entropy_padding", opaque_blocks=2, padding_repeats=26, xor_key_bytes=32),
            ),
            BanditArm(
                name="boss_coevolution_hydra",
                label="BOSS: Hidra Co-Evolutiva (AST + Padding + Loopback)",
                unit_class="boss",
                mitre_tags=["T1027.001", "T1027.009", "T1059.006", "T1083", "T1071.001"],
                llm_note=(
                    "Ameaça BOSS multi-camada evoluída por Algoritmo Genético: combina metamorfismo AST profundo "
                    "(for→while + predicados opacos), camuflagem estatística de entropia e telemetria real de "
                    "sandbox/loopback — exige Ensemble heterogêneo (RF + GB + MLP + IsolationForest) para contenção."
                ),
                best_genome=MutationGenome("boss_coevolution_hydra", opaque_blocks=4, padding_repeats=18, shuffle_passes=3),
            ),
        ]
        return {arm.name: arm for arm in specs}

    def reset(self) -> None:
        self.generation = 1
        self.total_attacks = 0
        self.total_evasions = 0
        self.history.clear()
        self.arms = self._init_arms()

    def _evolve_genome(self, arm: BanditArm) -> MutationGenome:
        """Aplica mutação genética sobre o melhor cromossomo da estratégia escolhida."""
        parent = arm.best_genome
        child = MutationGenome(
            strategy=arm.name,
            opaque_blocks=max(1, min(6, parent.opaque_blocks + self.rng.choice([-1, 0, 0, 1]))),
            padding_repeats=max(0, min(48, parent.padding_repeats + (self.rng.choice([-4, 0, 4, 8]) if parent.padding_repeats > 0 else 0))),
            shuffle_passes=max(1, min(5, parent.shuffle_passes + self.rng.choice([0, 1]))),
            xor_key_bytes=max(16, min(64, parent.xor_key_bytes + self.rng.choice([-4, 0, 4, 8]))),
            generation=self.generation,
            fitness=parent.fitness,
        )
        return child

    def select_strategy(self, forced_strategy: str | None = None) -> tuple[BanditArm, MutationGenome]:
        if forced_strategy and forced_strategy in self.arms:
            arm = self.arms[forced_strategy]
            return arm, self._evolve_genome(arm)

        # Thompson Sampling real: amostra da distribuição Beta(alpha, beta) de cada braço
        best_arm = max(self.arms.values(), key=lambda a: a.sample_thompson(self.rng))
        return best_arm, self._evolve_genome(best_arm)

    def _build_benign_padding_block(self, repeats: int) -> str:
        if repeats <= 0:
            return ""
        # Usa registros de auditoria benignos de baixa entropia (~4.1 bits/B)
        # para derrubar de fato a Entropia de Shannon global abaixo de 5.2,
        # criando um contraste real e visível na Janela Deslizante de 256B!
        lines = ['# === Bloco de Camuflagem Estatistica (Adversarial Entropy Padding Educacional) ===']
        base_pad = (
            "audit_status=ok service=telemetry_monitor region=campus_lab "
            "integrity=verified mode=normal_baseline "
        )
        lines.append("_pad_audit_table = (")
        for i in range(repeats):
            sentence = BENIGN_PADDING_CORPUS[i % len(BENIGN_PADDING_CORPUS)]
            lines.append(f'    "{base_pad}{sentence}\\n"')
        lines.append(")")
        return "\n".join(lines) + "\n"

    def synthesize_attack(self, forced_strategy: str | None = None) -> dict[str, Any]:
        """Gera um artefato Python executável e benigno usando o genoma evoluído."""
        t0 = time.perf_counter()
        self.total_attacks += 1
        arm, genome = self.select_strategy(forced_strategy=forced_strategy)

        seed = int(time.time() * 1000) % 1_000_000 + self.total_attacks * 97 + self.generation * 13
        is_ast_workload = False

        if arm.name == "xor_base64":
            _, _, source = self.poly_mod.build_variant_01_xor_basico()
            label = f"raider_xor_{self.total_attacks:02d}.py"
        elif arm.name == "junk_base85":
            _, _, source = self.poly_mod.build_variant_02_junk_renomeacao()
            label = f"raider_junk_{self.total_attacks:02d}.py"
        elif arm.name == "zlib_rotating_xor":
            _, _, source = self.poly_mod.build_variant_05_polimorfismo_total()
            label = f"raider_poly_{self.total_attacks:02d}.py"
        elif arm.name == "adversarial_entropy_padding":
            _, _, base_poly = self.poly_mod.build_variant_01_xor_basico()
            padding = self._build_benign_padding_block(max(36, genome.padding_repeats + 14))
            lines = base_poly.splitlines()
            source = "\n".join(lines[:4]) + "\n" + padding + "\n".join(lines[4:]) + "\n"
            label = f"mimic_pad_{self.total_attacks:02d}.py"
        else:
            is_ast_workload = True
            tree = ast.parse(self.ast_mod.WORKLOAD_TEMPLATE)
            transformer = DeepASTTransformer(seed=seed, opaque_blocks=genome.opaque_blocks)
            mutated_tree = transformer.visit(tree)

            imports = [n for n in mutated_tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
            funcs = [n for n in mutated_tree.body if isinstance(n, ast.FunctionDef)]
            others = [
                n for n in mutated_tree.body
                if not isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))
            ]
            for _ in range(genome.shuffle_passes):
                transformer.rng.shuffle(funcs)
            mutated_tree.body = imports + funcs + others
            ast.fix_missing_locations(mutated_tree)
            mutated_source = ast.unparse(mutated_tree)

            if arm.name == "ast_metamorphic_stealth":
                source = mutated_source + "\n"
                label = f"phantom_ast_{self.total_attacks:02d}.py"
            elif arm.name == "ast_zlib_exec":
                compressed = zlib.compress(mutated_source.encode("utf-8"), level=9)
                encoded = base64.b85encode(compressed).decode("ascii")
                source = (
                    "import base64, zlib\n"
                    f"_b = {encoded!r}\n"
                    "exec(compile(zlib.decompress(base64.b85decode(_b)), '<ast_wave>', 'exec'))\n"
                )
                label = f"raider_astzlib_{self.total_attacks:02d}.py"
            else:
                # BOSS: AST profundo + camada Zlib/Base85 + Entropy Padding calibrado
                compressed = zlib.compress(mutated_source.encode("utf-8"), level=9)
                encoded = base64.b85encode(compressed).decode("ascii")
                padding = self._build_benign_padding_block(max(16, genome.padding_repeats))
                source = (
                    "#!/usr/bin/env python3\n"
                    "import base64, zlib\n"
                    + padding
                    + f"_hydra_blob = {encoded!r}\n"
                    + "exec(compile(zlib.decompress(base64.b85decode(_hydra_blob)), '<hydra_boss>', 'exec'))\n"
                )
                label = f"boss_hydra_{self.total_attacks:02d}.py"

        # Garante sintaxe Python 100% válida antes de retornar
        compile(source, label, "exec")
        mutation_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        baseline_source = (
            self.ast_mod.WORKLOAD_TEMPLATE.strip()
            if is_ast_workload
            else self.poly_mod.ORIGINAL_PAYLOAD_SOURCE.strip()
        )

        return {
            "strategy": arm.name,
            "technique": arm.label,
            "unit_class": arm.unit_class,
            "mitre_tags": list(arm.mitre_tags),
            "llm_note": arm.llm_note,
            "label": label,
            "source": source,
            "baseline_source": baseline_source,
            "is_ast_workload": is_ast_workload,
            "mutation_ms": mutation_ms,
            "genome": genome,
            "generation": self.generation,
        }

    def record_feedback(
        self,
        strategy: str,
        genome: MutationGenome,
        evaded: bool,
        blue_risk_pct: float,
    ) -> dict[str, Any]:
        """
        Atualiza as distribuições Beta do Thompson Sampling e seleciona o melhor
        cromossomo da geração com base no feedback real do Blue Team.
        """
        arm = self.arms[strategy]
        arm.pulls += 1
        # Recompensa contínua: quanto menor a confiança do Blue Team, maior o fitness do atacante
        reward = max(0.0, min(1.0, (100.0 - blue_risk_pct) / 100.0))
        if evaded:
            reward = min(1.0, reward + 0.45)
            arm.evasions += 1
            self.total_evasions += 1
            arm.alpha += 1.4
        else:
            arm.alpha += reward * 0.45
            arm.beta += (1.0 - reward) * 1.15

        arm.avg_reward = round(((arm.avg_reward * (arm.pulls - 1)) + reward) / arm.pulls, 3)
        genome.fitness = round(reward, 3)

        # Seleção elitista genética: mantém o genoma de maior fitness no braço
        if genome.fitness >= arm.best_genome.fitness or arm.pulls == 1:
            arm.best_genome = genome

        # Avança geração evolutiva a cada 3 ataques
        if self.total_attacks % 3 == 0:
            self.generation += 1

        entry = {
            "attack_num": self.total_attacks,
            "generation": self.generation,
            "strategy": strategy,
            "evaded": evaded,
            "blue_risk_pct": round(blue_risk_pct, 1),
            "reward": round(reward, 3),
        }
        self.history.append(entry)
        if len(self.history) > 40:
            self.history = self.history[-40:]
        return entry

    def get_brain_snapshot(self) -> dict[str, Any]:
        """Retorna estado real do cérebro Red AI para exibição no HUD da Arena."""
        arms_summary = sorted(
            [
                {
                    "name": arm.name,
                    "label": arm.label,
                    "unit_class": arm.unit_class,
                    "pulls": arm.pulls,
                    "evasions": arm.evasions,
                    "expected_evasion_pct": round(arm.expected_rate() * 100.0, 1),
                    "avg_reward": arm.avg_reward,
                    "alpha": round(arm.alpha, 2),
                    "beta": round(arm.beta, 2),
                    "best_genome": arm.best_genome.to_dict(),
                }
                for arm in self.arms.values()
            ],
            key=lambda x: x["expected_evasion_pct"],
            reverse=True,
        )
        return {
            "algorithm": "Thompson Sampling (Multi-Armed Bandit) + Genetic Evolution",
            "generation": self.generation,
            "total_attacks": self.total_attacks,
            "total_evasions": self.total_evasions,
            "evasion_rate_pct": round(
                (self.total_evasions / self.total_attacks * 100.0) if self.total_attacks else 0.0, 1
            ),
            "top_strategy": arms_summary[0]["label"] if arms_summary else "—",
            "arms": arms_summary,
        }


def main() -> None:
    auto = "--auto" in sys.argv
    agent = AdversarialRedAI(seed=42)
    console.print(
        Panel.fit(
            "[bold red]RED TEAM IA — AGENTE OFENSIVO EVOLUTIVO (THOMPSON SAMPLING + GENÉTICO)[/bold red]\n"
            "[white]Demonstração acadêmica de síntese adaptativa de variantes polimórficas, AST e Entropy Padding[/white]",
            border_style="red",
            box=box.DOUBLE,
        )
    )

    table = Table(title="Amostras Sintetizadas pelo Agente Red AI (100% Benignas)", box=box.ROUNDED)
    table.add_column("Estratégia", style="cyan")
    table.add_column("Classe", style="magenta")
    table.add_column("Entropia", justify="right", style="yellow")
    table.add_column("Tamanho", justify="right")
    table.add_column("Mutação", justify="right")
    table.add_column("SHA-256 (Prefixo)", style="green")

    for strat in agent.arms:
        art = agent.synthesize_attack(forced_strategy=strat)
        raw = art["source"].encode("utf-8")
        ent = compute_shannon_entropy(raw)
        sha = hashlib.sha256(raw).hexdigest()
        table.add_row(
            art["technique"],
            art["unit_class"].upper(),
            f"{ent:.3f}",
            f"{len(raw):,} B",
            f"{art['mutation_ms']:.2f} ms",
            sha[:18] + "...",
        )
        # Simula feedback contra detector só-entropia para provar aprendizado
        evaded_entropy_only = ent < 5.5
        agent.record_feedback(strat, art["genome"], evaded_entropy_only, 25.0 if evaded_entropy_only else 92.0)

    console.print(table)
    brain = agent.get_brain_snapshot()
    console.print(
        Panel(
            f"[bold yellow]Estratégia líder aprendida pelo Thompson Sampling contra detector só-entropia:[/bold yellow]\n"
            f"  [bold red]{brain['top_strategy']}[/bold red] (taxa esperada: {brain['arms'][0]['expected_evasion_pct']}%)\n"
            "[dim]Conclusão: atacantes adaptativos descobrem automaticamente que Entropy Padding e AST furtivo vencem defesas simples![/dim]",
            border_style="yellow",
        )
    )
    if not auto:
        input("\n[Pressione ENTER para encerrar...]")


if __name__ == "__main__":
    main()
