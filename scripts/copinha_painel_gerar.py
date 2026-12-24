"""Junta painel/modelo.html e painel/dados.json em painel/index.html (abre com dois cliques). Uso: python scripts/copinha_painel_gerar.py"""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "painel"
d = (P / "dados.json").read_text(encoding="utf-8").replace("</", "<\\/")
h = (P / "modelo.html").read_text(encoding="utf-8").replace("/*DADOS*/", d, 1)
(P / "index.html").write_text(h, encoding="utf-8", newline="\n")
print("index.html:", len(h.encode()) // 1024, "KB")
