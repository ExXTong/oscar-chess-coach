// App shell: game lifecycle, result modal, preferences and init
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
