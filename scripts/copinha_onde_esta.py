"""Copinha 2018-2023: onde estão hoje os garotos das fases finais e o que eles já mostravam na época.

Entradas: dados/brutos/copinha/ (ogol_copinha.py) e a lista de times da Série A por ano (Futebol_Preditivo).
Saídas:   dados/tratados/copinha_jogadores.csv  (uma linha por jogador: sinais da época + desfecho)
          relatorios/copinha_onde_estao.xlsx    (lista para o Felipe filtrar + taxas por sinal + teste do passado)

Desfecho (critério do Felipe, 17/12/2026: "titular na Série A ou em time de mercado forte da Europa"):
  chegou_longe  = alguma temporada DEPOIS da Copinha com >= 15 jogos num clube da Série A daquele ano
                  ou num clube de país europeu forte (FORTES, reaproveitado de classificar_base_historico.py)
  estreou_elite = ao menos 1 jogo nesses clubes (desfecho mais leve, para comparar)
Limitação: "país europeu forte" conta o país inteiro (inclui 2ª divisão de Portugal, por exemplo).

Rodar com o Python do Futebol_Preditivo (tem sklearn):
  E:/Felipe/Estudos/ciencia_dados/08_Projetos/Futebol_Preditivo/.venv/Scripts/python.exe -X utf8 scripts/copinha_onde_esta.py
e depois a planilha com o Python do sistema (tem openpyxl):
  python -X utf8 scripts/copinha_onde_esta.py excel
"""
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

PASTA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from classificar_base_historico import FORTES, PAISES  # noqa: E402

COP = PASTA / "dados" / "brutos" / "copinha"
SERIE_A = PASTA.parent / "Futebol_Preditivo" / "dados" / "tratados" / "jogos_serie_a.parquet"
JOGOS_TITULAR = 15
FASES = {"2ª Fase": 1, "3ª Fase": 2, "Oitavas de final": 3, "Quartas de Final": 4, "Semifinais": 5, "Final": 6}
# nome no ogol -> nome na tabela da Série A
OGOL_PARA_A = {"Atlético Mineiro": "Atlético-MG", "Athletico Paranaense": "Athletico-PR", "Atlético Paranaense": "Athletico-PR",
               "América Mineiro": "América-MG", "Atlético Goianiense": "Atlético-GO", "Red Bull Bragantino": "Bragantino",
               "Vasco da Gama": "Vasco"}


def nome_clube(eq):
    return re.split(r"\s*\(E\)|\s*\[", str(eq))[0].strip()


def inteiro(x):
    m = re.sub(r"\D", "", str(x))
    return int(m) if m else 0


def serie_a_por_ano():
    a = pd.read_parquet(SERIE_A, columns=["temporada", "mandante"])
    return {int(t): set(g.mandante) for t, g in a.groupby("temporada")}


def carreira_profissional(serie_a):
    c = pd.read_csv(COP / "carreiras.csv", dtype=str)
    c = c[~c.equipe.str.contains(r"\[S\d+\]|Sub-?\d+|U\d\d", regex=True, na=False)].copy()   # só times profissionais
    c["ano"] = c.temporada.str[:4].astype(int)
    c["clube"] = c.equipe.map(nome_clube)
    c["pais"] = c.pais_clube.fillna("").str.upper()
    c["j"] = c.jogos.map(inteiro)
    na_a = [(p == "BR") and (OGOL_PARA_A.get(cl, cl) in serie_a.get(a, set())) for p, cl, a in zip(c.pais, c.clube, c.ano)]
    c["serie_a"] = na_a
    c["europa_forte"] = c.pais.isin(FORTES)
    c["elite"] = c.serie_a | c.europa_forte
    return c


TOKENS = re.compile(r"\(pen\.\)|\(g\.c\.\)|\d+(?:\+\d+)?'|[78RBACS]\b|n/d")
CODIGOS = {"7", "8", "R", "B", "A", "C", "S"}


def ler_escalacao(texto, nome):
    """Lê a linha de um jogador na escalação do ogol (texto depois do nome).

    Formato (conferido em 20/12/2026 nas 2.384 escalações de 2015-2026). A ordem no ogol é:
    entrada, gols, assistências, cartões, saída.
      7 46'           entrou aos 46 (um minuto)          8 78'   saiu aos 78 (um minuto)
      33' 50'         minutos sem letra = GOLS (90+4' = acréscimo, conta como 90)
      58' (pen.)      o gol anterior foi de pênalti (pode vir colado: (pen.)79' = pênalti + novo gol aos 79)
      71' (g.c.)      o gol anterior foi CONTRA: conta para o adversário, não para o jogador
      B 55' 64'       ASSISTÊNCIAS nos minutos seguintes (2.048 de 2.051 batem com um gol do próprio time)
      R 38' / S R 61' / A / C   cartões e outras marcas: os minutos seguintes não são gol (R bate com gol só 3%: acaso)
      n/d             marca sem minuto
    Devolve dict com entrou, saiu e listas de minutos: gols, penaltis, gols_contra, assistencias, cartoes.
    """
    t, n = str(texto), str(nome)
    resto = t.split(n, 1)[1] if n in t else ""
    out = {"entrou": None, "saiu": None, "gols": [], "penaltis": [], "gols_contra": [], "assistencias": [], "cartoes": []}
    codigo, ultimo = None, None
    for tok in TOKENS.findall(resto):
        if tok in CODIGOS:
            codigo, ultimo = tok, None
        elif tok == "n/d":
            if codigo not in ("B", "R", "S", "A", "C"):
                codigo = None
        elif tok in ("(pen.)", "(g.c.)"):
            if ultimo is not None:
                if tok == "(pen.)":
                    out["penaltis"].append(ultimo)
                else:
                    out["gols"].remove(ultimo)
                    out["gols_contra"].append(ultimo)
                ultimo = None
        else:
            minuto = min(int(tok.rstrip("'").split("+")[0]), 120)
            if codigo == "7":
                out["entrou"] = minuto if out["entrou"] is None else out["entrou"]
                codigo = None
            elif codigo == "8":
                out["saiu"] = minuto if out["saiu"] is None else out["saiu"]
                codigo = None
            elif codigo == "B":
                out["assistencias"].append(minuto)
            elif codigo in ("R", "S", "A", "C"):
                out["cartoes"].append(minuto)
            else:
                out["gols"].append(minuto)
                ultimo = minuto
    return out


def minutos_e_gols(texto, nome, titular):
    """Minutos em campo e gols do jogador (sem gol contra). Jogo de 90 minutos (mata-mata vai direto aos pênaltis).
    Titular conta do início; reserva do minuto em que entrou; até a saída ou 90'."""
    e = ler_escalacao(texto, nome)
    inicio = 0 if titular else e["entrou"]
    if inicio is None:
        return 0, len(e["gols"])
    return max(0, min(e["saiu"] if e["saiu"] is not None else 90, 90) - min(inicio, 90)), len(e["gols"])


def conferir_placar(cache=None):
    """Soma os gols lidos das escalações (gol contra para o adversário) e compara com o placar do título do jogo.
    Devolve uma linha por jogo: ano, placar real, placar lido e se bate.
    20/12/2026: bate em 99,6-100% dos jogos de 2018-2026. Em 2015-2017 os que não batem têm só 2-4 jogadores
    cadastrados na escalação do ogol (escalação incompleta na fonte, não erro de leitura)."""
    import json
    cache = cache or COP / "escalacoes_cache.jsonl"
    linhas = []
    for l in open(cache, encoding="utf-8"):
        r = json.loads(l)
        m = re.search(r"(\d+)-(\d+)(?:\(\d+-\d+\)\S*)? .*\((\d\d)-(\d\d)-(\d{4})\) ::", r["titulo"])
        if not r.get("jogadores") or not m:
            continue
        g = {"casa": 0, "fora": 0}
        for j in r["jogadores"]:
            e = ler_escalacao(j["texto"], j["nome"])
            outro = "fora" if j["lado"] == "casa" else "casa"
            g[j["lado"]] += len(e["gols"])
            g[outro] += len(e["gols_contra"])
        real = (int(m.group(1)), int(m.group(2)))
        linhas.append({"jogo": r["jogo"], "ano": int(m.group(5)), "jogadores_na_escalacao": len(r["jogadores"]),
                       "real_casa": real[0], "real_fora": real[1],
                       "lido_casa": g["casa"], "lido_fora": g["fora"], "bate": (g["casa"], g["fora"]) == real})
    return pd.DataFrame(linhas)


def sinais_da_epoca(serie_a):
    j = pd.read_csv(COP / "jogadores_jogos.csv")
    mg = [minutos_e_gols(t, n, ti) for t, n, ti in zip(j.texto, j.nome, j.titular)]
    j["minutos"] = [m for m, _ in mg]
    j["gols"] = [g for _, g in mg]
    j["assistencias"] = [len(ler_escalacao(t, n)["assistencias"]) for t, n in zip(j.texto, j.nome)]
    j["fase_n"] = j.fase.map(FASES)
    j["time_serie_a"] = [OGOL_PARA_A.get(t, t) in serie_a.get(a, set()) for t, a in zip(j.time, j.ano)]
    g = j.groupby("link")
    s = pd.DataFrame({
        "nome": g.nome.first(),
        "primeira_copinha": g.ano.min(), "ultima_copinha": g.ano.max(), "edicoes": g.ano.nunique(),
        "time_copinha": g.time.agg(lambda x: x.value_counts().index[0]),
        "time_da_serie_a": g.time_serie_a.max(),
        "jogos_fases_finais": g.jogou.sum(), "relacionado_em": g.jogo.nunique(),
        "titular_em": g.titular.sum(), "fase_maxima": g.fase_n.max(),
        "minutos_copinha": g.minutos.sum(), "gols_copinha": g.gols.sum(), "assistencias_copinha": g.assistencias.sum(),
    })
    # por 90 minutos, como no Simonetti e na StatsBomb; só com 90+ minutos (senão um gol em 10 minutos vira 9 por 90)
    s["gols_p90_copinha"] = (s.gols_copinha / s.minutos_copinha * 90).where(s.minutos_copinha >= 90).round(2)
    s["minutos_por_jogo"] = (s.minutos_copinha / s.jogos_fases_finais.where(s.jogos_fases_finais > 0)).round(1)
    s["pct_titular"] = (s.titular_em / s.relacionado_em).round(2)
    p = pd.read_csv(COP / "perfis.csv", dtype=str).set_index("link")
    s = s.join(p[["nome_completo", "nascimento", "posicao", "pe", "altura_peso", "situacao", "titulo"]])
    nasc = pd.to_datetime(s.nascimento.str[:10], errors="coerce")
    copa = pd.to_datetime(s.primeira_copinha.astype(str) + "-01-10")
    s["idade_na_copinha"] = ((copa - nasc).dt.days / 365.25).round(1)
    s["mes_nascimento"] = nasc.dt.month
    s["trimestre_nascimento"] = ((nasc.dt.month - 1) // 3 + 1).astype("Int64")       # efeito da idade relativa
    s["altura_cm"] = pd.to_numeric(s.altura_peso.str.extract(r"(\d+)\s*cm")[0], errors="coerce")
    s["setor"] = s.posicao.fillna("").map(setor)
    return s


def setor(pos):
    p = pos.lower()
    if "goleiro" in p:
        return "Goleiro"
    if "zagueiro" in p or "defesa" in p:
        return "Zagueiro"
    if "lateral" in p or "ala" in p:
        return "Lateral"
    if "volante" in p or "médio" in p or "meia" in p or "meio" in p:
        return "Meio"
    if "atacante" in p or "ponta" in p or "extremo" in p or "avançado" in p:
        return "Ataque"
    return "Sem posição"


def desfecho(s, c):
    c = c.join(s[["ultima_copinha"]], on="link", how="inner")
    depois = c[c.ano >= c.ultima_copinha]
    el = depois[depois.elite]
    out = pd.DataFrame(index=s.index)
    out["jogos_elite"] = el.groupby("link").j.sum()
    out["melhor_temporada_elite"] = el.groupby("link").j.max()
    out["jogos_serie_a"] = depois[depois.serie_a].groupby("link").j.sum()
    out["jogos_europa_forte"] = depois[depois.europa_forte].groupby("link").j.sum()
    out["jogos_profissionais"] = depois.groupby("link").j.sum()
    out = out.fillna(0).astype(int)
    out["estreou_elite"] = out.jogos_elite > 0
    out["chegou_longe"] = out.melhor_temporada_elite >= JOGOS_TITULAR
    ult = c.sort_values("ano").groupby("link").tail(1).set_index("link")
    out["clube_recente"] = ult.equipe
    out["pais_recente"] = ult.pais.map(lambda x: PAISES.get(x, x))
    out["temporada_recente"] = ult.temporada
    out["jogos_temporada_recente"] = ult.j
    return out


def taxas(d, col):
    t = d.groupby(col, observed=True).agg(jogadores=("chegou_longe", "size"), chegaram_longe=("chegou_longe", "sum"),
                                         estrearam_elite=("estreou_elite", "sum"))
    t["% chegou longe"] = (100 * t.chegaram_longe / t.jogadores).round(1)
    t["% estreou na elite"] = (100 * t.estrearam_elite / t.jogadores).round(1)
    return t.reset_index().rename(columns={col: "grupo"}).assign(sinal=col)


def teste_do_passado(d):
    """Os sinais da época separam quem chegou longe? Regressão logística x chute fixo (Dummy), validação cruzada 5 partes."""
    from sklearn.dummy import DummyClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score, brier_score_loss
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x = d[d.jogos_fases_finais > 0].copy()
    x["gols_p90_copinha"] = x.gols_p90_copinha.fillna(0)          # menos de 90 minutos: sem sinal de gol
    # altura fora (19/12): vem do perfil ATUAL do ogol e está vazia em 45% de quem não chegou longe x 6% de quem chegou
    # (informação do futuro). Ver notebooks/Passo_09.
    num = ["idade_na_copinha", "minutos_copinha", "gols_p90_copinha", "pct_titular", "fase_maxima", "edicoes"]
    for cnum in num:
        x[cnum] = x[cnum].astype(float).fillna(x[cnum].astype(float).median())
    X = pd.concat([x[num], x.time_da_serie_a.astype(int).rename("time_da_serie_a"),
                   pd.get_dummies(x.trimestre_nascimento.astype(str), prefix="tri", dtype=int),
                   pd.get_dummies(x.setor, prefix="setor", dtype=int)], axis=1)
    y = x.chegou_longe.astype(int).to_numpy()
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    modelo = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5))
    p = cross_val_predict(modelo, X, y, cv=cv, method="predict_proba")[:, 1]
    p0 = cross_val_predict(DummyClassifier(strategy="prior"), X, y, cv=cv, method="predict_proba")[:, 1]
    modelo.fit(X, y)
    coef = pd.Series(modelo[-1].coef_[0], index=X.columns).sort_values()
    x["prob_modelo"] = p
    top = x.sort_values("prob_modelo", ascending=False)
    k = int(round(0.1 * len(x)))
    resumo = pd.DataFrame([
        ("jogadores no teste", len(x)), ("chegaram longe", int(y.sum())), ("% base", round(100 * y.mean(), 1)),
        ("AUC modelo (0,5 = sorte)", round(roc_auc_score(y, p), 3)), ("AUC chute fixo", round(roc_auc_score(y, p0), 3)),
        ("Brier modelo (menor = melhor)", round(brier_score_loss(y, p), 4)), ("Brier chute fixo", round(brier_score_loss(y, p0), 4)),
        (f"% que chegou longe entre os 10% mais bem avaliados ({k})", round(100 * top.head(k).chegou_longe.mean(), 1)),
    ], columns=["medida", "valor"])
    return resumo, coef.rename("peso (padronizado)").reset_index().rename(columns={"index": "sinal"}), x[["prob_modelo"]]


def main():
    serie_a = serie_a_por_ano()
    s = sinais_da_epoca(serie_a)
    c = carreira_profissional(serie_a)
    d = s.join(desfecho(s, c))
    resumo, coef, prob = teste_do_passado(d)
    d = d.join(prob)
    d["ogol"] = "https://www.ogol.com.br" + d.index
    (PASTA / "dados" / "tratados").mkdir(parents=True, exist_ok=True)
    d.reset_index().to_csv(PASTA / "dados" / "tratados" / "copinha_jogadores.csv", index=False, encoding="utf-8")

    d["faixa_idade"] = pd.cut(d.idade_na_copinha, [0, 18, 19, 20, 30], labels=["até 18", "18-19", "19-20", "20+"])
    d["faixa_jogos"] = pd.cut(d.jogos_fases_finais, [-1, 0, 1, 3, 99], labels=["0 (só banco)", "1", "2-3", "4+"])
    d["faixa_minutos"] = pd.cut(d.minutos_copinha, [-1, 0, 89, 269, 449, 9999], labels=["0", "1-89", "90-269", "270-449", "450+"])
    ata = d[(d.setor == "Ataque") & (d.minutos_copinha >= 90)].copy()
    ata["atacante_gols_p90"] = pd.cut(ata.gols_p90_copinha, [-0.01, 0, 0.4, 0.8, 99], labels=["0", "até 0,4", "0,4-0,8", "0,8+"])
    tx = pd.concat([taxas(d, c_) for c_ in ["primeira_copinha", "time_da_serie_a", "faixa_idade", "trimestre_nascimento",
                                             "faixa_jogos", "faixa_minutos", "fase_maxima", "setor", "edicoes"]]
                   + [taxas(ata, "atacante_gols_p90")])
    tx = tx[["sinal", "grupo", "jogadores", "chegaram_longe", "% chegou longe", "estrearam_elite", "% estreou na elite"]]

    lista = d.reset_index()[["nome", "nome_completo", "time_copinha", "primeira_copinha", "ultima_copinha", "edicoes", "idade_na_copinha",
                             "setor", "posicao", "altura_cm", "jogos_fases_finais", "minutos_copinha", "gols_copinha", "assistencias_copinha", "gols_p90_copinha", "pct_titular", "fase_maxima", "chegou_longe",
                             "estreou_elite", "melhor_temporada_elite", "jogos_serie_a", "jogos_europa_forte", "jogos_profissionais",
                             "clube_recente", "pais_recente", "temporada_recente", "jogos_temporada_recente", "situacao",
                             "prob_modelo", "ogol"]].sort_values(["chegou_longe", "melhor_temporada_elite"], ascending=False)
    T = PASTA / "dados" / "tratados"
    lista.to_csv(T / "copinha_lista.csv", index=False, encoding="utf-8")
    tx.to_csv(T / "copinha_taxas.csv", index=False, encoding="utf-8")
    resumo.to_csv(T / "copinha_teste_resumo.csv", index=False, encoding="utf-8")
    coef.to_csv(T / "copinha_teste_pesos.csv", index=False, encoding="utf-8")
    print(resumo.to_string(index=False))
    print(coef.round(2).to_string(index=False))
    print(tx.to_string(index=False))
    print("chegaram longe:", int(d.chegou_longe.sum()), "de", len(d))


def excel():
    """O Python do Futebol_Preditivo não tem openpyxl: a planilha sai com o Python do sistema (python copinha_onde_esta.py excel)."""
    T = PASTA / "dados" / "tratados"
    lista, tx = pd.read_csv(T / "copinha_lista.csv"), pd.read_csv(T / "copinha_taxas.csv")
    resumo, coef = pd.read_csv(T / "copinha_teste_resumo.csv"), pd.read_csv(T / "copinha_teste_pesos.csv")
    with pd.ExcelWriter(PASTA / "relatorios" / "copinha_onde_estao.xlsx") as w:
        pd.DataFrame({"Leia primeiro": [
            "Copinha 2018-2023 (fases finais, 2ª fase em diante; 2021 não houve). Fonte: ogol.",
            f"chegou_longe = alguma temporada depois da Copinha com {JOGOS_TITULAR}+ jogos na Série A daquele ano ou em país europeu forte ({', '.join(sorted(FORTES))}).",
            "estreou_elite = pelo menos 1 jogo nesses clubes.",
            "2018 tem menos da metade dos jogadores dos outros anos (o ogol registrou quase só titulares). Comparar 2018 com cuidado.",
            "Quem jogou em 2022-2023 teve menos tempo para chegar: a taxa deles tende a ser menor sem ser pior.",
            "Altura e posição são as de hoje no ogol, não as da época.",
            "Minutos: titular conta do início; reserva do minuto em que entrou; até a saída ou 90'. Gols: minuto sem marca na escalação do ogol, sem gol contra (ver conferir_placar).",
            "gols_p90_copinha = gols por 90 minutos, só para quem jogou 90+ minutos (mesma lógica do Simonetti e da StatsBomb).",
            "prob_modelo = chance estimada pelo teste do passado, calculada sem ver o próprio jogador (validação cruzada).",
        ]}).to_excel(w, sheet_name="Leia primeiro", index=False)
        lista.to_excel(w, sheet_name="Jogadores", index=False)
        tx.to_excel(w, sheet_name="Taxas por sinal", index=False)
        resumo.to_excel(w, sheet_name="Teste do passado", index=False)
        coef.to_excel(w, sheet_name="Teste do passado", index=False, startrow=len(resumo) + 3)
    print("planilha ok")


if __name__ == "__main__":
    excel() if sys.argv[1:] == ["excel"] else main()
