// Review, Stockfish line comparison and sandbox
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

