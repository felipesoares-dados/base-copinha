"""Números do painel público da Copinha: SÓ totais, nenhum nome de garoto. Saída: painel/dados.json
Uso: python -X utf8 scripts/copinha_painel_dados.py   (depois: python -X utf8 scripts/copinha_painel_gerar.py)

chance : quem chegou longe (chegou_longe_3t), garotos com a última Copinha de 2017 a 2023
clubes : campanha de cada clube de 2017 a 2026 (pelos títulos dos jogos) e quantos garotos dele chegaram longe
selecao: seleção de base x onde está hoje (só quem passou pela base do Cruzeiro, Passo 03)
base   : degraus dos garotos da base do Cruzeiro (Passo 02)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copinha_tabela_ampliada import COP, FASES, PASTA, T, TITULO, fases_por_time  # noqa: E402

ALVO = "chegou_longe_3t"
MESMO = {"Atlético Paranaense": "Athletico Paranaense", "Bragantino": "Red Bull Bragantino"}      # mudaram de nome
PENALTIS = re.compile(r" \d+-\d+\((\d+)-(\d+)\)")
CSV = dict(sep=";", decimal=",", encoding="utf-8-sig")


def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def faixa(s, cortes, nomes):
    return pd.cut(s, cortes, labels=nomes, right=False)


def chance():
    d = pd.read_parquet(T / "copinha_ampliada_jogadores.parquet")
    # fase pelos TÍTULOS dos jogos: na tabela, 19 campanhas de 2017-2018 ficam uma fase ou mais abaixo, porque falta a escalação de um jogo no ogol
    q = pd.read_parquet(T / "copinha_ampliada_participacoes.parquet").join(fases_por_time().rename("fase_titulo"), on=["time", "ano"])
    d["fase_maxima"] = d.link.map(q.groupby("link").fase_titulo.max()).astype(int)
    d = d[d.tem_perfil & d.ultima_copinha.between(2017, 2023)].copy()
    d[ALVO] = d[ALVO].astype(int)
    inf = float("inf")
    d["fase"] = d.fase_maxima.map({0: "Primeira fase", 1: "Segunda fase", 2: "Terceira fase", 3: "Oitavas de final", 4: "Quartas de final", 5: "Semifinal", 6: "Final"})
    d["clube"] = d.time_da_serie_a.map({True: "Da Série A", False: "De fora da Série A"})
    d["min"] = faixa(d.minutos, [0, 1, 90, 270, 450, inf], ["Não entrou em campo", "Menos de 1 jogo inteiro", "De 1 a 3 jogos inteiros", "De 3 a 5 jogos inteiros", "5 jogos inteiros ou mais"])
    d["gol"] = faixa(d.gols, [0, 1, 2, 3, inf], ["Nenhum", "1 gol", "2 gols", "3 gols ou mais"])
    d["ida"] = faixa(d.idade_na_copinha, [0, 17, 18, 19, 20, inf], ["Até 16 anos", "17 anos", "18 anos", "19 anos", "20 anos ou mais"])
    d["edi"] = faixa(d.edicoes, [1, 2, 3, inf], ["1 Copinha", "2 Copinhas", "3 ou mais"])
    d["pos"] = d.setor.map({"Goleiro": "Goleiro", "Zagueiro": "Zagueiro", "Lateral": "Lateral", "Meio": "Meio-campo", "Ataque": "Ataque"})
    d["nas"] = d.trimestre_nascimento.map({1: "Janeiro a março", 2: "Abril a junho", 3: "Julho a setembro", 4: "Outubro a dezembro"})
    d["pro"] = faixa(d.jogos_prof_antes, [0, 1, 6, inf], ["Nenhum jogo", "De 1 a 5 jogos", "6 jogos ou mais"])
    ordem = {"fase": ["Primeira fase", "Segunda fase", "Terceira fase", "Oitavas de final", "Quartas de final", "Semifinal", "Final"], "clube": ["Da Série A", "De fora da Série A"],
             "pos": ["Goleiro", "Zagueiro", "Lateral", "Meio-campo", "Ataque"], "nas": ["Janeiro a março", "Abril a junho", "Julho a setembro", "Outubro a dezembro"]}
    fatores = {}
    for c in ["fase", "clube", "min", "gol", "ida", "pos", "edi", "pro", "nas"]:
        x = d[d.pos != "Goleiro"] if c == "gol" else d
        g = x.groupby(c, observed=False)[ALVO].agg(["size", "sum"])
        fatores[c] = [[str(k), int(g.loc[k, "size"]), int(g.loc[k, "sum"])] for k in ordem.get(c, list(g.index))]
    # combinações para "monte um perfil": só contagens
    d["f4"] = d.fase_maxima.map({0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3})
    d["m3"] = np.select([d.minutos < 90, d.minutos < 270], [0, 1], 2)
    d["i3"] = np.select([d.idade_na_copinha < 18, d.idade_na_copinha < 19, d.idade_na_copinha < 20], [0, 1, 2], 3)
    d["p5"] = d.pos.map({p: i for i, p in enumerate(ordem["pos"])}).fillna(-1).astype(int)
    d["s"] = d.time_da_serie_a.astype(int)
    d.loc[d.idade_na_copinha.isna(), "i3"] = -1
    cubo = d.groupby(["s", "f4", "m3", "i3", "p5"])[ALVO].agg(["size", "sum"]).reset_index().astype(int).values.tolist()
    return {"n": len(d), "k": int(d[ALVO].sum()), "fatores": fatores, "cubo": cubo}, d


def jogos():
    lista = pd.read_csv(COP / "lista_jogos.csv").drop_duplicates("jogo").set_index("jogo")
    linhas = {}
    for l in open(COP / "escalacoes_cache.jsonl", encoding="utf-8"):
        r = json.loads(l)
        m = TITULO.search(r.get("titulo", ""))
        if not m or r["jogo"] not in lista.index:
            continue
        i = lista.loc[r["jogo"]]
        a, b = (MESMO.get(m[x].strip(), m[x].strip()) for x in ("casa", "fora"))
        ga, gb = int(m["gc"]), int(m["gf"])
        p = PENALTIS.search(r["titulo"])
        pa, pb = (int(p[1]), int(p[2])) if p else (0, 0)
        linhas[r["jogo"]] = (int(i.ano), FASES[i.fase], a, b, ga, gb, pa, pb)
    x = pd.DataFrame(linhas.values(), columns="ano fase a b ga gb pa pb".split())
    return x[x.ano >= 2017]


def clubes(d):
    g = jogos()
    lado = pd.concat([g.rename(columns={"a": "t", "ga": "gp", "gb": "gc", "pa": "pp", "pb": "pc"}).drop(columns="b"),
                      g.rename(columns={"b": "t", "gb": "gp", "ga": "gc", "pb": "pp", "pa": "pc"}).drop(columns="a")])
    lado["v"] = lado.gp > lado.gc
    lado["campeao"] = (lado.fase == 6) & (lado.v | ((lado.gp == lado.gc) & (lado.pp > lado.pc)))
    d = d.assign(t=d.time_copinha.replace(MESMO))
    j = d.groupby("t")[ALVO].agg(["size", "sum"])
    out = []
    for t, x in lado.groupby("t"):
        c = x.groupby("ano").agg(f=("fase", "max"), c=("campeao", "max"))
        n, k = (int(j.loc[t, "size"]), int(j.loc[t, "sum"])) if t in j.index else (0, 0)
        out.append({"n": t, "s": slug(t), "c": {int(a): int(7 if r.c else r.f) for a, r in c.iterrows()},
                    "j": len(x), "v": int(x.v.sum()), "e": int((x.gp == x.gc).sum()), "gp": int(x.gp.sum()), "gc": int(x.gc.sum()), "g": n, "l": k})
    sobra = set(j.index) - {o["n"] for o in out}
    assert not sobra, sobra
    assert len({o["s"] for o in out}) == len(out), "endereço repetido"
    print("clubes", len(out), "| garotos", sum(o["g"] for o in out), "| longe", sum(o["l"] for o in out), "| jogos", len(g))
    print("campeões", {a: o["n"] for o in out for a, f in o["c"].items() if f == 7})
    return sorted(out, key=lambda o: o["s"])


def selecao():
    t = pd.read_csv(PASTA / "relatorios/base_historica_hoje.csv", **CSV)
    longe = t["Mercado (provisório)"].isin(["Série A 2026", "Europa: mercado forte"]) & (t["Jogos na temporada mais recente"].fillna(0) >= 5)
    foi = t["Jogos em seleção de base"].fillna(0) > 0
    antes = t["Último ano na base"] <= 2023
    return {k: {q: [int((m & s).sum()), int((m & s & longe).sum())] for q, s in (("sim", foi), ("nao", ~foi))} for k, m in (("saiu", antes), ("ainda", ~antes))}


def base():
    b = pd.read_csv(PASTA / "relatorios/base_metricas.csv", **CSV)
    ordem = ["Só base", "Relacionado no profissional", "Estreou no profissional", "Chegou a 500 minutos", "Virou titular"]
    grupos = {"sub17": (b.Grupo == "A") & (b.Categoria == "S17"), "sub20": (b.Grupo == "A") & (b.Categoria == "S20"), "casa": b.Grupo == "B"}
    return {k: {"n": int(m.sum()), "d": [int((b[m]["Degrau (nome)"] == o).sum()) for o in ordem], "meses": round(float(b[m]["Meses de exposição"].median()))} for k, m in grupos.items()}


if __name__ == "__main__":
    c, d = chance()
    dados = {"chance": c, "clubes": clubes(d), "selecao": selecao(), "base": base()}
    (PASTA / "painel").mkdir(exist_ok=True)
    (PASTA / "painel/dados.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({k: v for k, v in c.items() if k != "cubo"}, ensure_ascii=False), len(c["cubo"]), "combinações")
    print(dados["selecao"], dados["base"])
