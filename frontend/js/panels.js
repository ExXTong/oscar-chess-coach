// Profile, analytics, move log, puzzles and dock state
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

