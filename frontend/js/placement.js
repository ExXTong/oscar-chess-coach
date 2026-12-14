// Placement-match UI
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

