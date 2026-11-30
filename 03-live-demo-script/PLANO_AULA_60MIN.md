# 🎓 Plano de Aula & Roteiro Cronometrado de 1 Hora (`50–60 min`) — `ai-cyber-duel`

> **Disciplina:** Sistemas de Segurança da Informação (Seminário Universitário Prático)
> **Duração Total:** 50 a 60 minutos (5 atos estruturados + demonstrações ao vivo sem slides)
> **Ambiente Alvo:** **Linux Mint 100% sem `sudo`** (espaço de usuário) ou GitHub Codespaces (Plano B)

---

## 🛠️ Pré-Voo no Laboratório (3 Minutos Antes — Linux Mint sem `sudo`)

Execute exatamente este bloco no terminal do Linux Mint da sala (zero privilégios administrativos necessários):

```bash
git clone https://github.com/victorherculini/ai-cyber-duel.git
cd ai-cyber-duel
python3 -m venv .venv || (python3 -m pip install --user virtualenv && python3 -m virtualenv .venv)
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
export TERM=xterm-256color
clear
python3 apresentar.py
```

- **Se o `pip` não vier instalado na máquina:** execute antes de criar o `.venv`:
  ```bash
  curl -sS https://bootstrap.pypa.io/get-pip.py | python3 - --user
  ```
- **Plano B (Emergência em 1 Clique):** no repositório do GitHub, clique em **`<> Code → Codespaces → Create codespace on main`** — tudo sobe pronto em ~1 minuto no navegador.
- **Ajuste de projetor:** aumente a fonte do terminal com `Ctrl + Shift + +` até ficar legível no fundo da sala (mantenha largura `>= 96` colunas no topo do `apresentar.py` para o Split-Screen lado a lado).

---

## ⏱️ Visão Geral do Cronograma (59 Minutos)

| Ato | Tempo | Foco Principal | Ferramenta / Teclas no Projetor |
| :---: | :---: | :--- | :--- |
| **Ato 1** | `00–10 min` *(10m)* | Fundamentos, Efeito Avalanche & Arquitetura | Navegador no GitHub ([`README.md`](../README.md)) |
| **Ato 2** | `10–22 min` *(12m)* | Red Team no Terminal + Inspeção de AST Real | `apresentar.py` → `[1]`, `[2]`, `[4]` + inspeção em `generated_variants/` |
| **Ato 3** | `22–34 min` *(12m)* | Blue Team, Telemetria Real SO & Gráficos SOC | `apresentar.py` → `[3]`, `[5]`, `[6]`, `[7]` (`dashboard_soc.png`) |
| **Ato 4** | `34–49 min` *(15m)* | Grand Finale: Cyber Tower Defense IA vs. IA | `apresentar.py` → `[8]` (Campanha W1–W5 BOSS, Auto-Duelo, `[Q/W/E/D]`, `[R]`, `[T]`, `[C]`, `[F]`) |
| **Ato 5** | `49–59 min` *(10m)* | Debate Técnico, Ética em Sandbox & Banca | Q&A + [`PERGUNTAS_PROFESSOR.md`](./PERGUNTAS_PROFESSOR.md) + `[0]` Limpeza |

---

## 🗺️ Ato 1 (00–10 min) — Teoria Visual no GitHub (`README.md`)

**Objetivo pedagógico:** Nivelar a turma sobre por que assinaturas estáticas quebram diante de polimorfismo/LLMs e introduzir a mudança de paradigma para detecção estatística e comportamental.

### Roteiro na Tela
1. **(00–03 min) Abertura & Escopo Ético:** apresente o repositório aberto no GitHub (`Ctrl + +` para 125%–150%) explicando que não haverá slides — todo o conceito será provado ao vivo com código 100% benigno em sandbox local (`./sandbox_env/` e loopback `127.0.0.1`).
2. **(03–06 min) Tabela Comparativa:** percorra linha a linha **Antivírus Tradicional (SHA-256)** vs. **IDS/EDR com IA (Entropia + Comportamento)**, destacando:
   - *Efeito avalanche:* 1 único bit alterado gera um hash completamente inédito.
   - *Falsos positivos:* por que olhar apenas entropia bloquearia instaladores `.zip`/`.pkg` legítimos.
   - *XAI (Explicabilidade):* por que um analista SOC precisa saber *quais features* dispararam o alerta.
3. **(06–10 min) Diagrama Mermaid ("Arquitetura do Duelo"):** trace com o cursor o fluxo **Red Team → Defesa Legada (0% detecção nas variantes) → Blue Team com Machine Learning (100% detecção)** e faça a transição para o terminal.

---

## 🔴 Ato 2 (10–22 min) — Red Team no Terminal & Árvore Sintática Real (`[1]`, `[2]`, `[4]`)

**Objetivo pedagógico:** Provar empiricamente que polimorfismo e metamorfismo AST destroem a detecção estática preservando exatamente o mesmo comportamento.

### Passo a Passo no Terminal (`python3 apresentar.py`)
1. **(10–14 min) Tecla `[1]` — Gerador Polimórfico Básico (`polymorphic_simulator.py`):**
   - **Pausa 1 (`payload_original.py`):** aponte o SHA-256 determinístico e a Entropia de Shannon normal (`~4.73 bits/B`).
   - **Pausa 2 (5 Variantes):** destaque os 6 hashes 100% únicos (XOR simples/duplo/rotativo, *junk code*, renomeação, Zlib + Base85) e o salto de entropia (`> 6.0 bits/B`).
   - **Pausa 3 (Equivalência Funcional):** mostre o trecho ofuscado da Variante 5 gerando exatamente a mesma saída `"Simulacao de Payload Ativo"` do original.
2. **(14–17 min) Tecla `[2]` — Antivírus Tradicional SHA-256 (`static_av_bypass_demo.py`):**
   - Mostre o banco de assinaturas carregado com o hash do `payload_original.py`.
   - Rode a varredura e deixe o veredito em tela: **Original 1/1 bloqueado (100%)** vs. **Variantes Polimórficas 0/5 (0% — evasão total)**.
3. **(17–22 min) Tecla `[4]` — Motor Avançado de Mutação AST (`ast_transform_engine.py`) + Inspeção Real em Disco:**
   - Execute `[4]` para gerar as ondas AST (`wave_01_variant_01.py` até `wave_03_variant_02.py`).
   - **Destaque científico crucial:** aponte que nas ondas ímpares (`AST Shuffle + For->While + Opaque Predicates`), a entropia cai de volta para **`~4.93 bits/B`** (faixa de código comum!) enquanto o SHA-256 continua 100% inédito — mostrando exatamente o tipo de reescrita semântica que **LLMs** automatizam hoje.
   - *(Momento "prova real" no terminal — abra um 2º terminal ou após `[4]`):* exiba um arquivo mutado real gerado em `generated_variants/`:
     ```bash
     head -n 45 01-red-team-polymorphic/generated_variants/wave_01_variant_01.py
     ```
   - Aponte diretamente para a turma no código projetado:
     - Funções renomeadas dinamicamente (`stage_xxxxxx`) e reordenadas na árvore;
     - O laço `for idx in range(3):` reescrito pelo `ast.NodeTransformer` para `idx = 0; while idx < 3: ... idx += 1`;
     - Os blocos de predicados opacos (`chk_xxxxxx = (val * 2) - val; if chk_xxxxxx < 0: ...`).

---

## 🔵 Ato 3 (22–34 min) — Blue Team, Telemetria Real de SO e Visual Analytics (`[3]`, `[5]`, `[6]`, `[7]`)

**Objetivo pedagógico:** Demonstrar como Machine Learning + telemetria real de sistema operacional (`watchdog`, `psutil`, loopback) neutralizam tanto polimorfismo de alta entropia quanto metamorfismo AST de baixa entropia, sem gerar falsos positivos.

### Passo a Passo no Terminal (`python3 apresentar.py`)
*(Dica: se quiser rodar `[3]` logo após `[4]`, pressione `[1]` rapidamente antes ou rode `[3]` logo após `[2]` para que `variante_01..05.py` estejam em `generated_variants/`.)*

1. **(22–26 min) Tecla `[3]` — IDS Defensivo com IA (`train_and_detect_ids.py`):**
   - Explique o treino ao vivo do `RandomForestClassifier` (80% treino / 20% teste estratificado, ~98,5% acurácia, ROC-AUC > 99,6%) e o gráfico de **Importância das Features (XAI)**.
   - Destaque os dois controles verdes antes das ameaças:
     - `backup_diario.py` (normal) → liberado;
     - **`instalador_compactado.pkg`** (entropia `6.24`, comportamento limpo) → **0 falsos positivos!**
   - Mostre as 5 variantes polimórficas reais sendo interceptadas (5/5 = 100%) com a tabela XAI de cada evento.
2. **(26–30 min) Tecla `[5]` — Arena Ao Vivo Split-Screen (`arena_duel_live.py`):**
   - Explique os 3 sensores reais atuando simultaneamente:
     - **`watchdog`** (`inotify` no Linux Mint) detectando criação de arquivos no disco;
     - **`psutil`** medindo I/O real de escrita + servidor TCP em **`127.0.0.1:59999`** capturando os 10 pings reais enviados pelas variantes AST no sandbox;
     - **Ensemble `RandomForest + IsolationForest`** isolando automaticamente **10/10** variantes na pasta `quarantine/` com latência média de ~13 ms.
3. **(30–34 min) Teclas `[6]` e `[7]` — Relatório SOC & Dashboard Dark Mode (`dashboard_soc.png`):**
   - **`[6]`** mostra o relatório técnico **`RELATORIO_INCIDENTE_SOC.md`** gerado automaticamente com as métricas reais da rodada.
   - **`[7]`** projeta os gráficos em barras Unicode no terminal e abre automaticamente **`dashboard_soc.png`** no visualizador do Linux Mint (`xdg-open`). Analise os 3 subplots com a turma:
     1. **Curva ROC (`AUC ≈ 0.9969`) + Matriz de Confusão:** quase zero erros (`FP=5`, `FN=1` em 400 eventos inéditos).
     2. **Distribuição de Entropia de Shannon:** mostre a linha tracejada do limiar (`5.50 bits/B`) e os pontos **AST Opaque** à esquerda (`~4.93`) — prova visual de por que entropia sozinha não basta e telemetria comportamental é indispensável.
     3. **Latência de Inferência por Onda AST (~13 ms):** viabilidade prática em tempo real no endpoint.

---

## 🎮 Ato 4 (34–49 min) — Grand Finale: Arena Cyber Tower Defense IA vs. IA (`[8]` — `http://127.0.0.1:8080`)

**Objetivo pedagógico:** Consolidar todo o seminário em um **jogo tático interativo em tempo real** onde uma **IA Ofensiva Evolutiva** (`Thompson Sampling + Algoritmo Genético`) enfrenta um **Conselho Defensivo de 4 Modelos** (`RandomForest + GradientBoosting + MLP Neural Net + IsolationForest`) usando execução real em sandbox e 10 features reais (zero dados mockados!).

### Coreografia Ao Vivo no Navegador
1. **(34–36 min) Abertura, 4 Torres Clicáveis e Guia Teórico `[T]`:**
   - No terminal, pressione **`[8]`** → o navegador abre automaticamente em `http://127.0.0.1:8080` (fallback `8081`).
   - Pressione **`[F]`** para **Tela Cheia**, **`[T]`** sempre que quiser abrir os **4 Cartões do Guia Teórico** com botões de teste imediato e opcionalmente **`[M]`** para som sintetizado Web Audio.
   - Aponte os elementos do tabuleiro 3-vias: **Fábrica Red AI (`GEN #1`)** à esquerda → **4 Torres Clicáveis** (`[Q]` Muralha SHA-256, `[W]` Torreta Entropia, `[E]` Conselho ML 4-IA, `[D]` Sentinela Zero-Day) → **Servidor Alvo (`HP 100%`) + Cofre de Quarentena** à direita.
2. **(36–41 min) Modo Campanha — Ondas 1 a 4 + Prova de Entropy Padding & 0 FP:**
   - Ative **`[6]` Câmera Lenta (`0.4x`)** se quiser narrar cada colisão com calma.
   - Dispare **Onda 1 (Base)** e **Onda 2 (Polimórfico):** mostre o original barrado na Muralha SHA-256 enquanto os polimórficos mudam de forma em voo, furam o AV e são interceptados pelo Conselho ML.
   - Dispare **Onda 3 (AST Furtivo + ZIP Legítimo):** mostre o `installer_legit` compactado (entropia alta uniforme `>7.2`) passando com **`0 FP ZIP SAFE!`** enquanto os fantasmas AST de baixa entropia são travados.
   - Dispare **Onda 4 (Adversarial Entropy Padding):** clique no pacote no radar ou feed e aponte no Inspetor o **Mapa de Calor de Entropia em 12 Janelas** — entropia global baixa (`~4.9`), mas pico vermelho escondido na janela deslizante 256B + selo **`⚠ ENTROPY PADDING DETECTADO`** + tags **MITRE ATT&CK (`T1027.001`)**! Pressione **`[C]`** para exibir o **Diff Código Real** mostrando o bloco de camuflagem estatística lado a lado.
3. **(41–45 min) Auto-Duelo Co-Evolutivo + Queda de HP + Retreino Adversarial `[R]`:**
   - Troque para a aba **`⚔️ Auto-Duelo IA vs. IA`**.
   - **Demonstração de impacto científico:** clique diretamente nas torres **`[E]` Conselho ML** e **`[D]` Zero-Day** no Canvas para DESLIGÁ-LAS (deixando só SHA-256 + Entropia Estática). Inicie o Auto-Duelo e mostre o painel **Cérebro Red AI (Thompson Sampling)** descobrindo sozinho que **AST Furtivo** e **Entropy Padding** vencem defesas simples — derrubando o **HP do Servidor** com tremor de tela!
   - Religar **`[E]`** e **`[D]`** e pressionar **`[R]` Retreinar IA (Active Learning):** mostre o pulso dourado no Canvas, os 4 modelos sendo retreinados ao vivo em `<0.5s` (`v1.0 → v1.1`) incorporando amostras reais da batalha e o gráfico de Co-Evolução no canto inferior esquerdo do Canvas virando a favor do Blue Team!
4. **(45–49 min) Clímax Final — Onda 5: 👑 BOSS Hidra Co-Evolutiva:**
   - Volte à aba **Campanha**, selecione **`👑 W5 BOSS`** (ou clique em `👑 BOSS Hidra` no Sandbox) com velocidade normal **`1.0x`** e lance!
   - Assista a **Hidra Co-Evolutiva** (com barra de armadura própria e 4 nós orbitais) ser travada pelos **feixes triplos sincronizados** das torres de IA, explodir em partículas neon até a Quarentena e encerrar a campanha com a tela de **Debrief & Rank `S+`**!
   - Encerre voltando ao terminal com **`Ctrl+C`**.

---

## 💬 Ato 5 (49–59 min) — Debate Técnico, Ética em Sandbox e Encerramento

### Pergunta-Chave da Banca: *"Por que usar sandbox local controlado em vez de testar contra máquinas reais ou malware de verdade?"*
**Resposta técnica completa (para 1–2 minutos):**
1. **Ética, Legislação e Segurança Operacional:** executar malware real ou disparar tráfego ofensivo contra hosts sem autorização viola normas acadêmicas e o **Art. 154-A do Código Penal** (invasão de dispositivo informático), além de oferecer risco real de contaminação na rede do laboratório da universidade.
2. **Validade Científica com Telemetria Real do SO:** usar um **workload benigno controlado** em `./sandbox_env/` com socket exclusivamente em loopback (`127.0.0.1:59999`) permite medir **exatamente os mesmos sinais de sistema operacional** que um EDR/IDS observa no mundo real — eventos reais de disco via `inotify`/`watchdog`, I/O real via `psutil`, conexões TCP reais, Entropia de Shannon real e AST Python real — mantendo **100% de reprodutibilidade e zero risco**.
3. **Alinhamento com Práticas de Indústria:** equipes reais de Red/Purple Team usam *Breach and Attack Simulation (BAS)* e emulação benigna controlada (como Atomic Red Team / Caldera) exatamente por esse motivo: validar a eficácia dos detectores sem colocar ativos reais em perigo.

*(Para mais 5 perguntas difíceis — falsos positivos, latência/custo computacional, ataques adversariais, diferença entre polimorfismo/metamorfismo/LLMs e XAI — consulte [`PERGUNTAS_PROFESSOR.md`](./PERGUNTAS_PROFESSOR.md).)*

### Limpeza Final ao Encerrar a Apresentação
No menu do terminal (`apresentar.py`), pressione **`[0]`** para remover automaticamente todos os artefatos temporários (`generated_variants/`, `sandbox_env/`, `quarantine/`, `telemetry_dataset.csv`, `RELATORIO_INCIDENTE_SOC.md` e `dashboard_soc.png`) e deixar a máquina do laboratório completamente limpa.
