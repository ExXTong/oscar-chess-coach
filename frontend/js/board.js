// Board rendering, moves, coach/eval panels and player bars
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
        fr.mate_loss || fr.cp_loss >= 10000
          ? " (必杀局面)"
          : typeof fr.cp_loss === "number" && fr.cp_loss > 0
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
