"""Painel de observação da Copinha 2027: uma página HTML que abre com dois cliques (sem instalar nada, sem internet).

Lê a pré-lista do Passo 04 (relatorios/copinha_pre_lista_2027.csv) e o histórico de cada Copinha
(dados/tratados/copinha_ampliada_participacoes.parquet) e grava relatorios/painel_observacao_copinha_2027.html.
O arquivo tem NOMES de garotos (muitos menores de idade): fica só no computador / envio particular, fora do GitHub.

Uso:  python -X utf8 scripts\\painel_observacao.py
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parents[1]
R = PASTA / "relatorios"
T = PASTA / "dados" / "tratados"
SAIDA = R / "painel_observacao_copinha_2027.html"

FASE = {0: "1ª fase", 1: "2ª fase", 2: "3ª fase", 3: "Oitavas", 4: "Quartas", 5: "Semifinal", 6: "Final"}
FAIXAS = [(20, "Observar já"), (10, "Fila"), (0, "Só se pedirem")]


def faixa(chance: float) -> str:
    return next(n for corte, n in FAIXAS if chance >= corte)


def montar() -> list[dict]:
    lista = pd.read_csv(R / "copinha_pre_lista_2027.csv", sep=";", decimal=",", encoding="utf-8-sig")
    jog = pd.read_parquet(T / "copinha_ampliada_jogadores.parquet",
                          columns=["link", "nome_completo", "pe", "nacionalidade", "nascimento", "estreou_elite", "jogos_profissionais_depois"])
    part = pd.read_parquet(T / "copinha_ampliada_participacoes.parquet")
    lista = lista.rename(columns={"chance_3t_%": "chance"})
    lista["link"] = lista.ogol.str.replace("https://www.ogol.com.br", "", regex=False)
    lista = lista.merge(jog, on="link", how="left")
    part = part[part.link.isin(lista.link)].sort_values("ano")
    hist = {k: [{"ano": int(r.ano), "time": r.time, "jogos": int(r.jogou), "rel": int(r.relacionado), "tit": int(r.titular),
                 "min": int(r.minutos), "gols": int(r.gols), "ast": int(r.assistencias), "fase": FASE.get(int(r.fase_maxima), "?"),
                 "pmin": round(100 * float(r.pct_minutos_time))} for r in g.itertuples()]
            for k, g in part.groupby("link")}
    out = []
    for r in lista.itertuples():
        chance = float(r.chance)
        out.append({
            "c": r.codigo, "n": r.nome, "nc": r.nome_completo if isinstance(r.nome_completo, str) else "",
            "nasc": int(r.nascimento_ano), "dn": str(r.nascimento)[:10] if isinstance(r.nascimento, str) else "",
            "setor": r.setor, "pos": r.posicao if isinstance(r.posicao, str) else "", "pe": r.pe if isinstance(r.pe, str) else "",
            "nac": r.nacionalidade if isinstance(r.nacionalidade, str) else "",
            "time": r.time_copinha, "atual": r.clube_recente if isinstance(r.clube_recente, str) else "",
            "ult": int(r.ultima_copinha), "ed": int(r.edicoes), "serieA": bool(r.time_da_serie_a),
            "prof": int(r.jogos_prof_antes), "profDepois": int(r.jogos_profissionais_depois or 0),
            "chance": round(chance, 1), "faixa": faixa(chance), "pq": r.por_que if isinstance(r.por_que, str) else "",
            "ogol": r.ogol, "h": hist.get(r.link, []),
        })
    return out


HTML = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel de observação: Copinha 2027</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--txt:#1f2328;--sub:#5f6368;--borda:#e3e5e8;--azul:#1a73e8;
 --verde:#1e8e3e;--verde-f:#e6f4ea;--amar:#b06000;--amar-f:#fef3e0;--cinza:#5f6368;--cinza-f:#f1f3f4}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt)}
header{background:#0b3d91;color:#fff;padding:18px 24px}header h1{margin:0;font-size:20px}header p{margin:4px 0 0;opacity:.85;font-size:13px}
main{max-width:1280px;margin:0 auto;padding:16px 24px 60px}
.legenda{display:flex;gap:10px;flex-wrap:wrap;margin:4px 0 14px;font-size:13px;color:var(--sub)}
.chip{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;font-weight:600;font-size:12px}
.f-Observar{background:var(--verde-f);color:var(--verde)}.f-Fila{background:var(--amar-f);color:var(--amar)}.f-Só{background:var(--cinza-f);color:var(--cinza)}
.filtros{display:grid;grid-template-columns:2fr repeat(5,1fr);gap:10px;background:var(--card);border:1px solid var(--borda);border-radius:14px;padding:14px}
.filtros label{display:flex;flex-direction:column;font-size:12px;color:var(--sub);gap:4px}
.filtros input,.filtros select{font:inherit;padding:7px 9px;border:1px solid var(--borda);border-radius:8px;background:#fff;color:var(--txt)}
.linha2{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin:10px 2px;font-size:13px;color:var(--sub)}
.linha2 b{color:var(--txt)}button{font:inherit;cursor:pointer;border:1px solid var(--borda);background:#fff;border-radius:8px;padding:6px 12px}
button.prim{background:var(--azul);color:#fff;border-color:var(--azul)}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(285px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--borda);border-radius:14px;padding:12px 14px;cursor:pointer;position:relative;transition:box-shadow .15s}
.card:hover{box-shadow:0 2px 10px rgba(0,0,0,.08)}
.card .topo{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.card h3{margin:0;font-size:15px}.card .meta{color:var(--sub);font-size:12px;margin-top:2px}
.chance{font-size:22px;font-weight:700;text-align:right;line-height:1}.chance small{display:block;font-size:11px;font-weight:400;color:var(--sub)}
.barra{height:6px;border-radius:3px;background:var(--cinza-f);margin:10px 0 8px;overflow:hidden}.barra i{display:block;height:100%;border-radius:3px}
.nums{display:flex;gap:12px;font-size:12px;color:var(--sub)}.nums b{color:var(--txt)}
.pq{font-size:12px;color:var(--sub);margin-top:6px}
.estrela{position:absolute;right:10px;bottom:8px;border:none;background:none;font-size:18px;color:#c4c7cc;padding:2px}.estrela.on{color:#f9ab00}
.mais{display:block;margin:16px auto}
.fundo{position:fixed;inset:0;background:rgba(0,0,0,.35);display:none;align-items:flex-start;justify-content:center;padding:40px 16px;overflow:auto}
.fundo.aberto{display:flex}.ficha{background:#fff;border-radius:16px;max-width:820px;width:100%;padding:20px 24px}
.ficha h2{margin:0}.ficha table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
.ficha th,.ficha td{text-align:right;padding:6px 8px;border-bottom:1px solid var(--borda)}.ficha th:first-child,.ficha td:first-child,.ficha th:nth-child(2),.ficha td:nth-child(2){text-align:left}
.ficha th{color:var(--sub);font-weight:600;font-size:12px}
.kv{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}.kv div{background:var(--bg);border-radius:10px;padding:8px 10px;font-size:12px;color:var(--sub)}.kv b{display:block;color:var(--txt);font-size:14px}
.aviso{font-size:12px;color:var(--sub);margin-top:14px}
a{color:var(--azul)}
@media (max-width:900px){.filtros{grid-template-columns:1fr 1fr}.kv{grid-template-columns:1fr 1fr}}
</style></head><body>
<header><h1>Painel de observação: Copinha 2027</h1>
<p>__TOTAL__ garotos que ainda têm idade (nascidos a partir de 2006) e jogaram a Copinha de 2024, 2025 ou 2026. Gerado em __DATA__. Arquivo local: contém nomes, não publicar.</p></header>
<main>
<div class="legenda">
 <span><b>Chance</b> = probabilidade, segundo o modelo, de ter uma temporada com 15+ jogos na Série A ou numa liga forte da Europa em até 3 temporadas.</span>
</div>
<div class="legenda">
 <span class="chip f-Observar">Observar já · 20% ou mais</span><span>no teste, ~1 em cada 4 desse grupo chegou longe</span>
 <span class="chip f-Fila">Fila · 10% a 20%</span>
 <span class="chip f-Só">Só se pedirem · abaixo de 10%</span>
 <span>A média de todos é 4%. É um filtro para olhar primeiro, não um veredito.</span>
</div>
<div class="filtros">
 <label>Buscar nome ou clube<input id="busca" placeholder="ex.: Cruzeiro, Kauã, lateral..."></label>
 <label>Setor<select id="setor"></select></label>
 <label>Posição<select id="pos"></select></label>
 <label>Nascidos a partir de<select id="nasc"></select></label>
 <label>Faixa<select id="faixa"><option value="">Todas</option><option>Observar já</option><option>Fila</option><option>Só se pedirem</option></select></label>
 <label>Ordenar por<select id="ordem"><option value="chance">Maior chance</option><option value="novo">Mais novo</option><option value="gols">Mais gols na Copinha</option><option value="nome">Nome</option></select></label>
</div>
<div class="linha2">
 <label><input type="checkbox" id="foraA"> só clubes fora da Série A (garimpo)</label>
 <label><input type="checkbox" id="soEstrela"> só a minha lista ★</label>
 <span id="conta"></span>
 <button id="exportar" class="prim">Baixar minha lista ★ (CSV)</button>
 <button id="limpar">Limpar filtros</button>
</div>
<div class="grade" id="grade"></div>
<button class="mais" id="mais">Mostrar mais</button>
<p class="aviso">Fontes: ogol (escalações e carreiras), modelo do Passo 04 do projeto Base_Copinha (treino nas Copinhas de 2017 a 2020, teste em 2022 e 2023: AUC 0,82).
A Copinha não mostra o futebol jogado (passes, duelos): o modelo vê idade, clube, minutos, fase e gols. O olho do scout decide.
A lista ★ fica guardada neste navegador.</p>
</main>
<div class="fundo" id="fundo"><div class="ficha" id="ficha"></div></div>
<script>
const D = __DADOS__;
const COR = {"Observar já":"var(--verde)","Fila":"var(--amar)","Só se pedirem":"#9aa0a6"};
const CLS = f => "f-" + f.split(" ")[0];
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const semAc = s => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
let estrelas = new Set(JSON.parse(localStorage.getItem("copinha2027_estrelas") || "[]"));
let limite = 60;
function opcoes(sel, valores, todos){ sel.innerHTML = `<option value="">${todos}</option>` + valores.map(v => `<option>${esc(v)}</option>`).join(""); }
const SETORES = ["Goleiro","Zagueiro","Lateral","Meio","Ataque"];
opcoes($("setor"), SETORES, "Todos");
function posicoes(){ const s = $("setor").value; const v = [...new Set(D.filter(d => !s || d.setor === s).map(d => d.pos).filter(Boolean))].sort(); const atual = $("pos").value; opcoes($("pos"), v, "Todas"); if (v.includes(atual)) $("pos").value = atual; }
posicoes();
opcoes($("nasc"), [...new Set(D.map(d => d.nasc))].sort(), "Todos");
function filtrar(){
  const q = semAc($("busca").value.trim()), s = $("setor").value, p = $("pos").value, n = +$("nasc").value || 0, f = $("faixa").value;
  let r = D.filter(d => (!s || d.setor === s) && (!p || d.pos === p) && d.nasc >= n && (!f || d.faixa === f)
    && (!$("foraA").checked || !d.serieA) && (!$("soEstrela").checked || estrelas.has(d.c))
    && (!q || semAc(d.n + " " + d.nc + " " + d.time + " " + d.atual + " " + d.pos + " " + d.c).includes(q)));
  const o = $("ordem").value;
  const gols = d => d.h.reduce((a, x) => a + x.gols, 0);
  r.sort(o === "novo" ? (a, b) => b.nasc - a.nasc || b.chance - a.chance : o === "gols" ? (a, b) => gols(b) - gols(a) || b.chance - a.chance
       : o === "nome" ? (a, b) => a.n.localeCompare(b.n) : (a, b) => b.chance - a.chance);
  return r;
}
function cartao(d){
  const g = d.h.reduce((a, x) => a + x.gols, 0), as = d.h.reduce((a, x) => a + x.ast, 0), j = d.h.reduce((a, x) => a + x.jogos, 0);
  const pct = Math.min(100, d.chance / 0.5);
  return `<div class="card" data-c="${d.c}">
   <div class="topo"><div><h3>${esc(d.n)}</h3><div class="meta">${esc(d.pos || d.setor)} · ${d.nasc} · ${esc(d.time)}${d.atual && d.atual !== d.time ? " → " + esc(d.atual) : ""}</div></div>
   <div class="chance" style="color:${COR[d.faixa]}">${d.chance.toFixed(0)}%<small>${d.faixa}</small></div></div>
   <div class="barra" title="chance de ${d.chance}% (barra cheia = 50%)"><i style="width:${pct}%;background:${COR[d.faixa]}"></i></div>
   <div class="nums"><span><b>${d.ed}</b> Copinha${d.ed > 1 ? "s" : ""}</span><span><b>${j}</b> jogos</span><span><b>${g}</b> gols</span><span><b>${as}</b> assist.</span>${d.prof ? `<span><b>${d.prof}</b> no prof.</span>` : ""}</div>
   <div class="pq">Por quê: ${esc(d.pq || "—")}</div>
   <button class="estrela ${estrelas.has(d.c) ? "on" : ""}" data-e="${d.c}" title="pôr ou tirar da minha lista">★</button></div>`;
}
function desenhar(){
  const r = filtrar();
  $("conta").innerHTML = `<b>${r.length.toLocaleString("pt-BR")}</b> garotos · <b>${r.filter(d => d.faixa === "Observar já").length}</b> em "Observar já" · minha lista ★: <b>${estrelas.size}</b>`;
  $("grade").innerHTML = r.slice(0, limite).map(cartao).join("") || "<p>Nenhum garoto com esses filtros.</p>";
  $("mais").style.display = r.length > limite ? "block" : "none";
}
function ficha(c){
  const d = D.find(x => x.c === c);
  const linhas = d.h.map(x => `<tr><td>${x.ano}</td><td>${esc(x.time)}</td><td>${x.fase}</td><td>${x.jogos} de ${x.rel}</td><td>${x.tit}</td><td>${x.min}</td><td>${x.pmin}%</td><td>${x.gols}</td><td>${x.ast}</td></tr>`).join("");
  $("ficha").innerHTML = `<div style="display:flex;justify-content:space-between;gap:12px"><div><h2>${esc(d.n)}</h2>
   <div class="meta" style="color:var(--sub)">${esc(d.nc)} · código ${d.c}</div></div>
   <div class="chance" style="color:${COR[d.faixa]}">${d.chance.toFixed(1)}%<small><span class="chip ${CLS(d.faixa)}">${d.faixa}</span></small></div></div>
   <div class="kv"><div>Posição<b>${esc(d.pos || d.setor)}</b></div><div>Nascimento<b>${esc(d.dn || d.nasc)}</b></div><div>Pé<b>${esc(d.pe || "—")}</b></div>
   <div>Clube na última Copinha<b>${esc(d.time)} (${d.ult})</b></div><div>Clube hoje (ogol)<b>${esc(d.atual || "—")}</b></div>
   <div>Jogos profissionais<b>${d.prof} antes da última Copinha · ${d.profDepois} depois</b></div></div>
   <p style="margin:12px 0 0"><b>Por que a nota:</b> ${esc(d.pq || "—")}</p>
   <table><thead><tr><th>Copinha</th><th>Time</th><th>Time chegou até</th><th>Jogou</th><th>Titular</th><th>Minutos</th><th>% dos minutos do time</th><th>Gols</th><th>Assist.</th></tr></thead><tbody>${linhas}</tbody></table>
   <p class="aviso">"Jogou x de y" = entrou em campo em x dos y jogos em que foi relacionado. "% dos minutos do time" = quanto do tempo de jogo do time ele esteve em campo.</p>
   <div style="display:flex;gap:10px;margin-top:12px"><a href="${esc(d.ogol)}" target="_blank" rel="noopener"><button class="prim">Abrir no ogol</button></a>
   <button data-e="${d.c}" class="estrela-ficha">${estrelas.has(d.c) ? "★ Tirar da minha lista" : "☆ Pôr na minha lista"}</button>
   <button id="fechar">Fechar</button></div>`;
  $("fundo").classList.add("aberto");
}
function alternar(c){ estrelas.has(c) ? estrelas.delete(c) : estrelas.add(c); localStorage.setItem("copinha2027_estrelas", JSON.stringify([...estrelas])); }
document.addEventListener("click", e => {
  const est = e.target.closest("[data-e]");
  if (est){ e.stopPropagation(); alternar(est.dataset.e); desenhar(); if ($("fundo").classList.contains("aberto")) ficha(est.dataset.e); return; }
  if (e.target.id === "fechar" || e.target.id === "fundo"){ $("fundo").classList.remove("aberto"); return; }
  const card = e.target.closest(".card"); if (card) ficha(card.dataset.c);
});
document.addEventListener("keydown", e => { if (e.key === "Escape") $("fundo").classList.remove("aberto"); });
["busca","setor","pos","nasc","faixa","ordem","foraA","soEstrela"].forEach(id => $(id).addEventListener("input", () => { if (id === "setor") posicoes(); limite = 60; desenhar(); }));
$("mais").onclick = () => { limite += 60; desenhar(); };
$("limpar").onclick = () => { ["busca","setor","pos","nasc","faixa"].forEach(id => $(id).value = ""); $("ordem").value = "chance"; $("foraA").checked = $("soEstrela").checked = false; posicoes(); limite = 60; desenhar(); };
$("exportar").onclick = () => {
  const r = D.filter(d => estrelas.has(d.c)).sort((a, b) => b.chance - a.chance);
  if (!r.length){ alert("Sua lista ★ está vazia: clique na estrela dos cartões."); return; }
  const cab = ["codigo","nome","posicao","nascimento","clube_copinha","clube_hoje","chance_%","faixa","por_que","ogol"];
  const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const csv = "\ufeff" + [cab.join(";")].concat(r.map(d => [d.c, d.n, d.pos, d.dn || d.nasc, d.time, d.atual, String(d.chance).replace(".", ","), d.faixa, d.pq, d.ogol].map(q).join(";"))).join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], {type: "text/csv"})); a.download = "minha_lista_copinha_2027.csv"; a.click();
};
desenhar();
</script></body></html>
"""


def main() -> None:
    dados = montar()
    html = (HTML.replace("__DADOS__", json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
                .replace("__TOTAL__", f"{len(dados):,}".replace(",", "."))
                .replace("__DATA__", date.today().strftime("%d/%m/%Y")))
    SAIDA.write_text(html, encoding="utf-8")
    print(f"{SAIDA} | {len(dados)} garotos | {SAIDA.stat().st_size / 1e6:.1f} MB | "
          f"observar já: {sum(d['faixa'] == 'Observar já' for d in dados)} | fila: {sum(d['faixa'] == 'Fila' for d in dados)}")


if __name__ == "__main__":
    main()
