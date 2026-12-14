// Pro & Duolingo-style SVG chess piece sets (100% local offline assets)
window.CHESS_PIECE_SETS = {
  duo: "🦉 多邻国圆润 (Duo)",
  kosal: "✦ 现代极简 (Kosal)",
  maestro: "♟ 大师立体 (Maestro)",
  staunty: "🪵 3D 木雕 (Staunty)",
  cardinal: "♛ 锦标赛 (Cardinal)",
};

window.CURRENT_PIECE_SET = localStorage.getItem("oscar_piece_set_v2") || "duo";

window.pieceSymbolToCode = function (sym) {
  if (!sym) return null;
  const isWhite = sym === sym.toUpperCase();
  return (isWhite ? "w" : "b") + sym.toUpperCase();
};

window.renderPieceImg = function (sym, cls = "piece-img") {
  const code = window.pieceSymbolToCode(sym);
  if (!code) return "";
  const set = window.CURRENT_PIECE_SET || "duo";
  return `<img class="${cls}" src="/static/pieces/${set}/${code}.svg?v=4" alt="${sym}" draggable="false" />`;
};
