// Core constants, shared state and low-level helpers
  const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];
  const GRADE_COLOR = {
    brilliant: "#06b6d4",
    great: "#58cc02",
    good: "#84cc16",
    inaccuracy: "#f59e0b",
    mistake: "#f97316",
    blunder: "#ef4444",
  };
  const GRADE_SYMBOL = {
    brilliant: "!!",
    great: "★",
    good: "✓",
    inaccuracy: "?!",
    mistake: "?",
    blunder: "??",
  };

  // Custom illustrated SVG Coach Oscar avatar with dynamic expressions
  function oscarAvatarSvg(mood = "happy") {
    const bgMap = {
      cheering: ["#22c55e", "#eab308"],
      happy: ["#16a34a", "#38bdf8"],
      thinking: ["#3b82f6", "#6366f1"],
      worried: ["#f97316", "#ea580c"],
      shocked: ["#ef4444", "#dc2626"],
    };
    const [c1, c2] = bgMap[mood] || bgMap.happy;

    let brows = `<path d="M18 22 Q23 19 27 22 M37 22 Q41 19 46 22" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
    let mouth = `<path d="M26 42 Q32 47 38 42" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
    let eyes = `<circle cx="23" cy="29" r="3" fill="#0f172a"/><circle cx="41" cy="29" r="3" fill="#0f172a"/><circle cx="24" cy="28" r="1" fill="#fff"/><circle cx="42" cy="28" r="1" fill="#fff"/>`;

    if (mood === "cheering") {
      brows = `<path d="M18 20 Q23 16 28 20 M36 20 Q41 16 46 20" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
      eyes = `<path d="M19 29 Q23 24 27 29 M37 29 Q41 24 45 29" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" fill="none"/>`;
      mouth = `<path d="M25 40 Q32 49 39 40 Z" fill="#1e293b"/>`;
    } else if (mood === "thinking") {
      brows = `<path d="M18 22 L27 23 M37 20 Q42 17 46 21" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
      mouth = `<path d="M27 43 L37 42" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round"/>`;
    } else if (mood === "worried") {
      brows = `<path d="M18 24 Q23 21 27 20 M37 20 Q41 21 46 24" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
      mouth = `<path d="M27 45 Q32 41 37 45" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
    } else if (mood === "shocked") {
      brows = `<path d="M18 19 Q23 15 27 19 M37 19 Q41 15 46 19" stroke="#1e293b" stroke-width="2.4" stroke-linecap="round" fill="none"/>`;
      eyes = `<circle cx="23" cy="29" r="4" fill="#0f172a"/><circle cx="41" cy="29" r="4" fill="#0f172a"/><circle cx="24.2" cy="27.8" r="1.3" fill="#fff"/><circle cx="42.2" cy="27.8" r="1.3" fill="#fff"/>`;
      mouth = `<ellipse cx="32" cy="43" rx="4.2" ry="5" fill="#1e293b"/>`;
    }

    return `
      <svg viewBox="0 0 64 64" fill="none">
        <defs>
          <linearGradient id="oscBg_${mood}" x1="0" y1="0" x2="64" y2="64">
            <stop stop-color="${c1}"/>
            <stop offset="1" stop-color="${c2}"/>
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="16" fill="url(#oscBg_${mood})"/>
        <!-- Shoulders / Green Tweed Jacket -->
        <path d="M10 64 C12 52 20 49 32 49 C44 49 52 52 54 64 Z" fill="#14532d"/>
        <path d="M27 50 L32 58 L37 50 Z" fill="#fef3c7"/>
        <!-- Head -->
        <circle cx="32" cy="31" r="18" fill="#fde68a"/>
        <!-- Hair -->
        <path d="M14 29 C14 15 22 10 33 11 C43 11 50 17 50 28 C47 20 40 17 32 17 C24 17 17 21 14 29 Z" fill="#334155"/>
        <!-- Round Professor Glasses -->
        <circle cx="23" cy="29" r="6.8" fill="rgba(255,255,255,0.45)" stroke="#0f172a" stroke-width="2"/>
        <circle cx="41" cy="29" r="6.8" fill="rgba(255,255,255,0.45)" stroke="#0f172a" stroke-width="2"/>
        <path d="M29.8 29 L34.2 29" stroke="#0f172a" stroke-width="2"/>
        ${eyes}
        ${brows}
        <!-- Stylish Mustache -->
        <path d="M24 38 Q28 35 32 37.5 Q36 35 40 38" stroke="#334155" stroke-width="2.6" stroke-linecap="round" fill="none"/>
        ${mouth}
      </svg>
    `;
  }

  function userAvatarSvg(emoji = "🙂") {
    return `
      <svg viewBox="0 0 64 64" fill="none">
        <rect width="64" height="64" rx="16" fill="url(#usrBg)"/>
        <defs>
          <linearGradient id="usrBg" x1="0" y1="0" x2="64" y2="64">
            <stop stop-color="#38bdf8"/>
            <stop offset="1" stop-color="#2563eb"/>
          </linearGradient>
        </defs>
        <text x="32" y="42" text-anchor="middle" font-size="30">${emoji}</text>
      </svg>
    `;
  }

  let state = null;
  let statusInfo = null;
  let analyticsData = null;
  let profilesList = [];
  let selectedNewAvatar = "🦊";
  let selectedNewElo = 600;
  let selectedSq = null;
  let flipped = false;
  let hintArrow = null;
  let lastHintUci = null;
  let boardArrows = [];
  let reviewState = null;     // { report, ply }
  let compareState = null;    // { data, activeLine: 'a'|'b', ply, playTimer, returnToReview }
  let sandboxState = null;    // { history: [stepRes...], idx: 0, returnToReview: bool }
  let latestPlacementReport = null;
  let pendingPromo = null;
  let activePuzzleCat = "all";
  let busy = false;
  let soundOn = true;
  let landedSquares = new Set();

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  function sqToRowCol(sq) {
    const f = FILES.indexOf(sq[0]);
    const r = Number(sq[1]) - 1;
    return {
      col: flipped ? 7 - f : f,
      row: flipped ? r : 7 - r,
    };
  }

  function getCastleRookMove(pieceSym, fromSq, toSq) {
    if (!pieceSym || pieceSym.toLowerCase() !== "k") return null;
    const map = {
      e1g1: ["h1", "f1", "R"],
      e1c1: ["a1", "d1", "R"],
      e8g8: ["h8", "f8", "r"],
      e8c8: ["a8", "d8", "r"],
    };
    return map[fromSq + toSq] || null;
  }

  function spawnCaptureBurst(sq) {
    const layer = $("animLayer");
    if (!layer) return;
    const { col, row } = sqToRowCol(sq);
    const el = document.createElement("div");
    el.className = "capture-burst";
    el.style.transform = `translate3d(${col * 100}%, ${row * 100}%, 0)`;
    layer.appendChild(el);
    setTimeout(() => el.remove(), 350);
  }

  async function animateSlide(movesList, durationMs = 220, captureSq = null) {
    const layer = $("animLayer");
    if (!layer || !movesList.length) return;
    layer.innerHTML = "";

    const flyers = [];
    for (const item of movesList) {
      const start = sqToRowCol(item.from);
      const end = sqToRowCol(item.to);
      const el = document.createElement("div");
      el.className = "flying-piece";
      el.innerHTML = renderPiece(item.sym);
      el.style.transform = `translate3d(${start.col * 100}%, ${start.row * 100}%, 0) scale(1.06)`;
      layer.appendChild(el);
      flyers.push({ el, end });
    }

    // Force layout flush so the CSS transition starts from the origin square
    layer.getBoundingClientRect();

    for (const f of flyers) {
      f.el.style.transition = `transform ${durationMs}ms cubic-bezier(0.22, 1, 0.36, 1)`;
      f.el.style.transform = `translate3d(${f.end.col * 100}%, ${f.end.row * 100}%, 0) scale(1)`;
    }

    await sleep(durationMs);
    if (captureSq) spawnCaptureBurst(captureSq);
    layer.innerHTML = "";
  }

  // Web Audio subtle wood sounds
  let audioCtx = null;
  function playTone(type) {
    if (!soundOn) return;
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      const now = audioCtx.currentTime;
      if (type === "move") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(210, now);
        osc.frequency.exponentialRampToValueAtTime(105, now + 0.055);
        gain.gain.setValueAtTime(0.14, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.06);
        osc.start(now);
        osc.stop(now + 0.065);
      } else if (type === "capture") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(290, now);
        osc.frequency.exponentialRampToValueAtTime(85, now + 0.085);
        gain.gain.setValueAtTime(0.15, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
        osc.start(now);
        osc.stop(now + 0.095);
      } else if (type === "check") {
        osc.type = "sine";
        osc.frequency.setValueAtTime(660, now);
        osc.frequency.setValueAtTime(880, now + 0.07);
        gain.gain.setValueAtTime(0.12, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
        osc.start(now);
        osc.stop(now + 0.21);
      } else if (type === "win") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(523, now);
        osc.frequency.setValueAtTime(659, now + 0.1);
        osc.frequency.setValueAtTime(784, now + 0.2);
        gain.gain.setValueAtTime(0.14, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.42);
        osc.start(now);
        osc.stop(now + 0.43);
      }
    } catch (_) {}
  }

  const $ = (id) => document.getElementById(id);

  function showToast(msg) {
    const host = $("toastHost");
    if (!host) return;
    const t = document.createElement("div");
    t.className = "toast";
    t.textContent = msg;
    host.appendChild(t);
    setTimeout(() => {
      t.style.opacity = "0";
      t.style.transition = "opacity 0.2s ease";
      setTimeout(() => t.remove(), 220);
    }, 1800);
  }

  function renderPiece(sym, cls = "piece-img") {
    if (typeof window.renderPieceImg === "function") {
      return window.renderPieceImg(sym, cls);
    }
    if (!sym) return "";
    const code = (sym === sym.toUpperCase() ? "w" : "b") + sym.toUpperCase();
    const set = window.CURRENT_PIECE_SET || localStorage.getItem("oscar_piece_set_v2") || "duo";
    return `<img class="${cls}" src="/static/pieces/${set}/${code}.svg?v=4" alt="${sym}" draggable="false" />`;
  }

  async function api(url, body = null, method = null) {
    const m = method || (body ? "POST" : "GET");
    const opts = body
      ? {
          method: m,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : { method: m };
    const res = await fetch(url, opts);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "请求失败");
    }
    return res.json();
  }

  function parseFenBoard(fen) {
    const map = {};
    const rows = fen.split(" ")[0].split("/");
    for (let r = 0; r < 8; r++) {
      let f = 0;
      for (const ch of rows[r]) {
        if (ch >= "1" && ch <= "8") {
          f += Number(ch);
        } else {
          const sq = FILES[f] + (8 - r);
          map[sq] = ch;
          f++;
        }
      }
    }
    return map;
  }

  function isOwnPiece(pieceSym, playerColor) {
    if (!pieceSym) return false;
    return playerColor === "white"
      ? pieceSym === pieceSym.toUpperCase()
      : pieceSym === pieceSym.toLowerCase();
  }

  function showRiskBanner(risk, text) {
    const el = $("riskBanner");
    if (!text || !$("chkRiskWarning").checked) {
      el.classList.add("hidden");
      return;
    }
    el.className = "risk-float";
    if (risk === "caution") el.classList.add("caution");
    else if (risk === "good" || risk === "mate") el.classList.add("good");
    el.textContent =
      (risk === "danger" ? "⚠️ " : risk === "caution" ? "💡 " : "✨ ") + text;
    el.classList.remove("hidden");
  }

  function renderArrow() {
    const svg = $("arrowOverlay");
    svg.innerHTML = "";
    const arrows = boardArrows.length
      ? boardArrows
      : hintArrow
      ? [{ from: hintArrow.from, to: hintArrow.to, color: "amber" }]
      : [];
    if (!arrows.length) return;

    const palette = {
      amber: { stroke: "#fbbf24", glow: "#f59e0b" },
      green: { stroke: "#22c55e", glow: "#16a34a" },
      red: { stroke: "#ef4444", glow: "#dc2626" },
    };

    const toCoord = (sq) => {
      const f = FILES.indexOf(sq[0]);
      const r = Number(sq[1]) - 1;
      const col = flipped ? 7 - f : f;
      const row = flipped ? r : 7 - r;
      return { x: col * 100 + 50, y: row * 100 + 50 };
    };

    const defs = Object.entries(palette)
      .map(
        ([k, c]) => `
        <filter id="arrowGlow_${k}" filterUnits="userSpaceOnUse" x="0" y="0" width="800" height="800">
          <feDropShadow dx="0" dy="3" stdDeviation="3.5" flood-color="${c.glow}" flood-opacity="0.5"/>
        </filter>
        <marker id="arrowHead_${k}" markerWidth="6" markerHeight="6" refX="2.5" refY="3" orient="auto">
          <path d="M0,0 L6,3 L0,6 Z" fill="${c.stroke}" />
        </marker>`
      )
      .join("");

    const lines = arrows
      .map((arr) => {
        const c = palette[arr.color] || palette.amber;
        const k = palette[arr.color] ? arr.color : "amber";
        const p1 = toCoord(arr.from);
        const p2 = toCoord(arr.to);
        const dx = p2.x - p1.x;
        const dy = p2.y - p1.y;
        const len = Math.hypot(dx, dy) || 1;
        const ex = p2.x - (dx / len) * 24;
        const ey = p2.y - (dy / len) * 24;
        return `<line x1="${p1.x}" y1="${p1.y}" x2="${ex}" y2="${ey}"
          stroke="${c.stroke}" stroke-width="17" stroke-opacity="0.88"
          stroke-linecap="round" marker-end="url(#arrowHead_${k})" filter="url(#arrowGlow_${k})" />`;
      })
      .join("");

    svg.innerHTML = `<defs>${defs}</defs>${lines}`;
  }
