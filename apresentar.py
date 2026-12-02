#!/usr/bin/env python3
"""
AI Cyber Duel — Menu Interativo de Apresentação Ao Vivo
=======================================================
Central de comando para executar todos os módulos da demonstração com uma
única tecla no projetor (compatível com Linux Mint e Windows, Python 3.10+).

Uso:
  python3 apresentar.py
  python3 apresentar.py --auto
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import signal
import subprocess
import sys
from pathlib import Path


def _ensure_venv_runtime() -> None:
    """Se executado fora do .venv (sem `rich`), reexecuta automaticamente usando o `.venv` local."""
    try:
        import rich  # noqa: F401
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
        "[AI Cyber Duel] Módulo 'rich' não encontrado neste Python.\n"
        "Ative o ambiente virtual (.venv) ou execute:\n"
        "  Windows:    .\\.venv\\Scripts\\python.exe apresentar.py\n"
        "  Linux Mint: source .venv/bin/activate && python3 apresentar.py",
        file=sys.stderr,
    )
    sys.exit(1)


_ensure_venv_runtime()

from rich import box
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

console = Console()

ROOT_DIR = Path(__file__).resolve().parent
VARIANTS_DIR = ROOT_DIR / "01-red-team-polymorphic" / "generated_variants"
SANDBOX_DIR = ROOT_DIR / "sandbox_env"
QUARANTINE_DIR = ROOT_DIR / "quarantine"
TELEMETRY_CSV = ROOT_DIR / "02-blue-team-realtime-ids" / "telemetry_dataset.csv"
REPORT_PATH = ROOT_DIR / "RELATORIO_INCIDENTE_SOC.md"
DASHBOARD_PATH = ROOT_DIR / "dashboard_soc.png"

MENU_SCRIPTS: dict[str, tuple[str, Path, bool]] = {
    "1": (
        "Gerador Polimórfico Básico",
        ROOT_DIR / "01-red-team-polymorphic" / "polymorphic_simulator.py",
        True,
    ),
    "2": (
        "Teste no Antivírus Tradicional SHA-256",
        ROOT_DIR / "01-red-team-polymorphic" / "static_av_bypass_demo.py",
        True,
    ),
    "3": (
        "Treinar e Rodar IDS Defensivo com IA",
        ROOT_DIR / "02-blue-team-realtime-ids" / "train_and_detect_ids.py",
        True,
    ),
    "4": (
        "Motor Avançado de Mutação AST",
        ROOT_DIR / "01-red-team-polymorphic" / "ast_transform_engine.py",
        False,
    ),
    "5": (
        "Arena Ao Vivo Split-Screen",
        ROOT_DIR / "arena_duel_live.py",
        True,
    ),
    "7": (
        "Gráficos Visuais SOC (Terminal + dashboard_soc.png)",
        ROOT_DIR / "visual_analytics.py",
        True,
    ),
    "8": (
        "Arena Cyber Tower Defense v3 (7 Famílias Red RL vs. Blue 5-Modelos + Auto-SOAR)",
        ROOT_DIR / "web_arena.py",
        True,
    ),
}

AI_BENCHMARK_SCRIPTS: list[tuple[str, Path]] = [
    ("Red Team IA v3 Multi-Família (7 Ameaças × 5 Evasões • RL+MAB+CFG-Flat)", ROOT_DIR / "01-red-team-polymorphic" / "adversarial_red_ai.py"),
    ("Blue Team IA v3 (Conselho 5 Modelos + Zero-Day + Auto-SOAR Sigma)", ROOT_DIR / "02-blue-team-realtime-ids" / "blue_ensemble_ai.py"),
]

TEMP_ARTIFACTS: list[tuple[str, Path]] = [
    ("Variantes geradas (Red Team)", VARIANTS_DIR),
    ("Ambiente sandbox benigno", SANDBOX_DIR),
    ("Quarentena SOAR", QUARANTINE_DIR),
    ("Dataset de telemetria CSV", TELEMETRY_CSV),
    ("Relatório técnico SOC", REPORT_PATH),
    ("Dashboard gráfico SOC (PNG)", DASHBOARD_PATH),
]


def read_single_key(prompt: str) -> str:
    """
    Lê uma única tecla sem exigir ENTER quando em terminal interativo
    (Linux Mint via termios/tty e Windows via msvcrt). Em modo não-TTY,
    faz fallback transparente para input().
    """
    console.print(prompt, end="", highlight=False)
    sys.stdout.flush()

    if not sys.stdin.isatty():
        line = sys.stdin.readline()
        if not line:
            return "0"
        return line.strip()[:1]

    if sys.platform == "win32":
        import msvcrt

        ch = msvcrt.getwch()
        if ch in ("\x03", "\x04"):
            raise KeyboardInterrupt
        if ch in ("\x00", "\xe0"):
            _ = msvcrt.getwch()
            return ""
        console.print(ch if ch.isprintable() else "")
        return ch.strip()

    import termios
    import tty

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        ch = sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

    if ch in ("\x03", "\x04"):
        raise KeyboardInterrupt
    console.print(ch if ch.isprintable() else "")
    return ch.strip()


def wait_return_to_menu(auto_mode: bool) -> None:
    """Aguarda confirmação antes de voltar ao menu principal."""
    if auto_mode:
        return
    if sys.stdin.isatty():
        read_single_key("\n[dim]Pressione qualquer tecla para voltar ao menu...[/dim] ")
    else:
        input("\n[Pressione ENTER para voltar ao menu...]")


def render_menu(auto_mode: bool) -> None:
    """Desenha o painel principal do menu interativo adaptado à resolução do projetor."""
    console.clear()
    term_w, term_h = console.size.width, console.size.height

    poly_count = len(list(VARIANTS_DIR.glob("variante_*.py"))) if VARIANTS_DIR.exists() else 0
    quarantine_count = len(list(QUARANTINE_DIR.glob("*.py"))) if QUARANTINE_DIR.exists() else 0
    report_badge = "[bold green]OK[/bold green]" if REPORT_PATH.exists() else "[dim]Não gerado[/dim]"
    png_badge = "[bold green]OK[/bold green]" if DASHBOARD_PATH.exists() else "[dim]Não gerado[/dim]"
    mode_badge = "[bold yellow]AUTO (--auto)[/bold yellow]" if auto_mode else "[bold cyan]INTERATIVO[/bold cyan]"
    os_label = f"{platform.system()} | Python {platform.python_version()}"
    res_style = "green" if term_w >= 96 else "yellow"
    res_note = "" if term_w >= 96 else " (compacto)"

    console.print(
        Panel.fit(
            "[bold white]⚔ AI CYBER DUEL — CENTRAL DE APRESENTAÇÃO AO VIVO[/bold white]\n"
            f"[dim]{os_label}  •  Terminal: [{res_style}]{term_w}x{term_h}{res_note}[/{res_style}]  •  Modo: {mode_badge}[/dim]\n"
            f"[white]Variantes:[/white] [cyan]{poly_count}[/cyan]  |  "
            f"[white]Quarentena:[/white] [yellow]{quarantine_count}[/yellow]  |  "
            f"[white]Relatório SOC:[/white] {report_badge}  |  "
            f"[white]Dashboard PNG:[/white] {png_badge}\n"
            "[dim]Roteiro no palco: [bold yellow][1]→[2]→[3][/bold yellow] Clássico  •  [bold yellow][4]→[5]→[7][/bold yellow] AST + SO  •  [bold yellow][8][/bold yellow] Jogo Web  •  [bold yellow][9][/bold yellow] IA v3  •  [bold yellow][0][/bold yellow] Limpar[/dim]",
            border_style="blue",
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    menu_table = Table(
        title="Selecione a Etapa da Demonstração (1 tecla)",
        box=box.ROUNDED,
        header_style="bold white on dark_blue",
        show_lines=True,
        expand=term_w < 100,
    )
    menu_table.add_column("Tecla", justify="center", style="bold yellow", no_wrap=True)
    menu_table.add_column("Módulo / Ação", style="bold white")
    menu_table.add_column("Camada", style="cyan", no_wrap=True)

    menu_table.add_row("[1]", "Gerador Polimórfico Básico", "[red]Red Team[/red]")
    menu_table.add_row("[2]", "Teste no Antivírus Tradicional SHA-256", "[yellow]Defesa Legada[/yellow]")
    menu_table.add_row("[3]", "Treinar e Rodar IDS Defensivo com IA", "[blue]Blue Team (ML)[/blue]")
    menu_table.add_row("[4]", "Motor Avançado de Mutação AST", "[red]Red Team (AST)[/red]")
    menu_table.add_row("[5]", "Arena Ao Vivo Split-Screen", "[magenta]Duelo Real SO[/magenta]")
    menu_table.add_row("[6]", "Exibir Relatório Técnico Gerado (RELATORIO_INCIDENTE_SOC.md)", "[green]Relatório SOC[/green]")
    menu_table.add_row("[7]", "Gráficos Visuais SOC (Terminal + dashboard_soc.png)", "[cyan]Visual Analytics[/cyan]")
    menu_table.add_row("[8]", "Arena Cyber Tower Defense Web (localhost:8080 — IA vs. IA)", "[bold cyan]Cyber Game SOC[/bold cyan]")
    menu_table.add_row("[9]", "Benchmark Terminal Red AI (MAB) vs. Blue AI (4 Modelos)", "[bold magenta]IA Adversarial[/bold magenta]")
    menu_table.add_row("[0]", "Limpar artefatos temporários e sair", "[dim]Limpeza / Sair[/dim]")

    console.print()
    console.print(menu_table)


def run_module_script(choice: str, auto_mode: bool) -> int:
    """Executa o script selecionado usando o mesmo interpretador Python (sys.executable)."""
    title, script_path, supports_auto = MENU_SCRIPTS[choice]
    if not script_path.exists():
        console.print(
            Panel(
                f"[bold red]Arquivo não encontrado:[/bold red] [cyan]{script_path}[/cyan]",
                title="Erro de Caminho",
                border_style="red",
            )
        )
        return 1

    cmd = [sys.executable, str(script_path)]
    if auto_mode and supports_auto:
        cmd.append("--auto")

    console.print(
        f"\n[bold cyan]▶ Executando [{choice}] {title}...[/bold cyan]\n"
        f"[dim]Comando: {' '.join(cmd)}[/dim]\n"
    )
    proc = subprocess.Popen(cmd, cwd=str(ROOT_DIR))
    prev_sigterm = None

    def _forward_sigterm(_signum: int, _frame: object) -> None:
        if proc.poll() is None:
            proc.terminate()
        raise KeyboardInterrupt

    if hasattr(signal, "SIGTERM"):
        prev_sigterm = signal.signal(signal.SIGTERM, _forward_sigterm)

    try:
        rc = proc.wait()
        if rc != 0:
            console.print(
                f"\n[bold yellow]⚠ O módulo encerrou com código {rc}.[/bold yellow]"
            )
        return rc
    except KeyboardInterrupt:
        # Aguarda o processo filho (ex.: web_arena.py) concluir o shutdown limpo
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
        console.print("\n[yellow]Execução encerrada pelo apresentador (Ctrl+C).[/yellow]")
        return 0
    finally:
        if prev_sigterm is not None and hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, prev_sigterm)


def show_soc_report() -> None:
    """Renderiza o relatório técnico RELATORIO_INCIDENTE_SOC.md no terminal."""
    console.clear()
    if not REPORT_PATH.exists():
        console.print(
            Panel(
                "[bold yellow]O relatório técnico ainda não foi gerado.[/bold yellow]\n\n"
                "Execute primeiro a opção [bold magenta][5] Arena Ao Vivo Split-Screen[/bold magenta] "
                "para capturar telemetria real (`watchdog` + `psutil`) e gerar o arquivo "
                "[cyan]RELATORIO_INCIDENTE_SOC.md[/cyan].",
                title="Relatório SOC Ausente",
                border_style="yellow",
                box=box.ROUNDED,
            )
        )
        return

    content = REPORT_PATH.read_text(encoding="utf-8")
    console.print(
        Panel(
            Markdown(content),
            title=f"[bold green]Relatório Técnico SOC — {REPORT_PATH.name}[/bold green]",
            border_style="green",
            box=box.ROUNDED,
            padding=(1, 2),
        )
    )


def cleanup_artifacts() -> None:
    """Remove todos os artefatos temporários de demonstração antes de encerrar."""
    table = Table(
        title="Limpeza de Artefatos Temporários",
        box=box.ROUNDED,
        header_style="bold white on dark_blue",
    )
    table.add_column("Artefato", style="white")
    table.add_column("Caminho", style="cyan")
    table.add_column("Status", justify="center")

    for label, path in TEMP_ARTIFACTS:
        rel = str(path.relative_to(ROOT_DIR))
        if not path.exists():
            table.add_row(label, rel, "[dim]Já limpo[/dim]")
            continue
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            table.add_row(label, rel, "[bold green]✔ Removido[/bold green]")
        except OSError as exc:
            table.add_row(label, rel, f"[bold red]✖ Erro: {exc}[/bold red]")

    console.print()
    console.print(table)
    console.print(
        Panel.fit(
            "[bold green]✔ Ambiente limpo! Apresentação encerrada com segurança.[/bold green]",
            border_style="green",
        )
    )


def handle_choice(choice: str, auto_mode: bool) -> tuple[bool, int]:
    """Processa uma opção do menu. Retorna (continuar_loop, codigo_retorno)."""
    if choice in MENU_SCRIPTS:
        rc = run_module_script(choice, auto_mode)
        wait_return_to_menu(auto_mode)
        return True, rc
    if choice == "6":
        show_soc_report()
        wait_return_to_menu(auto_mode)
        return True, 0
    if choice == "9":
        rc_total = 0
        for label, script_path in AI_BENCHMARK_SCRIPTS:
            cmd = [sys.executable, str(script_path), "--auto"]
            console.print(f"\n[bold magenta]▶ {label}[/bold magenta]\n[dim]Comando: {' '.join(cmd)}[/dim]\n")
            res = subprocess.run(cmd, cwd=str(ROOT_DIR), check=False)
            if res.returncode != 0:
                rc_total = res.returncode
        wait_return_to_menu(auto_mode)
        return True, rc_total
    if choice == "0":
        cleanup_artifacts()
        return False, 0

    console.print(
        f"\n[bold red]Opção inválida:[/bold red] {choice!r}. Escolha uma tecla de [bold yellow]0[/bold yellow] a [bold yellow]9[/bold yellow]."
    )
    wait_return_to_menu(auto_mode)
    return True, 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Menu interativo de apresentação ao vivo do AI Cyber Duel."
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Passa --auto para os scripts executados (sem pausas internas).",
    )
    parser.add_argument(
        "--choice",
        choices=["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
        help="Executa uma única opção do menu e encerra (útil para testes automatizados).",
    )
    args = parser.parse_args()

    if args.choice is not None:
        _, rc = handle_choice(args.choice, auto_mode=True)
        sys.exit(rc)

    try:
        while True:
            render_menu(args.auto)
            choice = read_single_key("\n[bold cyan]Digite a tecla da opção [0-9]:[/bold cyan] ")
            keep_running, _ = handle_choice(choice, args.auto)
            if not keep_running:
                break
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Menu encerrado via Ctrl+C (artefatos preservados).[/yellow]")


if __name__ == "__main__":
    main()
