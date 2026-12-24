"""Copinha ampliada: todas as fases (inclusive a 1ª), 2015-2026, com gols, assistências e placar no momento do gol.

Entradas: dados/brutos/copinha/escalacoes_cache.jsonl, lista_jogos.csv e perfis_cache.jsonl (ogol_copinha.py);
          Série A por ano (Futebol_Preditivo).
Saídas (parquet zstd 19, em dados/tratados/):
  copinha_ampliada_jogos.parquet          uma linha por jogador e jogo
  copinha_ampliada_participacoes.parquet  uma linha por jogador e edição
  copinha_ampliada_jogadores.parquet      uma linha por jogador (sinais até a ÚLTIMA Copinha dele + desfecho)

Regras contra vazamento (só entra o que se sabia na época da Copinha):
  - jogos profissionais "antes": só temporadas que TERMINARAM antes do ano da Copinha (2020/21 conta só para 2022+);
  - histórico do clube na Copinha: só edições anteriores;
  - altura fica fora (vem do perfil de hoje: ver Passo 01). A posição também é a de hoje: fica, com aviso.
Desfecho = critério do Felipe (17/12/2026): alguma temporada a partir do ano da última Copinha com 15+ jogos num clube da
Série A daquele ano ou de país forte da Europa. Time B ([B]) e base ([S20] etc.) NÃO contam (corrigido 20/12/2026:
na versão anterior "Palmeiras [B]" virava "Palmeiras" e contava como Série A).

Rodar (pode rodar com a coleta pela metade; quem ainda não tem perfil fica com tem_perfil = False):
  python -X utf8 scripts/copinha_tabela_ampliada.py
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from classificar_base_historico import FORTES, PAISES  # noqa: E402
from copinha_onde_esta import (COP, JOGOS_TITULAR, OGOL_PARA_A, PASTA, inteiro, ler_escalacao,  # noqa: E402
                               nome_clube, serie_a_por_ano, setor)

T = PASTA / "dados" / "tratados"
FASES = {"1ª Fase": 0, "2ª Fase": 1, "3ª Fase": 2, "Oitavas de final": 3, "Quartas de Final": 4, "Semifinais": 5, "Final": 6}
JOGOS_ESPERADOS = {0: 192, 1: 32, 2: 16, 3: 8, 4: 4, 5: 2, 6: 1}          # 128 times em 32 grupos de 4
TITULO = re.compile(r"^(?P<casa>.+?) (?P<gc>\d+)-(?P<gf>\d+)(?:\(\d+-\d+\)\S*)? (?P<fora>.+?) \((?P<data>\d\d-\d\d-\d{4})\) ::")
BASE = re.compile(r"\[S\d+\]|Sub-?\d+|U\d\d")                                # times de base na carreira
TIME_B = re.compile(r"\[B\]")


def ler_jogos():
    """Uma linha por jogador e jogo, com minutos, gols, assistências e o placar antes de cada gol."""
    lista = pd.read_csv(COP / "lista_jogos.csv").drop_duplicates("jogo").set_index("jogo")
    linhas = []
    for l in open(COP / "escalacoes_cache.jsonl", encoding="utf-8"):
        r = json.loads(l)
        m = TITULO.search(r.get("titulo", ""))
        if not r.get("jogadores") or not m or r["jogo"] not in lista.index:
            continue
        info = lista.loc[r["jogo"]]
        times = {"casa": m["casa"].strip(), "fora": m["fora"].strip()}
        placar = {"casa": int(m["gc"]), "fora": int(m["gf"])}
        lidos = [(j, ler_escalacao(j["texto"], j["nome"])) for j in r["jogadores"]]
        # linha do tempo dos gols: (minuto, lado que marcou, link de quem marcou ou None se gol contra)
        linha_gols = []
        for j, e in lidos:
            outro = "fora" if j["lado"] == "casa" else "casa"
            linha_gols += [(mi, j["lado"], j["link"]) for mi in e["gols"]]
            linha_gols += [(mi, outro, None) for mi in e["gols_contra"]]
        linha_gols.sort(key=lambda x: x[0])
        estado = {}                                                       # link -> contagem de gols por placar antes do gol
        p = {"casa": 0, "fora": 0}
        for mi, lado, link in linha_gols:
            outro = "fora" if lado == "casa" else "casa"
            dif = p[lado] - p[outro]
            if link:
                k = "perdendo" if dif < 0 else "empatando" if dif == 0 else "ganhando"
                estado.setdefault(link, {"perdendo": 0, "empatando": 0, "ganhando": 0})[k] += 1
            p[lado] += 1
        bate = (p["casa"], p["fora"]) == (placar["casa"], placar["fora"])
        for j, e in lidos:
            lado, outro = j["lado"], "fora" if j["lado"] == "casa" else "casa"
            titular = j["bloco"] == 0
            inicio = 0 if titular else e["entrou"]
            minutos = 0 if inicio is None else max(0, min(e["saiu"] if e["saiu"] is not None else 90, 90) - min(inicio, 90))
            st = estado.get(j["link"], {"perdendo": 0, "empatando": 0, "ganhando": 0})
            linhas.append({
                "jogo": r["jogo"], "ano": int(info.ano), "fase": info.fase, "fase_n": FASES.get(info.fase, np.nan),
                "data": pd.to_datetime(m["data"], format="%d-%m-%Y"),
                "link": j["link"], "nome": j["nome"], "time": times[lado], "adversario": times[outro], "lado": lado,
                "titular": titular, "jogou": titular or inicio is not None, "minutos": minutos,
                "gols": len(e["gols"]), "penaltis": len(e["penaltis"]), "gols_contra": len(e["gols_contra"]),
                "assistencias": len(e["assistencias"]), "cartoes": len(e["cartoes"]),
                "gols_perdendo": st["perdendo"], "gols_empatando": st["empatando"], "gols_ganhando": st["ganhando"],
                "gols_time": placar[lado], "gols_sofridos": placar[outro],
                "resultado": "V" if placar[lado] > placar[outro] else "E" if placar[lado] == placar[outro] else "D",
                "placar_confere": bate, "jogadores_na_escalacao": len(r["jogadores"]),
            })
    return pd.DataFrame(linhas)


def fases_por_time():
    """Fase máxima de cada time em cada edição, pelos TÍTULOS de todos os jogos (inclusive os sem escalação no ogol)."""
    lista = pd.read_csv(COP / "lista_jogos.csv").drop_duplicates("jogo").set_index("jogo")
    linhas = []
    for l in open(COP / "escalacoes_cache.jsonl", encoding="utf-8"):
        r = json.loads(l)
        m = TITULO.search(r.get("titulo", ""))
        if m and r["jogo"] in lista.index:
            info = lista.loc[r["jogo"]]
            for t in (m["casa"].strip(), m["fora"].strip()):
                linhas.append({"time": t, "ano": int(info.ano), "fase_n": FASES.get(info.fase, np.nan)})
    return pd.DataFrame(linhas).groupby(["time", "ano"]).fase_n.max()


def historico_clube(janela=2):
    """Força recente do clube na Copinha, só com edições ANTERIORES (o que se sabia na época).
    hist_clube = média, nas `janela` edições anteriores, de (fase atingida + 1), com 0 quando o clube não jogou.
    Escala: 0 = não jogou nenhuma; 1 = caiu na 1ª fase; 7 = foi à final. NaN = sem edições anteriores suficientes (2015-2016).
    20/12/2026: antes era a média de TODAS as edições anteriores com escalação, vazia em 30% (quase toda 2017)."""
    fase = fases_por_time()
    edicoes = sorted(fase.index.get_level_values("ano").unique())
    out = []
    for i, a in enumerate(edicoes):
        if i < janela:
            continue
        ant = edicoes[i - janela:i]
        times = fase.index.get_level_values("time").unique()
        tab = pd.DataFrame({e: (fase.xs(e, level="ano") + 1).reindex(times).fillna(0) for e in ant})
        out.append(pd.DataFrame({"hist_clube": tab.mean(axis=1).round(2), "hist_edicoes_clube": (tab > 0).sum(axis=1),
                                 "ano": a}, index=times))
    return pd.concat(out).rename_axis("time").reset_index().set_index(["time", "ano"])


def setor_fino(pos):
    """setor() do script antigo + 'Defensor' e 'Centroavante', que ficavam em 'Sem posição' (20/12/2026)."""
    p = str(pos).lower()
    if "defensor" in p:
        return "Zagueiro"
    if "centroavante" in p:
        return "Ataque"
    return setor(p)


def participacoes(j, serie_a):
    """Uma linha por jogador e edição."""
    jogos_time = j.groupby(["time", "ano"]).jogo.nunique().rename("jogos_do_time")
    # fase pelos TÍTULOS (23/12/2026): antes vinha só dos jogos com escalação, e 19 campanhas de 2017-2018 ficavam uma fase ou mais abaixo
    fase_time = fases_por_time().astype(int).rename("fase_maxima")
    k = j.assign(mata=j.fase_n >= 1)
    g = k.groupby(["link", "ano"])
    p = pd.DataFrame({
        "nome": g.nome.first(),
        "time": g.time.agg(lambda x: x.value_counts().index[0]),
        "relacionado": g.jogo.nunique(), "jogou": g.jogou.sum(), "titular": g.titular.sum(), "minutos": g.minutos.sum(),
        "gols": g.gols.sum(), "assistencias": g.assistencias.sum(), "penaltis": g.penaltis.sum(),
        "cartoes": g.cartoes.sum(), "gols_perdendo": g.gols_perdendo.sum(), "gols_empatando": g.gols_empatando.sum(),
        "gols_mata_mata": k[k.mata].groupby(["link", "ano"]).gols.sum(),
        "minutos_mata_mata": k[k.mata].groupby(["link", "ano"]).minutos.sum(),
        "inicio_copinha": g.data.min(),
    }).fillna({"gols_mata_mata": 0, "minutos_mata_mata": 0}).reset_index()
    p = p.join(jogos_time, on=["time", "ano"]).join(fase_time, on=["time", "ano"])
    p = p.join(historico_clube(), on=["time", "ano"])
    p["pct_minutos_time"] = (p.minutos / (p.jogos_do_time * 90)).clip(upper=1).round(3)
    p["time_da_serie_a"] = [OGOL_PARA_A.get(t, t) in serie_a.get(a, set()) for t, a in zip(p.time, p.ano)]
    return p


def ler_perfis():
    """Perfis dos dois caches, como o coletor faz: primeiro o da base do Cruzeiro (historico), depois o da Copinha."""
    perf = {}
    for arq in (PASTA / "dados" / "brutos" / "historico" / "perfis_cache.jsonl", COP / "perfis_cache.jsonl"):
        for l in open(arq, encoding="utf-8"):
            r = json.loads(l)
            perf[r["link"]] = r
    # reserva: perfis.csv/carreiras.csv de 18/12 (fases finais 2018-2023), para quem o coletor ainda não buscou de novo
    pf, car = COP / "perfis.csv", COP / "carreiras.csv"
    if pf.exists() and car.exists():
        p = pd.read_csv(pf, dtype=str).set_index("link")
        c = pd.read_csv(car, dtype=str)
        c = c[c.link.isin(p.index.difference(list(perf)))]
        for link, g in c.groupby("link"):
            perf[link] = p.loc[link].where(p.loc[link].notna(), None).to_dict() | {
                "link": link, "carreira": g.drop(columns="link").where(g.notna(), None).to_dict("records")}
    return perf


def carreira(perf, links, serie_a):
    linhas = [c | {"link": l} for l in links if l in perf for c in perf[l].get("carreira") or []]
    c = pd.DataFrame(linhas)
    c["ano"] = c.temporada.str[:4].astype(int)
    c["ano_fim"] = [int(t[:4]) + (1 if "/" in t else 0) for t in c.temporada]
    c["base"] = c.equipe.str.contains(BASE, na=False)
    c["time_b"] = c.equipe.str.contains(TIME_B, na=False)
    c["clube"] = c.equipe.map(nome_clube)
    c["pais"] = c.pais_clube.fillna("").str.upper()
    c["j"] = c.jogos.map(inteiro)
    prof = ~c.base
    no_br_a = np.array([(p == "BR") and (OGOL_PARA_A.get(cl, cl) in serie_a.get(a, set()))
                        for p, cl, a in zip(c.pais, c.clube, c.ano)], dtype=bool)
    c["serie_a"] = prof & ~c.time_b & no_br_a
    c["europa_forte"] = prof & ~c.time_b & c.pais.isin(FORTES)
    c["elite"] = c.serie_a | c.europa_forte
    c["profissional"] = prof
    return c


def jogadores(p, perf, c):
    """Uma linha por jogador: sinais somados até a última Copinha + desfecho depois dela."""
    p = p.sort_values(["link", "ano"])
    g = p.groupby("link")
    ult = g.tail(1).set_index("link")
    s = pd.DataFrame({
        "nome": g.nome.last(), "primeira_copinha": g.ano.min(), "ultima_copinha": g.ano.max(), "edicoes": g.ano.nunique(),
        "time_copinha": ult.time, "time_da_serie_a": g.time_da_serie_a.max(),
        "relacionado": g.relacionado.sum(), "jogou": g.jogou.sum(), "titular": g.titular.sum(), "minutos": g.minutos.sum(),
        "gols": g.gols.sum(), "assistencias": g.assistencias.sum(), "penaltis": g.penaltis.sum(), "cartoes": g.cartoes.sum(),
        "gols_perdendo": g.gols_perdendo.sum(), "gols_empatando": g.gols_empatando.sum(),
        "gols_mata_mata": g.gols_mata_mata.sum(), "minutos_mata_mata": g.minutos_mata_mata.sum(),
        "fase_maxima": g.fase_maxima.max(), "pct_minutos_time": g.pct_minutos_time.mean().round(3),
        "hist_clube": ult.hist_clube, "hist_edicoes_clube": ult.hist_edicoes_clube,
        "inicio_ultima_copinha": ult.inicio_copinha,
    })
    s["pct_titular"] = (s.titular / s.relacionado).round(3)
    noventa = s.minutos >= 90                     # por 90 só com 90+ minutos (senão 1 gol em 10 minutos vira 9 por 90)
    for col in ["gols", "assistencias"]:
        s[f"{col}_p90"] = (s[col] / s.minutos * 90).where(noventa).round(3)
    s["participacoes_gol_p90"] = ((s.gols + s.assistencias) / s.minutos * 90).where(noventa).round(3)

    # perfil (nascimento e posição; altura fica fora: vazamento)
    s["tem_perfil"] = s.index.isin(list(perf))
    pf = pd.DataFrame([{"link": l, "nome_completo": perf[l].get("nome_completo"), "nascimento": perf[l].get("nascimento"),
                        "posicao": perf[l].get("posicao"), "pe": perf[l].get("pe"), "nacionalidade": perf[l].get("nacionalidade")}
                       for l in s.index if l in perf]).set_index("link")
    s = s.join(pf)
    nasc = pd.to_datetime(s.nascimento.astype(str).str[:10], errors="coerce")
    s["idade_na_copinha"] = ((s.inicio_ultima_copinha - nasc).dt.days / 365.25).round(2)
    s["trimestre_nascimento"] = ((nasc.dt.month - 1) // 3 + 1).astype("Int64")
    s["setor"] = s.posicao.fillna("").map(setor_fino).where(s.tem_perfil)

    # carreira ANTES da última Copinha (temporadas já terminadas)
    cc = c.join(s[["ultima_copinha"]], on="link", how="inner")
    antes = cc[cc.ano_fim < cc.ultima_copinha]
    s["jogos_prof_antes"] = antes[antes.profissional].groupby("link").j.sum()
    s["jogos_elite_antes"] = antes[antes.elite].groupby("link").j.sum()
    # desfecho: a partir do ano da última Copinha
    depois = cc[cc.ano >= cc.ultima_copinha]
    el = depois[depois.elite]
    s["jogos_elite"] = el.groupby("link").j.sum()
    s["melhor_temporada_elite"] = el.groupby("link").j.max()
    s["jogos_profissionais_depois"] = depois[depois.profissional].groupby("link").j.sum()
    chegou = el[el.j >= JOGOS_TITULAR].groupby("link").ano.min()
    s["ano_chegou_longe"] = chegou
    # desfecho com a MESMA janela para todas as edições: chegou longe em até 3 temporadas (ano da Copinha, +1, +2)
    s["chegou_longe_3t"] = (s.ano_chegou_longe <= s.ultima_copinha + 2).where(s.tem_perfil & (s.ultima_copinha <= 2024))
    cols = ["jogos_prof_antes", "jogos_elite_antes", "jogos_elite", "melhor_temporada_elite", "jogos_profissionais_depois"]
    s[cols] = s[cols].fillna(0).astype(int)
    s["chegou_longe"] = (s.melhor_temporada_elite >= JOGOS_TITULAR).where(s.tem_perfil)
    s["estreou_elite"] = (s.jogos_elite > 0).where(s.tem_perfil)
    s["anos_de_observacao"] = 2026 - s.ultima_copinha + 1                 # temporadas vistas depois da Copinha (censura)
    rec = depois[depois.profissional].sort_values("ano").groupby("link").tail(1).set_index("link")
    s["clube_recente"] = rec.equipe
    s["pais_recente"] = rec.pais.map(lambda x: PAISES.get(x, x))
    s["ogol"] = "https://www.ogol.com.br" + s.index
    return s.drop(columns=["inicio_ultima_copinha"])


def salvar(df, nome):
    arq = T / nome
    df.to_parquet(arq, compression="zstd", compression_level=19, index=False)
    volta = pd.read_parquet(arq)
    assert volta.shape == df.shape, (nome, volta.shape, df.shape)
    print(f"  {nome}: {len(df):,} linhas, {arq.stat().st_size / 1e6:.1f} MB (conferido)".replace(",", "."))


def unificar(j, perf):
    """O ogol muda o apelido do link de jogo para jogo (/jogador/apelido-a/123, /jogador/apelido-b/123...),
    mas o número no fim é fixo: é ele que identifica o jogador. Junta tudo num link só por número
    (de preferência o que tem perfil baixado; senão o mais usado) e usa o nome do jogo mais recente."""
    pid = j.link.str.extract(r"/(\d+)$")[0]
    cont = j.assign(pid=pid, perfil=j.link.isin(list(perf))).groupby(["pid", "link"]).agg(perfil=("perfil", "first"), n=("jogo", "size"),
                                                                                       ult=("data", "max"))
    canon = cont.sort_values(["perfil", "n", "ult"], ascending=False).reset_index().drop_duplicates("pid").set_index("pid").link
    nome = j.assign(pid=pid).sort_values("data").groupby("pid").nome.last()
    antes = j.link.nunique()
    j = j.assign(link=pid.map(canon), nome=pid.map(nome))
    print(f"Links do ogol: {antes} -> {j.link.nunique()} jogadores (mesmo número de jogador com apelidos diferentes no link)")
    return j


def main():
    serie_a = serie_a_por_ano()
    j = ler_jogos()
    perf = ler_perfis()
    j = unificar(j, perf)
    p = participacoes(j, serie_a)
    c = carreira(perf, p.link.unique(), serie_a)
    s = jogadores(p, perf, c)

    print("Cobertura por edição")
    jogos = j.drop_duplicates("jogo")
    cob = pd.DataFrame({
        "jogos": jogos.groupby("ano").size(),
        "jogos_esperados": 255,
        "placar_confere_%": (jogos.groupby("ano").placar_confere.mean() * 100).round(1),
        "jogadores": p.groupby("ano").link.nunique(),
        "com_perfil_%": (p.assign(t=p.link.isin(list(perf))).groupby("ano").t.mean() * 100).round(1),
    })
    print(cob.to_string())
    fases = jogos.groupby(["ano", "fase_n"]).size().unstack(fill_value=0)
    falta = fases.apply(lambda r: {f: JOGOS_ESPERADOS[f] - n for f, n in r.items() if n < JOGOS_ESPERADOS[f]}, axis=1)
    falta = falta[falta.map(len) > 0]
    if len(falta):
        print("Jogos faltando na lista (fase: quantos):", falta.to_dict())

    print("\nDesfecho (só quem tem perfil), pela última Copinha")
    d = s[s.tem_perfil]
    print(d.groupby("ultima_copinha").agg(jogadores=("chegou_longe", "size"), chegou_longe=("chegou_longe", "sum"),
                                          taxa=("chegou_longe", "mean")).round(3).to_string())
    salvar(j, "copinha_ampliada_jogos.parquet")
    salvar(p, "copinha_ampliada_participacoes.parquet")
    salvar(s.reset_index(), "copinha_ampliada_jogadores.parquet")


if __name__ == "__main__":
    main()
