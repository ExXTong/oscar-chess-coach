(() => {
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

  function getActiveBoardView() {
    if (sandboxState) {
      const cur = sandboxState.history[sandboxState.idx];
      return {
        fen: cur.fen,
        in_check: cur.in_check,
        king_square: cur.king_square,
        lastMove: cur.from && cur.to ? cur : null,
        gradePinMove: null,
        legalMoves: cur.legal_moves || {},
        canInteract: !cur.game_over,
        playerColor: cur.turn,
      };
    }
    if (compareState) {
      const line = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
      const fr = line.frames[compareState.ply];
      return {
        fen: fr.fen,
        in_check: fr.in_check,
        king_square: fr.king_square,
        lastMove: fr.ply > 0 ? fr : null,
        gradePinMove: null,
        legalMoves: {},
        canInteract: false,
        playerColor: compareState.data.player_color,
      };
    }
    if (reviewState) {
      const fr = reviewState.report.frames[reviewState.ply];
      return {
        fen: fr.fen,
        in_check: fr.in_check,
        king_square: fr.king_square,
        lastMove: fr.ply > 0 ? fr : null,
        gradePinMove: fr.ply > 0 && fr.grade && GRADE_SYMBOL[fr.grade] ? fr : null,
        legalMoves: {},
        canInteract: false,
        playerColor: reviewState.report.player_color,
      };
    }
    if (!state) return null;
    const lastMove = state.move_log.length ? state.move_log[state.move_log.length - 1] : null;
    let lastPlayerMove = null;
    for (let i = state.move_log.length - 1; i >= 0; i--) {
      if (state.move_log[i].by === "player") {
        lastPlayerMove = state.move_log[i];
        break;
      }
    }
    return {
      fen: state.fen,
      in_check: state.in_check,
      king_square: state.king_square,
      lastMove,
      gradePinMove: lastPlayerMove,
      legalMoves: state.legal_moves || {},
      canInteract: !state.finished,
      playerColor: state.player_color,
    };
  }

  function renderBoard() {
    const view = getActiveBoardView();
    if (!view) return;
    const boardEl = $("chessboard");
    boardEl.innerHTML = "";
    const pieces = parseFenBoard(view.fen);
    const riskEnabled = $("chkRiskWarning").checked && !reviewState && !compareState && !sandboxState && !(state && state.is_placement);

    const lastMove = view.lastMove;
    const lastPlayerMove = view.gradePinMove;

    const legalFromSelected = selectedSq ? view.legalMoves[selectedSq] || [] : [];
    const targetMap = {};
    for (const m of legalFromSelected) {
      if (!targetMap[m.to] || m.promotion === "q") {
        targetMap[m.to] = m;
      }
    }

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        const fIdx = flipped ? 7 - col : col;
        const rNum = flipped ? row + 1 : 8 - row;
        const sq = FILES[fIdx] + rNum;
        const isLight = (fIdx + rNum) % 2 === 1;

        const sqEl = document.createElement("div");
        sqEl.className = `square ${isLight ? "light" : "dark"}`;
        sqEl.dataset.sq = sq;

        if (lastMove && (lastMove.from === sq || lastMove.to === sq)) {
          sqEl.classList.add("last-move");
        }
        if (selectedSq === sq) {
          sqEl.classList.add("selected");
        }
        if (view.in_check && view.king_square === sq) {
          sqEl.classList.add("in-check");
        }

        if (col === 0) {
          const rSpan = document.createElement("span");
          rSpan.className = "coord-rank";
          rSpan.textContent = rNum;
          sqEl.appendChild(rSpan);
        }
        if (row === 7) {
          const fSpan = document.createElement("span");
          fSpan.className = "coord-file";
          fSpan.textContent = FILES[fIdx];
          sqEl.appendChild(fSpan);
        }

        const pSym = pieces[sq];
        if (pSym) {
          const wrap = document.createElement("div");
          wrap.className = "piece-wrap";
          if (landedSquares.has(sq)) wrap.classList.add("piece-land");
          wrap.innerHTML = renderPiece(pSym);
          wrap.draggable = view.canInteract && isOwnPiece(pSym, view.playerColor);
          wrap.addEventListener("dragstart", (e) => {
            if (busy || !view.canInteract) return e.preventDefault();
            selectedSq = sq;
            e.dataTransfer.setData("text/plain", sq);
            setTimeout(() => renderBoard(), 0);
          });
          sqEl.appendChild(wrap);
        }

        // On-board move grade badge for player's most recent move
        if (
          lastPlayerMove &&
          lastPlayerMove.to === sq &&
          lastPlayerMove.grade &&
          GRADE_SYMBOL[lastPlayerMove.grade] &&
          !selectedSq
        ) {
          const pin = document.createElement("span");
          pin.className = `move-grade-pin pin-${lastPlayerMove.grade}`;
          pin.textContent = GRADE_SYMBOL[lastPlayerMove.grade];
          pin.title = lastPlayerMove.label_zh || "";
          sqEl.appendChild(pin);
        }

        const hint = targetMap[sq];
        if (hint) {
          const ind = document.createElement("div");
          ind.className = hint.is_capture ? "move-ring" : "move-dot";
          if (riskEnabled && hint.risk !== "safe") {
            ind.classList.add(`risk-${hint.risk}`);
          }
          sqEl.appendChild(ind);

          if (riskEnabled && (hint.risk === "danger" || hint.risk === "mate")) {
            const badge = document.createElement("span");
            badge.className = `risk-badge-mini ${hint.risk === "mate" ? "mate" : ""}`;
            badge.textContent = hint.risk === "mate" ? "★" : "!";
            sqEl.appendChild(badge);
          }

          sqEl.addEventListener("mouseenter", () => {
            if (hint.note) showRiskBanner(hint.risk, hint.note);
          });
        }

        sqEl.addEventListener("dragover", (e) => e.preventDefault());
        sqEl.addEventListener("drop", (e) => {
          e.preventDefault();
          const fromSq = e.dataTransfer.getData("text/plain");
          if (fromSq && fromSq !== sq) tryMove(fromSq, sq);
        });

        sqEl.addEventListener("click", () => handleSquareClick(sq, pSym));
        boardEl.appendChild(sqEl);
      }
    }

    renderArrow();
  }

  function handleSquareClick(sq, pSym) {
    const view = getActiveBoardView();
    if (!view || busy || !view.canInteract) return;

    if (selectedSq) {
      const legalFrom = view.legalMoves[selectedSq] || [];
      const matching = legalFrom.filter((m) => m.to === sq);
      if (matching.length > 0) {
        if (matching.length > 1 && matching.some((m) => m.promotion)) {
          openPromotionModal(selectedSq, sq);
        } else {
          submitMove(matching[0].uci);
        }
        return;
      }
    }

    if (isOwnPiece(pSym, view.playerColor) && view.legalMoves[sq]) {
      selectedSq = selectedSq === sq ? null : sq;
      showRiskBanner("safe", "");
      renderBoard();
    } else {
      selectedSq = null;
      showRiskBanner("safe", "");
      renderBoard();
    }
  }

  function tryMove(fromSq, toSq) {
    const view = getActiveBoardView();
    if (!view || busy || !view.canInteract) return;
    const legalFrom = view.legalMoves[fromSq] || [];
    const matching = legalFrom.filter((m) => m.to === toSq);
    if (!matching.length) {
      selectedSq = null;
      renderBoard();
      return;
    }
    if (matching.length > 1 && matching.some((m) => m.promotion)) {
      openPromotionModal(fromSq, toSq);
    } else {
      submitMove(matching[0].uci, { fromDrag: true });
    }
  }

  function openPromotionModal(fromSq, toSq) {
    pendingPromo = { from: fromSq, to: toSq };
    const view = getActiveBoardView();
    const isWhite = (view ? view.playerColor : state.player_color) === "white";
    const opts = isWhite ? ["Q", "R", "B", "N"] : ["q", "r", "b", "n"];
    const box = $("promoOptions");
    box.innerHTML = "";
    for (const sym of opts) {
      const btn = document.createElement("button");
      btn.className = "promo-choice";
      btn.innerHTML = renderPiece(sym);
      btn.addEventListener("click", () => {
        $("promoModal").classList.add("hidden");
        const uci = pendingPromo.from + pendingPromo.to + sym.toLowerCase();
        pendingPromo = null;
        submitMove(uci);
      });
      box.appendChild(btn);
    }
    $("promoModal").classList.remove("hidden");
  }

  function hideSquarePiece(sq) {
    const el = document.querySelector(`.square[data-sq="${sq}"] .piece-wrap`);
    if (el) el.classList.add("anim-hidden");
  }

  function applyLocalMoveToPieceMap(piecesMap, fromSq, toSq, promoChar = null) {
    const nextMap = { ...piecesMap };
    const sym = nextMap[fromSq];
    if (!sym) return nextMap;
    delete nextMap[fromSq];
    // Handle en passant capture if pawn moves diagonally to empty square
    if (sym.toLowerCase() === "p" && fromSq[0] !== toSq[0] && !nextMap[toSq]) {
      delete nextMap[toSq[0] + fromSq[1]];
    }
    const rookMove = getCastleRookMove(sym, fromSq, toSq);
    if (rookMove) {
      delete nextMap[rookMove[0]];
      nextMap[rookMove[1]] = rookMove[2];
    }
    let placedSym = sym;
    if (promoChar) {
      placedSym = sym === sym.toUpperCase() ? promoChar.toUpperCase() : promoChar.toLowerCase();
    }
    nextMap[toSq] = placedSym;
    return nextMap;
  }

  function renderTransientPieces(piecesMap, highlightSquares = []) {
    const boardEl = $("chessboard");
    if (!boardEl) return;
    const hiSet = new Set(highlightSquares);
    boardEl.querySelectorAll(".square").forEach((sqEl) => {
      const sq = sqEl.dataset.sq;
      sqEl.classList.remove("selected", "last-move");
      if (hiSet.has(sq)) sqEl.classList.add("last-move");
      sqEl.querySelectorAll(".move-dot, .move-ring, .risk-badge-mini, .piece-wrap").forEach((n) => n.remove());
      const pSym = piecesMap[sq];
      if (pSym) {
        const wrap = document.createElement("div");
        wrap.className = "piece-wrap";
        wrap.innerHTML = renderPiece(pSym);
        sqEl.appendChild(wrap);
      }
    });
  }

  async function submitMove(uci, opts = {}) {
    if (sandboxState) {
      return playSandboxMove(uci, opts);
    }
    if (!state || busy || reviewState || compareState) return;
    busy = true;
    selectedSq = null;
    hintArrow = null;
    lastHintUci = null;
    boardArrows = [];
    landedSquares.clear();
    showRiskBanner("safe", "");

    const fromSq = uci.slice(0, 2);
    const toSq = uci.slice(2, 4);
    const promoChar = uci.length >= 5 ? uci[4] : null;
    const beforePieces = parseFenBoard(state.fen);
    const movingSym = beforePieces[fromSq];
    const isPlayerCapture =
      Boolean(beforePieces[toSq]) ||
      (movingSym && movingSym.toLowerCase() === "p" && fromSq[0] !== toSq[0]);

    // Fire API request immediately in parallel with smooth player slide animation
    const reqPromise = api("/api/game/move", { game_id: state.game_id, uci });

    try {
      // 1. Animate player's piece smoothly (skip slide if already dragged by hand)
      if (movingSym && !opts.fromDrag) {
        const playerFlyers = [{ from: fromSq, to: toSq, sym: movingSym }];
        hideSquarePiece(fromSq);
        const rookMv = getCastleRookMove(movingSym, fromSq, toSq);
        if (rookMv) {
          hideSquarePiece(rookMv[0]);
          playerFlyers.push({ from: rookMv[0], to: rookMv[1], sym: rookMv[2] });
        }
        await animateSlide(playerFlyers, 190, isPlayerCapture ? toSq : null);
      }
      playTone(isPlayerCapture ? "capture" : "move");

      const afterPlayerPieces = applyLocalMoveToPieceMap(beforePieces, fromSq, toSq, promoChar);
      renderTransientPieces(afterPlayerPieces, [fromSq, toSq]);

      const next = await reqPromise;

      // 2. If Oscar replied, smoothly animate Oscar's move so beginners clearly see what moved
      if (next.ai_move && next.ai_move.from && next.ai_move.to) {
        const aiFrom = next.ai_move.from;
        const aiTo = next.ai_move.to;
        const aiSym = afterPlayerPieces[aiFrom];
        if (aiSym) {
          await sleep(80);
          const isAiCapture =
            Boolean(afterPlayerPieces[aiTo]) ||
            (aiSym.toLowerCase() === "p" && aiFrom[0] !== aiTo[0]);
          const aiFlyers = [{ from: aiFrom, to: aiTo, sym: aiSym }];
          hideSquarePiece(aiFrom);
          const aiRook = getCastleRookMove(aiSym, aiFrom, aiTo);
          if (aiRook) {
            hideSquarePiece(aiRook[0]);
            aiFlyers.push({ from: aiRook[0], to: aiRook[1], sym: aiRook[2] });
          }
          await animateSlide(aiFlyers, 260, isAiCapture ? aiTo : null);
          landedSquares = new Set([aiTo]);
          if (next.game_over && next.game_over.result === "win") {
            playTone("win");
          } else if (next.in_check) {
            playTone("check");
          } else {
            playTone(isAiCapture ? "capture" : "move");
          }
        }
      } else {
        landedSquares = new Set([toSq]);
        if (next.game_over && next.game_over.result === "win") {
          playTone("win");
        } else if (next.in_check) {
          playTone("check");
        }
      }

      state = next;
      renderAll();
      setTimeout(() => landedSquares.clear(), 200);
      if (state.placement_report) {
        showPlacementReportModal(state.placement_report);
      } else if (state.finished && state.game_over) {
        refreshAnalytics();
        showResultModal(state.game_over, state.elo_delta);
      }
    } catch (e) {
      console.error(e);
      renderBoard();
    } finally {
      busy = false;
    }
  }

  function renderCaptured(containerId, syms) {
    $(containerId).innerHTML = syms.map((s) => renderPiece(s, "captured-img")).join("");
  }

  function renderEvalBar() {
    let wpRaw = 0.5;
    let cp = 0;
    if (sandboxState) {
      const cur = sandboxState.history[sandboxState.idx];
      wpRaw = cur.win_prob_white;
      cp = cur.eval_cp_white;
    } else if (compareState) {
      const line = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
      const fr = line.frames[compareState.ply];
      wpRaw = fr.win_prob_white;
      cp = fr.eval_cp_white;
    } else if (reviewState) {
      const fr = reviewState.report.frames[reviewState.ply];
      wpRaw = fr.win_prob_white;
      cp = fr.eval_cp_white;
    } else if (state) {
      wpRaw = state.win_prob_white;
      cp = state.eval_cp_white;
    } else {
      return;
    }
    const wp = Math.max(0.03, Math.min(0.97, wpRaw));
    const pct = flipped ? (1 - wp) * 100 : wp * 100;
    $("evalBarWhite").style.height = `${pct.toFixed(1)}%`;

    let label = "0.0";
    if (Math.abs(cp) >= 20000) {
      label = cp > 0 ? "+M" : "-M";
    } else {
      const pawns = (cp / 100).toFixed(1);
      label = cp > 0 ? `+${pawns}` : pawns;
    }
    const labelEl = $("evalLabel");
    labelEl.textContent = label;
    labelEl.className = `eval-label ${pct >= 52 ? "bottom" : "top"}`;
  }

  function renderCoach() {
    if (sandboxState) {
      const cur = sandboxState.history[sandboxState.idx];
      const turnZh = cur.turn === "white" ? "白方" : "黑方";
      const best = cur.top_lines && cur.top_lines.length ? cur.top_lines[0] : null;
      $("coachFace").innerHTML = oscarAvatarSvg("thinking");
      $("coachCard").className = "card coach-card accent-info";
      const badge = $("coachGradeBadge");
      badge.textContent = cur.game_over ? "对局已终结" : `轮到${turnZh}`;
      badge.className = "grade-badge grade-info";
      $("coachBubble").textContent = cur.game_over
        ? "当前推演分支已终结！你可以点「◀ 退一步」或点击棋谱标签回到前面尝试不同走法。"
        : `自由推演沙盘：现在轮到${turnZh}走棋，你可以直接拖拽/点击${turnZh}任意棋子，或点击下方 Stockfish 推荐线自动演进。`;
      $("resignOfferBox").classList.add("hidden");
      $("ddaStatusText").textContent = `自由沙盘 · 第 ${sandboxState.idx} 步${cur.san ? `（刚走 ${cur.san}）` : ""}`;
      const insight = $("maiaInsight");
      if (best) {
        insight.innerHTML = `<strong>🟢 Stockfish 首选（${turnZh}）：</strong>${best.san}（评分 ${best.eval_text}）· 悬停或点击下方候选线即可试走`;
        insight.classList.remove("hidden");
      } else {
        insight.classList.add("hidden");
      }
      return;
    }

    if (compareState) {
      const d = compareState.data;
      const isA = compareState.activeLine === "a";
      const line = isA ? d.line_a : d.line_b;
      const fr = line.frames[compareState.ply];
      const wpPct = Math.round(fr.player_win_prob * 100);
      $("coachFace").innerHTML = oscarAvatarSvg(wpPct >= 55 ? "happy" : wpPct >= 30 ? "thinking" : "worried");
      $("coachCard").className = `card coach-card accent-${isA ? "inaccuracy" : "great"}`;
      const badge = $("coachGradeBadge");
      badge.textContent = `${isA ? "线路 A" : "线路 B"} · 胜率 ${wpPct}%`;
      badge.className = `grade-badge grade-${isA ? "inaccuracy" : "great"}`;
      $("coachBubble").textContent = d.summary_zh || "";
      $("resignOfferBox").classList.add("hidden");
      $("ddaStatusText").textContent = `当前步：${fr.ply === 0 ? "起始局面" : `第 ${fr.ply} 步 ${fr.san}（${fr.eval_text}）`} · ${line.stop_reason}`;
      const insight = $("maiaInsight");
      insight.innerHTML = `<strong>🔮 Stockfish vs Stockfish 推演：</strong>按 A/B 卡片切换对比线路，点「▶ 自动播放」看完整演进`;
      insight.classList.remove("hidden");
      return;
    }

    if (reviewState) {
      const rep = reviewState.report;
      const fr = rep.frames[reviewState.ply];
      $("coachFace").innerHTML = oscarAvatarSvg(fr.mood || "happy");
      $("coachCard").className = `card coach-card accent-${fr.grade || "info"}`;
      const badge = $("coachGradeBadge");
      const lossTag =
        fr.cp_loss >= 10000
          ? " (必杀局面)"
          : fr.cp_loss > 0
          ? ` (-${fr.cp_loss}cp)`
          : "";
      badge.textContent = fr.ply === 0 ? "复盘开始" : `${fr.label_zh || "分析"}${lossTag}`;
      badge.className = `grade-badge grade-${fr.grade || "info"}`;
      $("coachBubble").textContent = fr.comment_zh || "";
      $("resignOfferBox").classList.add("hidden");
      $("ddaStatusText").textContent = `复盘中 · 执${rep.player_color === "white" ? "白" : "黑"} vs ${rep.opponent_elo} Elo · 整局准确度 ${rep.accuracy}%`;
      const insight = $("maiaInsight");
      const parts = [];
      if (fr.best_move_san) parts.push(`🟢 引擎推荐：${fr.best_move_san}`);
      if (fr.refutation_san) parts.push(`🔴 对手反击：${fr.refutation_san}`);
      if (parts.length) {
        insight.innerHTML = parts.join(" &nbsp;·&nbsp; ");
        insight.classList.remove("hidden");
      } else {
        insight.classList.add("hidden");
      }
      return;
    }

    if (!state) return;
    const c = state.coach || {
      grade: "info",
      label_zh: "对局中",
      mood: "happy",
      message_zh: "轮到你走了！",
    };

    $("coachFace").innerHTML = oscarAvatarSvg(c.mood || "happy");
    $("coachCard").className = `card coach-card accent-${c.grade || "info"}`;

    const badge = $("coachGradeBadge");
    badge.textContent = c.label_zh || "点评";
    badge.className = `grade-badge grade-${c.grade || "info"}`;

    $("coachBubble").textContent = c.message_zh || "";

    const offerBox = $("resignOfferBox");
    if (state.ai_resign_offer && state.ai_resign_offer.offered && !state.finished) {
      $("resignOfferText").textContent = state.ai_resign_offer.message_zh;
      offerBox.classList.remove("hidden");
    } else {
      offerBox.classList.add("hidden");
    }

    const insight = $("maiaInsight");
    if (state.ai_move) {
      const am = state.ai_move;
      $("latencyBadge").textContent = `${am.latency_ms} ms`;
      $("ddaStatusText").textContent = `本步匹配 ${am.effective_elo} Elo · ${am.dda_note}`;

      if (am.top_probs && am.top_probs.length) {
        const probsStr = am.top_probs
          .map(([u, p]) => `${u} (${Math.round(p * 100)}%)`)
          .join(" · ");
        if (am.mcts_nodes && am.mcts_nodes > 1) {
          const entStr =
            typeof am.entropy === "number" ? ` · 复杂度 ${Math.round(am.entropy * 100)}%` : "";
          insight.innerHTML = `<strong>⚡ Allie 人类价值 MCTS（${am.mcts_nodes} 节点${entStr}）：</strong>${probsStr}`;
        } else {
          insight.innerHTML = `<strong>Maia-3 拟人直觉（${am.effective_elo} Elo）：</strong>${probsStr}`;
        }
        insight.classList.remove("hidden");
      } else {
        insight.classList.add("hidden");
      }
    } else {
      $("ddaStatusText").textContent = state.puzzle
        ? `练习模式 · 难度约 ${state.puzzle.difficulty} Elo`
        : state.dda_enabled
        ? "局内动态难度控盘 (DDA) 已开启"
        : "固定 Elo 匹配模式";
      insight.classList.add("hidden");
    }
  }

  function renderPlayerBars() {
    if (!state) return;
    const aiIsTop =
      (state.player_color === "white" && !flipped) ||
      (state.player_color === "black" && flipped);

    const aiEloText =
      state.is_placement && state.placement_info
        ? `定级探测 Elo ${state.placement_info.current_est_elo}`
        : state.ai_move
        ? `动态 Elo ${state.ai_move.effective_elo}`
        : `目标 Elo ${state.profile.elo}`;

    const oscSvg = oscarAvatarSvg("happy");
    const userName = state.profile.name || "你";
    const usrSvg = userAvatarSvg(state.profile.avatar || "🙂");

    if (aiIsTop) {
      $("topAvatar").innerHTML = oscSvg;
      $("topAvatar").className = "mini-avatar ai-avatar";
      $("topName").textContent = state.puzzle ? `练习题：${state.puzzle.title}` : "奥斯卡 AI";
      $("topMeta").textContent = state.puzzle
        ? `${state.puzzle.category} · 约 ${state.puzzle.difficulty} Elo`
        : aiEloText;

      $("bottomAvatar").innerHTML = usrSvg;
      $("bottomAvatar").className = "mini-avatar user-avatar";
      $("bottomName").textContent = `${userName}（执${state.player_color === "white" ? "白" : "黑"}）`;
      $("bottomMeta").textContent = `当前 Elo ${state.profile.elo} · 准确度 ${state.avg_accuracy}%`;
    } else {
      $("bottomAvatar").innerHTML = oscSvg;
      $("bottomAvatar").className = "mini-avatar ai-avatar";
      $("bottomName").textContent = "奥斯卡 AI";
      $("bottomMeta").textContent = aiEloText;

      $("topAvatar").innerHTML = usrSvg;
      $("topAvatar").className = "mini-avatar user-avatar";
      $("topName").textContent = `${userName}（执${state.player_color === "white" ? "白" : "黑"}）`;
      $("topMeta").textContent = `当前 Elo ${state.profile.elo}`;
    }

    const whiteCap = state.captured.white || [];
    const blackCap = state.captured.black || [];
    if (!flipped) {
      renderCaptured("topCaptured", blackCap);
      renderCaptured("bottomCaptured", whiteCap);
    } else {
      renderCaptured("topCaptured", whiteCap);
      renderCaptured("bottomCaptured", blackCap);
    }
  }

  function renderProfileAndChart() {
    if (!state) return;
    const p = state.profile;
    $("statElo").textContent = p.elo;
    const headerElo = $("headerElo");
    if (headerElo) headerElo.textContent = p.elo;
    $("statPeak").textContent = p.peak_elo;
    $("statWld").textContent = `${p.wins}/${p.draws}/${p.losses}`;
    $("statAcc").textContent = `${state.avg_accuracy}%`;
    const streakEl = $("streakVal");
    if (streakEl) streakEl.textContent = Math.max(0, p.streak || 0);

    $("eloSlider").value = Math.max(200, Math.min(2200, Math.round(p.elo / 50) * 50));
    $("sliderEloVal").textContent = `${$("eloSlider").value} Elo`;

    const svg = $("eloChart");
    const hist = (p.history || []).slice(-25);
    if (!hist.length) {
      svg.innerHTML = "";
      return;
    }
    const vals = hist.map((h) => h.elo);
    const minV = Math.min(...vals) - 40;
    const maxV = Math.max(...vals) + 40;
    const span = Math.max(80, maxV - minV);
    const W = 340;
    const H = 116;
    const padX = 32;
    const padY = 14;

    const pts = vals.map((v, i) => {
      const x =
        vals.length === 1
          ? W / 2
          : padX + (i / (vals.length - 1)) * (W - padX * 1.35);
      const y = H - padY - ((v - minV) / span) * (H - padY * 2);
      return { x, y, v };
    });

    const lineD = pts
      .map((pt, i) => `${i === 0 ? "M" : "L"}${pt.x.toFixed(1)},${pt.y.toFixed(1)}`)
      .join(" ");
    const areaD =
      pts.length > 1
        ? `${lineD} L${pts[pts.length - 1].x.toFixed(1)},${H - padY} L${pts[0].x.toFixed(1)},${H - padY} Z`
        : "";

    svg.innerHTML = `
      <defs>
        <linearGradient id="eloFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#22c55e" stop-opacity="0.34" />
          <stop offset="100%" stop-color="#22c55e" stop-opacity="0.01" />
        </linearGradient>
      </defs>
      <line x1="${padX}" y1="${padY}" x2="${W - 8}" y2="${padY}" stroke="currentColor" stroke-opacity="0.14" stroke-dasharray="3,4" />
      <line x1="${padX}" y1="${H / 2}" x2="${W - 8}" y2="${H / 2}" stroke="currentColor" stroke-opacity="0.1" stroke-dasharray="3,4" />
      <line x1="${padX}" y1="${H - padY}" x2="${W - 8}" y2="${H - padY}" stroke="currentColor" stroke-opacity="0.16" />
      <text x="3" y="${padY + 3}" fill="#8b9db5" font-size="9.5">${Math.round(maxV)}</text>
      <text x="3" y="${H - padY + 3}" fill="#8b9db5" font-size="9.5">${Math.round(minV)}</text>
      ${areaD ? `<path d="${areaD}" fill="url(#eloFill)" />` : ""}
      ${pts.length > 1 ? `<path d="${lineD}" fill="none" stroke="#22c55e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />` : ""}
      ${pts
        .map(
          (pt, idx) =>
            `<circle cx="${pt.x.toFixed(1)}" cy="${pt.y.toFixed(1)}" r="${
              idx === pts.length - 1 ? 4.8 : 2.6
            }" fill="${idx === pts.length - 1 ? "#facc15" : "#22c55e"}" />`
        )
        .join("")}
    `;
  }

  function renderMoveLog() {
    const el = $("moveList");
    const log = reviewState
      ? reviewState.report.frames.slice(1)
      : state
      ? state.move_log || []
      : [];
    if (!log.length) {
      el.innerHTML = `<div class="empty-tip">走下第一步后，这里会记录完整棋谱和每步的 Stockfish 评级。</div>`;
      return;
    }

    const activePly = reviewState ? reviewState.ply : -1;
    const rows = [];
    for (let i = 0; i < log.length; i += 2) {
      const m1 = log[i];
      const m2 = log[i + 1];
      const cell = (m, plyIdx) => {
        if (!m) return `<div class="move-cell"></div>`;
        const col = m.grade && GRADE_COLOR[m.grade] ? GRADE_COLOR[m.grade] : null;
        const dot = col
          ? `<span class="dot-grade" style="background:${col}" title="${m.label_zh || ""}"></span>`
          : "";
        const isAct = reviewState && activePly === plyIdx;
        const clickCls = reviewState ? "clickable" : "";
        return `<div class="move-cell ${clickCls} ${isAct ? "review-active" : ""}" data-ply="${plyIdx}">${dot}<span>${m.san}</span></div>`;
      };
      rows.push(`
        <div class="move-pair">
          <span class="move-num">${Math.floor(i / 2) + 1}.</span>
          ${cell(m1, i + 1)}
          ${cell(m2, i + 2)}
        </div>
      `);
    }
    el.innerHTML = rows.join("");

    if (reviewState) {
      el.querySelectorAll(".move-cell.clickable").forEach((c) => {
        c.addEventListener("click", () => setReviewPly(Number(c.dataset.ply)));
      });
      const actEl = el.querySelector(".move-cell.review-active");
      if (actEl) actEl.scrollIntoView({ block: "nearest" });
    } else {
      el.scrollTop = el.scrollHeight;
    }
  }

  function renderPuzzles() {
    if (!statusInfo) return;
    const solved = new Set(
      (state ? state.profile.solved_puzzles : statusInfo.profile.solved_puzzles) || []
    );
    const total = statusInfo.puzzles.length;
    const solvedCount = statusInfo.puzzles.filter((pz) => solved.has(pz.id)).length;
    $("puzzleProgressText").textContent = `已通关 ${solvedCount} / ${total} 题`;
    $("puzzleProgressFill").style.width = `${Math.round((solvedCount / Math.max(1, total)) * 100)}%`;

    const activeId = state && state.puzzle ? state.puzzle.id : null;
    const filtered =
      activePuzzleCat === "all"
        ? statusInfo.puzzles
        : statusInfo.puzzles.filter((pz) => pz.category === activePuzzleCat);

    const list = $("puzzleList");
    list.innerHTML = filtered
      .map((pz) => {
        const done = solved.has(pz.id);
        return `
          <div class="puzzle-item ${activeId === pz.id ? "active" : ""}" data-pid="${pz.id}">
            <div>
              <div class="puzzle-title">${pz.title}</div>
              <div class="puzzle-meta">${pz.category} · 难度约 ${pz.difficulty} Elo</div>
            </div>
            <div class="puzzle-check">${done ? "✅" : "▶"}</div>
          </div>
        `;
      })
      .join("");

    list.querySelectorAll(".puzzle-item").forEach((item) => {
      item.addEventListener("click", () => startNewGame({ puzzle_id: item.dataset.pid }));
    });
  }

  async function refreshAnalytics() {
    try {
      analyticsData = await api("/api/analytics");
      renderAnalytics();
    } catch (_) {}
  }

  function renderAnalytics() {
    const el = $("analyticsBody");
    if (!el || !analyticsData) return;
    const d = analyticsData;
    const ph = d.phases || {};
    const m = d.metrics || {};

    const phaseRow = (label, val) => {
      const pct = val == null ? 0 : Math.max(4, Math.min(100, Math.round(val)));
      const color =
        val == null ? "#94a3b8" : val >= 72 ? "#58cc02" : val >= 58 ? "#1cb0f6" : "#f97316";
      return `
        <div class="phase-row">
          <span class="phase-name">${label}</span>
          <div class="phase-track"><div class="phase-fill" style="width:${pct}%;background:${color}"></div></div>
          <span class="phase-val">${val == null ? "待记录" : val + "%"}</span>
        </div>
      `;
    };

    const lostText =
      m.top_lost_pieces && m.top_lost_pieces.length
        ? m.top_lost_pieces.map((x) => `${x.piece}×${x.count}`).join(" ")
        : "暂无";

    const wStats = d.colors ? d.colors.white : { games: 0, wins: 0 };
    const bStats = d.colors ? d.colors.black : { games: 0, wins: 0 };
    const colorSummary =
      wStats.games + bStats.games > 0
        ? `白 ${wStats.wins}/${wStats.games} · 黑 ${bStats.wins}/${bStats.games}`
        : "待积累";

    const recentHtml =
      d.recent_games && d.recent_games.length
        ? `
          <div>
            <div class="rec-block-title">最近详细复盘记录</div>
            <div class="rec-list">
              ${d.recent_games
                .slice(0, 8)
                .map((g) => {
                  const resLabel = g.result === "win" ? "胜" : g.result === "draw" ? "和" : "负";
                  const resCls = g.result === "win" ? "rg-win" : g.result === "draw" ? "rg-draw" : "rg-loss";
                  const colText = g.player_color === "white" ? "执白" : "执黑";
                  return `
                    <div class="recent-game-row clickable" data-review-gid="${g.game_id || ""}">
                      <span><span class="rg-badge ${resCls}">${resLabel}</span> ${colText} vs ${g.opponent_elo}</span>
                      <span>准确 ${g.accuracy}% · 漏着 ${g.blunders}<span class="rg-review-pill">复盘 →</span></span>
                    </div>
                  `;
                })
                .join("")}
            </div>
          </div>
        `
        : "";

    el.innerHTML = `
      <div class="an-meta">
        <span>已深度记录 <strong>${d.detailed_games_count}</strong> 局（累计 ${d.total_games_count} 局 / ${d.total_analyzed_moves} 步）</span>
      </div>

      <div class="phase-bars">
        ${phaseRow("开局", ph.opening)}
        ${phaseRow("中局", ph.middlegame)}
        ${phaseRow("残局", ph.endgame)}
      </div>

      <div class="sw-box strengths">
        <div class="sw-title">✨ 你擅长的方面</div>
        <ul class="sw-list">
          ${(d.strengths || []).map((s) => `<li>${s}</li>`).join("")}
        </ul>
      </div>

      <div class="sw-box weaknesses">
        <div class="sw-title">🎯 优先提升项</div>
        <ul class="sw-list">
          ${(d.weaknesses || []).map((w) => `<li>${w}</li>`).join("")}
        </ul>
      </div>

      <div class="an-metrics-grid">
        <div class="an-kpi"><span>漏着率</span><strong>${m.blunder_rate == null ? "--" : m.blunder_rate + "%"}</strong></div>
        <div class="an-kpi"><span>王车易位率</span><strong>${m.castle_rate == null ? "--" : m.castle_rate + "%"}</strong></div>
        <div class="an-kpi"><span>易丢棋子</span><strong>${lostText}</strong></div>
      </div>

      <div class="an-metrics-grid">
        <div class="an-kpi"><span>胜局均准</span><strong>${m.avg_win_acc == null ? "--" : m.avg_win_acc + "%"}</strong></div>
        <div class="an-kpi"><span>负局均准</span><strong>${m.avg_loss_acc == null ? "--" : m.avg_loss_acc + "%"}</strong></div>
        <div class="an-kpi"><span>执色胜局</span><strong>${colorSummary}</strong></div>
      </div>

      <div>
        <div class="rec-block-title">💊 奥斯卡为你开的训练处方</div>
        <div class="rec-list">
          ${(d.recommendations || [])
            .map(
              (r) => `
              <div class="rec-card" data-rec-pid="${r.id}">
                <div>
                  <div class="rec-card-title">${r.title}</div>
                  <div class="rec-card-sub">${r.category} · 难度约 ${r.difficulty} Elo</div>
                </div>
                <span class="rec-go">去练习 →</span>
              </div>
            `
            )
            .join("")}
        </div>
      </div>

      ${recentHtml}
    `;

    el.querySelectorAll(".rec-card").forEach((card) => {
      card.addEventListener("click", () => {
        startNewGame({ puzzle_id: card.dataset.recPid });
        showToast("已为你打开专属针对训练题！");
      });
    });

    el.querySelectorAll(".recent-game-row.clickable").forEach((row) => {
      row.addEventListener("click", () => {
        const gid = row.dataset.reviewGid;
        if (gid) enterReviewMode(gid);
      });
    });
  }

  function renderProfileSwitcher() {
    if (!state) return;
    if (state.profiles && state.profiles.length) {
      profilesList = state.profiles;
    }
    const cur = state.profile;
    $("headerAvatar").textContent = cur.avatar || "🙂";
    $("headerProfileName").textContent = cur.name || "初学者";

    const listEl = $("profileList");
    if (!listEl) return;
    const canDelete = profilesList.length > 1;
    listEl.innerHTML = profilesList
      .map((pf) => {
        const isAct = pf.id === cur.id;
        return `
          <div class="profile-row ${isAct ? "active" : ""}" data-prof-id="${pf.id}">
            <div class="profile-row-left">
              <div class="profile-row-avatar">${pf.avatar || "🙂"}</div>
              <div class="profile-row-info">
                <div class="profile-row-name">${pf.name} ${isAct ? "✓" : ""}</div>
                <div class="profile-row-meta">Elo ${pf.elo} · ${pf.wins}胜 ${pf.losses}负 (${pf.games_played}局)</div>
              </div>
            </div>
            <div class="profile-row-actions">
              <button class="mini-icon-act" data-act="rename" data-prof-id="${pf.id}" title="重命名">✏️</button>
              ${canDelete ? `<button class="mini-icon-act" data-act="delete" data-prof-id="${pf.id}" title="删除档案">🗑️</button>` : ""}
            </div>
          </div>
        `;
      })
      .join("");

    listEl.querySelectorAll(".profile-row").forEach((row) => {
      row.addEventListener("click", async (e) => {
        const actBtn = e.target.closest("[data-act]");
        const pid = row.dataset.profId;
        if (actBtn) {
          e.stopPropagation();
          const act = actBtn.dataset.act;
          if (act === "rename") {
            const target = profilesList.find((x) => x.id === pid);
            const newName = prompt("请输入新的档案名称：", target ? target.name : "");
            if (newName && newName.trim()) {
              const res = await api("/api/profiles/rename", { profile_id: pid, name: newName.trim() });
              profilesList = res.profiles;
              if (state.profile.id === pid) state.profile.name = res.profile.name;
              renderAll();
              showToast(`已改名为「${res.profile.name}」`);
            }
          } else if (act === "delete") {
            const target = profilesList.find((x) => x.id === pid);
            if (!confirm(`确定删除档案「${target ? target.name : pid}」及其历史记录吗？`)) return;
            const res = await api(`/api/profiles/${encodeURIComponent(pid)}`, null, "DELETE");
            profilesList = res.profiles;
            analyticsData = res.analytics;
            $("profilePopover").classList.add("hidden");
            $("btnProfile").classList.remove("open");
            await startNewGame({ player_color: "white" });
            renderAnalytics();
            showToast("已删除该档案");
          }
          return;
        }
        if (pid === state.profile.id) {
          $("profilePopover").classList.add("hidden");
          $("btnProfile").classList.remove("open");
          return;
        }
        const res = await api("/api/profiles/switch", { profile_id: pid });
        profilesList = res.profiles;
        analyticsData = res.analytics;
        $("profilePopover").classList.add("hidden");
        $("btnProfile").classList.remove("open");
        await startNewGame({ player_color: "white" });
        renderAnalytics();
        showToast(`已切换到档案「${res.profile.name}」（Elo ${res.profile.elo}）`);
      });
    });
  }

  function syncModeDocks() {
    const isSandbox = Boolean(sandboxState);
    const isCompare = Boolean(compareState) && !isSandbox;
    const isPlace = Boolean(state && state.is_placement && !reviewState && !isCompare && !isSandbox);
    $("sandboxDock").classList.toggle("hidden", !isSandbox);
    $("compareDock").classList.toggle("hidden", !isCompare);
    $("reviewDock").classList.toggle("hidden", !reviewState || isCompare || isSandbox);
    $("placementDock").classList.toggle("hidden", !isPlace);
    $("actionDock").classList.toggle("hidden", Boolean(reviewState || isCompare || isSandbox));
    if (isPlace && state.placement_info) {
      const pi = state.placement_info;
      $("placementTitle").textContent = `🎯 实战定级赛 · 第 ${pi.moves_played} 步（置信度 ${pi.confidence}%）`;
      $("placementDiffBadge").textContent = `实时探测约 ${pi.current_est_elo} Elo`;
      $("placementProgressFill").style.width = `${pi.confidence}%`;
      const btnFin = $("btnPlacementFinishNow");
      const remain = Math.max(0, pi.min_moves - pi.moves_played);
      btnFin.disabled = !pi.can_finish;
      btnFin.textContent = pi.can_finish
        ? "📊 立即生成定级报告"
        : `📊 满 ${pi.min_moves} 步可提前结算（还差 ${remain} 步，也可直接下完整局）`;
    }
  }

  function renderReviewSparkline() {
    const svg = $("reviewChart");
    if (!svg || !reviewState) return;
    const frames = reviewState.report.frames;
    const n = frames.length;
    if (n < 2) {
      svg.innerHTML = "";
      return;
    }
    const W = 520;
    const H = 46;
    const padX = 8;
    const padY = 6;
    const pts = frames.map((fr, i) => {
      const x = padX + (i / (n - 1)) * (W - padX * 2);
      const y = H - padY - fr.win_prob_white * (H - padY * 2);
      return { x, y, fr };
    });
    const lineD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaD = `${lineD} L${pts[pts.length - 1].x.toFixed(1)},${H - padY} L${pts[0].x.toFixed(1)},${H - padY} Z`;
    const cur = pts[reviewState.ply];

    const critDots = pts
      .filter((p) => p.fr.by === "player" && (p.fr.grade === "blunder" || p.fr.grade === "mistake"))
      .map(
        (p) =>
          `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.4" fill="${
            p.fr.grade === "blunder" ? "#ef4444" : "#f97316"
          }" />`
      )
      .join("");

    svg.innerHTML = `
      <line x1="${padX}" y1="${H / 2}" x2="${W - padX}" y2="${H / 2}" stroke="currentColor" stroke-opacity="0.18" stroke-dasharray="3,3" />
      <path d="${areaD}" fill="rgba(34, 197, 94, 0.16)" />
      <path d="${lineD}" fill="none" stroke="#22c55e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
      ${critDots}
      <line x1="${cur.x.toFixed(1)}" y1="2" x2="${cur.x.toFixed(1)}" y2="${H - 2}" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="2,2" />
      <circle cx="${cur.x.toFixed(1)}" cy="${cur.y.toFixed(1)}" r="4.6" fill="#fbbf24" stroke="#0f172a" stroke-width="1.2" />
    `;
  }

  let animToken = 0;

  async function animateStepForward(prevFen, fromSq, toSq, inCheck = false, durationMs = 210) {
    if (!prevFen || !fromSq || !toSq) return false;
    const prevPieces = parseFenBoard(prevFen);
    const sym = prevPieces[fromSq];
    if (!sym) return false;
    const isCap =
      Boolean(prevPieces[toSq]) ||
      (sym.toLowerCase() === "p" && fromSq[0] !== toSq[0]);
    const flyers = [{ from: fromSq, to: toSq, sym }];
    hideSquarePiece(fromSq);
    const rookMv = getCastleRookMove(sym, fromSq, toSq);
    if (rookMv) {
      hideSquarePiece(rookMv[0]);
      flyers.push({ from: rookMv[0], to: rookMv[1], sym: rookMv[2] });
    }
    await animateSlide(flyers, durationMs, isCap ? toSq : null);
    playTone(inCheck ? "check" : isCap ? "capture" : "move");
    landedSquares = new Set([toSq]);
    setTimeout(() => landedSquares.clear(), 200);
    return true;
  }

  async function setReviewPly(ply, animate = true) {
    if (!reviewState) return;
    const myTok = ++animToken;
    const prevPly = reviewState.ply;
    const maxPly = reviewState.report.total_plies;
    const nextPly = Math.max(0, Math.min(maxPly, ply));
    const fr = reviewState.report.frames[nextPly];

    if (animate && nextPly === prevPly + 1 && fr.from && fr.to) {
      const prevFr = reviewState.report.frames[prevPly];
      await animateStepForward(prevFr.fen, fr.from, fr.to, fr.in_check, 200);
      if (myTok !== animToken || !reviewState) return;
    }

    reviewState.ply = nextPly;

    boardArrows = [];
    if (fr.best_move_from && fr.best_move_to) {
      boardArrows.push({ from: fr.best_move_from, to: fr.best_move_to, color: "green" });
    }
    if (fr.refutation_from && fr.refutation_to) {
      boardArrows.push({ from: fr.refutation_from, to: fr.refutation_to, color: "red" });
    }

    $("reviewPlyBadge").textContent = `第 ${reviewState.ply} / ${maxPly} 步`;
    syncModeDocks();
    renderBoard();
    renderEvalBar();
    renderCoach();
    renderMoveLog();
    renderReviewSparkline();
  }

  async function enterReviewMode(gameId) {
    if (busy) return;
    busy = true;
    $("resultModal").classList.add("hidden");
    $("placementModal").classList.add("hidden");
    showToast("正在用 Stockfish 逐手复盘分析，请稍候...");
    try {
      const report = await api("/api/review/analyze", { game_id: gameId });
      reviewState = { report, ply: 0 };
      flipped = report.player_color === "black";
      selectedSq = null;
      hintArrow = null;

      // Switch sidebar tab to Move Log so user can click any move
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === "moves"));
      document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === "tab-moves"));

      const startPly = report.critical_plies && report.critical_plies.length ? report.critical_plies[0] : report.total_plies;
      setReviewPly(startPly);
      const critN = (report.critical_plies || []).length;
      showToast(critN > 0 ? `复盘就绪！发现 ${critN} 处关键失误/漏着，已定位到第 ${startPly} 步` : "复盘就绪！本局发挥非常稳健");
    } catch (e) {
      showToast("无法复盘：" + e.message);
    } finally {
      busy = false;
    }
  }

  function jumpNextBlunder() {
    if (!reviewState) return;
    const crits = reviewState.report.critical_plies || [];
    if (!crits.length) {
      showToast("本局没有失误或漏着，太稳了！");
      return;
    }
    const next = crits.find((p) => p > reviewState.ply);
    setReviewPly(next !== undefined ? next : crits[0]);
  }

  function stopCompareAutoplay() {
    if (compareState && compareState.playTimer) {
      clearInterval(compareState.playTimer);
      compareState.playTimer = null;
    }
    const btn = $("btnCmpPlay");
    if (btn) btn.textContent = "▶ 自动播放";
  }

  function renderCompareDock() {
    if (!compareState) return;
    const d = compareState.data;
    const la = d.line_a;
    const lb = d.line_b;
    const isA = compareState.activeLine === "a";
    const active = isA ? la : lb;

    $("btnLineA").classList.toggle("active", isA);
    $("btnLineB").classList.toggle("active", !isA);
    $("cmpMoveALabel").textContent = la.first_move_san;
    $("cmpMoveBLabel").textContent = lb.first_move_san;
    $("cmpStatA").textContent = `结局胜率 ${Math.round(la.final_player_win_prob * 100)}% · ${la.final_eval_text}（${la.total_plies}步）`;
    $("cmpStatB").textContent = `结局胜率 ${Math.round(lb.final_player_win_prob * 100)}% · ${lb.final_eval_text}（${lb.total_plies}步）`;
    $("cmpReasonA").textContent = la.stop_reason;
    $("cmpReasonB").textContent = lb.stop_reason;
    $("comparePlyBadge").textContent = `${isA ? "线路 A" : "线路 B"} · 第 ${compareState.ply} / ${active.total_plies} 步`;

    const strip = $("compareMovesStrip");
    strip.innerHTML = active.frames
      .map((fr) => {
        const label = fr.ply === 0 ? "起点" : `${fr.ply}.${fr.san}`;
        const actCls = fr.ply === compareState.ply ? "active" : "";
        return `<button type="button" class="cmp-ply-chip ${actCls}" data-cply="${fr.ply}">${label}</button>`;
      })
      .join("");
    strip.querySelectorAll(".cmp-ply-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        stopCompareAutoplay();
        setComparePly(Number(btn.dataset.cply));
      });
    });
    const actChip = strip.querySelector(".cmp-ply-chip.active");
    if (actChip) actChip.scrollIntoView({ inline: "nearest", block: "nearest" });
  }

  async function setComparePly(ply, animate = true) {
    if (!compareState) return;
    const myTok = ++animToken;
    const line = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
    const prevPly = compareState.ply;
    const nextPly = Math.max(0, Math.min(line.total_plies, ply));
    const fr = line.frames[nextPly];

    if (animate && nextPly === prevPly + 1 && fr.from && fr.to) {
      const prevFr = line.frames[prevPly];
      await animateStepForward(prevFr.fen, fr.from, fr.to, fr.in_check, 230);
      if (myTok !== animToken || !compareState) return;
    }

    compareState.ply = nextPly;

    boardArrows = [];
    if (fr.ply > 0 && fr.from && fr.to) {
      const col = fr.by === "player" ? (compareState.activeLine === "a" ? "amber" : "green") : "red";
      boardArrows.push({ from: fr.from, to: fr.to, color: col });
    }

    syncModeDocks();
    renderCompareDock();
    renderBoard();
    renderEvalBar();
    renderCoach();
  }

  function switchCompareLine(which) {
    if (!compareState) return;
    stopCompareAutoplay();
    compareState.activeLine = which;
    const line = which === "a" ? compareState.data.line_a : compareState.data.line_b;
    compareState.ply = 0;
    renderBoard();
    setComparePly(Math.min(1, line.total_plies), true);
  }

  function toggleCompareAutoplay() {
    if (!compareState) return;
    if (compareState.playTimer) {
      stopCompareAutoplay();
      return;
    }
    const line = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
    if (compareState.ply >= line.total_plies) {
      setComparePly(0, false);
    }
    $("btnCmpPlay").textContent = "⏸ 暂停";
    compareState.playTimer = setInterval(() => {
      if (!compareState) return;
      const curLine = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
      if (compareState.ply >= curLine.total_plies) {
        stopCompareAutoplay();
        return;
      }
      setComparePly(compareState.ply + 1, true);
    }, 900);
  }

  function exitCompareMode(silent = false) {
    if (!compareState) return;
    stopCompareAutoplay();
    const backToRev = compareState.returnToReview;
    compareState = null;
    boardArrows = [];
    syncModeDocks();
    if (!silent) {
      if (backToRev && reviewState) {
        setReviewPly(reviewState.ply);
      } else if (state) {
        flipped = state.player_color === "black";
        renderAll();
      }
    }
  }

  async function runDualCompare(params) {
    if (busy) return;
    busy = true;
    $("compareSetupModal").classList.add("hidden");
    showToast("正在用全强度 Stockfish 双线推演，约需 1 秒...");
    try {
      const data = await api("/api/game/compare", {
        fen: params.fen,
        move_a_uci: params.move_a_uci,
        move_b_uci: params.move_b_uci || null,
        player_color: params.player_color || "white",
        min_win_prob: params.min_win_prob ?? 0.15,
        max_plies: params.max_plies ?? 12,
      });
      compareState = {
        data,
        activeLine: "a",
        ply: 0,
        playTimer: null,
        returnToReview: Boolean(params.returnToReview),
      };
      flipped = data.player_color === "black";
      setComparePly(Math.min(1, data.line_a.total_plies));
      showToast("双线推演完成！点击线路 A / B 或自动播放对比结局");
    } catch (e) {
      showToast("推演失败：" + e.message);
    } finally {
      busy = false;
    }
  }

  function openCompareSetupModal() {
    if (!state || busy) return;
    const allMoves = [];
    const lm = state.legal_moves || {};
    for (const [fromSq, list] of Object.entries(lm)) {
      for (const m of list) {
        allMoves.push({
          uci: m.uci,
          san: m.san || `${fromSq}→${m.to}`,
          from: fromSq,
          to: m.to,
        });
      }
    }
    // Sort: moves from currently selected square first, then alphabetical
    allMoves.sort((a, b) => {
      const aSel = selectedSq && a.from === selectedSq ? 0 : 1;
      const bSel = selectedSq && b.from === selectedSq ? 0 : 1;
      if (aSel !== bSel) return aSel - bSel;
      return a.san.localeCompare(b.san);
    });

    const selA = $("selCmpMoveA");
    const selB = $("selCmpMoveB");
    selA.innerHTML = allMoves
      .map((m) => `<option value="${m.uci}">${m.san} (${m.from} → ${m.to})</option>`)
      .join("");
    selB.innerHTML =
      `<option value="">✨ Stockfish 自动推荐最优解</option>` +
      allMoves
        .map(
          (m) =>
            `<option value="${m.uci}" ${lastHintUci === m.uci ? "selected" : ""}>${m.san} (${m.from} → ${m.to})</option>`
        )
        .join("");

    // Check if the player's latest move can be quick-compared against engine best move
    let lastPlayer = null;
    for (let i = (state.move_log || []).length - 1; i >= 0; i--) {
      if (state.move_log[i].by === "player") {
        lastPlayer = state.move_log[i];
        break;
      }
    }
    const quickWrap = $("cmpQuickLastWrap");
    const quickBtn = $("btnCmpQuickLast");
    if (lastPlayer && lastPlayer.fen_before && lastPlayer.best_move_uci && lastPlayer.uci !== lastPlayer.best_move_uci) {
      quickWrap.classList.remove("hidden");
      quickBtn.textContent = `⚡ 一键对比上一步：你走的 ${lastPlayer.san} vs 推荐 ${lastPlayer.best_move_san}`;
      quickBtn.onclick = () =>
        runDualCompare({
          fen: lastPlayer.fen_before,
          move_a_uci: lastPlayer.uci,
          move_b_uci: lastPlayer.best_move_uci,
          player_color: state.player_color,
          min_win_prob: Number($("selCmpMinWp").value),
        });
    } else {
      quickWrap.classList.add("hidden");
    }

    $("btnRunCompare").disabled = allMoves.length === 0;
    $("compareSetupModal").classList.remove("hidden");
  }

  function renderSandboxDock() {
    if (!sandboxState) return;
    const cur = sandboxState.history[sandboxState.idx];
    const turnZh = cur.turn === "white" ? "白方" : "黑方";
    $("sandboxTurnBadge").textContent = cur.game_over ? "已终局" : `当前轮到：${turnZh}`;

    const linesEl = $("sandboxTopLines");
    const lines = cur.top_lines || [];
    if (lines.length) {
      linesEl.innerHTML = lines
        .map(
          (ln, i) => `
          <div class="sbx-line-row" data-sbx-uci="${ln.uci}" data-sbx-from="${ln.from}" data-sbx-to="${ln.to}" title="点击直接走出 ${ln.san}">
            <span class="sbx-eval-pill">${ln.eval_text}</span>
            <span class="sbx-san">${i + 1}. ${ln.san}</span>
            <span class="sbx-pv">${ln.pv_text}</span>
          </div>`
        )
        .join("");
      linesEl.querySelectorAll(".sbx-line-row").forEach((row) => {
        row.addEventListener("mouseenter", () => {
          boardArrows = [{ from: row.dataset.sbxFrom, to: row.dataset.sbxTo, color: "green" }];
          renderArrow();
        });
        row.addEventListener("mouseleave", () => {
          syncSandboxDefaultArrow();
        });
        row.addEventListener("click", () => playSandboxMove(row.dataset.sbxUci));
      });
    } else {
      linesEl.innerHTML = `<div class="empty-tip" style="padding:6px 0;">当前局面已终结或无候选着法</div>`;
    }

    const strip = $("sandboxMovesStrip");
    strip.innerHTML = sandboxState.history
      .map((item, i) => {
        const label = i === 0 ? "起点" : `${i}.${item.san}`;
        const actCls = i === sandboxState.idx ? "active" : "";
        return `<button type="button" class="cmp-ply-chip ${actCls}" data-sidx="${i}">${label}</button>`;
      })
      .join("");
    strip.querySelectorAll(".cmp-ply-chip").forEach((btn) => {
      btn.addEventListener("click", () => setSandboxIdx(Number(btn.dataset.sidx)));
    });
    const actChip = strip.querySelector(".cmp-ply-chip.active");
    if (actChip) actChip.scrollIntoView({ inline: "nearest", block: "nearest" });
  }

  function syncSandboxDefaultArrow() {
    if (!sandboxState) return;
    const cur = sandboxState.history[sandboxState.idx];
    boardArrows = [];
    if (cur.top_lines && cur.top_lines.length) {
      boardArrows.push({ from: cur.top_lines[0].from, to: cur.top_lines[0].to, color: "green" });
    }
    renderArrow();
  }

  async function setSandboxIdx(idx, animate = true) {
    if (!sandboxState) return;
    const myTok = ++animToken;
    const prevIdx = sandboxState.idx;
    const nextIdx = Math.max(0, Math.min(sandboxState.history.length - 1, idx));
    const cur = sandboxState.history[nextIdx];

    if (animate && nextIdx === prevIdx + 1 && cur.from && cur.to) {
      const prevStep = sandboxState.history[prevIdx];
      await animateStepForward(prevStep.fen, cur.from, cur.to, cur.in_check, 200);
      if (myTok !== animToken || !sandboxState) return;
    }

    sandboxState.idx = nextIdx;
    selectedSq = null;
    syncModeDocks();
    renderSandboxDock();
    syncSandboxDefaultArrow();
    renderBoard();
    renderEvalBar();
    renderCoach();
  }

  async function enterSandboxMode(fen, opts = {}) {
    if (busy) return;
    busy = true;
    exitCompareMode(true);
    $("resultModal").classList.add("hidden");
    $("compareSetupModal").classList.add("hidden");
    try {
      const step0 = await api("/api/sandbox/step", { fen, uci: null });
      sandboxState = {
        history: [step0],
        idx: 0,
        returnToReview: Boolean(opts.returnToReview),
      };
      selectedSq = null;
      hintArrow = null;
      setSandboxIdx(0, false);
      showToast("已进入自由推演沙盘：可直接操控白黑双方棋子！");
    } catch (e) {
      showToast("进入沙盘失败：" + e.message);
    } finally {
      busy = false;
    }
  }

  async function playSandboxMove(uci, opts = {}) {
    if (!sandboxState || busy) return;
    busy = true;
    selectedSq = null;
    const cur = sandboxState.history[sandboxState.idx];
    const fromSq = uci.slice(0, 2);
    const toSq = uci.slice(2, 4);
    const promoChar = uci.length >= 5 ? uci[4] : null;
    const beforePieces = parseFenBoard(cur.fen);
    const movingSym = beforePieces[fromSq];
    const isCap =
      Boolean(beforePieces[toSq]) ||
      (movingSym && movingSym.toLowerCase() === "p" && fromSq[0] !== toSq[0]);

    const reqPromise = api("/api/sandbox/step", { fen: cur.fen, uci });
    try {
      if (movingSym && !opts.fromDrag) {
        const flyers = [{ from: fromSq, to: toSq, sym: movingSym }];
        hideSquarePiece(fromSq);
        const rookMv = getCastleRookMove(movingSym, fromSq, toSq);
        if (rookMv) {
          hideSquarePiece(rookMv[0]);
          flyers.push({ from: rookMv[0], to: rookMv[1], sym: rookMv[2] });
        }
        await animateSlide(flyers, 190, isCap ? toSq : null);
      }
      const afterPieces = applyLocalMoveToPieceMap(beforePieces, fromSq, toSq, promoChar);
      renderTransientPieces(afterPieces, [fromSq, toSq]);

      const nextStep = await reqPromise;
      sandboxState.history = sandboxState.history.slice(0, sandboxState.idx + 1);
      sandboxState.history.push(nextStep);
      playTone(nextStep.in_check ? "check" : isCap ? "capture" : "move");
      landedSquares = new Set([toSq]);
      setSandboxIdx(sandboxState.history.length - 1, false);
      setTimeout(() => landedSquares.clear(), 200);
    } catch (e) {
      showToast("走法无效：" + e.message);
      renderBoard();
    } finally {
      busy = false;
    }
  }

  function exitSandboxMode(silent = false) {
    if (!sandboxState) return;
    const backToRev = sandboxState.returnToReview;
    sandboxState = null;
    boardArrows = [];
    selectedSq = null;
    syncModeDocks();
    if (!silent) {
      if (backToRev && reviewState) {
        setReviewPly(reviewState.ply);
      } else if (state) {
        flipped = state.player_color === "black";
        renderAll();
      }
    }
  }

  function exitReviewMode(silent = false) {
    if (!reviewState) return;
    reviewState = null;
    boardArrows = [];
    syncModeDocks();
    if (!silent && state) {
      flipped = state.player_color === "black";
      renderAll();
    }
  }

  function showPlacementReportModal(report) {
    if (!report) return;
    latestPlacementReport = report;
    $("placementResultElo").textContent = `${report.estimated_elo} Elo`;
    $("placementResultTier").textContent = report.tier_zh || "定位完成";
    $("placementResultSummary").textContent = report.summary_zh || "";
    $("placementBreakdown").innerHTML = `
      <div class="pt-cell pt-correct"><span>对局步数</span><strong>${report.moves_played}</strong></div>
      <div class="pt-cell pt-correct"><span>平均准确度</span><strong>${report.avg_accuracy}%</strong></div>
      <div class="pt-cell pt-partial"><span>最高应对</span><strong>${report.peak_probe_elo}</strong></div>
      <div class="pt-cell ${report.blunders > 0 ? "pt-wrong" : "pt-correct"}"><span>漏着次数</span><strong>${report.blunders}</strong></div>
    `;
    $("placementModal").classList.remove("hidden");
    playTone("win");
  }

  async function startPlacementMatch() {
    $("profilePopover").classList.add("hidden");
    $("btnProfile").classList.remove("open");
    await startNewGame({ player_color: "white", is_placement: true });
    showToast("实战定级赛开始！AI 会随你发挥实时升降难度");
  }

  async function finishPlacementMatchEarly() {
    if (!state || !state.is_placement || busy) return;
    busy = true;
    try {
      const report = await api("/api/placement/match/finish", {
        game_id: state.game_id,
        apply: false,
      });
      state.finished = true;
      renderAll();
      showPlacementReportModal(report);
    } catch (e) {
      showToast("结算失败：" + e.message);
    } finally {
      busy = false;
    }
  }

  function renderAll() {
    syncModeDocks();
    renderBoard();
    renderEvalBar();
    renderCoach();
    renderPlayerBars();
    renderProfileAndChart();
    renderProfileSwitcher();
    renderMoveLog();
    renderPuzzles();
  }

  function showResultModal(gameOver, eloDelta) {
    const emojiMap = { win: "🏆", draw: "🤝", loss: "💪" };
    const titleMap = { win: "太棒了，你赢了！", draw: "平分秋色！", loss: "再接再厉！" };
    $("resultEmoji").textContent = emojiMap[gameOver.result] || "♟";
    $("resultTitle").textContent = titleMap[gameOver.result] || "对局结束";
    $("resultReason").textContent = gameOver.reason || "";

    const changeEl = $("resultEloChange");
    if (typeof eloDelta === "number") {
      const sign = eloDelta >= 0 ? "+" : "";
      changeEl.textContent = `动态 Elo：${state.profile.elo} (${sign}${eloDelta})`;
      changeEl.style.color = eloDelta >= 0 ? "var(--green)" : "var(--amber)";
    } else {
      changeEl.textContent = state.puzzle ? "练习题已通关！" : "";
    }
    $("resultModal").classList.remove("hidden");
  }

  async function startNewGame(opts = {}) {
    busy = true;
    exitCompareMode(true);
    exitSandboxMode(true);
    reviewState = null;
    latestPlacementReport = null;
    selectedSq = null;
    hintArrow = null;
    lastHintUci = null;
    boardArrows = [];
    showRiskBanner("safe", "");
    $("resultModal").classList.add("hidden");
    $("placementModal").classList.add("hidden");
    $("compareSetupModal").classList.add("hidden");
    syncModeDocks();
    try {
      const payload = {
        player_color: opts.player_color || "white",
        engine_mode: $("selEngineMode").value,
        dda_enabled: $("chkDda").checked,
        puzzle_id: opts.puzzle_id || null,
        is_placement: Boolean(opts.is_placement),
      };
      state = await api("/api/game/new", payload);
      flipped = state.player_color === "black";
      landedSquares.clear();

      // If playing Black and Oscar opened first, animate Oscar's opening move smoothly
      if (state.ai_move && state.ai_move.from && state.ai_move.to) {
        const startPieces = parseFenBoard("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        renderAll();
        renderTransientPieces(startPieces, []);
        const aiFrom = state.ai_move.from;
        const aiTo = state.ai_move.to;
        const aiSym = startPieces[aiFrom];
        if (aiSym) {
          hideSquarePiece(aiFrom);
          await sleep(120);
          await animateSlide([{ from: aiFrom, to: aiTo, sym: aiSym }], 260, null);
          playTone("move");
          landedSquares = new Set([aiTo]);
        }
      }
      renderAll();
      setTimeout(() => landedSquares.clear(), 200);
    } catch (e) {
      showToast("开局失败：" + e.message);
    } finally {
      busy = false;
    }
  }

  function initPrefs() {
    const savedTheme = localStorage.getItem("oscar_theme_v2") || "light";
    const savedBoard = localStorage.getItem("oscar_board_v2") || "duo";
    const savedPieces = localStorage.getItem("oscar_piece_set_v2") || "duo";
    document.documentElement.dataset.theme = savedTheme;
    document.documentElement.dataset.board = savedBoard;
    window.CURRENT_PIECE_SET = savedPieces;
    $("themeToggleBtn").textContent = savedTheme === "dark" ? "🌙" : "☀️";

    // Popover toggles (Settings & Profile) + outside-click close
    const pop = $("settingsPopover");
    const btnSet = $("btnSettings");
    const profPop = $("profilePopover");
    const btnProf = $("btnProfile");

    btnSet.addEventListener("click", (e) => {
      e.stopPropagation();
      profPop.classList.add("hidden");
      btnProf.classList.remove("open");
      const isHidden = pop.classList.toggle("hidden");
      btnSet.classList.toggle("open", !isHidden);
    });
    btnProf.addEventListener("click", (e) => {
      e.stopPropagation();
      pop.classList.add("hidden");
      btnSet.classList.remove("open");
      const isHidden = profPop.classList.toggle("hidden");
      btnProf.classList.toggle("open", !isHidden);
    });
    pop.addEventListener("click", (e) => e.stopPropagation());
    profPop.addEventListener("click", (e) => e.stopPropagation());
    document.addEventListener("click", () => {
      if (!pop.classList.contains("hidden")) {
        pop.classList.add("hidden");
        btnSet.classList.remove("open");
      }
      if (!profPop.classList.contains("hidden")) {
        profPop.classList.add("hidden");
        btnProf.classList.remove("open");
      }
    });

    // Elo preset chips for new profile creation
    document.querySelectorAll("#eloPresetRow .preset-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        selectedNewElo = Number(chip.dataset.elo);
        document.querySelectorAll("#eloPresetRow .preset-chip").forEach((c) => c.classList.toggle("active", c === chip));
      });
    });

    $("btnCreateProfile").addEventListener("click", async () => {
      const nameInput = $("newProfileName");
      const name = (nameInput.value || "").trim() || `棋手 ${profilesList.length + 1}`;
      try {
        const res = await api("/api/profiles", {
          name,
          starting_elo: selectedNewElo,
          avatar: selectedNewAvatar,
        });
        profilesList = res.profiles;
        analyticsData = res.analytics;
        nameInput.value = "";
        profPop.classList.add("hidden");
        btnProf.classList.remove("open");
        await startNewGame({ player_color: "white" });
        renderAnalytics();
        showToast(`已创建并切换到「${res.profile.name}」（初始 ${res.profile.elo} Elo）`);
      } catch (e) {
        showToast("创建失败：" + e.message);
      }
    });

    // Piece style buttons inside popover
    document.querySelectorAll(".style-opt").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.piece === savedPieces);
      btn.addEventListener("click", () => {
        const val = btn.dataset.piece;
        window.CURRENT_PIECE_SET = val;
        localStorage.setItem("oscar_piece_set_v2", val);
        document.querySelectorAll(".style-opt").forEach((b) => b.classList.toggle("active", b === btn));
        renderBoard();
        renderPlayerBars();
        showToast(`已切换棋子风格：${btn.textContent.trim()}`);
      });
    });

    // Board color swatches inside popover
    document.querySelectorAll(".swatch-card").forEach((sw) => {
      sw.classList.toggle("active", sw.dataset.board === savedBoard);
      sw.addEventListener("click", () => {
        const skin = sw.dataset.board;
        document.documentElement.dataset.board = skin;
        localStorage.setItem("oscar_board_v2", skin);
        document.querySelectorAll(".swatch-card").forEach((s) => s.classList.toggle("active", s === sw));
      });
    });

    $("themeToggleBtn").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      localStorage.setItem("oscar_theme_v2", next);
      $("themeToggleBtn").textContent = next === "dark" ? "🌙" : "☀️";
    });
  }

  async function init() {
    initPrefs();
    $("coachFace").innerHTML = oscarAvatarSvg("happy");

    statusInfo = await api("/api/status");
    profilesList = statusInfo.profiles || [];
    analyticsData = statusInfo.analytics || null;

    // Render avatar picker inside profile creation box
    const avatars = statusInfo.avatars || ["🙂", "🦊", "🐼", "🦉", "🚀", "👑", "🧠", "🐱"];
    const picker = $("avatarPicker");
    if (picker) {
      picker.innerHTML = avatars
        .map(
          (av) =>
            `<button type="button" class="avatar-opt ${av === selectedNewAvatar ? "active" : ""}" data-av="${av}">${av}</button>`
        )
        .join("");
      picker.querySelectorAll(".avatar-opt").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedNewAvatar = btn.dataset.av;
          picker.querySelectorAll(".avatar-opt").forEach((b) => b.classList.toggle("active", b === btn));
        });
      });
    }
    renderAnalytics();
    const eng = statusInfo.engine;
    const badgeText = $("engineBadgeText");
    if (eng.maia_available) {
      const shortBackend = eng.backend.includes("NPU") ? "Hexagon NPU" : "Oryon CPU";
      badgeText.textContent = `${shortBackend} 在线`;
      $("hwFootnote").textContent = `引擎：${eng.model_name} (${eng.backend})${
        eng.stockfish_available ? " + " + eng.stockfish_name : ""
      }`;
    } else {
      badgeText.textContent = "内置教学引擎";
      $("hwFootnote").textContent = eng.npu_note || "离线模式";
      $("selEngineMode").value = eng.stockfish_available ? "stockfish" : "fallback";
    }
    const sfBadge = $("sfBadge");
    if (eng.stockfish_available) {
      sfBadge.textContent = `${eng.stockfish_name} 裁判`;
      sfBadge.classList.remove("hidden");
    }

    $("btnNewWhite").addEventListener("click", () => startNewGame({ player_color: "white" }));
    $("btnNewBlack").addEventListener("click", () => startNewGame({ player_color: "black" }));
    $("btnFlip").addEventListener("click", () => {
      flipped = !flipped;
      renderBoard();
      renderEvalBar();
      renderPlayerBars();
    });
    $("btnUndo").addEventListener("click", async () => {
      if (!state || busy) return;
      busy = true;
      hintArrow = null;
      selectedSq = null;
      try {
        state = await api("/api/game/undo", { game_id: state.game_id });
        renderAll();
      } finally {
        busy = false;
      }
    });
    $("btnHint").addEventListener("click", async () => {
      if (!state || busy || state.finished || reviewState || compareState) return;
      busy = true;
      try {
        const res = await api("/api/game/hint", { game_id: state.game_id });
        boardArrows = [];
        hintArrow = null;
        lastHintUci = res.uci || null;
        if (res.from && res.to) {
          boardArrows.push({ from: res.from, to: res.to, color: "amber" });
          // If PV has opponent's reply (step 1), show it as a subtle red arrow so player sees why
          if (res.pv_steps && res.pv_steps.length >= 2) {
            const oppStep = res.pv_steps[1];
            if (oppStep.from && oppStep.to) {
              boardArrows.push({ from: oppStep.from, to: oppStep.to, color: "red" });
            }
          }
          renderArrow();
        }
        $("coachGradeBadge").textContent = "教练提示";
        $("coachGradeBadge").className = "grade-badge grade-inaccuracy";
        $("coachCard").className = "card coach-card accent-inaccuracy";
        $("coachFace").innerHTML = oscarAvatarSvg("thinking");
        $("coachBubble").textContent = res.reason || "暂无提示";
        const insight = $("maiaInsight");
        if (res.pv_text) {
          insight.innerHTML = `<strong>🔮 后续推演（金箭头=你 · 红箭头=对手应对）：</strong>${res.pv_text}`;
          insight.classList.remove("hidden");
        }
      } finally {
        busy = false;
      }
    });
    $("btnResign").addEventListener("click", async () => {
      if (!state || busy || state.finished) return;
      busy = true;
      try {
        state = await api("/api/game/resign", { game_id: state.game_id });
        renderAll();
        if (state.placement_report) {
          showPlacementReportModal(state.placement_report);
        } else {
          refreshAnalytics();
          if (state.game_over) showResultModal(state.game_over, state.elo_delta);
        }
      } finally {
        busy = false;
      }
    });

    $("btnAcceptResign").addEventListener("click", async () => {
      if (!state || busy || state.finished) return;
      busy = true;
      try {
        state = await api("/api/game/resign-offer", { game_id: state.game_id, action: "accept" });
        playTone("win");
        renderAll();
        if (state.placement_report) {
          showPlacementReportModal(state.placement_report);
        } else {
          refreshAnalytics();
          if (state.game_over) showResultModal(state.game_over, state.elo_delta);
        }
      } finally {
        busy = false;
      }
    });
    $("btnContinueMate").addEventListener("click", async () => {
      if (!state || busy || state.finished) return;
      busy = true;
      try {
        state = await api("/api/game/resign-offer", { game_id: state.game_id, action: "continue" });
        renderAll();
      } finally {
        busy = false;
      }
    });

    $("chkRiskWarning").addEventListener("change", () => {
      showRiskBanner("safe", "");
      renderBoard();
    });
    $("chkDda").addEventListener("change", () => {
      if (state && !state.puzzle) startNewGame({ player_color: state.player_color });
    });
    $("selEngineMode").addEventListener("change", () => {
      if (state && !state.puzzle) startNewGame({ player_color: state.player_color });
    });

    $("soundToggleBtn").addEventListener("click", () => {
      soundOn = !soundOn;
      $("soundToggleBtn").textContent = soundOn ? "🔊" : "🔇";
    });

    $("eloSlider").addEventListener("input", (e) => {
      $("sliderEloVal").textContent = `${e.target.value} Elo`;
    });
    $("btnApplyElo").addEventListener("click", async () => {
      const val = Number($("eloSlider").value);
      await api("/api/profile/elo", { elo: val });
      showToast(`已将陪练难度校准为 ${val} Elo`);
      startNewGame({ player_color: state ? state.player_color : "white" });
    });

    // Keyboard shortcuts (Game: Z=undo, H=hint, F=flip; Sandbox/Review/Compare: Arrows/Home/End/Esc)
    document.addEventListener("keydown", (e) => {
      if (e.target && ["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName)) return;
      if (sandboxState) {
        if (e.key === "ArrowLeft") { e.preventDefault(); setSandboxIdx(sandboxState.idx - 1); return; }
        if (e.key === "ArrowRight") { e.preventDefault(); setSandboxIdx(sandboxState.idx + 1); return; }
        if (e.key === "Home") { e.preventDefault(); setSandboxIdx(0); return; }
        if (e.key === "Escape") { exitSandboxMode(); return; }
      }
      if (compareState) {
        if (e.key === "ArrowLeft") { e.preventDefault(); stopCompareAutoplay(); setComparePly(compareState.ply - 1); return; }
        if (e.key === "ArrowRight") { e.preventDefault(); stopCompareAutoplay(); setComparePly(compareState.ply + 1); return; }
        if (e.key === "Home") { e.preventDefault(); stopCompareAutoplay(); setComparePly(0); return; }
        if (e.key === "End") {
          e.preventDefault();
          stopCompareAutoplay();
          const l = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
          setComparePly(l.total_plies);
          return;
        }
        if (e.key === "Escape") { exitCompareMode(); return; }
        if (e.key.toLowerCase() === "a") { switchCompareLine("a"); return; }
        if (e.key.toLowerCase() === "b") { switchCompareLine("b"); return; }
      }
      if (reviewState) {
        if (e.key === "ArrowLeft") { e.preventDefault(); setReviewPly(reviewState.ply - 1); return; }
        if (e.key === "ArrowRight") { e.preventDefault(); setReviewPly(reviewState.ply + 1); return; }
        if (e.key === "Home") { e.preventDefault(); setReviewPly(0); return; }
        if (e.key === "End") { e.preventDefault(); setReviewPly(reviewState.report.total_plies); return; }
        if (e.key === "Escape") { exitReviewMode(); return; }
      }
      const k = e.key.toLowerCase();
      if (k === "z") $("btnUndo").click();
      else if (k === "h") $("btnHint").click();
      else if (k === "f") $("btnFlip").click();
    });

    // Review mode buttons
    $("btnReviewCurrent").addEventListener("click", async () => {
      if (state && !state.puzzle && state.move_log && state.move_log.length > 0) {
        enterReviewMode(state.game_id);
        return;
      }
      try {
        const res = await api("/api/review/games");
        if (res.games && res.games.length > 0) {
          enterReviewMode(res.games[0].game_id);
        } else {
          showToast("暂无可复盘的对局，先下一盘吧！");
        }
      } catch (e) {
        showToast("获取历史对局失败：" + e.message);
      }
    });
    $("btnExitReview").addEventListener("click", () => exitReviewMode());
    $("btnRevFirst").addEventListener("click", () => setReviewPly(0));
    $("btnRevPrev").addEventListener("click", () => reviewState && setReviewPly(reviewState.ply - 1));
    $("btnRevNext").addEventListener("click", () => reviewState && setReviewPly(reviewState.ply + 1));
    $("btnRevLast").addEventListener("click", () => reviewState && setReviewPly(reviewState.report.total_plies));
    $("btnRevNextBlunder").addEventListener("click", () => jumpNextBlunder());
    $("btnRevCompare").addEventListener("click", () => {
      if (!reviewState || reviewState.ply <= 0) {
        showToast("请先切换到具体某一步棋再进行双线推演");
        return;
      }
      const prevFr = reviewState.report.frames[reviewState.ply - 1];
      const curFr = reviewState.report.frames[reviewState.ply];
      const moveBUci = curFr.best_move_from && curFr.best_move_to ? curFr.best_move_from + curFr.best_move_to : null;
      runDualCompare({
        fen: prevFr.fen,
        move_a_uci: curFr.uci,
        move_b_uci: moveBUci,
        player_color: reviewState.report.player_color,
        min_win_prob: 0.15,
        returnToReview: true,
      });
    });
    $("btnRevSandbox").addEventListener("click", () => {
      if (!reviewState) return;
      const curFr = reviewState.report.frames[reviewState.ply];
      enterSandboxMode(curFr.fen, { returnToReview: true });
    });

    // Free Sandbox buttons
    $("btnSandbox").addEventListener("click", () => {
      const fen = state ? state.fen : "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
      enterSandboxMode(fen, { returnToReview: false });
    });
    $("btnExitSandbox").addEventListener("click", () => exitSandboxMode());
    $("btnSbxFirst").addEventListener("click", () => setSandboxIdx(0));
    $("btnSbxPrev").addEventListener("click", () => sandboxState && setSandboxIdx(sandboxState.idx - 1));
    $("btnSbxNext").addEventListener("click", () => sandboxState && setSandboxIdx(sandboxState.idx + 1));
    $("btnSbxStartPos").addEventListener("click", () =>
      enterSandboxMode("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", {
        returnToReview: sandboxState ? sandboxState.returnToReview : false,
      })
    );
    $("btnSbxFlip").addEventListener("click", () => {
      flipped = !flipped;
      renderBoard();
      renderEvalBar();
    });

    // Dual-Line Compare buttons
    $("btnCompare").addEventListener("click", () => openCompareSetupModal());
    $("btnCancelCompare").addEventListener("click", () => $("compareSetupModal").classList.add("hidden"));
    $("btnRunCompare").addEventListener("click", () => {
      if (!state) return;
      const moveA = $("selCmpMoveA").value;
      const moveB = $("selCmpMoveB").value || null;
      const minWp = Number($("selCmpMinWp").value);
      if (!moveA) return;
      runDualCompare({
        fen: state.fen,
        move_a_uci: moveA,
        move_b_uci: moveB,
        player_color: state.player_color,
        min_win_prob: minWp,
      });
    });
    $("btnLineA").addEventListener("click", () => switchCompareLine("a"));
    $("btnLineB").addEventListener("click", () => switchCompareLine("b"));
    $("btnCmpFirst").addEventListener("click", () => { stopCompareAutoplay(); setComparePly(0); });
    $("btnCmpPrev").addEventListener("click", () => { stopCompareAutoplay(); compareState && setComparePly(compareState.ply - 1); });
    $("btnCmpNext").addEventListener("click", () => { stopCompareAutoplay(); compareState && setComparePly(compareState.ply + 1); });
    $("btnCmpLast").addEventListener("click", () => {
      if (!compareState) return;
      stopCompareAutoplay();
      const l = compareState.activeLine === "a" ? compareState.data.line_a : compareState.data.line_b;
      setComparePly(l.total_plies);
    });
    $("btnCmpPlay").addEventListener("click", () => toggleCompareAutoplay());
    $("btnExitCompare").addEventListener("click", () => exitCompareMode());
    $("reviewChart").addEventListener("click", (e) => {
      if (!reviewState) return;
      const rect = e.currentTarget.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / Math.max(1, rect.width)));
      const ply = Math.round(ratio * reviewState.report.total_plies);
      setReviewPly(ply);
    });

    // Placement Match buttons (Duolingo-style 1-game adaptive Elo calibration)
    $("btnStartPlacement").addEventListener("click", () => startPlacementMatch());
    $("btnProfilePlacement").addEventListener("click", () => startPlacementMatch());
    $("btnExitPlacement").addEventListener("click", () => {
      showToast("已退出实战定级赛");
      startNewGame({ player_color: "white" });
    });
    $("btnPlacementFinishNow").addEventListener("click", () => finishPlacementMatchEarly());
    $("btnApplyPlacementElo").addEventListener("click", async () => {
      if (!latestPlacementReport) return;
      const targetElo = latestPlacementReport.estimated_elo;
      const tier = latestPlacementReport.tier_zh || "";
      await api("/api/profile/elo", { elo: targetElo });
      $("placementModal").classList.add("hidden");
      showToast(`已将初始 Elo 定级为 ${targetElo}（${tier}）！`);
      await startNewGame({ player_color: "white" });
    });
    $("btnClosePlacementModal").addEventListener("click", () => {
      $("placementModal").classList.add("hidden");
    });

    $("btnModalNew").addEventListener("click", () => {
      startNewGame({ player_color: state ? state.player_color : "white" });
    });
    $("btnModalClose").addEventListener("click", () => {
      $("resultModal").classList.add("hidden");
      if (state && !state.puzzle && state.move_log && state.move_log.length > 0) {
        enterReviewMode(state.game_id);
      }
    });

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        $(`tab-${btn.dataset.tab}`).classList.add("active");
        if (btn.dataset.tab === "analytics") refreshAnalytics();
      });
    });

    document.querySelectorAll(".filter-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        activePuzzleCat = chip.dataset.cat;
        document.querySelectorAll(".filter-chip").forEach((c) => c.classList.toggle("active", c === chip));
        renderPuzzles();
      });
    });

    await startNewGame({ player_color: "white" });
  }

  init().catch((err) => {
    console.error(err);
    $("coachBubble").textContent = "连接后端失败：" + err.message + "（请确认本地服务已启动）";
  });
})();
