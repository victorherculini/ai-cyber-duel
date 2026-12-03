/* AI Cyber Duel v3 — Autonomous Cyber Tower Defense Engine (100% Offline, Real ML & Sandbox) */
(() => {
  "use strict";

  // ===================== SYNTHESIZED WEB AUDIO SFX (Muted by Default) =====================
  const Sound = {
    enabled: false,
    ctx: null,
    ensure() {
      if (!this.enabled) return null;
      if (!this.ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (AC) this.ctx = new AC();
      }
      if (this.ctx && this.ctx.state === "suspended") this.ctx.resume();
      return this.ctx;
    },
    tone(freq, dur, type = "sine", vol = 0.075, endFreq = null, delay = 0) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (endFreq !== null) osc.frequency.exponentialRampToValueAtTime(Math.max(25, endFreq), now + dur);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(vol, now + 0.014);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    },
    spawn(isBoss) {
      if (isBoss) {
        this.tone(150, 0.36, "sawtooth", 0.09, 75, 0);
        this.tone(220, 0.36, "sawtooth", 0.08, 110, 0.18);
      } else {
        this.tone(420, 0.08, "triangle", 0.045, 230);
      }
    },
    avBlock() { this.tone(330, 0.13, "square", 0.06, 150); },
    aiLaser() {
      this.tone(940, 0.15, "sawtooth", 0.055, 360);
      this.tone(1320, 0.12, "sine", 0.05, 640, 0.04);
    },
    bossKill() {
      this.tone(180, 0.45, "sawtooth", 0.095, 45);
      this.tone(520, 0.22, "triangle", 0.07, 1040, 0.07);
      this.tone(780, 0.32, "sine", 0.07, 1560, 0.16);
    },
    breach() {
      this.tone(145, 0.32, "sawtooth", 0.11, 64);
      this.tone(105, 0.26, "square", 0.08, 50, 0.14);
    },
    legitSafe() { this.tone(660, 0.09, "sine", 0.04, 880); },
    towerToggle(on) { this.tone(on ? 440 : 380, 0.11, "triangle", 0.055, on ? 760 : 190); },
    upgrade() {
      this.tone(523, 0.1, "triangle", 0.06, 659, 0);
      this.tone(659, 0.1, "triangle", 0.06, 784, 0.08);
      this.tone(784, 0.18, "sine", 0.07, 1046, 0.16);
    },
    ability() {
      this.tone(280, 0.25, "sine", 0.07, 880, 0);
      this.tone(880, 0.2, "triangle", 0.055, 440, 0.12);
    },
    retrain() {
      this.tone(440, 0.11, "sine", 0.06, 554, 0);
      this.tone(554, 0.11, "sine", 0.06, 659, 0.08);
      this.tone(659, 0.22, "sine", 0.07, 880, 0.16);
    },
  };

  // ===================== APP STATE =====================
  const state = {
    server: null,
    mode: "campaign",
    selectedWave: 1,
    completedWaves: new Set(),
    autoDuelRunning: false,
    autoDuelTimer: null,
    slowMo: false,
    speedFactor: 1.0,
    busy: false,
    brainTab: "both",
    logFilter: "all",
    systemNotes: [],
    noteSeq: 0,
    inFlight: new Map(),
    pendingTimers: [],
    selectedPacket: null,
    lockedUnitId: null,
    hpZeroLogged: false,
    hoverTower: null,
  };

  // ===================== CANVAS GAME ENGINE =====================
  const canvas = document.getElementById("battleCanvas");
  const ctx = canvas.getContext("2d");
  let W = 1200;
  let H = 475;
  let DPR = Math.min(window.devicePixelRatio || 1, 2);
  let lastFrame = performance.now();
  let animTime = 0;

  const units = [];
  const beams = [];
  const particles = [];
  const shockwaves = [];
  const floaters = [];
  const trappedOrbs = [];
  const ambientDots = Array.from({ length: 48 }, () => ({
    x: Math.random(),
    y: Math.random(),
    vx: 0.008 + Math.random() * 0.024,
    r: 0.8 + Math.random() * 1.6,
    a: 0.1 + Math.random() * 0.26,
  }));

  let shakeAmt = 0;
  let damageFlash = 0;
  let retrainPulse = 0;
  let empPulse = 0;
  let forgePulse = 0;
  let visualHp = 100;
  let damageTrailHp = 100;

  const LANES = [0.27, 0.50, 0.73];

  function getMapNodes() {
    return {
      forge: { x: W * 0.072, y: H * 0.50, r: 34 },
      honeypot: { x: W * 0.50, y: H * 0.80, r: 24 },
      towers: {
        signature_wall: {
          key: "signature_wall",
          name: "MURALHA SHA-256",
          short: "SHA-256",
          hotkey: "Q",
          x: W * 0.265,
          y: H * 0.50,
          hubY: H * 0.145,
          r: 24,
          range: 72,
          color: "#f59e0b",
        },
        entropy_ast_turret: {
          key: "entropy_ast_turret",
          name: "TORRETA ENTROPIA",
          short: "ENTROPIA",
          hotkey: "W",
          x: W * 0.44,
          y: H * 0.19,
          r: 25,
          range: 185,
          color: "#06b6d4",
        },
        ml_council: {
          key: "ml_council",
          name: "CONSELHO ML 5-IA",
          short: "ML 5-IA",
          hotkey: "E",
          x: W * 0.60,
          y: H * 0.50,
          r: 33,
          range: 210,
          color: "#3b82f6",
        },
        zeroday_sentinel: {
          key: "zeroday_sentinel",
          name: "ZERO-DAY EDR",
          short: "ZERO-DAY",
          hotkey: "D",
          x: W * 0.75,
          y: H * 0.79,
          r: 25,
          range: 195,
          color: "#a855f7",
        },
      },
      server: { x: W * 0.908, y: H * 0.56, r: 38 },
      vault: { x: W * 0.908, y: H * 0.175, r: 28 },
    };
  }

  function resizeCanvas() {
    const rect = canvas.parentElement.getBoundingClientRect();
    W = Math.max(640, Math.floor(rect.width));
    H = Math.max(380, Math.floor(rect.height));
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(W * DPR);
    canvas.height = Math.floor(H * DPR);
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
  window.addEventListener("resize", resizeCanvas);

  // ===================== API HELPERS =====================
  async function apiGet(url) {
    const res = await fetch(url, { cache: "no-store" });
    return res.json();
  }

  async function apiPost(url, body = {}) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    return res.json();
  }

  // ===================== UNIT APPEARANCE & SPAWN =====================
  function unitColor(pkt) {
    switch (pkt.unit_class) {
      case "original": return "#f59e0b";
      case "legit": return "#10b981";
      case "legit_packed": return "#22d3ee";
      case "ransomware": return "#f43f5e";
      case "infostealer": return "#fb923c";
      case "worm": return "#facc15";
      case "c2bot": return "#38bdf8";
      case "fileless": return "#c084fc";
      case "boss": return "#ec4899";
      default: return "#fb7185";
    }
  }

  function unitIcon(uc) {
    switch (uc) {
      case "ransomware": return "🦠";
      case "infostealer": return "🕵️";
      case "worm": return "🪱";
      case "c2bot": return "📡";
      case "fileless": return "👻";
      case "boss": return "👑";
      case "legit_packed": return "📦";
      case "legit": return "✅";
      case "original": return "🛡";
      default: return "🧬";
    }
  }

  function trackTimer(fn, delayMs) {
    const id = setTimeout(() => {
      state.pendingTimers = state.pendingTimers.filter((t) => t !== id);
      fn();
    }, delayMs);
    state.pendingTimers.push(id);
    return id;
  }

  function clearPendingTimers() {
    for (const id of state.pendingTimers) clearTimeout(id);
    state.pendingTimers = [];
  }

  function registerInFlightBatch(packets, prevServerHp, newServerHp) {
    let remainingDrop = Math.max(0, (prevServerHp ?? 100) - (newServerHp ?? 100));
    for (const pkt of packets) {
      let appliedDmg = 0;
      if (pkt.outcome === "BREACH") {
        appliedDmg = Math.min(pkt.damage_hp || 20, remainingDrop);
        remainingDrop = Math.max(0, remainingDrop - appliedDmg);
      }
      state.inFlight.set(pkt.id, {
        damageHp: appliedDmg,
        outcome: pkt.outcome,
        scoreDelta: pkt.score_delta || 0,
        isZeroDay: Boolean(pkt.is_zeroday_catch),
      });
    }
  }

  function getEffectiveMetrics() {
    const st = state.server?.stats || {};
    let pendingDamage = 0;
    let pendingBreaches = 0;
    let pendingAvBlocked = 0;
    let pendingAiCaught = 0;
    let pendingZeroDay = 0;
    let pendingFP = 0;
    let pendingScore = 0;

    for (const info of state.inFlight.values()) {
      pendingDamage += info.damageHp;
      if (info.outcome === "BREACH") pendingBreaches += 1;
      else if (info.outcome === "AV_BLOCKED") pendingAvBlocked += 1;
      else if (info.outcome === "AI_QUARANTINED") {
        pendingAiCaught += 1;
        if (info.isZeroDay) pendingZeroDay += 1;
      } else if (info.outcome === "FALSE_POSITIVE") pendingFP += 1;
      pendingScore += info.scoreDelta;
    }

    const hp = Math.max(0, Math.min(100, (st.server_hp ?? 100) + pendingDamage));
    const defcon = hp >= 95 ? 5 : hp >= 75 ? 4 : hp >= 50 ? 3 : hp >= 25 ? 2 : 1;
    return {
      hp,
      defcon,
      score: Math.max(0, (st.score || 0) - pendingScore),
      avBlocked: Math.max(0, (st.av_blocked || 0) - pendingAvBlocked),
      aiCaught: Math.max(0, (st.ai_intercepted || 0) - pendingAiCaught),
      zeroDay: Math.max(0, (st.zeroday_caught || 0) - pendingZeroDay),
      breaches: Math.max(0, (st.breaches || 0) - pendingBreaches),
      fp: Math.max(0, (st.false_positives || 0) - pendingFP),
    };
  }

  function resolveInFlight(pkt) {
    if (!pkt) return;
    const existed = state.inFlight.delete(pkt.id);
    if (!existed) return;

    syncEffectiveHud();
    if (state.server) {
      renderFeed(state.server.events || []);
      selectPacket(pkt);
    }

    if (pkt.auto_soar_event) {
      const ev = pkt.auto_soar_event;
      const ruleTxt = ev.sigma_rule
        ? `Regra criada: ${ev.sigma_rule.id} (IF ${ev.sigma_rule.expression}).`
        : "Pesos dos 5 modelos atualizados.";
      retrainPulse = 1.0;
      Sound.retrain();
      addSystemLog(
        `🤖 AUTO-SOAR: Blue AI evoluiu para ${ev.new_version} (${ev.train_ms} ms)`,
        `A IA defensiva aprendeu a família inédita "${pkt.family_short || pkt.family}" ao vivo! ${ruleTxt}`,
        "gold"
      );
    }
  }

  function enqueuePacketVisual(pkt, delayMs = 0) {
    trackTimer(() => {
      const nodes = getMapNodes();
      const laneIdx = typeof pkt.lane === "number" ? pkt.lane % 3 : Math.floor(Math.random() * 3);
      const laneY = H * LANES[laneIdx];
      const isBoss = pkt.unit_class === "boss";
      const empSlow = (state.server?.abilities?.emp_charges || 0) > 0 ? 0.72 : 1.0;
      const speedBase = (isBoss ? 84 : pkt.unit_class === "fileless" ? 168 : pkt.unit_class === "worm" ? 152 : 136) * empSlow;

      let stopX = nodes.server.x - 32;
      let triggerTower = null;
      let lureToHoneypot = false;

      if (pkt.outcome === "AV_BLOCKED") {
        stopX = nodes.towers.signature_wall.x - 14;
        triggerTower = "signature_wall";
      } else if (pkt.outcome === "AI_QUARANTINED" || pkt.outcome === "FALSE_POSITIVE") {
        if (pkt.triggered_by === "HONEYPOT_DECOY") {
          stopX = nodes.honeypot.x;
          triggerTower = "honeypot";
          lureToHoneypot = true;
        } else if (pkt.triggered_by === "ENTROPY_TURRET") {
          stopX = nodes.towers.entropy_ast_turret.x + 12;
          triggerTower = "entropy_ast_turret";
        } else if (pkt.triggered_by === "ZERODAY_SENTINEL") {
          stopX = nodes.towers.zeroday_sentinel.x - 6;
          triggerTower = "zeroday_sentinel";
        } else {
          stopX = nodes.towers.ml_council.x + (isBoss ? 18 : 6);
          triggerTower = "ml_council";
        }
      }

      units.push({
        id: pkt.id,
        pkt,
        x: nodes.forge.x + 34,
        y: laneY,
        targetY: laneY,
        vx: speedBase,
        r: isBoss ? 26 : 13.5,
        color: unitColor(pkt),
        stopX,
        triggerTower,
        lureToHoneypot,
        phase: "moving",
        engageTimer: isBoss ? 1.05 : 0.0,
        bossArmor: 1.0,
        passedWall: false,
        morphTimer: 0,
        sides: 5,
        trail: [],
        captureProgress: 0,
        captureStartX: 0,
        captureStartY: 0,
        age: 0,
      });

      forgePulse = 1.0;
      Sound.spawn(isBoss);

      if (isBoss) {
        addSystemLog(
          "👑 BOSS EM CAMPO — APT-Ω HIDRA (KILL CHAIN 3-ESTÁGIOS)",
          "Executa 3 ataques simultâneos no sandbox: carregamento Fileless em RAM → roubo no cofre → varredura de portas 59996..59999 + rajada Ransomware.",
          "boss"
        );
      }
    }, delayMs);
  }

  function burstParticles(x, y, color, count = 20, speed = 155) {
    for (let i = 0; i < count; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = (0.3 + Math.random() * 0.9) * speed;
      particles.push({
        x, y,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd,
        r: 1.4 + Math.random() * 2.9,
        color,
        life: 0.42 + Math.random() * 0.45,
        maxLife: 0.87,
      });
    }
  }

  function addShockwave(x, y, color, maxR = 65) {
    shockwaves.push({ x, y, r: 8, maxR, color, alpha: 0.95 });
  }

  function addFloater(x, y, text, color = "#fff") {
    floaters.push({ x, y, vy: -34, text, color, life: 1.55, maxLife: 1.55 });
  }

  function addBeam(x1, y1, x2, y2, color, width = 3.2, life = 0.42) {
    beams.push({ x1, y1, x2, y2, color, width, life, maxLife: life });
  }

  function addTrappedOrb(color, isBoss) {
    trappedOrbs.push({
      ang: Math.random() * Math.PI * 2,
      dist: 6 + Math.random() * 14,
      spd: (0.8 + Math.random() * 1.4) * (Math.random() < 0.5 ? 1 : -1),
      r: isBoss ? 5.0 : 3.0,
      color,
    });
    if (trappedOrbs.length > 24) trappedOrbs.shift();
  }

  // ===================== UPDATE LOOP =====================
  function update(dtRaw) {
    const dt = Math.min(0.05, dtRaw) * state.speedFactor;
    animTime += dt;
    const nodes = getMapNodes();

    if (shakeAmt > 0) shakeAmt = Math.max(0, shakeAmt - dt * 26);
    if (damageFlash > 0) damageFlash = Math.max(0, damageFlash - dt * 1.85);
    if (retrainPulse > 0) retrainPulse = Math.max(0, retrainPulse - dt * 1.1);
    if (empPulse > 0) empPulse = Math.max(0, empPulse - dt * 1.3);
    if (forgePulse > 0) forgePulse = Math.max(0, forgePulse - dt * 2.4);

    // Smoothly animate HP bar & red damage-trail bar toward impact-synchronized HP
    const targetHp = getEffectiveMetrics().hp;
    visualHp += (targetHp - visualHp) * Math.min(1, dt * 14);
    if (Math.abs(targetHp - visualHp) < 0.25) visualHp = targetHp;
    if (damageTrailHp > visualHp) {
      damageTrailHp = Math.max(visualHp, damageTrailHp - dt * 28);
    } else {
      damageTrailHp = visualHp;
    }

    for (const d of ambientDots) {
      d.x += d.vx * dt;
      if (d.x > 1.02) { d.x = -0.02; d.y = Math.random(); }
    }
    for (const o of trappedOrbs) o.ang += o.spd * dt;

    for (let i = units.length - 1; i >= 0; i--) {
      const u = units[i];
      u.age += dt;
      u.morphTimer += dt;
      if (u.morphTimer > 0.16) {
        u.morphTimer = 0;
        u.sides = 3 + ((u.sides - 2) % 6);
      }

      if (u.phase === "moving") {
        u.x += u.vx * dt;
        if (u.lureToHoneypot && u.x > W * 0.30) {
          // Swerve smoothly toward Holographic Cyber Honeypot trap!
          u.y += (nodes.honeypot.y - u.y) * Math.min(1, dt * 4.2);
        } else if (u.pkt.unit_class === "fileless") {
          u.y = u.targetY + Math.sin(u.age * 8.0) * 10;
        } else if (u.pkt.unit_class === "worm") {
          u.y = u.targetY + Math.sin(u.age * 11.0) * 6;
        }
        u.trail.push({ x: u.x, y: u.y });
        if (u.trail.length > 20) u.trail.shift();

        if (!u.passedWall && u.x >= nodes.towers.signature_wall.x) {
          u.passedWall = true;
          if (u.pkt.av_verdict === "BYPASSED" && u.pkt.kind !== "legit" && u.pkt.kind !== "legit_packed") {
            addFloater(u.x, u.y - 22, "EVADED SHA-256!", "#fb7185");
          }
        }

        if (u.x >= u.stopX) {
          const out = u.pkt.outcome;
          if (out === "AV_BLOCKED") {
            burstParticles(u.x, u.y, "#f59e0b", 22, 130);
            addShockwave(u.x, u.y, "#f59e0b", 48);
            addFloater(u.x, u.y - 18, "🛡 SHA-256 BLOCKED", "#fde68a");
            Sound.avBlock();
            resolveInFlight(u.pkt);
            units.splice(i, 1);
            continue;
          }
          if (out === "AI_QUARANTINED" || out === "FALSE_POSITIVE") {
            if (u.pkt.unit_class === "boss") {
              u.phase = "boss_engage";
            } else {
              triggerIntercept(u, nodes);
            }
          } else if (out === "BREACH") {
            shakeAmt = u.pkt.unit_class === "boss" ? 17 : 10;
            damageFlash = u.pkt.unit_class === "boss" ? 0.95 : 0.7;
            burstParticles(nodes.server.x, nodes.server.y, "#f43f5e", 34, 195);
            addShockwave(nodes.server.x, nodes.server.y, "#f43f5e", 90);
            addFloater(nodes.server.x - 20, nodes.server.y - 36, `-${u.pkt.damage_hp || 20} HP BREACH!`, "#ff6b81");
            Sound.breach();
            resolveInFlight(u.pkt);
            units.splice(i, 1);
            checkDefeatOverlay();
            continue;
          } else {
            burstParticles(nodes.server.x, nodes.server.y, u.color, 14, 90);
            addShockwave(nodes.server.x, nodes.server.y, u.color, 44);
            addFloater(
              nodes.server.x - 22,
              nodes.server.y - 28,
              u.pkt.unit_class === "legit_packed" ? "✔ 0 FP ZIP SAFE!" : "✔ LEGIT OK",
              "#6ee7b7"
            );
            Sound.legitSafe();
            resolveInFlight(u.pkt);
            units.splice(i, 1);
            continue;
          }
        }
      } else if (u.phase === "boss_engage") {
        // Synchronized QUAD-BEAM convergence on APT-Ω Hydra BOSS!
        u.engageTimer -= dt;
        u.bossArmor = Math.max(0, u.engageTimer / 1.05);
        const tws = state.server?.towers || {};
        if (Math.random() < 0.5) {
          if (tws.ml_council) addBeam(nodes.towers.ml_council.x, nodes.towers.ml_council.y, u.x, u.y, "#38bdf8", 4.4, 0.14);
          if (tws.entropy_ast_turret) addBeam(nodes.towers.entropy_ast_turret.x, nodes.towers.entropy_ast_turret.y, u.x, u.y, "#22d3ee", 3.0, 0.14);
          if (tws.zeroday_sentinel) addBeam(nodes.towers.zeroday_sentinel.x, nodes.towers.zeroday_sentinel.y, u.x, u.y, "#c084fc", 3.2, 0.14);
          if (tws.signature_wall) addBeam(nodes.towers.signature_wall.x, nodes.towers.signature_wall.hubY, u.x, u.y, "#f59e0b", 2.0, 0.14);
          burstParticles(u.x, u.y, "#ec4899", 6, 120);
        }
        if (u.engageTimer <= 0) {
          Sound.bossKill();
          addShockwave(u.x, u.y, "#ec4899", 125);
          addShockwave(u.x, u.y, "#22d3ee", 88);
          burstParticles(u.x, u.y, "#ec4899", 48, 240);
          burstParticles(u.x, u.y, "#fde047", 28, 190);
          addFloater(u.x, u.y - 36, `👑 APT-Ω NEUTRALIZED +${u.pkt.score_delta}`, "#6ee7b7");
          u.phase = "captured";
          u.captureStartX = u.x;
          u.captureStartY = u.y;
          u.captureProgress = 0;
        }
      } else if (u.phase === "captured") {
        u.captureProgress += dt * 1.95;
        const t = Math.min(1, u.captureProgress);
        const ease = 1 - Math.pow(1 - t, 3);
        u.x = u.captureStartX + (nodes.vault.x - u.captureStartX) * ease;
        u.y = u.captureStartY + (nodes.vault.y - u.captureStartY) * ease - Math.sin(t * Math.PI) * 34;
        if (t >= 1) {
          addTrappedOrb(u.color, u.pkt.unit_class === "boss");
          addShockwave(nodes.vault.x, nodes.vault.y, "#a855f7", 38);
          resolveInFlight(u.pkt);
          units.splice(i, 1);
        }
      }
    }

    for (let i = beams.length - 1; i >= 0; i--) {
      beams[i].life -= dt;
      if (beams[i].life <= 0) beams.splice(i, 1);
    }
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= 0.94; p.vy *= 0.94; p.life -= dt;
      if (p.life <= 0) particles.splice(i, 1);
    }
    for (let i = shockwaves.length - 1; i >= 0; i--) {
      const s = shockwaves[i];
      s.r += (s.maxR - s.r) * Math.min(1, dt * 8.5);
      s.alpha -= dt * 1.65;
      if (s.alpha <= 0.02) shockwaves.splice(i, 1);
    }
    for (let i = floaters.length - 1; i >= 0; i--) {
      const f = floaters[i];
      f.y += f.vy * dt; f.life -= dt;
      if (f.life <= 0) floaters.splice(i, 1);
    }
  }

  function triggerIntercept(u, nodes) {
    const srcKey = u.triggerTower || "ml_council";
    const isHoneypot = srcKey === "honeypot";
    const src = isHoneypot ? nodes.honeypot : (nodes.towers[srcKey] || nodes.towers.ml_council);
    const beamCol = isHoneypot ? "#facc15" : (u.pkt.sigma_rule_hit ? "#fde047" : src.color);

    if (!isHoneypot) addBeam(src.x, src.y, u.x, u.y, beamCol, 4.0, 0.45);
    if (u.pkt.iso_anomaly && state.server?.towers?.zeroday_sentinel && srcKey !== "zeroday_sentinel") {
      addBeam(nodes.towers.zeroday_sentinel.x, nodes.towers.zeroday_sentinel.y, u.x, u.y, "#c084fc", 2.2, 0.35);
    }

    burstParticles(u.x, u.y, beamCol, 28, 165);
    addShockwave(u.x, u.y, beamCol, 66);

    let callout = `⚡ NEURAL LOCK +${u.pkt.score_delta}`;
    if (isHoneypot) callout = `🍯 HONEYPOT TRAP! +${u.pkt.score_delta}`;
    else if (u.pkt.sigma_rule_hit) callout = `📜 ${u.pkt.sigma_rule_hit} HIT! +${u.pkt.score_delta}`;
    else if (u.pkt.padding_detected) callout = `🔍 PADDING EXPOSED! +${u.pkt.score_delta}`;
    else if (u.pkt.cfg_flattened) callout = `🌀 CFG-FLAT CAUGHT! +${u.pkt.score_delta}`;
    else if (u.pkt.is_zeroday_catch) callout = `👁️ ZERO-DAY CAUGHT! +${u.pkt.score_delta}`;

    addFloater(u.x, u.y - 24, callout, isHoneypot || u.pkt.sigma_rule_hit ? "#fde047" : "#67e8f9");
    Sound.aiLaser();

    u.phase = "captured";
    u.captureStartX = u.x;
    u.captureStartY = u.y;
    u.captureProgress = 0;
  }

  // ===================== CANVAS RENDERING =====================
  function drawPolygon(x, y, radius, sides, rot) {
    ctx.beginPath();
    for (let i = 0; i < sides; i++) {
      const a = rot + (i * Math.PI * 2) / sides;
      const px = x + Math.cos(a) * radius;
      const py = y + Math.sin(a) * radius;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.closePath();
  }

  function render() {
    ctx.save();
    if (shakeAmt > 0.2) {
      ctx.translate((Math.random() - 0.5) * shakeAmt, (Math.random() - 0.5) * shakeAmt);
    }

    const defcon = getEffectiveMetrics().defcon;
    const bg = ctx.createLinearGradient(0, 0, W, H);
    if (defcon <= 2) {
      bg.addColorStop(0, "#14060d");
      bg.addColorStop(0.5, "#190a18");
      bg.addColorStop(1, "#0d0611");
    } else if (defcon === 3) {
      bg.addColorStop(0, "#0d0c16");
      bg.addColorStop(0.5, "#131326");
      bg.addColorStop(1, "#090b16");
    } else {
      bg.addColorStop(0, "#040814");
      bg.addColorStop(0.5, "#071026");
      bg.addColorStop(1, "#040814");
    }
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // Tactical grid
    ctx.strokeStyle = defcon <= 2 ? "rgba(244, 63, 94, 0.08)" : "rgba(56, 189, 248, 0.06)";
    ctx.lineWidth = 1;
    const grid = 36;
    for (let x = 0; x < W; x += grid) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = 0; y < H; y += grid) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }

    // Radar horizontal sweep
    const scanX = ((animTime * 118) % (W + 180)) - 90;
    const scanGrad = ctx.createLinearGradient(scanX - 75, 0, scanX + 10, 0);
    scanGrad.addColorStop(0, "rgba(34, 211, 238, 0)");
    scanGrad.addColorStop(1, "rgba(34, 211, 238, 0.065)");
    ctx.fillStyle = scanGrad;
    ctx.fillRect(scanX - 75, 0, 85, H);

    for (const d of ambientDots) {
      ctx.fillStyle = `rgba(56, 189, 248, ${d.a})`;
      ctx.beginPath(); ctx.arc(d.x * W, d.y * H, d.r, 0, Math.PI * 2); ctx.fill();
    }

    const nodes = getMapNodes();
    const towersOn = state.server?.towers || { signature_wall: true, entropy_ast_turret: true, ml_council: true, zeroday_sentinel: true };
    const levels = state.server?.tower_levels || { signature_wall: 1, entropy_ast_turret: 1, ml_council: 1, zeroday_sentinel: 1 };

    // 3 Cyber Data Conduits
    for (let li = 0; li < LANES.length; li++) {
      const ly = H * LANES[li];
      ctx.strokeStyle = "rgba(34, 211, 238, 0.14)";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(nodes.forge.x + 28, ly); ctx.lineTo(nodes.server.x - 30, ly); ctx.stroke();

      ctx.save();
      ctx.setLineDash([12, 26]);
      ctx.lineDashOffset = -(animTime * 75 + li * 40);
      ctx.strokeStyle = "rgba(56, 189, 248, 0.28)";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(nodes.forge.x + 28, ly); ctx.lineTo(nodes.server.x - 30, ly); ctx.stroke();
      ctx.restore();
    }

    // Active global pulses (Auto-SOAR Golden Wave & EMP Cyan Wave)
    if (retrainPulse > 0) {
      const pr = (1 - retrainPulse) * W * 0.68;
      ctx.save();
      ctx.strokeStyle = `rgba(250, 204, 21, ${retrainPulse * 0.9})`;
      ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.arc(nodes.towers.ml_council.x, nodes.towers.ml_council.y, pr, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
    if (empPulse > 0) {
      const pr = (1 - empPulse) * W * 0.68;
      ctx.save();
      ctx.strokeStyle = `rgba(34, 211, 238, ${empPulse * 0.9})`;
      ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.arc(nodes.towers.ml_council.x, nodes.towers.ml_council.y, pr, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }

    // Holographic Cyber Honeypot Decoy Node (when active!)
    const hpCharges = state.server?.abilities?.honeypot_charges || 0;
    if (hpCharges > 0) drawHoneypotDecoy(nodes.honeypot, hpCharges);

    // Base & Towers & Citadel
    drawRedForge(nodes.forge);
    drawSignatureWall(nodes.towers.signature_wall, towersOn.signature_wall, levels.signature_wall);
    drawEntropyTurret(nodes.towers.entropy_ast_turret, towersOn.entropy_ast_turret, levels.entropy_ast_turret);
    drawMlCouncilNexus(nodes.towers.ml_council, towersOn.ml_council, levels.ml_council);
    drawZeroDaySentinel(nodes.towers.zeroday_sentinel, towersOn.zeroday_sentinel, levels.zeroday_sentinel);
    drawDatacenterCore(nodes.server);
    drawQuarantineVault(nodes.vault);

    // Laser Beams
    for (const b of beams) {
      const alpha = Math.max(0, b.life / b.maxLife);
      ctx.save();
      ctx.strokeStyle = b.color;
      ctx.globalAlpha = alpha;
      ctx.lineWidth = b.width;
      ctx.shadowColor = b.color;
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.moveTo(b.x1, b.y1);
      ctx.lineTo((b.x1 + b.x2) / 2 + (Math.random() - 0.5) * 7, (b.y1 + b.y2) / 2 + (Math.random() - 0.5) * 7);
      ctx.lineTo(b.x2, b.y2);
      ctx.stroke();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = Math.max(1, b.width * 0.35);
      ctx.stroke();
      ctx.restore();
    }

    // Units
    for (const u of units) drawUnit(u);

    // Shockwaves & Particles
    for (const s of shockwaves) {
      ctx.save();
      ctx.strokeStyle = s.color; ctx.globalAlpha = Math.max(0, s.alpha); ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.stroke();
      ctx.restore();
    }
    for (const p of particles) {
      ctx.save();
      ctx.globalAlpha = Math.max(0, p.life / p.maxLife);
      ctx.fillStyle = p.color; ctx.shadowColor = p.color; ctx.shadowBlur = 8;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }
    for (const f of floaters) {
      ctx.save();
      ctx.globalAlpha = Math.min(1, f.life / 0.5);
      ctx.font = "800 11.5px Consolas, monospace"; ctx.textAlign = "center";
      ctx.fillStyle = "#040710"; ctx.fillText(f.text, f.x + 1, f.y + 1);
      ctx.fillStyle = f.color; ctx.fillText(f.text, f.x, f.y);
      ctx.restore();
    }

    drawArmsRaceSparkline();

    if (damageFlash > 0.01) {
      const vig = ctx.createRadialGradient(W / 2, H / 2, W * 0.25, W / 2, H / 2, W * 0.65);
      vig.addColorStop(0, "rgba(244, 63, 94, 0)");
      vig.addColorStop(1, `rgba(244, 63, 94, ${damageFlash * 0.54})`);
      ctx.fillStyle = vig;
      ctx.fillRect(0, 0, W, H);
    }

    ctx.restore();
  }

  function stars(lvl) { return "★".repeat(Math.max(1, Math.min(3, lvl || 1))); }

  function drawHoneypotDecoy(node, charges) {
    const { x, y, r } = node;
    ctx.save();
    ctx.strokeStyle = "rgba(250, 204, 21, 0.35)";
    ctx.setLineDash([5, 5]);
    ctx.beginPath(); ctx.arc(x, y, r + 24 + Math.sin(animTime * 5) * 4, 0, Math.PI * 2); ctx.stroke();
    ctx.setLineDash([]);
    ctx.shadowColor = "#facc15"; ctx.shadowBlur = 18;
    drawPolygon(x, y, r, 6, animTime * 0.8);
    ctx.fillStyle = "rgba(113, 63, 18, 0.72)"; ctx.fill();
    ctx.strokeStyle = "#fde047"; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#fef9c3"; ctx.font = "800 10px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText("🍯 DECOY", x, y + 3);
    ctx.fillText(`HONEYPOT (×${charges})`, x, y + r + 14);
    ctx.restore();
  }

  function drawRedForge(node) {
    const { x, y, r } = node;
    const gen = state.server?.red_brain?.generation || 1;
    ctx.save();
    ctx.shadowColor = "#f43f5e"; ctx.shadowBlur = 18 + forgePulse * 18;
    drawPolygon(x, y, r + 4, 6, animTime * 0.35);
    ctx.fillStyle = "rgba(136, 19, 55, 0.56)"; ctx.fill();
    ctx.strokeStyle = "#f43f5e"; ctx.lineWidth = 2.4; ctx.stroke();
    drawPolygon(x, y, r * 0.6, 6, -animTime * 0.75);
    ctx.strokeStyle = "#fb923c"; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#ffe4e6"; ctx.font = "900 11px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText("RED AI", x, y - 3);
    ctx.fillStyle = "#fda4af"; ctx.font = "800 10px Consolas, monospace";
    ctx.fillText(`GEN #${gen}`, x, y + 11);
    ctx.fillStyle = "#fca5a5"; ctx.font = "700 9.5px Segoe UI, sans-serif";
    ctx.fillText("7 FAMÍLIAS × 5 EVASÕES", x, y + r + 17);
    ctx.restore();
  }

  function drawHoverHalo(t, enabled) {
    if (state.hoverTower !== t.key) return;
    ctx.save();
    ctx.strokeStyle = enabled ? t.color : "#f43f5e";
    ctx.fillStyle = enabled ? "rgba(34, 211, 238, 0.07)" : "rgba(244, 63, 94, 0.08)";
    ctx.lineWidth = 1.4; ctx.setLineDash([6, 5]);
    ctx.beginPath(); ctx.arc(t.x, t.y, t.range, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function drawUpgradeRings(x, y, r, lvl, col) {
    if (lvl >= 2) {
      ctx.strokeStyle = col;
      ctx.lineWidth = 1.5;
      ctx.setLineDash([6, 5]);
      ctx.beginPath(); ctx.arc(x, y, r + 7, animTime * 1.1, animTime * 1.1 + Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
    }
    if (lvl >= 3) {
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.arc(x, y, r + 13, -animTime * 0.9, -animTime * 0.9 + Math.PI * 1.5); ctx.stroke();
    }
  }

  function drawSignatureWall(t, on, lvl) {
    drawHoverHalo(t, on);
    ctx.save();
    ctx.strokeStyle = on ? "rgba(245, 158, 11, 0.78)" : "rgba(100, 116, 139, 0.28)";
    ctx.lineWidth = on ? (3.5 + lvl * 0.8) : 2;
    ctx.setLineDash(on ? [10, 6] : [4, 10]);
    ctx.lineDashOffset = on ? -animTime * 35 : 0;
    if (on) { ctx.shadowColor = "#f59e0b"; ctx.shadowBlur = 14; }
    ctx.beginPath(); ctx.moveTo(t.x, H * 0.16); ctx.lineTo(t.x, H * 0.84); ctx.stroke();
    ctx.setLineDash([]);

    const hy = t.hubY;
    if (on) drawUpgradeRings(t.x, hy, 18, lvl, "#fbbf24");
    ctx.fillStyle = on ? "rgba(120, 53, 15, 0.88)" : "rgba(30, 41, 59, 0.8)";
    ctx.strokeStyle = on ? "#f59e0b" : "#64748b";
    ctx.lineWidth = 2;
    drawPolygon(t.x, hy, 19, 4, Math.PI / 4);
    ctx.fill(); ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#fef3c7" : "#94a3b8";
    ctx.font = "800 9.5px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(on ? "SHA" : "OFF", t.x, hy + 3);
    ctx.fillText(`[${t.hotkey}] AV ${stars(lvl)}`, t.x, hy - 25);
    ctx.restore();
  }

  function drawEntropyTurret(t, on, lvl) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    if (on) {
      ctx.fillStyle = "rgba(6, 182, 212, 0.085)";
      ctx.beginPath(); ctx.moveTo(x, y);
      const a = Math.PI * 0.5 + Math.sin(animTime * 2.0) * 0.65;
      ctx.arc(x, y, 115 + lvl * 12, a - 0.24, a + 0.24); ctx.closePath(); ctx.fill();
      drawUpgradeRings(x, y, r, lvl, "#22d3ee");
      ctx.shadowColor = "#06b6d4"; ctx.shadowBlur = 16;
    }
    drawPolygon(x, y, r, 6, Math.PI / 6);
    ctx.fillStyle = on ? "rgba(8, 51, 68, 0.92)" : "rgba(30, 41, 59, 0.75)"; ctx.fill();
    ctx.strokeStyle = on ? "#22d3ee" : "#64748b"; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#cffafe" : "#94a3b8"; ctx.font = "800 9.5px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(on ? (lvl >= 3 ? "256B" : "H/AST") : "OFF", x, y + 3);
    ctx.fillText(`[${t.hotkey}] ENTROPIA ${stars(lvl)}`, x, y - r - 11);
    ctx.restore();
  }

  function drawMlCouncilNexus(t, on, lvl) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    const upgraded = (state.server?.blue_council?.retrain_count || 0) > 0 || lvl >= 3;
    const ver = state.server?.blue_council?.metrics?.version || "v1.0";

    if (on) {
      drawUpgradeRings(x, y, r, Math.max(lvl, upgraded ? 2 : 1), upgraded ? "#facc15" : "#38bdf8");
      ctx.shadowColor = upgraded ? "#facc15" : "#3b82f6"; ctx.shadowBlur = 22;
    }
    drawPolygon(x, y, r, 8, animTime * 0.25);
    ctx.fillStyle = on ? "rgba(15, 29, 68, 0.94)" : "rgba(30, 41, 59, 0.75)"; ctx.fill();
    ctx.strokeStyle = on ? (upgraded ? "#facc15" : "#38bdf8") : "#64748b"; ctx.lineWidth = 2.6; ctx.stroke();

    if (on) {
      const pts = [[x - 11, y - 8], [x - 11, y + 8], [x + 11, y], [x, y - 11], [x, y + 11]];
      ctx.strokeStyle = "rgba(125, 211, 252, 0.65)"; ctx.lineWidth = 1.1;
      for (let i = 0; i < 2; i++) {
        for (let j = 2; j < pts.length; j++) {
          ctx.beginPath(); ctx.moveTo(pts[i][0], pts[i][1]); ctx.lineTo(pts[j][0], pts[j][1]); ctx.stroke();
        }
      }
      for (const [px, py] of pts) {
        ctx.fillStyle = upgraded ? "#fde047" : "#38bdf8";
        ctx.beginPath(); ctx.arc(px, py, 2.7, 0, Math.PI * 2); ctx.fill();
      }
    }

    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#e0f2fe" : "#94a3b8"; ctx.font = "800 10px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(`[${t.hotkey}] ML 5-IA ${ver} ${stars(lvl)}`, x, y - r - 17);
    ctx.fillStyle = on ? (upgraded ? "#fde047" : "#7dd3fc") : "#f43f5e";
    ctx.fillText(on ? "RF•ET•GB•MLP" : "OFFLINE", x, y + r + 15);
    ctx.restore();
  }

  function drawZeroDaySentinel(t, on, lvl) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    if (on) {
      const ang = animTime * 2.2;
      const g = ctx.createRadialGradient(x, y, 4, x, y, 105 + lvl * 12);
      g.addColorStop(0, "rgba(168, 85, 247, 0.25)");
      g.addColorStop(1, "rgba(168, 85, 247, 0)");
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, 105 + lvl * 12, ang, ang + 0.72); ctx.closePath(); ctx.fill();
      drawUpgradeRings(x, y, r, lvl, "#c084fc");
      ctx.shadowColor = "#a855f7"; ctx.shadowBlur = 16;
    }
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = on ? "rgba(46, 16, 101, 0.9)" : "rgba(30, 41, 59, 0.75)"; ctx.fill();
    ctx.strokeStyle = on ? "#c084fc" : "#64748b"; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#f3e8ff" : "#94a3b8"; ctx.font = "800 9.5px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(on ? "0-DAY" : "OFF", x, y + 3);
    ctx.fillText(`[${t.hotkey}] EDR ${stars(lvl)}`, x, y + r + 16);
    ctx.restore();
  }

  function drawDatacenterCore(node) {
    const { x, y, r } = node;
    const hp = Math.round(visualHp);
    const hpColor = hp >= 70 ? "#10b981" : hp >= 35 ? "#f59e0b" : "#f43f5e";
    ctx.save();
    ctx.shadowColor = hpColor; ctx.shadowBlur = 18;
    drawPolygon(x, y, r, 8, Math.PI / 8);
    ctx.fillStyle = "rgba(8, 17, 36, 0.94)"; ctx.fill();
    ctx.strokeStyle = hpColor; ctx.lineWidth = 2.6; ctx.stroke();
    ctx.shadowBlur = 0;
    for (let k = -1; k <= 1; k++) {
      ctx.fillStyle = "rgba(148, 163, 184, 0.25)";
      ctx.fillRect(x - 16, y + k * 9 - 3, 32, 5);
      ctx.fillStyle = hpColor;
      ctx.fillRect(x - 14, y + k * 9 - 2, 5, 3);
    }
    const bw = 78, bh = 9, bx = x - bw / 2, by = y - r - 20;
    ctx.fillStyle = "rgba(15, 23, 42, 0.95)"; ctx.fillRect(bx, by, bw, bh);
    if (damageTrailHp > visualHp + 0.5) {
      ctx.fillStyle = "rgba(244, 63, 94, 0.72)";
      ctx.fillRect(bx + 1, by + 1, Math.max(0, (bw - 2) * (damageTrailHp / 100)), bh - 2);
    }
    ctx.fillStyle = hpColor; ctx.fillRect(bx + 1, by + 1, Math.max(0, (bw - 2) * (visualHp / 100)), bh - 2);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.35)"; ctx.lineWidth = 1; ctx.strokeRect(bx, by, bw, bh);
    ctx.fillStyle = "#f8fafc"; ctx.font = "800 10.5px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(`HP ${hp}%`, x, by - 5);
    ctx.fillStyle = "#cbd5e1"; ctx.font = "700 9.5px Segoe UI, sans-serif";
    ctx.fillText("SERVIDOR ALVO", x, y + r + 15);
    ctx.restore();
  }

  function drawQuarantineVault(node) {
    const { x, y, r } = node;
    const qCount = getEffectiveMetrics().aiCaught;
    ctx.save();
    ctx.shadowColor = "#a855f7"; ctx.shadowBlur = 14;
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(38, 12, 74, 0.68)"; ctx.fill();
    ctx.strokeStyle = "#a855f7"; ctx.lineWidth = 2; ctx.stroke();
    for (const o of trappedOrbs) {
      ctx.fillStyle = o.color;
      ctx.beginPath(); ctx.arc(x + Math.cos(o.ang) * o.dist, y + Math.sin(o.ang) * o.dist, o.r, 0, Math.PI * 2); ctx.fill();
    }
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#e9d5ff"; ctx.font = "800 9.5px Consolas, monospace"; ctx.textAlign = "center";
    ctx.fillText(`QUARENTENA (${qCount})`, x, y - r - 7);
    ctx.restore();
  }

  function drawUnit(u) {
    const { x, y, r, color, pkt } = u;
    ctx.save();

    // Motion trail
    if (u.trail.length > 1) {
      for (let t = 1; t < u.trail.length; t++) {
        ctx.strokeStyle = color;
        ctx.globalAlpha = (t / u.trail.length) * 0.45;
        ctx.lineWidth = Math.max(1.5, (t / u.trail.length) * (pkt.unit_class === "boss" ? 9 : 4.5));
        ctx.beginPath(); ctx.moveTo(u.trail[t - 1].x, u.trail[t - 1].y); ctx.lineTo(u.trail[t].x, u.trail[t].y); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    ctx.shadowColor = color;
    ctx.shadowBlur = pkt.unit_class === "boss" ? 28 : 15;

    if (pkt.unit_class === "boss") {
      // Colossal APT-Ω Hydra BOSS
      drawPolygon(x, y, r, 8, animTime * 1.2);
      ctx.fillStyle = "rgba(131, 24, 67, 0.92)"; ctx.fill();
      ctx.strokeStyle = "#ec4899"; ctx.lineWidth = 3; ctx.stroke();
      drawPolygon(x, y, r * 0.62, 5, -animTime * 2.1);
      ctx.strokeStyle = "#facc15"; ctx.lineWidth = 2; ctx.stroke();
      for (let k = 0; k < 4; k++) {
        const a = animTime * 2.7 + (k * Math.PI) / 2;
        ctx.fillStyle = "#fb7185";
        ctx.beginPath(); ctx.arc(x + Math.cos(a) * (r + 8), y + Math.sin(a) * (r + 8), 4.2, 0, Math.PI * 2); ctx.fill();
      }
      ctx.shadowBlur = 0;
      const bw = 68;
      ctx.fillStyle = "rgba(0,0,0,0.78)"; ctx.fillRect(x - bw / 2, y - r - 18, bw, 7);
      ctx.fillStyle = "#ec4899"; ctx.fillRect(x - bw / 2 + 1, y - r - 17, (bw - 2) * u.bossArmor, 5);
      ctx.fillStyle = "#fce7f3"; ctx.font = "900 10px Consolas, monospace"; ctx.textAlign = "center";
      ctx.fillText("👑 BOSS APT-Ω", x, y - r - 22);
    } else if (pkt.unit_class === "ransomware") {
      // Armored crimson hex padlock
      drawPolygon(x, y, r + 2, 6, 0);
      ctx.fillStyle = "rgba(159, 18, 57, 0.92)"; ctx.fill();
      ctx.strokeStyle = "#fda4af"; ctx.lineWidth = 2.4; ctx.stroke();
      ctx.fillStyle = "#fff"; ctx.fillRect(x - 4, y - 1, 8, 6);
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.arc(x, y - 1, 3.2, Math.PI, 0); ctx.stroke();
    } else if (pkt.unit_class === "infostealer") {
      // Sleek amber stealth interceptor diamond + spy arc
      drawPolygon(x, y, r + 1, 4, 0);
      ctx.fillStyle = "rgba(194, 65, 12, 0.9)"; ctx.fill();
      ctx.strokeStyle = "#fed7aa"; ctx.lineWidth = 2; ctx.stroke();
      ctx.strokeStyle = "rgba(251, 146, 60, 0.6)"; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(x, y, r + 6 + (animTime * 20) % 8, -0.5, 0.5); ctx.stroke();
    } else if (pkt.unit_class === "worm") {
      // Segmented electric-yellow 3-node worm emitting port-scan rings!
      for (let s = 2; s >= 0; s--) {
        ctx.fillStyle = s === 0 ? "#facc15" : "rgba(234, 179, 8, 0.72)";
        ctx.beginPath(); ctx.arc(x - s * 10, y + Math.sin(animTime * 12 + s) * 3, r * (1 - s * 0.18), 0, Math.PI * 2); ctx.fill();
      }
      ctx.strokeStyle = "rgba(250, 204, 21, 0.5)"; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.arc(x, y, r + (animTime * 28) % 16, 0, Math.PI * 2); ctx.stroke();
    } else if (pkt.unit_class === "c2bot") {
      // Pulsing C2 Beacon transmitting concentric radio waves
      drawPolygon(x, y, r, 4, Math.PI / 4);
      ctx.fillStyle = "rgba(14, 116, 144, 0.92)"; ctx.fill();
      ctx.strokeStyle = "#fb7185"; ctx.lineWidth = 2.2; ctx.stroke();
      ctx.setLineDash([3, 3]);
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath(); ctx.arc(x, y, r + 5 + (animTime * 24) % 12, 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
    } else if (pkt.unit_class === "fileless") {
      // Chromatic-aberration glitching RAM Ghost!
      ctx.globalAlpha = 0.55 + 0.4 * Math.sin(animTime * 14);
      drawPolygon(x - 2, y, r, 3, 0); ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 1.6; ctx.stroke();
      drawPolygon(x + 2, y, r, 3, 0); ctx.strokeStyle = "#ec4899"; ctx.lineWidth = 1.6; ctx.stroke();
      drawPolygon(x, y, r, 3, 0); ctx.fillStyle = "rgba(168, 85, 247, 0.78)"; ctx.fill();
      ctx.globalAlpha = 1;
    } else if (pkt.unit_class === "legit_packed") {
      drawPolygon(x, y, r, 6, 0);
      ctx.fillStyle = "rgba(8, 145, 178, 0.88)"; ctx.fill();
      ctx.strokeStyle = "#67e8f9"; ctx.lineWidth = 2; ctx.stroke();
    } else if (pkt.unit_class === "legit") {
      ctx.beginPath(); ctx.arc(x, y, r - 1, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(16, 185, 129, 0.88)"; ctx.fill();
      ctx.strokeStyle = "#a7f3d0"; ctx.lineWidth = 2; ctx.stroke();
    } else if (pkt.unit_class === "original") {
      drawPolygon(x, y, r, 4, Math.PI / 4);
      ctx.fillStyle = "rgba(245, 158, 11, 0.9)"; ctx.fill();
      ctx.strokeStyle = "#fef3c7"; ctx.lineWidth = 2; ctx.stroke();
    } else {
      // Morphing polymorphic crypter (with emerald outer mask if Entropy Padding!)
      if (pkt.padding_detected) {
        ctx.beginPath(); ctx.arc(x, y, r + 3, 0, Math.PI * 2);
        ctx.strokeStyle = "#10b981"; ctx.lineWidth = 2.3; ctx.stroke();
      }
      drawPolygon(x, y, r, u.sides, animTime * 3.5);
      ctx.fillStyle = "rgba(244, 63, 94, 0.88)"; ctx.fill();
      ctx.strokeStyle = "#ffe4e6"; ctx.lineWidth = 2; ctx.stroke();
    }

    if (state.lockedUnitId === u.id) {
      ctx.shadowBlur = 0; ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(x, y, r + 9, animTime * 2, animTime * 2 + Math.PI * 1.4); ctx.stroke();
    }

    ctx.shadowBlur = 0;
    ctx.font = "700 9.5px Consolas, monospace"; ctx.textAlign = "center"; ctx.fillStyle = "#e2e8f0";
    const lbl = pkt.family_short || pkt.unit_class.toUpperCase();
    ctx.fillText(`${lbl} H:${pkt.entropy.toFixed(1)}`, x, y + r + 13);
    ctx.restore();
  }

  function drawArmsRaceSparkline() {
    const hist = state.server?.arms_race_history || [];
    const gw = 238, gh = 72, gx = 12, gy = H - gh - 10;
    ctx.save();
    ctx.fillStyle = "rgba(5, 10, 22, 0.84)";
    ctx.strokeStyle = "rgba(56, 189, 248, 0.3)";
    ctx.lineWidth = 1;
    ctx.fillRect(gx, gy, gw, gh);
    ctx.strokeRect(gx, gy, gw, gh);
    ctx.font = "800 9.5px Consolas, monospace"; ctx.fillStyle = "#7dd3fc";
    ctx.fillText("CO-EVOLUÇÃO: BLUE RISK vs RED EVASÃO", gx + 7, gy + 12);

    if (hist.length >= 2) {
      const plotX = gx + 8, plotY = gy + 18, plotW = gw - 16, plotH = gh - 25;
      ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 1.8; ctx.beginPath();
      hist.forEach((pt, idx) => {
        const px = plotX + (idx / (hist.length - 1)) * plotW;
        const py = plotY + plotH * (1 - Math.min(100, pt.blue_risk_pct) / 100);
        if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.stroke();

      ctx.strokeStyle = "#f43f5e"; ctx.lineWidth = 1.8; ctx.beginPath();
      hist.forEach((pt, idx) => {
        const px = plotX + (idx / (hist.length - 1)) * plotW;
        const py = plotY + plotH * (1 - Math.min(100, pt.red_evasion_pct) / 100);
        if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.stroke();
    } else {
      ctx.fillStyle = "#64748b"; ctx.font = "600 10px Segoe UI, sans-serif";
      ctx.fillText("Lance ataques para ver a corrida armamentista", gx + 8, gy + 45);
    }
    ctx.restore();
  }

  function loop(now) {
    const dt = (now - lastFrame) / 1000;
    lastFrame = now;
    update(dt);
    render();
    requestAnimationFrame(loop);
  }

  // ===================== CANVAS INTERACTIVITY =====================
  function canvasCoords(ev) {
    const rect = canvas.getBoundingClientRect();
    return { x: ((ev.clientX - rect.left) / rect.width) * W, y: ((ev.clientY - rect.top) / rect.height) * H };
  }

  function hitTestTower(mx, my) {
    const nodes = getMapNodes();
    for (const key of Object.keys(nodes.towers)) {
      const t = nodes.towers[key];
      if (key === "signature_wall") {
        if (Math.abs(mx - t.x) <= 22 && my >= H * 0.10 && my <= H * 0.85) return key;
      } else if (Math.hypot(mx - t.x, my - t.y) <= t.r + 14) {
        return key;
      }
    }
    return null;
  }

  canvas.addEventListener("mousemove", (ev) => {
    const { x, y } = canvasCoords(ev);
    state.hoverTower = hitTestTower(x, y);
    const hitUnit = units.some((u) => Math.hypot(x - u.x, y - u.y) <= u.r + 11);
    canvas.style.cursor = state.hoverTower || hitUnit ? "pointer" : "crosshair";
  });

  canvas.addEventListener("click", (ev) => {
    const { x, y } = canvasCoords(ev);
    for (const u of units) {
      if (Math.hypot(x - u.x, y - u.y) <= u.r + 13) {
        state.lockedUnitId = u.id;
        selectPacket(u.pkt);
        addFloater(u.x, u.y - 24, `🎯 TARGET ${u.id}`, "#22d3ee");
        return;
      }
    }
    const twKey = hitTestTower(x, y);
    if (twKey) toggleTower(twKey);
  });

  // ===================== 6-AXIS BEHAVIORAL DNA RADAR (SVG) =====================
  function renderDnaRadar(dna) {
    const svg = document.getElementById("dnaRadarSvg");
    const keys = ["Entropia", "AST/CFG", "Disco", "Cofre", "Rede", "RAM/LotL"];
    const cx = 90, cy = 78, maxR = 52;
    const parts = [];

    // Concentric guide hexagons
    for (const frac of [0.33, 0.66, 1.0]) {
      const pts = keys.map((_, i) => {
        const a = -Math.PI / 2 + (i * Math.PI * 2) / 6;
        return `${(cx + Math.cos(a) * maxR * frac).toFixed(1)},${(cy + Math.sin(a) * maxR * frac).toFixed(1)}`;
      }).join(" ");
      parts.push(`<polygon points="${pts}" fill="none" stroke="rgba(56,189,248,0.2)" stroke-width="1"/>`);
    }

    // Axis spokes & labels
    keys.forEach((k, i) => {
      const a = -Math.PI / 2 + (i * Math.PI * 2) / 6;
      const x2 = cx + Math.cos(a) * maxR;
      const y2 = cy + Math.sin(a) * maxR;
      const lx = cx + Math.cos(a) * (maxR + 15);
      const ly = cy + Math.sin(a) * (maxR + 13) + 3;
      parts.push(`<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>`);
      parts.push(`<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" fill="#94a3b8" font-size="8.5" font-family="Consolas,monospace" text-anchor="middle">${k}</text>`);
    });

    // Behavioral DNA data polygon
    const vals = keys.map((k) => Math.max(6, Math.min(100, Number(dna?.[k] ?? 0))));
    const polyPts = vals.map((v, i) => {
      const a = -Math.PI / 2 + (i * Math.PI * 2) / 6;
      const r = (v / 100) * maxR;
      return `${(cx + Math.cos(a) * r).toFixed(1)},${(cy + Math.sin(a) * r).toFixed(1)}`;
    }).join(" ");
    parts.push(`<polygon points="${polyPts}" fill="rgba(34,211,238,0.28)" stroke="#22d3ee" stroke-width="2"/>`);
    vals.forEach((v, i) => {
      const a = -Math.PI / 2 + (i * Math.PI * 2) / 6;
      const r = (v / 100) * maxR;
      parts.push(`<circle cx="${(cx + Math.cos(a) * r).toFixed(1)}" cy="${(cy + Math.sin(a) * r).toFixed(1)}" r="2.6" fill="#fde047"/>`);
    });

    svg.innerHTML = parts.join("");
  }

  // ===================== EXPLAINED SOC LOG (ZERO POPUPS ON CANVAS!) =====================
  function nowTimeStr() {
    const d = new Date();
    return d.toTimeString().slice(0, 8);
  }

  function addSystemLog(title, detail, style = "gold") {
    state.noteSeq += 1;
    state.systemNotes.push({
      id: `SYS-${state.noteSeq}`,
      ts: nowTimeStr(),
      order: Date.now() + state.noteSeq,
      title,
      detail,
      style,
    });
    if (state.systemNotes.length > 40) state.systemNotes = state.systemNotes.slice(-40);
    renderFeed(state.server?.events || []);
  }

  function checkDefeatOverlay() {
    if (!state.hpZeroLogged && getEffectiveMetrics().hp <= 0) {
      state.hpZeroLogged = true;
      stopAutoDuel();
      const eff = getEffectiveMetrics();
      addSystemLog(
        "🚨 SERVIDOR COMPROMETIDO (HP 0%)",
        `Os ataques derrubaram o núcleo (Breaches: ${eff.breaches}). Dica ao vivo: religue as Torres de IA [4], use [P] +25% HP e [R] Retreinar IA para virar o jogo!`,
        "red"
      );
    }
  }

  function syncEffectiveHud() {
    const sv = state.server;
    if (!sv) return;
    const st = sv.stats || {};
    const eff = getEffectiveMetrics();

    const defEl = document.getElementById("hudDefcon");
    defEl.className = `hud-pill defcon-${eff.defcon}`;
    document.getElementById("valDefcon").textContent = String(eff.defcon);
    document.getElementById("valScore").textContent = String(eff.score);
    document.getElementById("valCombo").textContent = `x${st.combo || 0}`;
    document.getElementById("valRank").textContent = st.rank || "S+";

    document.getElementById("kpiAvBlocked").textContent = String(eff.avBlocked);
    document.getElementById("kpiAiCaught").textContent = String(eff.aiCaught);
    document.getElementById("kpiZeroDay").textContent = String(eff.zeroDay);
    document.getElementById("kpiBreaches").textContent = String(eff.breaches);
    document.getElementById("kpiFP").textContent = String(eff.fp);
    document.getElementById("kpiLatency").textContent = `${(st.avg_latency_ms || 0).toFixed(1)} ms`;
    document.getElementById("btnAbPatch").disabled = eff.hp >= 100;
  }

  function applyServerState(sv) {
    state.server = sv;
    const st = sv.stats || {};

    // Impact-synchronized HUD counters & HP
    syncEffectiveHud();
    document.getElementById("valBlueVer").textContent = sv.blue_council?.metrics?.version || "v1.0";
    document.getElementById("valRedGen").textContent = `#${sv.red_brain?.generation || 1}`;

    // Auto-SOAR button
    const soarBtn = document.getElementById("btnAutoSoar");
    const soarOn = Boolean(sv.auto_soar_enabled);
    soarBtn.textContent = soarOn ? "🤖 [A] Auto-SOAR: ON" : "🤖 [A] Auto-SOAR: OFF";
    soarBtn.classList.toggle("active", soarOn);

    // Dual-AI Neural Thought Ticker
    if (sv.red_brain?.last_thought) document.getElementById("redThoughtText").textContent = sv.red_brain.last_thought;
    if (sv.blue_council?.last_thought) document.getElementById("blueThoughtText").textContent = sv.blue_council.last_thought;

    // 4 Upgradeable Towers (100% livres para demonstração ao vivo)
    const towers = sv.towers || {};
    const lvls = sv.tower_levels || {};
    for (const key of ["signature_wall", "entropy_ast_turret", "ml_council", "zeroday_sentinel"]) {
      const card = document.getElementById(`card-${key}`);
      const lvlEl = document.getElementById(`lvl-${key}`);
      const upgBtn = document.getElementById(`upg-${key}`);
      const isOn = Boolean(towers[key]);
      const lv = lvls[key] || 1;
      if (card) { card.classList.toggle("on", isOn); card.classList.toggle("off", !isOn); }
      if (lvlEl) lvlEl.textContent = `${stars(lv)} LVL ${lv} • ${isOn ? "ON" : "OFF"}`;
      if (upgBtn) {
        if (lv >= 3) {
          upgBtn.textContent = "★★★ MAX";
          upgBtn.classList.add("maxed");
          upgBtn.disabled = true;
        } else {
          upgBtn.textContent = `⬆ LVL ${lv + 1}`;
          upgBtn.classList.remove("maxed");
          upgBtn.disabled = false;
        }
      }
    }

    // Active Abilities (livres para demonstração)
    const ab = sv.abilities || {};
    const hpC = ab.honeypot_charges || 0;
    const empC = ab.emp_charges || 0;
    const chHp = document.getElementById("chHoneypot");
    const chEmp = document.getElementById("chEmp");
    chHp.textContent = `×${hpC}`; chHp.classList.toggle("hidden", hpC <= 0);
    chEmp.textContent = `×${empC}`; chEmp.classList.toggle("hidden", empC <= 0);
    document.getElementById("btnAbHoneypot").disabled = false;
    document.getElementById("btnAbEmp").disabled = false;

    const allAiBtn = document.getElementById("btnToggleAllAI");
    allAiBtn.textContent = sv.ai_shield_enabled ? "🛡 [4] IA: ON" : "⚠ [4] IA: OFF";
    allAiBtn.classList.toggle("off", !sv.ai_shield_enabled);

    document.getElementById("retrainBadge").textContent = `+${sv.blue_council?.buffered_samples || 0}`;
    document.getElementById("blueVersionLbl").textContent = sv.blue_council?.metrics?.version || "v1.0";
    document.getElementById("blueAccLbl").textContent = `AUC ${sv.blue_council?.metrics?.ensemble_auc || 100}% • ${sv.blue_council?.metrics?.train_ms || 0} ms`;

    renderRedBrain(sv.red_brain);
    renderSigmaRules(sv.blue_council?.sigma_rules || []);
    renderFeed(sv.events || []);

    if (sv.selected_packet && !state.inFlight.has(sv.selected_packet.id)) {
      selectPacket(sv.selected_packet);
    }
  }

  function renderRedBrain(brain) {
    if (!brain) return;
    document.getElementById("redEvasionRateLbl").textContent = `Gen #${brain.generation} • Evasão: ${brain.evasion_rate_pct}%`;
    const list = document.getElementById("redArmsList");
    list.innerHTML = "";
    for (const arm of (brain.arms || []).slice(0, 8)) {
      const row = document.createElement("div");
      row.className = "arm-item";
      row.title = `Q=${arm.q_value} | Beta(${arm.alpha}, ${arm.beta}) | Evasões ${arm.evasions}/${arm.pulls}`;
      row.innerHTML = `
        <span class="arm-name">${unitIcon(arm.unit_class)} ${escapeHtml(arm.label)}</span>
        <div class="arm-bar"><div style="width:${Math.min(100, arm.expected_evasion_pct)}%"></div></div>
        <span class="arm-val">Q:${arm.q_value.toFixed(2)}</span>
      `;
      list.appendChild(row);
    }
  }

  function renderSigmaRules(rules) {
    document.getElementById("sigmaCountTab").textContent = String(rules.length);
    const list = document.getElementById("sigmaList");
    if (!rules.length) {
      list.innerHTML = `<div class="empty-note">Nenhuma regra Sigma sintetizada ainda. Lance um Zero-Day (Onda 2 ou Fileless) para ver o Auto-SOAR gerar uma regra ao vivo!</div>`;
      return;
    }
    list.innerHTML = "";
    for (const r of [...rules].reverse()) {
      const el = document.createElement("div");
      el.className = "sigma-item";
      el.innerHTML = `
        <div class="sigma-top">
          <span>📜 ${escapeHtml(r.id)} — ${escapeHtml(r.title)}</span>
          <span>Hits: ${r.hits} (${escapeHtml(r.created_version)})</span>
        </div>
        <div class="sigma-expr">IF ${escapeHtml(r.expression)} THEN QUARANTINE</div>
      `;
      list.appendChild(el);
    }
  }

  function selectPacket(pkt) {
    state.selectedPacket = pkt;
    document.getElementById("inspectorEmpty").classList.add("hidden");
    document.getElementById("inspectorBody").classList.remove("hidden");

    const v = pkt.council_votes || {};
    setMeter("voteRF", "voteRFVal", v.random_forest_pct || 0);
    setMeter("voteET", "voteETVal", v.extra_trees_pct || 0);
    setMeter("voteGB", "voteGBVal", v.gradient_boosting_pct || 0);
    setMeter("voteMLP", "voteMLPVal", v.mlp_neural_pct || 0);
    const isoAnom = Boolean(v.isolation_forest_anomaly);
    document.getElementById("voteISO").style.width = isoAnom ? "94%" : "12%";
    document.getElementById("voteISOVal").textContent = isoAnom ? "ANOMALIA" : "NORMAL";

    const famPred = pkt.predicted_family || "—";
    document.getElementById("predFamilyBadge").textContent = `Atribuição: ${famPred} (${pkt.predicted_family_conf || 0}%)`;

    document.getElementById("inspId").textContent = pkt.id;
    document.getElementById("inspFile").textContent = pkt.label;
    document.getElementById("inspTech").textContent = pkt.technique;

    const vEl = document.getElementById("inspVerdict");
    if (pkt.outcome === "AI_QUARANTINED") {
      vEl.textContent = `QUARENTENA (${pkt.triggered_by})`;
      vEl.className = "verdict-pill quarantine";
    } else if (pkt.outcome === "AV_BLOCKED") {
      vEl.textContent = "AV SHA-256 BLOQUEOU";
      vEl.className = "verdict-pill av";
    } else if (pkt.outcome === "LEGIT_PASSED") {
      vEl.textContent = "LEGÍTIMO LIBERADO";
      vEl.className = "verdict-pill ok";
    } else {
      vEl.textContent = pkt.outcome === "FALSE_POSITIVE" ? "FALSO POSITIVO" : "BREACH! ZERO-DAY";
      vEl.className = "verdict-pill breach";
    }

    document.getElementById("inspEnt").textContent = `${Number(pkt.entropy || 0).toFixed(2)} / ${Number(pkt.max_window_entropy || 0).toFixed(2)}`;
    document.getElementById("inspAst").textContent = `${pkt.ast_nodes || 0} / ${pkt.cyclomatic_complexity || 0}`;
    document.getElementById("inspRisk").textContent = `${Number(pkt.ai_risk_pct || 0).toFixed(1)}%`;
    document.getElementById("inspSha").textContent = pkt.sha256 || "—";

    renderDnaRadar(pkt.dna_radar || {});

    document.getElementById("inspPaddingBadge").classList.toggle("hidden", !pkt.padding_detected);
    document.getElementById("inspCfgBadge").classList.toggle("hidden", !pkt.cfg_flattened);

    const hm = document.getElementById("entropyHeatmap");
    hm.innerHTML = "";
    const prof = pkt.entropy_profile || [];
    for (let i = 0; i < 12; i++) {
      const val = Number(prof[i] ?? pkt.entropy ?? 0);
      const bar = document.createElement("div");
      bar.className = `hm-bar ${val >= 5.85 ? "high" : val >= 5.25 ? "mid" : "low"}`;
      bar.style.height = `${Math.max(10, Math.min(100, (val / 8.0) * 100))}%`;
      bar.title = `Janela #${i + 1}: ${val.toFixed(2)} bits/B`;
      hm.appendChild(bar);
    }

    const sb = pkt.sandbox_telemetry || {};
    document.getElementById("inspIO").textContent = `${sb.sandbox_io_kb ?? 0} KB`;
    document.getElementById("inspFiles").textContent = String(sb.files_touched ?? 0);
    document.getElementById("inspVault").textContent = String(sb.vault_reads ?? 0);
    document.getElementById("inspPings").textContent = String(sb.loopback_net_pings ?? 0);
    document.getElementById("inspPorts").textContent = String(sb.unique_ports_probed ?? 0);
    document.getElementById("inspChild").textContent = String(sb.child_procs_spawned ?? 0);

    const mRow = document.getElementById("mitreRow");
    mRow.innerHTML = "";
    for (const tag of (pkt.mitre_tags || []).slice(0, 6)) {
      const chip = document.createElement("span");
      chip.className = "mitre-chip";
      chip.textContent = `${tag.id} ${tag.name}`;
      mRow.appendChild(chip);
    }

    const xList = document.getElementById("xaiList");
    xList.innerHTML = "";
    for (const r of (pkt.xai_reasons || []).slice(0, 4)) {
      const sevCls = r.severity === "CRÍTICO" ? "crit" : r.severity === "ELEVADO" ? "elev" : "norm";
      const row = document.createElement("div");
      row.className = "xai-item";
      row.innerHTML = `
        <span class="xai-label">${escapeHtml(r.label)}</span>
        <span class="xai-obs">${r.observed}</span>
        <span class="xai-sev ${sevCls}">${r.severity}</span>
      `;
      xList.appendChild(row);
    }

    document.getElementById("inspNote").textContent = pkt.ai_reason || pkt.offensive_ai_note || "";
    document.querySelectorAll(".feed-item").forEach((el) => el.classList.toggle("selected", el.dataset.pktId === pkt.id));
  }

  function setMeter(barId, lblId, pct) {
    document.getElementById(barId).style.width = `${Math.max(0, Math.min(100, pct))}%`;
    document.getElementById(lblId).textContent = `${Number(pct).toFixed(1)}%`;
  }

  function explainPacketWhat(pkt) {
    const sb = pkt.sandbox_telemetry || {};
    switch (pkt.unit_class) {
      case "original":
        return "Amostra original sem mutação — hash SHA-256 conhecido na blacklist do antivírus.";
      case "legit":
        return `Script corporativo limpo (entropia ${pkt.entropy.toFixed(2)}, 0 ações suspeitas).`;
      case "legit_packed":
        return `Instalador ZIP legítimo com entropia altíssima (${pkt.entropy.toFixed(2)}), mas uniforme e sem código malicioso (teste anti-falso positivo).`;
      case "ransomware":
        return `Ransomware simulado: criou/renomeou ${sb.files_touched || 0} arquivos (.locked_sim) em sandbox_env/mock_docs (${sb.sandbox_io_kb || 0} KB).`;
      case "infostealer":
        return `Spyware/InfoStealer: leu ${sb.vault_reads || 0} tokens fictícios do cofre e enviou ${sb.loopback_net_pings || 0} pacote(s) TCP com baixa entropia (${pkt.entropy.toFixed(2)}).`;
      case "worm":
        return `Network Worm: varreu ${sb.unique_ports_probed || 0} portas loopback (59995..59999), abriu subprocesso filho e usou AST Control-Flow Flattening.`;
      case "c2bot":
        return `Botnet C2: disparou ${sb.loopback_net_pings || 0} beacons codificados na porta 59999 sem gravar arquivos em disco.`;
      case "fileless":
        return "Fileless LotL: carregou e executou código 100% em memória RAM (types.ModuleType) sem tocar disco nem rede.";
      case "boss":
        return `BOSS APT-Ω Kill Chain: combinou RAM Fileless + ${sb.vault_reads || 0} leituras no cofre + ${sb.unique_ports_probed || 0} portas + ${sb.files_touched || 0} arquivos no disco!`;
      default:
        return pkt.padding_detected
          ? `Polimórfico com Entropy Padding: camuflou entropia global (${pkt.entropy.toFixed(2)}), mas janela 256B expôs pico ${pkt.max_window_entropy.toFixed(2)}!`
          : `Polimórfico XOR/Zlib/Base85: gerou SHA-256 inédito (efeito avalanche) e entropia ${pkt.entropy.toFixed(2)}.`;
    }
  }

  function explainPacketVerdict(pkt) {
    if (pkt.outcome === "AV_BLOCKED") {
      return "🛡 Barrado na Muralha SHA-256: o hash bateu exatamente com a assinatura conhecida.";
    }
    if (pkt.outcome === "LEGIT_PASSED") {
      return `✅ Liberado sem Falso Positivo (risco ${pkt.ai_risk_pct.toFixed(1)}%): os 5 modelos confirmaram tráfego seguro.`;
    }
    if (pkt.outcome === "FALSE_POSITIVE") {
      return `⚠ Falso Positivo (${pkt.ai_risk_pct.toFixed(1)}%): pacote legítimo foi barrado por excesso de sensibilidade.`;
    }
    if (pkt.outcome === "BREACH") {
      return `🚨 INVASÃO (-${pkt.damage_hp || 20} HP): furou o AV SHA-256 e evadiu as torres ativas (risco ${pkt.ai_risk_pct.toFixed(1)}%).`;
    }
    if (pkt.triggered_by === "HONEYPOT_DECOY") {
      return "🍯 Capturado no Cyber Honeypot: a ameaça caiu na isca holográfica e foi quarentenada!";
    }
    if (pkt.sigma_rule_hit) {
      return `📜 Contido pela regra ${pkt.sigma_rule_hit} (Auto-SOAR): o Blue AI aplicou a regra que ele mesmo aprendeu!`;
    }
    if (pkt.triggered_by === "ZERODAY_SENTINEL") {
      return `👁️ Zero-Day caçado pelo IsolationForest (risco ${pkt.ai_risk_pct.toFixed(1)}%): anomalia inédita isolada em quarentena!`;
    }
    return `🔵 Contido por ${pkt.triggered_by} (risco ${pkt.ai_risk_pct.toFixed(1)}%): furou o AV estático, mas os 5 modelos de IA travaram o ataque!`;
  }

  function renderFeed(events) {
    const feed = document.getElementById("eventFeed");
    const filter = state.logFilter || "all";
    // Só revela o pacote no Log no instante exato em que ele colide/é interceptado/passa no mapa!
    const visibleEvents = events.filter((pkt) => !state.inFlight.has(pkt.id));

    const combined = [];
    if (filter === "system") {
      for (const n of [...state.systemNotes].reverse()) combined.push({ kind: "sys", note: n });
    } else if (filter === "packets") {
      for (const pkt of [...visibleEvents].reverse()) combined.push({ kind: "pkt", pkt });
    } else {
      const recentSys = [...state.systemNotes].reverse().slice(0, 8);
      for (const n of recentSys) combined.push({ kind: "sys", note: n });
      for (const pkt of [...visibleEvents].reverse()) combined.push({ kind: "pkt", pkt });
    }

    document.getElementById("feedCounter").textContent = `${visibleEvents.length} pacotes • ${state.systemNotes.length} notas`;
    if (!combined.length) {
      feed.innerHTML = `<div class="empty-note">Aguardando tráfego... Clique em <strong>LANÇAR ONDA 1</strong> e acompanhe aqui a explicação didática de cada evento!</div>`;
      return;
    }

    feed.innerHTML = "";
    for (const entry of combined) {
      if (entry.kind === "sys") {
        const n = entry.note;
        const div = document.createElement("div");
        div.className = `feed-item sys-note sys-${n.style || "gold"}`;
        div.innerHTML = `
          <div class="feed-top">
            <span>${escapeHtml(n.title)}</span>
            <span class="muted-small">${escapeHtml(n.ts)}</span>
          </div>
          <div class="feed-explain">${escapeHtml(n.detail)}</div>
        `;
        feed.appendChild(div);
        continue;
      }

      const pkt = entry.pkt;
      const div = document.createElement("div");
      const cls =
        pkt.outcome === "BREACH" || pkt.outcome === "FALSE_POSITIVE" ? "breach"
        : pkt.unit_class === "boss" ? "boss"
        : pkt.is_zeroday_catch ? "zeroday"
        : pkt.outcome === "AV_BLOCKED" ? "av"
        : pkt.outcome === "LEGIT_PASSED" ? "legit" : "";
      div.className = `feed-item ${cls} ${state.selectedPacket?.id === pkt.id ? "selected" : ""}`;
      div.dataset.pktId = pkt.id;
      const zdTag = pkt.auto_soar_event ? " • 🤖 Auto-SOAR" : (pkt.is_zeroday_catch ? " • 👁️ Zero-Day" : "");
      div.innerHTML = `
        <div class="feed-top">
          <span>${unitIcon(pkt.unit_class)} ${escapeHtml(pkt.id)} — ${escapeHtml(pkt.family_short || pkt.label)}${zdTag}</span>
          <span>Risco ${pkt.ai_risk_pct.toFixed(0)}%</span>
        </div>
        <div class="feed-explain"><strong>O que é:</strong> ${escapeHtml(explainPacketWhat(pkt))}</div>
        <div class="feed-verdict">${escapeHtml(explainPacketVerdict(pkt))}</div>
        <div class="feed-sub">
          <span>${escapeHtml(pkt.label)}</span>
          <span>H=${pkt.entropy.toFixed(2)} • ${pkt.ai_latency_ms ?? 0}ms • ${escapeHtml(pkt.timestamp)}</span>
        </div>
      `;
      div.addEventListener("click", () => selectPacket(pkt));
      div.addEventListener("dblclick", () => { selectPacket(pkt); openDiffModal(); });
      feed.appendChild(div);
    }
  }

  function escapeHtml(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  // ===================== DIFF MODAL [C] =====================
  function openDiffModal() {
    const pkt = state.selectedPacket;
    if (!pkt) return;
    document.getElementById("diffModalTitle").textContent = `Diff Real: ${pkt.id} — ${pkt.family_label || pkt.label}`;
    document.getElementById("diffModalMeta").textContent =
      `${pkt.technique} • Entropia ${pkt.entropy} (Pico ${pkt.max_window_entropy}) • McCabe ${pkt.cyclomatic_complexity} • SHA ${pkt.sha256.slice(0, 18)}...`;
    document.getElementById("diffOriginal").textContent = pkt.original_code_preview || "# Sem preview";
    document.getElementById("diffMutated").textContent = pkt.code_preview || "# Sem preview";
    document.getElementById("diffModal").classList.remove("hidden");
  }

  function closeDiffModal() { document.getElementById("diffModal").classList.add("hidden"); }

  // ===================== ACTIONS =====================
  async function launchCampaignWave(waveNum) {
    if (state.busy) return;
    state.busy = true;
    try {
      const prevHp = state.server?.stats?.server_hp ?? 100;
      const data = await apiPost("/api/campaign-wave", { wave: waveNum });
      const pkts = data.packets || [];
      registerInFlightBatch(pkts, prevHp, data.state?.stats?.server_hp ?? prevHp);
      const w = data.wave || {};
      addSystemLog(
        `🌊 ${w.title || `ONDA ${waveNum}/5`}`,
        w.subtitle || "Execução real em sandbox e inferência dos 5 modelos.",
        waveNum === 5 ? "boss" : "cyan"
      );
      applyServerState(data.state);
      pkts.forEach((p, idx) => enqueuePacketVisual(p, idx * 650));
      state.completedWaves.add(waveNum);
      updateWaveUI(waveNum < 5 ? waveNum + 1 : 5);
      if (waveNum === 5) {
        trackTimer(() => {
          const st = state.server?.stats || {};
          const eff = getEffectiveMetrics();
          const sigs = state.server?.blue_council?.sigma_rules?.length || 0;
          if (eff.hp > 0) {
            addSystemLog(
              `🏆 CAMPANHA CONCLUÍDA — RANK ${st.rank || "S+"} (HP ${eff.hp}%)`,
              `Resumo para a banca: Score ${eff.score}, ${sigs} regras Sigma criadas automaticamente pelo Auto-SOAR e ${eff.fp} falsos positivos nas 5 ondas + BOSS APT-Ω!`,
              "green"
            );
          }
        }, pkts.length * 680 + 3800);
      }
    } finally {
      state.busy = false;
    }
  }

  function updateWaveUI(nextWave) {
    state.selectedWave = nextWave;
    const hints = {
      1: "Original + Legítimo + Polimórfico XOR + Ransomware Clássico",
      2: "Zero-Day InfoStealer + C2 Botnet + ZIP 0-FP — veja o Auto-SOAR criar Regras Sigma!",
      3: "Network Worm (5 portas 59995..59999) + AST Control-Flow Flattening + Ransomware Furtivo",
      4: "Zero-Day Fileless LotL (RAM) + Adversarial Entropy Padding + ZIP 0-FP!",
      5: "👑 BOSS FINAL: APT-Ω Hidra executando Kill Chain completo de 3 estágios!",
    };
    document.querySelectorAll(".wave-btn").forEach((btn) => {
      const w = Number(btn.dataset.wave);
      btn.classList.toggle("active", w === state.selectedWave);
      btn.classList.toggle("completed", state.completedWaves.has(w));
    });
    document.getElementById("btnLaunchWave").textContent =
      state.selectedWave === 5 ? "👑 LANÇAR ONDA 5 (APT-Ω BOSS)" : `▶ LANÇAR ONDA ${state.selectedWave}`;
    document.getElementById("waveDescHint").textContent = hints[state.selectedWave] || "";
  }

  async function spawnSingle(endpoint, body = {}) {
    if (state.busy) return;
    state.busy = true;
    try {
      const prevHp = state.server?.stats?.server_hp ?? 100;
      const data = await apiPost(endpoint, body);
      const pkts = data.packets ? data.packets : (data.packet ? [data.packet] : []);
      registerInFlightBatch(pkts, prevHp, data.state?.stats?.server_hp ?? prevHp);
      applyServerState(data.state);
      pkts.forEach((p, i) => enqueuePacketVisual(p, i * 500));
    } finally {
      state.busy = false;
    }
  }

  async function toggleTower(towerName) {
    const data = await apiPost("/api/toggle-tower", { tower: towerName });
    const t = getMapNodes().towers[towerName];
    if (t) {
      addSystemLog(
        `🛡️ TORRE ${t.name}: ${data.enabled ? "LIGADA" : "DESLIGADA"}`,
        data.enabled
          ? `A camada ${t.name} voltou a proteger o perímetro.`
          : `A camada ${t.name} foi desligada para demonstrar o comportamento da defesa sem ela.`,
        data.enabled ? "cyan" : "red"
      );
      addShockwave(t.x, t.y, data.enabled ? t.color : "#f43f5e", 55);
      addFloater(t.x, t.y - 26, `${t.short}: ${data.enabled ? "ONLINE" : "OFFLINE"}`, data.enabled ? "#6ee7b7" : "#fda4af");
    }
    applyServerState(data.state);
    Sound.towerToggle(Boolean(data.enabled));
  }

  async function upgradeTower(towerName) {
    const data = await apiPost("/api/upgrade-tower", { tower: towerName });
    if (data.ok) {
      Sound.upgrade();
      const t = getMapNodes().towers[towerName];
      if (t) {
        addSystemLog(
          `⬆ EVOLUÇÃO: ${t.name} → LVL ${data.new_level}`,
          "Sensibilidade e cobertura defensiva desta torre foram ampliadas ao vivo.",
          "gold"
        );
        addShockwave(t.x, t.y, "#fde047", 72);
        burstParticles(t.x, t.y, "#fde047", 24, 150);
        addFloater(t.x, t.y - 30, `⬆ ${t.short} LVL ${data.new_level}!`, "#fde047");
      }
    }
    applyServerState(data.state);
  }

  async function triggerAbility(ability) {
    const data = await apiPost("/api/ability", { ability });
    if (!data.ok) { applyServerState(data.state); return; }
    Sound.ability();
    const nodes = getMapNodes();
    if (ability === "honeypot") {
      addSystemLog("🍯 CYBER HONEYPOT IMPLANTADO", data.message || "Isca holográfica ativa para capturar InfoStealer, Worm e C2.", "gold");
      addShockwave(nodes.honeypot.x, nodes.honeypot.y, "#facc15", 85);
      addFloater(nodes.honeypot.x, nodes.honeypot.y - 30, "🍯 HONEYPOT ONLINE!", "#fde047");
    } else if (ability === "emp") {
      empPulse = 1.0;
      addSystemLog("⚡ PULSO EMP NEURAL ATIVADO", data.message || "Desacelera ameaças e reforça sensibilidade dos 5 modelos.", "cyan");
      addFloater(nodes.towers.ml_council.x, nodes.towers.ml_council.y - 45, "⚡ EMP PULSE ATIVO!", "#67e8f9");
    } else if (ability === "patch") {
      addSystemLog("🔧 PATCH DE INTEGRIDADE APLICADO", data.message || "Servidor alvo restaurado (+25% HP).", "green");
      burstParticles(nodes.server.x, nodes.server.y, "#10b981", 30, 140);
      addShockwave(nodes.server.x, nodes.server.y, "#10b981", 70);
      addFloater(nodes.server.x, nodes.server.y - 40, "🔧 +25% HP REPARADO!", "#6ee7b7");
    }
    applyServerState(data.state);
  }

  async function toggleAutoSoar() {
    const data = await apiPost("/api/toggle-autosoar");
    addSystemLog(
      data.auto_soar_enabled ? "🤖 AUTO-SOAR LIGADO (DEFESA AUTÔNOMA)" : "🤖 AUTO-SOAR DESLIGADO (MODO MANUAL)",
      data.auto_soar_enabled
        ? "Ao detectar um Zero-Day, o Blue AI cria Regras Sigma e retreina os 5 modelos automaticamente."
        : "Modo manual: ideal para mostrar um Zero-Day passando pela v1.0 antes de você clicar em [R] Retreinar!",
      data.auto_soar_enabled ? "gold" : "cyan"
    );
    applyServerState(data.state);
    Sound.towerToggle(Boolean(data.auto_soar_enabled));
  }

  async function toggleAllAI() {
    const data = await apiPost("/api/toggle-ai");
    addSystemLog(
      data.ai_shield_enabled ? "🛡 ESCUDO DE IA ATIVADO" : "⚠ ESCUDO DE IA DESATIVADO",
      data.ai_shield_enabled
        ? "Todas as torres inteligentes voltaram a operar junto com a Muralha SHA-256."
        : "Somente o Antivírus legado SHA-256 está ativo — ataques polimórficos e Zero-Days atingirão o Servidor!",
      data.ai_shield_enabled ? "green" : "red"
    );
    applyServerState(data.state);
    Sound.towerToggle(Boolean(data.ai_shield_enabled));
  }

  async function retrainDefense() {
    if (state.busy) return;
    state.busy = true;
    try {
      const data = await apiPost("/api/retrain-ai");
      retrainPulse = 1.0;
      Sound.retrain();
      const after = data.retrain?.after || {};
      addSystemLog(
        `🧬 RETREINO ACTIVE LEARNING → BLUE AI ${after.version || "v1.1"}`,
        `Todos os 5 modelos (RF, ExtraTrees, GB, MLP Neural e IsoForest) foram retreinados em ${after.train_ms || 0} ms com +${data.retrain?.samples_incorporated || 0} amostras reais!`,
        "gold"
      );
      applyServerState(data.state);
    } finally {
      state.busy = false;
    }
  }

  async function resetArena() {
    stopAutoDuel();
    clearPendingTimers();
    state.inFlight.clear();
    visualHp = 100;
    damageTrailHp = 100;
    units.length = 0; beams.length = 0; particles.length = 0; shockwaves.length = 0; floaters.length = 0; trappedOrbs.length = 0;
    state.completedWaves.clear();
    state.hpZeroLogged = false;
    state.lockedUnitId = null;
    state.systemNotes = [];
    const sv = await apiPost("/api/reset");
    addSystemLog(
      "↺ ARENA REINICIADA (HP 100% • BLUE AI v1.0)",
      "Contadores, HP e conhecimento Zero-Day zerados — pronto para começar uma nova apresentação limpa!",
      "cyan"
    );
    applyServerState(sv);
    updateWaveUI(1);
  }

  function startAutoDuel() {
    if (state.autoDuelRunning) return;
    state.autoDuelRunning = true;
    const btn = document.getElementById("btnAutoDuel");
    btn.textContent = "⏹ PARAR AUTO-DUELO IA vs. IA";
    btn.classList.add("running");
    const tick = async () => {
      if (!state.autoDuelRunning) return;
      if (!state.busy) await spawnSingle("/api/coevolution-step");
      if (state.autoDuelRunning) state.autoDuelTimer = setTimeout(tick, state.slowMo ? 3400 : 2200);
    };
    tick();
  }

  function stopAutoDuel() {
    state.autoDuelRunning = false;
    if (state.autoDuelTimer) { clearTimeout(state.autoDuelTimer); state.autoDuelTimer = null; }
    const btn = document.getElementById("btnAutoDuel");
    if (btn) { btn.textContent = "⚔️ INICIAR AUTO-DUELO IA vs. IA"; btn.classList.remove("running"); }
  }

  function switchMode(mode) {
    state.mode = mode;
    if (mode !== "coevolution") stopAutoDuel();
    document.querySelectorAll(".mode-tab").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    document.getElementById("controls-campaign").classList.toggle("hidden", mode !== "campaign");
    document.getElementById("controls-coevolution").classList.toggle("hidden", mode !== "coevolution");
    document.getElementById("controls-sandbox").classList.toggle("hidden", mode !== "sandbox");
  }

  function switchBrainTab(tab) {
    state.brainTab = tab;
    document.querySelectorAll("[data-brain]").forEach((b) => b.classList.toggle("active", b.dataset.brain === tab));
    document.getElementById("brainBlueSection").classList.toggle("hidden", tab === "red" || tab === "sigma");
    document.getElementById("brainRedSection").classList.toggle("hidden", tab === "blue" || tab === "sigma");
    document.getElementById("brainSigmaSection").classList.toggle("hidden", tab !== "sigma");
  }

  function toggleSpeed() {
    state.slowMo = !state.slowMo;
    state.speedFactor = state.slowMo ? 0.42 : 1.0;
    const btn = document.getElementById("btnSpeed");
    btn.textContent = state.slowMo ? "🐢 0.4x Lenta" : "⏱ 1.0x";
    btn.classList.toggle("active", state.slowMo);
  }

  function toggleAudio() {
    Sound.enabled = !Sound.enabled;
    const btn = document.getElementById("btnAudio");
    btn.textContent = Sound.enabled ? "🔊 [M] Som: ON" : "🔇 [M] Som";
    btn.classList.toggle("active", Sound.enabled);
    if (Sound.enabled) Sound.towerToggle(true);
  }

  function toggleTheory() {
    const dr = document.getElementById("theoryDrawer");
    dr.classList.toggle("hidden");
    document.getElementById("btnTheory").classList.toggle("active", !dr.classList.contains("hidden"));
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
    else document.exitFullscreen?.().catch(() => {});
  }

  // ===================== EVENT BINDINGS & HOTKEYS =====================
  function bindEvents() {
    document.querySelectorAll(".mode-tab").forEach((b) => b.addEventListener("click", () => switchMode(b.dataset.mode)));
    document.querySelectorAll(".wave-btn").forEach((b) => b.addEventListener("click", () => updateWaveUI(Number(b.dataset.wave))));
    document.getElementById("btnLaunchWave").addEventListener("click", () => launchCampaignWave(state.selectedWave));
    document.getElementById("btnAutoDuel").addEventListener("click", () => (state.autoDuelRunning ? stopAutoDuel() : startAutoDuel()));
    document.getElementById("btnStepDuel").addEventListener("click", () => spawnSingle("/api/coevolution-step"));

    document.getElementById("btnOrig").addEventListener("click", () => spawnSingle("/api/spawn-original"));
    document.getElementById("btnStress").addEventListener("click", () => spawnSingle("/api/spawn-stress", { count: 8 }));
    document.querySelectorAll("[data-spawn-strategy]").forEach((b) =>
      b.addEventListener("click", () => spawnSingle("/api/spawn-strategy", { strategy: b.dataset.spawnStrategy }))
    );

    document.querySelectorAll("[data-tower]").forEach((b) => b.addEventListener("click", () => toggleTower(b.dataset.tower)));
    document.querySelectorAll("[data-upgrade]").forEach((b) => b.addEventListener("click", () => upgradeTower(b.dataset.upgrade)));

    document.getElementById("btnAbHoneypot").addEventListener("click", () => triggerAbility("honeypot"));
    document.getElementById("btnAbEmp").addEventListener("click", () => triggerAbility("emp"));
    document.getElementById("btnAbPatch").addEventListener("click", () => triggerAbility("patch"));
    document.getElementById("btnAutoSoar").addEventListener("click", toggleAutoSoar);
    document.getElementById("btnToggleAllAI").addEventListener("click", toggleAllAI);
    document.getElementById("btnRetrain").addEventListener("click", retrainDefense);
    document.getElementById("btnReset").addEventListener("click", resetArena);
    document.getElementById("btnSpeed").addEventListener("click", toggleSpeed);
    document.getElementById("btnAudio").addEventListener("click", toggleAudio);
    document.getElementById("btnTheory").addEventListener("click", toggleTheory);
    document.getElementById("btnCloseTheory").addEventListener("click", toggleTheory);
    document.getElementById("btnFullscreen").addEventListener("click", toggleFullscreen);
    document.getElementById("btnOpenDiff").addEventListener("click", openDiffModal);
    document.getElementById("btnCloseDiff").addEventListener("click", closeDiffModal);
    document.getElementById("diffModal").addEventListener("click", (ev) => { if (ev.target.id === "diffModal") closeDiffModal(); });

    document.querySelectorAll("[data-brain]").forEach((b) => b.addEventListener("click", () => switchBrainTab(b.dataset.brain)));
    document.querySelectorAll("[data-logfilter]").forEach((b) =>
      b.addEventListener("click", () => {
        state.logFilter = b.dataset.logfilter;
        document.querySelectorAll("[data-logfilter]").forEach((el) => el.classList.toggle("active", el === b));
        renderFeed(state.server?.events || []);
      })
    );

    document.querySelectorAll("[data-theory-action]").forEach((b) =>
      b.addEventListener("click", () => {
        const act = b.dataset.theoryAction;
        if (act === "worm") spawnSingle("/api/spawn-strategy", { strategy: "network_worm_scanner__ast_cfg_flattening" });
        else if (act === "fileless") spawnSingle("/api/spawn-strategy", { strategy: "fileless_lotl_dropper__string_reflection_lotl" });
        else if (act === "padding") spawnSingle("/api/spawn-strategy", { strategy: "polymorphic_crypter__entropy_mimicry_padding" });
        else if (act === "hardneg") spawnSingle("/api/spawn-strategy", { strategy: "legit_packed" });
      })
    );

    document.addEventListener("keydown", (ev) => {
      if (ev.target && ["INPUT", "TEXTAREA", "SELECT"].includes(ev.target.tagName)) return;
      const k = ev.key.toLowerCase();
      if (k === "1") spawnSingle("/api/spawn-original");
      else if (k === "2") spawnSingle("/api/spawn-polymorphic");
      else if (k === "3") spawnSingle("/api/spawn-mixed");
      else if (k === "4") toggleAllAI();
      else if (k === "5") resetArena();
      else if (k === "6" || k === "s") toggleSpeed();
      else if (k === "7") spawnSingle("/api/spawn-stress", { count: 8 });
      else if (k === "q") toggleTower("signature_wall");
      else if (k === "w") toggleTower("entropy_ast_turret");
      else if (k === "e") toggleTower("ml_council");
      else if (k === "d") toggleTower("zeroday_sentinel");
      else if (k === "h") triggerAbility("honeypot");
      else if (k === "x") triggerAbility("emp");
      else if (k === "p") triggerAbility("patch");
      else if (k === "a") toggleAutoSoar();
      else if (k === "r") retrainDefense();
      else if (k === "t") toggleTheory();
      else if (k === "c") openDiffModal();
      else if (k === "f") toggleFullscreen();
      else if (k === "m") toggleAudio();
      else if (k === "escape") {
        closeDiffModal();
        document.getElementById("theoryDrawer").classList.add("hidden");
        document.getElementById("btnTheory").classList.remove("active");
      }
    });
  }

  async function init() {
    resizeCanvas();
    bindEvents();
    try {
      const sv = await apiGet("/api/state");
      visualHp = sv.stats?.server_hp ?? 100;
      damageTrailHp = visualHp;
      applyServerState(sv);
      updateWaveUI(1);
    } catch (err) {
      console.error("Erro ao conectar à API local:", err);
    }
    requestAnimationFrame(loop);
  }

  init();
})();
