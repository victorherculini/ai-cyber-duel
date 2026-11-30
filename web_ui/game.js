/* AI Cyber Duel — Cyber Tower Defense Engine (100% Offline, Real Backend Telemetry & ML) */
(() => {
  "use strict";

  // ===================== AUDIO SYNTH ENGINE (Web Audio API, Muted by Default) =====================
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
    tone(freq, dur, type = "sine", vol = 0.08, endFreq = null, delay = 0) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime + delay;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (endFreq !== null) osc.frequency.exponentialRampToValueAtTime(Math.max(25, endFreq), now + dur);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(vol, now + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    },
    spawn(isBoss) {
      if (isBoss) {
        this.tone(160, 0.35, "sawtooth", 0.09, 85, 0);
        this.tone(240, 0.35, "sawtooth", 0.08, 120, 0.2);
      } else {
        this.tone(420, 0.09, "triangle", 0.05, 220);
      }
    },
    avBlock() { this.tone(320, 0.14, "square", 0.06, 150); },
    aiLaser() {
      this.tone(920, 0.16, "sawtooth", 0.06, 360);
      this.tone(1280, 0.12, "sine", 0.05, 620, 0.04);
    },
    bossKill() {
      this.tone(180, 0.45, "sawtooth", 0.1, 45);
      this.tone(520, 0.22, "triangle", 0.07, 1040, 0.06);
      this.tone(780, 0.3, "sine", 0.07, 1560, 0.16);
    },
    breach() {
      this.tone(150, 0.32, "sawtooth", 0.11, 68);
      this.tone(110, 0.28, "square", 0.08, 52, 0.14);
    },
    legitSafe() {
      this.tone(660, 0.1, "sine", 0.045, 880);
    },
    towerToggle(on) {
      this.tone(on ? 440 : 380, 0.12, "triangle", 0.06, on ? 760 : 190);
    },
    retrain() {
      this.tone(440, 0.12, "sine", 0.06, 554, 0);
      this.tone(554, 0.12, "sine", 0.06, 659, 0.09);
      this.tone(659, 0.22, "sine", 0.07, 880, 0.18);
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
    selectedPacket: null,
    lockedUnitId: null,
    debriefShownForHp0: false,
    hoverTower: null,
  };

  // ===================== CANVAS ENTITIES =====================
  const canvas = document.getElementById("battleCanvas");
  const ctx = canvas.getContext("2d");
  let W = 1200;
  let H = 465;
  let DPR = Math.min(window.devicePixelRatio || 1, 2);
  let lastFrame = performance.now();
  let animTime = 0;

  const units = [];
  const beams = [];
  const particles = [];
  const shockwaves = [];
  const floaters = [];
  const trappedOrbs = [];
  const ambientDots = Array.from({ length: 42 }, () => ({
    x: Math.random(),
    y: Math.random(),
    vx: 0.008 + Math.random() * 0.022,
    r: 0.9 + Math.random() * 1.6,
    a: 0.12 + Math.random() * 0.28,
  }));

  let shakeAmt = 0;
  let damageFlash = 0;
  let retrainPulse = 0;
  let forgePulse = 0;
  let bannerTimer = null;

  const LANES = [0.27, 0.50, 0.73];

  function getMapNodes() {
    return {
      forge: { x: W * 0.075, y: H * 0.50, r: 34 },
      towers: {
        signature_wall: {
          key: "signature_wall",
          name: "MURALHA SHA-256",
          short: "SHA-256",
          hotkey: "Q",
          x: W * 0.27,
          y: H * 0.50,
          hubY: H * 0.145,
          r: 25,
          range: 72,
          color: "#f59e0b",
        },
        entropy_ast_turret: {
          key: "entropy_ast_turret",
          name: "TORRETA ENTROPIA",
          short: "ENTROPIA",
          hotkey: "W",
          x: W * 0.45,
          y: H * 0.20,
          r: 25,
          range: 185,
          color: "#06b6d4",
        },
        ml_council: {
          key: "ml_council",
          name: "CONSELHO ML (4 IAs)",
          short: "ML 4-IA",
          hotkey: "E",
          x: W * 0.60,
          y: H * 0.50,
          r: 32,
          range: 205,
          color: "#3b82f6",
        },
        zeroday_sentinel: {
          key: "zeroday_sentinel",
          name: "SENTINELA ZERO-DAY",
          short: "ZERO-DAY",
          hotkey: "D",
          x: W * 0.74,
          y: H * 0.79,
          r: 25,
          range: 195,
          color: "#a855f7",
        },
      },
      server: { x: W * 0.905, y: H * 0.55, r: 38 },
      vault: { x: W * 0.905, y: H * 0.175, r: 28 },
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

  // ===================== SPAWNING VISUAL UNITS FROM REAL PACKETS =====================
  function unitColor(pkt) {
    switch (pkt.unit_class) {
      case "original": return "#f59e0b";
      case "legit": return "#10b981";
      case "legit_packed": return "#22d3ee";
      case "phantom": return "#c084fc";
      case "mimic": return "#fb923c";
      case "boss": return "#ec4899";
      default: return "#f43f5e";
    }
  }

  function enqueuePacketVisual(pkt, delayMs = 0) {
    setTimeout(() => {
      const nodes = getMapNodes();
      const laneIdx = typeof pkt.lane === "number" ? pkt.lane % 3 : Math.floor(Math.random() * 3);
      const laneY = H * LANES[laneIdx];
      const isBoss = pkt.unit_class === "boss";
      const speedBase = isBoss ? 86 : pkt.unit_class === "phantom" ? 168 : 138;

      let stopX = nodes.server.x - 32;
      let triggerTower = null;
      if (pkt.outcome === "AV_BLOCKED") {
        stopX = nodes.towers.signature_wall.x - 14;
        triggerTower = "signature_wall";
      } else if (pkt.outcome === "AI_QUARANTINED" || pkt.outcome === "FALSE_POSITIVE") {
        if (pkt.triggered_by === "ENTROPY_TURRET") {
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
        r: isBoss ? 25 : 13.5,
        color: unitColor(pkt),
        stopX,
        triggerTower,
        phase: "moving", // moving | boss_engage | captured | done
        engageTimer: isBoss ? 0.95 : 0.0,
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
        showBanner(
          "⚠ ALERTA MÁXIMO — AMEAÇA CO-EVOLUTIVA",
          "👑 BOSS: HIDRA CO-EVOLUTIVA DETECTADA",
          "AST Profundo + Adversarial Entropy Padding + Loopback TCP 127.0.0.1:59999",
          true
        );
      }
    }, delayMs);
  }

  function burstParticles(x, y, color, count = 20, speed = 150) {
    for (let i = 0; i < count; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = (0.3 + Math.random() * 0.9) * speed;
      particles.push({
        x,
        y,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd,
        r: 1.5 + Math.random() * 3.0,
        color,
        life: 0.45 + Math.random() * 0.45,
        maxLife: 0.9,
      });
    }
  }

  function addShockwave(x, y, color, maxR = 65) {
    shockwaves.push({ x, y, r: 8, maxR, color, alpha: 0.95 });
  }

  function addFloater(x, y, text, color = "#fff") {
    floaters.push({ x, y, vy: -34, text, color, life: 1.45, maxLife: 1.45 });
  }

  function addBeam(x1, y1, x2, y2, color, width = 3.2, life = 0.42) {
    beams.push({ x1, y1, x2, y2, color, width, life, maxLife: life });
  }

  function addTrappedOrb(color, isBoss) {
    trappedOrbs.push({
      ang: Math.random() * Math.PI * 2,
      dist: 6 + Math.random() * 14,
      spd: (0.8 + Math.random() * 1.4) * (Math.random() < 0.5 ? 1 : -1),
      r: isBoss ? 4.8 : 3.0,
      color,
    });
    if (trappedOrbs.length > 22) trappedOrbs.shift();
  }

  // ===================== UPDATE SIMULATION LOOP =====================
  function update(dtRaw) {
    const dt = Math.min(0.05, dtRaw) * state.speedFactor;
    animTime += dt;
    const nodes = getMapNodes();

    if (shakeAmt > 0) shakeAmt = Math.max(0, shakeAmt - dt * 26);
    if (damageFlash > 0) damageFlash = Math.max(0, damageFlash - dt * 1.9);
    if (retrainPulse > 0) retrainPulse = Math.max(0, retrainPulse - dt * 1.15);
    if (forgePulse > 0) forgePulse = Math.max(0, forgePulse - dt * 2.4);

    // Ambient background drift
    for (const d of ambientDots) {
      d.x += d.vx * dt;
      if (d.x > 1.02) {
        d.x = -0.02;
        d.y = Math.random();
      }
    }

    // Trapped quarantine orbs
    for (const o of trappedOrbs) o.ang += o.spd * dt;

    // Units movement & combat resolution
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
        // Slight wave motion for stealth phantoms
        if (u.pkt.unit_class === "phantom") {
          u.y = u.targetY + Math.sin(u.age * 7.5) * 9;
        }
        u.trail.push({ x: u.x, y: u.y });
        if (u.trail.length > 18) u.trail.shift();

        // Check crossing SHA-256 Wall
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
            shakeAmt = u.pkt.unit_class === "boss" ? 16 : 9;
            damageFlash = u.pkt.unit_class === "boss" ? 0.95 : 0.65;
            burstParticles(nodes.server.x, nodes.server.y, "#f43f5e", 34, 190);
            addShockwave(nodes.server.x, nodes.server.y, "#f43f5e", 88);
            addFloater(nodes.server.x - 16, nodes.server.y - 34, `-${u.pkt.damage_hp || 20} HP BREACH!`, "#ff6b81");
            Sound.breach();
            units.splice(i, 1);
            checkDefeatOverlay();
            continue;
          } else {
            // LEGIT_PASSED
            burstParticles(nodes.server.x, nodes.server.y, u.color, 14, 90);
            addShockwave(nodes.server.x, nodes.server.y, u.color, 44);
            addFloater(
              nodes.server.x - 20,
              nodes.server.y - 28,
              u.pkt.unit_class === "legit_packed" ? "✔ 0 FP ZIP SAFE!" : "✔ LEGIT OK",
              "#6ee7b7"
            );
            Sound.legitSafe();
            units.splice(i, 1);
            continue;
          }
        }
      } else if (u.phase === "boss_engage") {
        // Multi-tower synchronized TRI-BEAM boss showdown!
        u.engageTimer -= dt;
        u.bossArmor = Math.max(0, u.engageTimer / 0.95);
        const tws = state.server?.towers || {};
        if (Math.random() < 0.45) {
          if (tws.ml_council) addBeam(nodes.towers.ml_council.x, nodes.towers.ml_council.y, u.x, u.y, "#38bdf8", 4.2, 0.15);
          if (tws.entropy_ast_turret) addBeam(nodes.towers.entropy_ast_turret.x, nodes.towers.entropy_ast_turret.y, u.x, u.y, "#22d3ee", 2.8, 0.15);
          if (tws.zeroday_sentinel) addBeam(nodes.towers.zeroday_sentinel.x, nodes.towers.zeroday_sentinel.y, u.x, u.y, "#c084fc", 3.0, 0.15);
          burstParticles(u.x, u.y, "#ec4899", 5, 110);
        }
        if (u.engageTimer <= 0) {
          Sound.bossKill();
          addShockwave(u.x, u.y, "#ec4899", 115);
          addShockwave(u.x, u.y, "#22d3ee", 82);
          burstParticles(u.x, u.y, "#ec4899", 45, 230);
          burstParticles(u.x, u.y, "#22d3ee", 30, 180);
          addFloater(u.x, u.y - 34, `👑 BOSS NEUTRALIZED +${u.pkt.score_delta}`, "#6ee7b7");
          u.phase = "captured";
          u.captureStartX = u.x;
          u.captureStartY = u.y;
          u.captureProgress = 0;
        }
      } else if (u.phase === "captured") {
        u.captureProgress += dt * 1.9;
        const t = Math.min(1, u.captureProgress);
        const ease = 1 - Math.pow(1 - t, 3);
        u.x = u.captureStartX + (nodes.vault.x - u.captureStartX) * ease;
        u.y = u.captureStartY + (nodes.vault.y - u.captureStartY) * ease - Math.sin(t * Math.PI) * 34;
        if (t >= 1) {
          addTrappedOrb(u.color, u.pkt.unit_class === "boss");
          addShockwave(nodes.vault.x, nodes.vault.y, "#a855f7", 36);
          units.splice(i, 1);
        }
      }
    }

    // Beams
    for (let i = beams.length - 1; i >= 0; i--) {
      beams[i].life -= dt;
      if (beams[i].life <= 0) beams.splice(i, 1);
    }

    // Particles
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vx *= 0.94;
      p.vy *= 0.94;
      p.life -= dt;
      if (p.life <= 0) particles.splice(i, 1);
    }

    // Shockwaves
    for (let i = shockwaves.length - 1; i >= 0; i--) {
      const s = shockwaves[i];
      s.r += (s.maxR - s.r) * Math.min(1, dt * 8.5);
      s.alpha -= dt * 1.65;
      if (s.alpha <= 0.02) shockwaves.splice(i, 1);
    }

    // Floaters
    for (let i = floaters.length - 1; i >= 0; i--) {
      const f = floaters[i];
      f.y += f.vy * dt;
      f.life -= dt;
      if (f.life <= 0) floaters.splice(i, 1);
    }
  }

  function triggerIntercept(u, nodes) {
    const srcKey = u.triggerTower || "ml_council";
    const src = nodes.towers[srcKey] || nodes.towers.ml_council;
    addBeam(src.x, src.y, u.x, u.y, src.color, 3.8, 0.45);
    // Secondary support beam if Zero-Day Sentinel also flagged anomaly
    if (u.pkt.iso_anomaly && state.server?.towers?.zeroday_sentinel && srcKey !== "zeroday_sentinel") {
      addBeam(nodes.towers.zeroday_sentinel.x, nodes.towers.zeroday_sentinel.y, u.x, u.y, "#c084fc", 2.2, 0.35);
    }
    burstParticles(u.x, u.y, src.color, 26, 155);
    addShockwave(u.x, u.y, src.color, 64);
    const label = u.pkt.padding_detected
      ? `🔍 PADDING EXPOSED +${u.pkt.score_delta}`
      : `⚡ NEURAL LOCK +${u.pkt.score_delta}`;
    addFloater(u.x, u.y - 22, label, "#67e8f9");
    Sound.aiLaser();

    u.phase = "captured";
    u.captureStartX = u.x;
    u.captureStartY = u.y;
    u.captureProgress = 0;
  }

  // ===================== RENDERING ENGINE (60 FPS NEON CYBER MAP) =====================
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

    // 1) Deep cyber gradient backdrop
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, "#050915");
    bg.addColorStop(0.5, "#070f23");
    bg.addColorStop(1, "#050915");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // 2) Subtle cyber hex / tactical grid
    ctx.strokeStyle = "rgba(56, 189, 248, 0.06)";
    ctx.lineWidth = 1;
    const grid = 36;
    for (let x = 0; x < W; x += grid) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, H);
      ctx.stroke();
    }
    for (let y = 0; y < H; y += grid) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(W, y);
      ctx.stroke();
    }

    // Sweeping horizontal radar scanline
    const scanX = ((animTime * 115) % (W + 180)) - 90;
    const scanGrad = ctx.createLinearGradient(scanX - 70, 0, scanX + 10, 0);
    scanGrad.addColorStop(0, "rgba(34, 211, 238, 0)");
    scanGrad.addColorStop(1, "rgba(34, 211, 238, 0.06)");
    ctx.fillStyle = scanGrad;
    ctx.fillRect(scanX - 70, 0, 80, H);

    // Ambient cyber particles
    for (const d of ambientDots) {
      ctx.fillStyle = `rgba(56, 189, 248, ${d.a})`;
      ctx.beginPath();
      ctx.arc(d.x * W, d.y * H, d.r, 0, Math.PI * 2);
      ctx.fill();
    }

    const nodes = getMapNodes();
    const towersOn = state.server?.towers || {
      signature_wall: true,
      entropy_ast_turret: true,
      ml_council: true,
      zeroday_sentinel: true,
    };

    // 3) 3 Cyber Data Conduits (Lanes)
    for (let li = 0; li < LANES.length; li++) {
      const ly = H * LANES[li];
      ctx.strokeStyle = "rgba(34, 211, 238, 0.14)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(nodes.forge.x + 28, ly);
      ctx.lineTo(nodes.server.x - 30, ly);
      ctx.stroke();

      // Animated data pulse chevron along conduit
      ctx.save();
      ctx.setLineDash([12, 26]);
      ctx.lineDashOffset = -(animTime * 75 + li * 40);
      ctx.strokeStyle = "rgba(56, 189, 248, 0.28)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(nodes.forge.x + 28, ly);
      ctx.lineTo(nodes.server.x - 30, ly);
      ctx.stroke();
      ctx.restore();
    }

    // Golden neural pulse wave on Active Learning Retrain
    if (retrainPulse > 0) {
      const pr = (1 - retrainPulse) * W * 0.65;
      ctx.save();
      ctx.strokeStyle = `rgba(250, 204, 21, ${retrainPulse * 0.85})`;
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(nodes.towers.ml_council.x, nodes.towers.ml_council.y, pr, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    // 4) LEFT BASE — RED AI NEURAL FORGE
    drawRedForge(nodes.forge);

    // 5) 4 INTERACTIVE DEFENSE TOWERS
    drawSignatureWall(nodes.towers.signature_wall, towersOn.signature_wall);
    drawEntropyTurret(nodes.towers.entropy_ast_turret, towersOn.entropy_ast_turret);
    drawMlCouncilNexus(nodes.towers.ml_council, towersOn.ml_council);
    drawZeroDaySentinel(nodes.towers.zeroday_sentinel, towersOn.zeroday_sentinel);

    // 6) RIGHT CITADEL — DATACENTER CORE + QUARANTINE VAULT
    drawDatacenterCore(nodes.server);
    drawQuarantineVault(nodes.vault);

    // 7) LASER BEAMS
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
      const mx = (b.x1 + b.x2) / 2 + (Math.random() - 0.5) * 6;
      const my = (b.y1 + b.y2) / 2 + (Math.random() - 0.5) * 6;
      ctx.lineTo(mx, my);
      ctx.lineTo(b.x2, b.y2);
      ctx.stroke();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = Math.max(1, b.width * 0.35);
      ctx.stroke();
      ctx.restore();
    }

    // 8) FLYING UNITS
    for (const u of units) drawUnit(u);

    // 9) SHOCKWAVES & PARTICLES
    for (const s of shockwaves) {
      ctx.save();
      ctx.strokeStyle = s.color;
      ctx.globalAlpha = Math.max(0, s.alpha);
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    for (const p of particles) {
      ctx.save();
      ctx.globalAlpha = Math.max(0, p.life / p.maxLife);
      ctx.fillStyle = p.color;
      ctx.shadowColor = p.color;
      ctx.shadowBlur = 8;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    // 10) FLOATING COMBAT TEXT
    for (const f of floaters) {
      ctx.save();
      ctx.globalAlpha = Math.min(1, f.life / 0.5);
      ctx.font = "800 12px Consolas, monospace";
      ctx.textAlign = "center";
      ctx.fillStyle = "#040710";
      ctx.fillText(f.text, f.x + 1, f.y + 1);
      ctx.fillStyle = f.color;
      ctx.fillText(f.text, f.x, f.y);
      ctx.restore();
    }

    // 11) EMBEDDED ARMS-RACE TELEMETRY SPARKLINE (Bottom-Left)
    drawArmsRaceSparkline();

    // 12) RED VIGNETTE FLASH ON SERVER BREACH
    if (damageFlash > 0.01) {
      const vig = ctx.createRadialGradient(W / 2, H / 2, W * 0.25, W / 2, H / 2, W * 0.65);
      vig.addColorStop(0, "rgba(244, 63, 94, 0)");
      vig.addColorStop(1, `rgba(244, 63, 94, ${damageFlash * 0.5})`);
      ctx.fillStyle = vig;
      ctx.fillRect(0, 0, W, H);
    }

    ctx.restore();
  }

  function drawRedForge(node) {
    const { x, y, r } = node;
    const gen = state.server?.red_brain?.generation || 1;
    ctx.save();
    ctx.shadowColor = "#f43f5e";
    ctx.shadowBlur = 18 + forgePulse * 18;
    drawPolygon(x, y, r + 4, 6, animTime * 0.35);
    ctx.fillStyle = "rgba(136, 19, 55, 0.55)";
    ctx.fill();
    ctx.strokeStyle = "#f43f5e";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    drawPolygon(x, y, r * 0.6, 6, -animTime * 0.7);
    ctx.strokeStyle = "#fb923c";
    ctx.lineWidth = 1.6;
    ctx.stroke();

    ctx.shadowBlur = 0;
    ctx.fillStyle = "#ffe4e6";
    ctx.font = "900 11px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText("RED AI", x, y - 3);
    ctx.fillStyle = "#fda4af";
    ctx.font = "800 10px Consolas, monospace";
    ctx.fillText(`GEN #${gen}`, x, y + 11);

    ctx.fillStyle = "#fca5a5";
    ctx.font = "700 10px Segoe UI, sans-serif";
    ctx.fillText("FÁBRICA POLIMÓRFICA", x, y + r + 18);
    ctx.restore();
  }

  function drawHoverHalo(t, enabled) {
    if (state.hoverTower !== t.key) return;
    ctx.save();
    ctx.strokeStyle = enabled ? t.color : "#f43f5e";
    ctx.fillStyle = enabled ? "rgba(34, 211, 238, 0.07)" : "rgba(244, 63, 94, 0.08)";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    ctx.arc(t.x, t.y, t.range, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawSignatureWall(t, on) {
    drawHoverHalo(t, on);
    ctx.save();
    // Vertical laser curtain across all 3 lanes
    ctx.strokeStyle = on ? "rgba(245, 158, 11, 0.75)" : "rgba(100, 116, 139, 0.28)";
    ctx.lineWidth = on ? 4 : 2;
    ctx.setLineDash(on ? [10, 6] : [4, 10]);
    ctx.lineDashOffset = on ? -animTime * 35 : 0;
    if (on) {
      ctx.shadowColor = "#f59e0b";
      ctx.shadowBlur = 14;
    }
    ctx.beginPath();
    ctx.moveTo(t.x, H * 0.16);
    ctx.lineTo(t.x, H * 0.84);
    ctx.stroke();
    ctx.setLineDash([]);

    // Top hub node
    const hy = t.hubY;
    ctx.fillStyle = on ? "rgba(120, 53, 15, 0.85)" : "rgba(30, 41, 59, 0.8)";
    ctx.strokeStyle = on ? "#f59e0b" : "#64748b";
    ctx.lineWidth = 2;
    drawPolygon(t.x, hy, 20, 4, Math.PI / 4);
    ctx.fill();
    ctx.stroke();

    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#fef3c7" : "#94a3b8";
    ctx.font = "800 10px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(on ? "SHA" : "OFF", t.x, hy + 3);
    ctx.fillText(`[${t.hotkey}] MURALHA AV`, t.x, hy - 26);
    ctx.restore();
  }

  function drawEntropyTurret(t, on) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    if (on) {
      // Sweeping scan cone
      ctx.fillStyle = "rgba(6, 182, 212, 0.08)";
      ctx.beginPath();
      ctx.moveTo(x, y);
      const a = Math.PI * 0.5 + Math.sin(animTime * 1.9) * 0.6;
      ctx.arc(x, y, 115, a - 0.22, a + 0.22);
      ctx.closePath();
      ctx.fill();
      ctx.shadowColor = "#06b6d4";
      ctx.shadowBlur = 16;
    }
    drawPolygon(x, y, r, 6, Math.PI / 6);
    ctx.fillStyle = on ? "rgba(8, 51, 68, 0.9)" : "rgba(30, 41, 59, 0.75)";
    ctx.fill();
    ctx.strokeStyle = on ? "#22d3ee" : "#64748b";
    ctx.lineWidth = 2.2;
    ctx.stroke();

    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#cffafe" : "#94a3b8";
    ctx.font = "800 10px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(on ? "H/AST" : "OFF", x, y + 3);
    ctx.fillText(`[${t.hotkey}] TORRETA ENTROPIA`, x, y - r - 8);
    ctx.restore();
  }

  function drawMlCouncilNexus(t, on) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    const upgraded = (state.server?.blue_council?.retrain_count || 0) > 0;
    const ver = state.server?.blue_council?.metrics?.version || "v1.0";

    if (on) {
      // Rotating outer synaptic ring
      ctx.strokeStyle = upgraded ? "rgba(250, 204, 21, 0.72)" : "rgba(59, 130, 246, 0.55)";
      ctx.lineWidth = upgraded ? 2.6 : 1.8;
      ctx.setLineDash([8, 6]);
      ctx.beginPath();
      ctx.arc(x, y, r + 12, animTime * 0.9, animTime * 0.9 + Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.shadowColor = upgraded ? "#facc15" : "#3b82f6";
      ctx.shadowBlur = 22;
    }

    drawPolygon(x, y, r, 8, animTime * 0.25);
    ctx.fillStyle = on ? "rgba(15, 29, 68, 0.92)" : "rgba(30, 41, 59, 0.75)";
    ctx.fill();
    ctx.strokeStyle = on ? (upgraded ? "#facc15" : "#38bdf8") : "#64748b";
    ctx.lineWidth = 2.6;
    ctx.stroke();

    // Mini 3-node neural triangle inside core
    if (on) {
      const pts = [
        [x - 10, y - 7],
        [x - 10, y + 7],
        [x + 10, y],
      ];
      ctx.strokeStyle = "rgba(125, 211, 252, 0.7)";
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      ctx.lineTo(pts[2][0], pts[2][1]);
      ctx.lineTo(pts[1][0], pts[1][1]);
      ctx.stroke();
      for (const [px, py] of pts) {
        ctx.fillStyle = upgraded ? "#fde047" : "#38bdf8";
        ctx.beginPath();
        ctx.arc(px, py, 3, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#e0f2fe" : "#94a3b8";
    ctx.font = "800 10px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(`[${t.hotkey}] CONSELHO ML ${ver}`, x, y - r - 16);
    ctx.fillStyle = on ? (upgraded ? "#fde047" : "#7dd3fc") : "#f43f5e";
    ctx.fillText(on ? "RF • GB • MLP" : "OFFLINE", x, y + r + 15);
    ctx.restore();
  }

  function drawZeroDaySentinel(t, on) {
    drawHoverHalo(t, on);
    ctx.save();
    const { x, y, r } = t;
    if (on) {
      // Rotating radar sweep
      const ang = animTime * 2.1;
      const g = ctx.createRadialGradient(x, y, 4, x, y, 105);
      g.addColorStop(0, "rgba(168, 85, 247, 0.24)");
      g.addColorStop(1, "rgba(168, 85, 247, 0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.arc(x, y, 105, ang, ang + 0.72);
      ctx.closePath();
      ctx.fill();

      ctx.shadowColor = "#a855f7";
      ctx.shadowBlur = 16;
    }

    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = on ? "rgba(46, 16, 101, 0.88)" : "rgba(30, 41, 59, 0.75)";
    ctx.fill();
    ctx.strokeStyle = on ? "#c084fc" : "#64748b";
    ctx.lineWidth = 2.2;
    ctx.stroke();

    ctx.shadowBlur = 0;
    ctx.fillStyle = on ? "#f3e8ff" : "#94a3b8";
    ctx.font = "800 10px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(on ? "ISO" : "OFF", x, y + 3);
    ctx.fillText(`[${t.hotkey}] ZERO-DAY EDR`, x, y + r + 15);
    ctx.restore();
  }

  function drawDatacenterCore(node) {
    const { x, y, r } = node;
    const hp = state.server?.stats?.server_hp ?? 100;
    const hpColor = hp >= 70 ? "#10b981" : hp >= 35 ? "#f59e0b" : "#f43f5e";

    ctx.save();
    ctx.shadowColor = hpColor;
    ctx.shadowBlur = 18;
    drawPolygon(x, y, r, 8, Math.PI / 8);
    ctx.fillStyle = "rgba(8, 17, 36, 0.94)";
    ctx.fill();
    ctx.strokeStyle = hpColor;
    ctx.lineWidth = 2.6;
    ctx.stroke();

    // Server rack LED lines inside core
    ctx.shadowBlur = 0;
    for (let k = -1; k <= 1; k++) {
      ctx.fillStyle = "rgba(148, 163, 184, 0.25)";
      ctx.fillRect(x - 16, y + k * 9 - 3, 32, 5);
      ctx.fillStyle = hpColor;
      ctx.fillRect(x - 14, y + k * 9 - 2, 5, 3);
    }

    // Overhead HP BAR
    const bw = 78;
    const bh = 9;
    const bx = x - bw / 2;
    const by = y - r - 20;
    ctx.fillStyle = "rgba(15, 23, 42, 0.95)";
    ctx.fillRect(bx, by, bw, bh);
    ctx.fillStyle = hpColor;
    ctx.fillRect(bx + 1, by + 1, Math.max(0, (bw - 2) * (hp / 100)), bh - 2);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.35)";
    ctx.lineWidth = 1;
    ctx.strokeRect(bx, by, bw, bh);

    ctx.fillStyle = "#f8fafc";
    ctx.font = "800 10.5px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(`HP ${hp}%`, x, by - 5);
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "700 10px Segoe UI, sans-serif";
    ctx.fillText("SERVIDOR ALVO", x, y + r + 15);
    ctx.restore();
  }

  function drawQuarantineVault(node) {
    const { x, y, r } = node;
    const qCount = state.server?.stats?.ai_intercepted || 0;
    ctx.save();
    ctx.shadowColor = "#a855f7";
    ctx.shadowBlur = 14;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(38, 12, 74, 0.65)";
    ctx.fill();
    ctx.strokeStyle = "#a855f7";
    ctx.lineWidth = 2;
    ctx.stroke();

    // Orbiting trapped threat orbs
    for (const o of trappedOrbs) {
      const ox = x + Math.cos(o.ang) * o.dist;
      const oy = y + Math.sin(o.ang) * o.dist;
      ctx.fillStyle = o.color;
      ctx.beginPath();
      ctx.arc(ox, oy, o.r, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.shadowBlur = 0;
    ctx.fillStyle = "#e9d5ff";
    ctx.font = "800 10px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillText(`QUARENTENA (${qCount})`, x, y - r - 7);
    ctx.restore();
  }

  function drawUnit(u) {
    const { x, y, r, color, pkt } = u;
    ctx.save();

    // Luminous motion trail
    if (u.trail.length > 1) {
      for (let t = 1; t < u.trail.length; t++) {
        const a = (t / u.trail.length) * 0.48;
        ctx.strokeStyle = color;
        ctx.globalAlpha = a;
        ctx.lineWidth = Math.max(1.5, (t / u.trail.length) * (pkt.unit_class === "boss" ? 9 : 4.5));
        ctx.beginPath();
        ctx.moveTo(u.trail[t - 1].x, u.trail[t - 1].y);
        ctx.lineTo(u.trail[t].x, u.trail[t].y);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }

    ctx.shadowColor = color;
    ctx.shadowBlur = pkt.unit_class === "boss" ? 26 : 15;

    if (pkt.unit_class === "boss") {
      // Giant multi-ring rotating Hydra BOSS
      drawPolygon(x, y, r, 8, animTime * 1.2);
      ctx.fillStyle = "rgba(131, 24, 67, 0.9)";
      ctx.fill();
      ctx.strokeStyle = "#ec4899";
      ctx.lineWidth = 3;
      ctx.stroke();

      drawPolygon(x, y, r * 0.62, 5, -animTime * 2.1);
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 2;
      ctx.stroke();

      // 4 orbiting hydra satellite nodes
      for (let k = 0; k < 4; k++) {
        const a = animTime * 2.6 + (k * Math.PI) / 2;
        ctx.fillStyle = "#fb7185";
        ctx.beginPath();
        ctx.arc(x + Math.cos(a) * (r + 8), y + Math.sin(a) * (r + 8), 4, 0, Math.PI * 2);
        ctx.fill();
      }

      // Boss overhead armor bar
      ctx.shadowBlur = 0;
      const bw = 64;
      ctx.fillStyle = "rgba(0,0,0,0.75)";
      ctx.fillRect(x - bw / 2, y - r - 18, bw, 7);
      ctx.fillStyle = "#ec4899";
      ctx.fillRect(x - bw / 2 + 1, y - r - 17, (bw - 2) * u.bossArmor, 5);
      ctx.fillStyle = "#fce7f3";
      ctx.font = "900 10px Consolas, monospace";
      ctx.textAlign = "center";
      ctx.fillText("👑 BOSS HIDRA", x, y - r - 22);
    } else if (pkt.unit_class === "mimic") {
      // Dual-ring deceptive Entropy Padding Mimic (emerald outer mask, crimson inner threat!)
      ctx.beginPath();
      ctx.arc(x, y, r + 3, 0, Math.PI * 2);
      ctx.strokeStyle = "#10b981";
      ctx.lineWidth = 2.4;
      ctx.stroke();
      drawPolygon(x, y, r * 0.72, 4, animTime * 3.2);
      ctx.fillStyle = "#fb923c";
      ctx.fill();
    } else if (pkt.unit_class === "phantom") {
      // Stealth violet phasing chevron
      ctx.globalAlpha = 0.6 + 0.35 * Math.sin(animTime * 11);
      drawPolygon(x, y, r + 1, 3, 0);
      ctx.fillStyle = "rgba(168, 85, 247, 0.8)";
      ctx.fill();
      ctx.strokeStyle = "#e9d5ff";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.globalAlpha = 1;
    } else if (pkt.unit_class === "legit_packed") {
      drawPolygon(x, y, r, 6, 0);
      ctx.fillStyle = "rgba(8, 145, 178, 0.85)";
      ctx.fill();
      ctx.strokeStyle = "#67e8f9";
      ctx.lineWidth = 2;
      ctx.stroke();
    } else if (pkt.unit_class === "legit") {
      ctx.beginPath();
      ctx.arc(x, y, r - 1, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(16, 185, 129, 0.85)";
      ctx.fill();
      ctx.strokeStyle = "#a7f3d0";
      ctx.lineWidth = 2;
      ctx.stroke();
    } else if (pkt.unit_class === "original") {
      drawPolygon(x, y, r, 4, Math.PI / 4);
      ctx.fillStyle = "rgba(245, 158, 11, 0.9)";
      ctx.fill();
      ctx.strokeStyle = "#fef3c7";
      ctx.lineWidth = 2;
      ctx.stroke();
    } else {
      // Morphing polymorphic raider polygon!
      drawPolygon(x, y, r, u.sides, animTime * 3.5);
      ctx.fillStyle = "rgba(244, 63, 94, 0.88)";
      ctx.fill();
      ctx.strokeStyle = "#ffe4e6";
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // Locked target reticle when user clicked unit
    if (state.lockedUnitId === u.id) {
      ctx.shadowBlur = 0;
      ctx.strokeStyle = "#22d3ee";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(x, y, r + 9, animTime * 2, animTime * 2 + Math.PI * 1.4);
      ctx.stroke();
    }

    // Compact live telemetry badge below unit
    ctx.shadowBlur = 0;
    ctx.font = "700 9.5px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.fillStyle = "#e2e8f0";
    const tag = pkt.unit_class === "legit_packed"
      ? `ZIP H:${pkt.entropy.toFixed(1)}`
      : `${pkt.sha256.slice(0, 5)}|H:${pkt.entropy.toFixed(1)}`;
    ctx.fillText(tag, x, y + r + 13);
    ctx.restore();
  }

  function drawArmsRaceSparkline() {
    const hist = state.server?.arms_race_history || [];
    const gw = 235;
    const gh = 72;
    const gx = 12;
    const gy = H - gh - 10;

    ctx.save();
    ctx.fillStyle = "rgba(5, 10, 22, 0.82)";
    ctx.strokeStyle = "rgba(56, 189, 248, 0.28)";
    ctx.lineWidth = 1;
    ctx.fillRect(gx, gy, gw, gh);
    ctx.strokeRect(gx, gy, gw, gh);

    ctx.font = "800 9.5px Consolas, monospace";
    ctx.fillStyle = "#7dd3fc";
    ctx.fillText("CO-EVOLUÇÃO: BLUE RISK vs RED EVASÃO", gx + 7, gy + 12);

    if (hist.length >= 2) {
      const plotX = gx + 8;
      const plotY = gy + 18;
      const plotW = gw - 16;
      const plotH = gh - 25;

      // Blue risk % curve (cyan)
      ctx.strokeStyle = "#22d3ee";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      hist.forEach((pt, idx) => {
        const px = plotX + (idx / (hist.length - 1)) * plotW;
        const py = plotY + plotH * (1 - Math.min(100, pt.blue_risk_pct) / 100);
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();

      // Red evasion % curve (crimson)
      ctx.strokeStyle = "#f43f5e";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      hist.forEach((pt, idx) => {
        const px = plotX + (idx / (hist.length - 1)) * plotW;
        const py = plotY + plotH * (1 - Math.min(100, pt.red_evasion_pct) / 100);
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
    } else {
      ctx.fillStyle = "#64748b";
      ctx.font = "600 10px Segoe UI, sans-serif";
      ctx.fillText("Lance ataques para traçar a corrida armamentista", gx + 8, gy + 45);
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

  // ===================== CANVAS INTERACTIVITY (CLICK TOWERS & UNITS) =====================
  function canvasCoords(ev) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((ev.clientX - rect.left) / rect.width) * W,
      y: ((ev.clientY - rect.top) / rect.height) * H,
    };
  }

  function hitTestTower(mx, my) {
    const nodes = getMapNodes();
    for (const key of Object.keys(nodes.towers)) {
      const t = nodes.towers[key];
      if (key === "signature_wall") {
        if (Math.abs(mx - t.x) <= 22 && my >= H * 0.10 && my <= H * 0.85) return key;
      } else {
        if (Math.hypot(mx - t.x, my - t.y) <= t.r + 12) return key;
      }
    }
    return null;
  }

  canvas.addEventListener("mousemove", (ev) => {
    const { x, y } = canvasCoords(ev);
    state.hoverTower = hitTestTower(x, y);
    const hitUnit = units.some((u) => Math.hypot(x - u.x, y - u.y) <= u.r + 10);
    canvas.style.cursor = state.hoverTower || hitUnit ? "pointer" : "crosshair";
  });

  canvas.addEventListener("click", (ev) => {
    const { x, y } = canvasCoords(ev);
    // 1) Check flying unit lock-on
    for (const u of units) {
      if (Math.hypot(x - u.x, y - u.y) <= u.r + 12) {
        state.lockedUnitId = u.id;
        selectPacket(u.pkt);
        addFloater(u.x, u.y - 24, `🎯 TARGET ${u.id}`, "#22d3ee");
        return;
      }
    }
    // 2) Check defense tower toggle
    const twKey = hitTestTower(x, y);
    if (twKey) {
      toggleTower(twKey);
    }
  });

  // ===================== HUD & PANEL RENDERING =====================
  function showBanner(tag, title, sub, bossMode = false) {
    const el = document.getElementById("waveBanner");
    document.getElementById("waveBannerTag").textContent = tag;
    document.getElementById("waveBannerTitle").textContent = title;
    document.getElementById("waveBannerSub").textContent = sub;
    el.classList.toggle("boss-mode", bossMode);
    el.classList.remove("hidden");
    if (bannerTimer) clearTimeout(bannerTimer);
    bannerTimer = setTimeout(() => el.classList.add("hidden"), bossMode ? 2800 : 2100);
  }

  function showDebrief(victory) {
    const st = state.server?.stats || {};
    const ov = document.getElementById("debriefOverlay");
    document.getElementById("debriefRank").textContent = st.rank || "A";
    document.getElementById("debriefTitle").textContent = victory
      ? "🏆 CAMPANHA CONCLUÍDA — PERÍMETRO PROTEGIDO!"
      : "⚠ SERVIDOR COMPROMETIDO (HP 0%)!";
    document.getElementById("debriefSummary").textContent = victory
      ? "Você enfrentou polimorfismo, AST furtivo, Adversarial Entropy Padding e a Hidra BOSS com IA real!"
      : "Os ataques polimórficos/adversariais derrubaram o servidor. Ligue as 4 torres de IA e use [R] Retreinar IA!";
    document.getElementById("debriefScore").textContent = String(st.score || 0);
    document.getElementById("debriefHp").textContent = `${st.server_hp ?? 0}%`;
    document.getElementById("debriefCombo").textContent = `x${st.max_combo || 0}`;
    document.getElementById("debriefFP").textContent = String(st.false_positives || 0);
    ov.classList.remove("hidden");
  }

  function checkDefeatOverlay() {
    if (!state.debriefShownForHp0 && (state.server?.stats?.server_hp ?? 100) <= 0) {
      state.debriefShownForHp0 = true;
      stopAutoDuel();
      showDebrief(false);
    }
  }

  function applyServerState(sv) {
    state.server = sv;
    const st = sv.stats || {};

    // Top HUD
    const defEl = document.getElementById("hudDefcon");
    defEl.className = `hud-pill defcon-${st.defcon || 5}`;
    document.getElementById("valDefcon").textContent = String(st.defcon || 5);
    document.getElementById("valScore").textContent = String(st.score || 0);
    document.getElementById("valCombo").textContent = `x${st.combo || 0}`;
    document.getElementById("valRank").textContent = st.rank || "S+";
    document.getElementById("valBlueVer").textContent = sv.blue_council?.metrics?.version || "v1.0";
    document.getElementById("valRedGen").textContent = `#${sv.red_brain?.generation || 1}`;

    // Stage KPIs
    document.getElementById("kpiAvBlocked").textContent = String(st.av_blocked || 0);
    document.getElementById("kpiAvBypassed").textContent = String(st.av_bypassed || 0);
    document.getElementById("kpiAiCaught").textContent = String(st.ai_intercepted || 0);
    document.getElementById("kpiBreaches").textContent = String(st.breaches || 0);
    document.getElementById("kpiFP").textContent = String(st.false_positives || 0);
    document.getElementById("kpiLatency").textContent = `${(st.avg_latency_ms || 0).toFixed(1)} ms`;

    // 4 Tower Switches
    const towers = sv.towers || {};
    for (const key of ["signature_wall", "entropy_ast_turret", "ml_council", "zeroday_sentinel"]) {
      const btn = document.getElementById(`sw-${key}`);
      if (!btn) continue;
      const isOn = Boolean(towers[key]);
      btn.classList.toggle("on", isOn);
      btn.classList.toggle("off", !isOn);
      btn.querySelector("small").textContent = isOn ? "ON" : "OFF";
    }

    const allAiBtn = document.getElementById("btnToggleAllAI");
    allAiBtn.textContent = sv.ai_shield_enabled ? "🛡 [4] IA: ON" : "⚠ [4] IA: OFF";
    allAiBtn.classList.toggle("off", !sv.ai_shield_enabled);

    // Retrain badge + Blue version
    document.getElementById("retrainBadge").textContent = `+${sv.blue_council?.buffered_samples || 0}`;
    document.getElementById("blueVersionLbl").textContent = sv.blue_council?.metrics?.version || "v1.0";
    document.getElementById("blueAccLbl").textContent = `AUC ${sv.blue_council?.metrics?.ensemble_auc || 100}% • ${sv.blue_council?.metrics?.train_ms || 0} ms`;

    // Red AI Brain (Thompson Sampling leaderboard)
    renderRedBrain(sv.red_brain);

    // Event feed
    renderFeed(sv.events || []);

    if (sv.selected_packet) {
      selectPacket(sv.selected_packet);
    }
  }

  function renderRedBrain(brain) {
    if (!brain) return;
    document.getElementById("redEvasionRateLbl").textContent =
      `Gen #${brain.generation} • Evasão: ${brain.evasion_rate_pct}%`;
    const list = document.getElementById("redArmsList");
    list.innerHTML = "";
    for (const arm of brain.arms || []) {
      const row = document.createElement("div");
      row.className = "arm-item";
      row.title = `α=${arm.alpha} β=${arm.beta} | Evasões: ${arm.evasions}/${arm.pulls} | Genoma: opaque=${arm.best_genome.opaque_blocks}, pad=${arm.best_genome.padding_repeats}`;
      row.innerHTML = `
        <span class="arm-name">${escapeHtml(arm.label)}</span>
        <div class="arm-bar"><div style="width:${Math.min(100, arm.expected_evasion_pct)}%"></div></div>
        <span class="arm-val">${arm.expected_evasion_pct.toFixed(0)}%</span>
      `;
      list.appendChild(row);
    }
  }

  function selectPacket(pkt) {
    state.selectedPacket = pkt;
    document.getElementById("inspectorEmpty").classList.add("hidden");
    document.getElementById("inspectorBody").classList.remove("hidden");

    // Blue 4-model council live votes
    const votes = pkt.council_votes || {};
    setMeter("voteRF", "voteRFVal", votes.random_forest_pct || 0);
    setMeter("voteGB", "voteGBVal", votes.gradient_boosting_pct || 0);
    setMeter("voteMLP", "voteMLPVal", votes.mlp_neural_pct || 0);
    const isoAnom = Boolean(votes.isolation_forest_anomaly);
    document.getElementById("voteISO").style.width = isoAnom ? "94%" : "12%";
    document.getElementById("voteISOVal").textContent = isoAnom ? "ANOMALIA" : "NORMAL";

    // Packet summary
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
      vEl.textContent = pkt.outcome === "FALSE_POSITIVE" ? "FALSO POSITIVO" : "BREACH! INVADIDO";
      vEl.className = "verdict-pill breach";
    }

    document.getElementById("inspEnt").textContent = `${Number(pkt.entropy || 0).toFixed(2)} b/B`;
    document.getElementById("inspMaxWin").textContent = `${Number(pkt.max_window_entropy || pkt.entropy || 0).toFixed(2)} b/B`;
    document.getElementById("inspAst").textContent = `${pkt.ast_nodes || 0} / ${pkt.cyclomatic_complexity || 0}`;
    document.getElementById("inspRisk").textContent = `${Number(pkt.ai_risk_pct || 0).toFixed(1)}%`;
    document.getElementById("inspSha").textContent = pkt.sha256 || "—";

    // 12-Bin Sliding-Window Entropy Heatmap
    const padBadge = document.getElementById("inspPaddingBadge");
    padBadge.classList.toggle("hidden", !pkt.padding_detected);
    const hm = document.getElementById("entropyHeatmap");
    hm.innerHTML = "";
    const prof = pkt.entropy_profile || [];
    for (let i = 0; i < 12; i++) {
      const v = Number(prof[i] ?? pkt.entropy ?? 0);
      const pct = Math.max(10, Math.min(100, (v / 8.0) * 100));
      const bar = document.createElement("div");
      bar.className = `hm-bar ${v >= 5.85 ? "high" : v >= 5.25 ? "mid" : "low"}`;
      bar.style.height = `${pct}%`;
      bar.title = `Janela #${i + 1}: ${v.toFixed(2)} bits/B`;
      hm.appendChild(bar);
    }

    // MITRE ATT&CK Badges
    const mRow = document.getElementById("mitreRow");
    mRow.innerHTML = "";
    for (const tag of pkt.mitre_tags || []) {
      const chip = document.createElement("span");
      chip.className = "mitre-chip";
      chip.textContent = `${tag.id} ${tag.name}`;
      mRow.appendChild(chip);
    }

    // Real Sandbox Telemetry
    const sb = pkt.sandbox_telemetry || {};
    document.getElementById("inspIO").textContent = `${sb.sandbox_io_kb ?? 0} KB`;
    document.getElementById("inspPings").textContent = String(sb.loopback_net_pings ?? 0);
    document.getElementById("inspExec").textContent = `${sb.exec_ms ?? 0} ms`;

    // XAI Top Features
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

    // Highlight active feed item
    document.querySelectorAll(".feed-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.pktId === pkt.id);
    });
  }

  function setMeter(barId, lblId, pct) {
    document.getElementById(barId).style.width = `${Math.max(0, Math.min(100, pct))}%`;
    document.getElementById(lblId).textContent = `${Number(pct).toFixed(1)}%`;
  }

  function renderFeed(events) {
    const feed = document.getElementById("eventFeed");
    document.getElementById("feedCounter").textContent = `${events.length} eventos`;
    if (!events.length) {
      feed.innerHTML = `<div class="empty-note">Aguardando tráfego na Arena... Clique em <strong>LANÇAR ONDA 1</strong> para começar!</div>`;
      return;
    }
    feed.innerHTML = "";
    const recent = [...events].reverse();
    for (const pkt of recent) {
      const div = document.createElement("div");
      const cls =
        pkt.outcome === "BREACH" || pkt.outcome === "FALSE_POSITIVE"
          ? "breach"
          : pkt.unit_class === "boss"
          ? "boss"
          : pkt.outcome === "AV_BLOCKED"
          ? "av"
          : pkt.outcome === "LEGIT_PASSED"
          ? "legit"
          : "";
      div.className = `feed-item ${cls} ${state.selectedPacket?.id === pkt.id ? "selected" : ""}`;
      div.dataset.pktId = pkt.id;
      const icon =
        pkt.unit_class === "boss" ? "👑" :
        pkt.unit_class === "mimic" ? "🎭" :
        pkt.unit_class === "phantom" ? "👻" :
        pkt.unit_class === "legit_packed" ? "📦" :
        pkt.unit_class === "legit" ? "✅" :
        pkt.unit_class === "original" ? "🛡" : "🧬";
      div.innerHTML = `
        <div class="feed-top">
          <span>${icon} ${escapeHtml(pkt.id)} • ${escapeHtml(pkt.label)}</span>
          <span>${pkt.ai_risk_pct.toFixed(0)}%</span>
        </div>
        <div class="feed-sub">
          <span>${escapeHtml(pkt.outcome)} (${escapeHtml(pkt.triggered_by)})</span>
          <span>H=${pkt.entropy.toFixed(2)} • ${pkt.ai_latency_ms ?? 0}ms</span>
        </div>
      `;
      div.addEventListener("click", () => selectPacket(pkt));
      div.addEventListener("dblclick", () => {
        selectPacket(pkt);
        openDiffModal();
      });
      feed.appendChild(div);
    }
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ===================== DIFF MODAL [C] =====================
  function openDiffModal() {
    const pkt = state.selectedPacket;
    if (!pkt) return;
    document.getElementById("diffModalTitle").textContent = `Diff Real: ${pkt.id} — ${pkt.label}`;
    document.getElementById("diffModalMeta").textContent =
      `${pkt.technique} • Entropia Global ${pkt.entropy} (Pico Janela ${pkt.max_window_entropy}) • SHA-256 ${pkt.sha256.slice(0, 20)}...`;
    document.getElementById("diffOriginal").textContent = pkt.original_code_preview || "# Sem preview";
    document.getElementById("diffMutated").textContent = pkt.code_preview || "# Sem preview";
    document.getElementById("diffModal").classList.remove("hidden");
  }

  function closeDiffModal() {
    document.getElementById("diffModal").classList.add("hidden");
  }

  // ===================== GAME ACTIONS =====================
  async function launchCampaignWave(waveNum) {
    if (state.busy) return;
    state.busy = true;
    try {
      const data = await apiPost("/api/campaign-wave", { wave: waveNum });
      applyServerState(data.state);
      const w = data.wave || {};
      showBanner(
        `MODO CAMPANHA • ONDA ${waveNum}/5`,
        w.title || `ONDA ${waveNum}`,
        w.subtitle || "",
        waveNum === 5
      );
      (data.packets || []).forEach((p, idx) => enqueuePacketVisual(p, idx * 620));
      state.completedWaves.add(waveNum);
      updateWaveUI(waveNum < 5 ? waveNum + 1 : 5);
      if (waveNum === 5) {
        setTimeout(() => {
          if ((state.server?.stats?.server_hp ?? 0) > 0) showDebrief(true);
        }, (data.packets?.length || 4) * 650 + 3600);
      }
    } finally {
      state.busy = false;
    }
  }

  function updateWaveUI(nextWave) {
    state.selectedWave = nextWave;
    const hints = {
      1: "Original + Legítimo + 1º Polimórfico XOR",
      2: "Enxame XOR, Junk Base85 e Zlib+XOR Rotativo",
      3: "AST Furtivo (~4.9 entropia) + Compactado Legítimo (0 FP)",
      4: "Adversarial Entropy Padding — testa Janela Deslizante 256B!",
      5: "👑 BOSS FINAL: Hidra Co-Evolutiva + Escolta completa!",
    };
    document.querySelectorAll(".wave-btn").forEach((btn) => {
      const w = Number(btn.dataset.wave);
      btn.classList.toggle("active", w === state.selectedWave);
      btn.classList.toggle("completed", state.completedWaves.has(w));
    });
    document.getElementById("btnLaunchWave").textContent =
      state.selectedWave === 5 ? "👑 LANÇAR ONDA 5 (BOSS)" : `▶ LANÇAR ONDA ${state.selectedWave}`;
    document.getElementById("waveDescHint").textContent = hints[state.selectedWave] || "";
  }

  async function spawnSingle(endpoint, body = {}) {
    if (state.busy) return;
    state.busy = true;
    try {
      const data = await apiPost(endpoint, body);
      applyServerState(data.state);
      if (data.packet) enqueuePacketVisual(data.packet, 0);
      if (data.packets) data.packets.forEach((p, i) => enqueuePacketVisual(p, i * 480));
    } finally {
      state.busy = false;
    }
  }

  async function toggleTower(towerName) {
    const data = await apiPost("/api/toggle-tower", { tower: towerName });
    applyServerState(data.state);
    Sound.towerToggle(Boolean(data.enabled));
    const nodes = getMapNodes();
    const t = nodes.towers[towerName];
    if (t) {
      addShockwave(t.x, t.y, data.enabled ? t.color : "#f43f5e", 55);
      addFloater(t.x, t.y - 26, `${t.short}: ${data.enabled ? "ONLINE" : "OFFLINE"}`, data.enabled ? "#6ee7b7" : "#fda4af");
    }
  }

  async function toggleAllAI() {
    const data = await apiPost("/api/toggle-ai");
    applyServerState(data.state);
    Sound.towerToggle(Boolean(data.ai_shield_enabled));
    showBanner(
      "CONTROLE TÁTICO DO ESCUDO NEURAL",
      data.status_text,
      data.ai_shield_enabled
        ? "Todas as torres de IA defensiva estão ATIVAS"
        : "Apenas a Muralha SHA-256 legada permanece ativa — observe o impacto no HP!",
      !data.ai_shield_enabled
    );
  }

  async function retrainDefense() {
    if (state.busy) return;
    state.busy = true;
    try {
      const data = await apiPost("/api/retrain-ai");
      applyServerState(data.state);
      retrainPulse = 1.0;
      Sound.retrain();
      const after = data.retrain?.after || {};
      showBanner(
        "ACTIVE LEARNING • RETREINO ADVERSARIAL ONLINE",
        `CONSELHO BLUE AI ATUALIZADO → ${after.version || "v1.1"}`,
        `4 modelos retreinados em ${after.train_ms || 0} ms com +${data.retrain?.samples_incorporated || 0} amostras reais da batalha!`,
        false
      );
    } finally {
      state.busy = false;
    }
  }

  async function resetArena() {
    stopAutoDuel();
    units.length = 0;
    beams.length = 0;
    particles.length = 0;
    shockwaves.length = 0;
    floaters.length = 0;
    trappedOrbs.length = 0;
    state.completedWaves.clear();
    state.debriefShownForHp0 = false;
    state.lockedUnitId = null;
    document.getElementById("debriefOverlay").classList.add("hidden");
    const sv = await apiPost("/api/reset");
    applyServerState(sv);
    updateWaveUI(1);
    showBanner("ARENA REINICIADA", "HP 100% • DEFCON 5", "Todos os contadores e agentes foram zerados para nova rodada.");
  }

  function startAutoDuel() {
    if (state.autoDuelRunning) return;
    state.autoDuelRunning = true;
    const btn = document.getElementById("btnAutoDuel");
    btn.textContent = "⏹ PARAR AUTO-DUELO IA vs. IA";
    btn.classList.add("running");
    const tick = async () => {
      if (!state.autoDuelRunning) return;
      if (!state.busy) {
        await spawnSingle("/api/coevolution-step");
      }
      if (state.autoDuelRunning) {
        state.autoDuelTimer = setTimeout(tick, state.slowMo ? 3400 : 2100);
      }
    };
    tick();
  }

  function stopAutoDuel() {
    state.autoDuelRunning = false;
    if (state.autoDuelTimer) {
      clearTimeout(state.autoDuelTimer);
      state.autoDuelTimer = null;
    }
    const btn = document.getElementById("btnAutoDuel");
    if (btn) {
      btn.textContent = "⚔️ INICIAR AUTO-DUELO IA vs. IA";
      btn.classList.remove("running");
    }
  }

  function switchMode(mode) {
    state.mode = mode;
    if (mode !== "coevolution") stopAutoDuel();
    document.querySelectorAll(".mode-tab").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    document.getElementById("controls-campaign").classList.toggle("hidden", mode !== "campaign");
    document.getElementById("controls-coevolution").classList.toggle("hidden", mode !== "coevolution");
    document.getElementById("controls-sandbox").classList.toggle("hidden", mode !== "sandbox");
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
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }

  // ===================== WIRE UI EVENTS & KEYBOARD SHORTCUTS =====================
  function bindEvents() {
    document.querySelectorAll(".mode-tab").forEach((btn) =>
      btn.addEventListener("click", () => switchMode(btn.dataset.mode))
    );
    document.querySelectorAll(".wave-btn").forEach((btn) =>
      btn.addEventListener("click", () => updateWaveUI(Number(btn.dataset.wave)))
    );
    document.getElementById("btnLaunchWave").addEventListener("click", () => launchCampaignWave(state.selectedWave));
    document.getElementById("btnAutoDuel").addEventListener("click", () =>
      state.autoDuelRunning ? stopAutoDuel() : startAutoDuel()
    );
    document.getElementById("btnStepDuel").addEventListener("click", () => spawnSingle("/api/coevolution-step"));

    document.getElementById("btnOrig").addEventListener("click", () => spawnSingle("/api/spawn-original"));
    document.getElementById("btnPoly").addEventListener("click", () => spawnSingle("/api/spawn-polymorphic"));
    document.getElementById("btnMixed").addEventListener("click", () => spawnSingle("/api/spawn-mixed"));
    document.getElementById("btnStress").addEventListener("click", () => spawnSingle("/api/spawn-stress", { count: 8 }));
    document.querySelectorAll("[data-spawn-strategy]").forEach((btn) =>
      btn.addEventListener("click", () => spawnSingle("/api/spawn-strategy", { strategy: btn.dataset.spawnStrategy }))
    );

    document.querySelectorAll(".tower-switch").forEach((btn) =>
      btn.addEventListener("click", () => toggleTower(btn.dataset.tower))
    );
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
    document.getElementById("diffModal").addEventListener("click", (ev) => {
      if (ev.target.id === "diffModal") closeDiffModal();
    });
    document.getElementById("btnDebriefContinue").addEventListener("click", () =>
      document.getElementById("debriefOverlay").classList.add("hidden")
    );
    document.getElementById("btnDebriefRestart").addEventListener("click", resetArena);

    // Brain panel subtabs
    document.querySelectorAll(".subtab").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.brainTab = btn.dataset.brain;
        document.querySelectorAll(".subtab").forEach((b) => b.classList.toggle("active", b === btn));
        document.getElementById("brainBlueSection").classList.toggle("hidden", state.brainTab === "red");
        document.getElementById("brainRedSection").classList.toggle("hidden", state.brainTab === "blue");
      })
    );

    // Theory card quick demos
    document.querySelectorAll("[data-theory-action]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        const act = btn.dataset.theoryAction;
        if (act === "avalanche") {
          await spawnSingle("/api/spawn-original");
          setTimeout(() => spawnSingle("/api/spawn-polymorphic"), 500);
        } else if (act === "padding") {
          await spawnSingle("/api/spawn-strategy", { strategy: "adversarial_entropy_padding" });
        } else if (act === "retrain") {
          await retrainDefense();
        } else if (act === "hardneg") {
          await spawnSingle("/api/spawn-strategy", { strategy: "legit_packed" });
        }
      })
    );

    // Keyboard shortcuts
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
      else if (k === "r") retrainDefense();
      else if (k === "t") toggleTheory();
      else if (k === "c") openDiffModal();
      else if (k === "f") toggleFullscreen();
      else if (k === "m") toggleAudio();
      else if (k === "escape") {
        closeDiffModal();
        document.getElementById("theoryDrawer").classList.add("hidden");
        document.getElementById("btnTheory").classList.remove("active");
        document.getElementById("debriefOverlay").classList.add("hidden");
      }
    });
  }

  // ===================== BOOTSTRAP =====================
  async function init() {
    resizeCanvas();
    bindEvents();
    try {
      const sv = await apiGet("/api/state");
      applyServerState(sv);
      updateWaveUI(1);
    } catch (err) {
      console.error("Erro ao conectar à API local:", err);
    }
    requestAnimationFrame(loop);
  }

  init();
})();
