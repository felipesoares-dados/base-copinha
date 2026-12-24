"""Modelo ampliado da Copinha (Passo 04): quem chega longe, só com o que se via na época.

Tabela: dados/tratados/copinha_ampliada_jogadores.parquet (scripts/copinha_tabela_ampliada.py).
Alvo principal: chegou_longe_3t = 15+ jogos numa temporada na Série A ou Europa forte em até 3 temporadas
(ano da última Copinha, +1, +2). Mesma janela para todas as edições: a de 2023 não sai prejudicada por ser recente.
Treino: última Copinha 2017-2020. Teste: 2022-2023. 2024-2026 só recebem nota (lista de observação).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.config import D

ALVO = "chegou_longe_3t"
TREINO = (2017, 2020)
TESTE = (2022, 2023)
SETORES = ["Goleiro", "Zagueiro", "Lateral", "Meio", "Ataque"]          # "Sem posição" = referência

# o que o modelo do Passo 01 já usava (para medir o ganho dos sinais novos)
ANTIGAS = ["idade_na_copinha", "log_minutos", "gols_p90", "pct_titular", "fase_maxima", "edicoes", "time_da_serie_a",
           "tri_2", "tri_3", "tri_4"] + [f"setor_{s}" for s in SETORES]
NOVAS = ["hist_clube", "pct_minutos_time", "assistencias_p90", "gols_mata_mata", "log_prof_antes", "log_elite_antes"]
TODAS = ANTIGAS + NOVAS

NOMES = {"idade_na_copinha": "idade na Copinha", "log_minutos": "minutos (log)", "gols_p90": "gols por 90",
         "pct_titular": "% titular", "fase_maxima": "fase atingida", "edicoes": "nº de Copinhas",
         "time_da_serie_a": "time da Série A", "tri_2": "nasceu no 2º trim.", "tri_3": "nasceu no 3º trim.",
         "tri_4": "nasceu no 4º trim.", "hist_clube": "clube forte na Copinha (2 ed. antes)",
         "pct_minutos_time": "% dos minutos do time", "assistencias_p90": "assistências por 90",
         "gols_mata_mata": "gols no mata-mata", "log_prof_antes": "jogos profissionais antes (log)",
         "log_elite_antes": "jogos na elite antes (log)"} | {f"setor_{s}": f"setor: {s.lower()}" for s in SETORES}


def carregar():
    d = pd.read_parquet(D / "tratados" / "copinha_ampliada_jogadores.parquet")
    return d[d.tem_perfil].copy()


def preparar(d: pd.DataFrame) -> pd.DataFrame:
    """Variáveis do modelo. Nulos: por 90 vazio (<90 min) = 0, de propósito; idade vazia (0,1%) = mediana."""
    X = pd.DataFrame(index=d.index)
    X["idade_na_copinha"] = d.idade_na_copinha.fillna(d.idade_na_copinha.median())
    X["log_minutos"] = np.log1p(d.minutos)
    X["gols_p90"] = d.gols_p90.fillna(0)
    X["assistencias_p90"] = d.assistencias_p90.fillna(0)
    X["pct_titular"] = d.pct_titular.fillna(0)
    X["fase_maxima"] = d.fase_maxima
    X["edicoes"] = d.edicoes
    X["time_da_serie_a"] = d.time_da_serie_a.astype(int)
    for t in (2, 3, 4):
        X[f"tri_{t}"] = (d.trimestre_nascimento == t).fillna(False).astype(int)
    for s in SETORES:
        X[f"setor_{s}"] = (d.setor == s).astype(int)
    X["hist_clube"] = d.hist_clube.fillna(0)
    X["pct_minutos_time"] = d.pct_minutos_time
    X["gols_mata_mata"] = d.gols_mata_mata
    X["log_prof_antes"] = np.log1p(d.jogos_prof_antes)
    X["log_elite_antes"] = np.log1p(d.jogos_elite_antes)
    return X


def separar(d: pd.DataFrame):
    tr = d[d.ultima_copinha.between(*TREINO)]
    te = d[d.ultima_copinha.between(*TESTE)]
    return tr, te


def logistica():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))


def arvores():
    """Árvores com reforço, rasas e com aprendizado lento (poucos positivos: ~360 no treino)."""
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=250, min_samples_leaf=40,
                                          l2_regularization=1.0, random_state=0)


def medidas(y, p, nome):
    y = np.asarray(y).astype(int)
    p = np.asarray(p)
    corte = np.quantile(p, 0.9)
    top = y[p >= corte]
    brier = round(brier_score_loss(y, p), 4) if p.min() >= 0 and p.max() <= 1 else np.nan   # variável sozinha não é chance
    return {"modelo": nome, "AUC": round(roc_auc_score(y, p), 3),
            "AUPRC": round(average_precision_score(y, p), 3), "Brier": brier,
            "% chegou (todos)": round(100 * y.mean(), 1), "% chegou (10% mais indicados)": round(100 * top.mean(), 1),
            "vezes a média": round(top.mean() / y.mean(), 1)}


def comparar(d: pd.DataFrame, alvo: str = ALVO):
    """Treina em 2017-2020 e mede em 2022-2023. Devolve a tabela de medidas e as previsões no teste."""
    tr, te = separar(d)
    Xtr, Xte = preparar(tr), preparar(te)
    ytr, yte = tr[alvo].astype(int), te[alvo].astype(int)
    prev, linhas = {}, []
    burro = DummyClassifier(strategy="prior").fit(Xtr, ytr)
    prev["modelo burro (mesma chance)"] = burro.predict_proba(Xte)[:, 1]
    # melhor variável sozinha, escolhida no TREINO
    auc_tr = {c: roc_auc_score(ytr, Xtr[c]) for c in TODAS if Xtr[c].nunique() > 1}
    melhor = max(auc_tr, key=lambda c: abs(auc_tr[c] - 0.5))
    sinal = 1 if auc_tr[melhor] >= 0.5 else -1
    prev[f"só {NOMES[melhor]}"] = sinal * Xte[melhor].values
    prev["logística, sinais do Passo 01"] = logistica().fit(Xtr[ANTIGAS], ytr).predict_proba(Xte[ANTIGAS])[:, 1]
    prev["logística, sinais novos"] = logistica().fit(Xtr[TODAS], ytr).predict_proba(Xte[TODAS])[:, 1]
    prev["árvores com reforço, sinais novos"] = arvores().fit(Xtr[TODAS], ytr).predict_proba(Xte[TODAS])[:, 1]
    for nome, p in prev.items():
        linhas.append(medidas(yte, p, nome))
    return pd.DataFrame(linhas), pd.DataFrame(prev, index=te.index).assign(y=yte.values)


def ganho_bootstrap(y, p_novo, p_antigo, n=1000, semente=0, medida=roc_auc_score):
    """Diferença de AUC, ou de outra medida, (novo - antigo) com reamostragem dos jogadores do teste. Devolve média e intervalo de 95%."""
    rng = np.random.default_rng(semente)
    y, p_novo, p_antigo = map(np.asarray, (y, p_novo, p_antigo))
    difs = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        difs.append(medida(y[i], p_novo[i]) - medida(y[i], p_antigo[i]))
    difs = np.array(difs)
    return round(difs.mean(), 3), round(np.quantile(difs, 0.025), 3), round(np.quantile(difs, 0.975), 3), round((difs > 0).mean(), 3)


# ---- classes desbalanceadas: só ~5 de cada 100 garotos chegaram longe ----
def _undersampling(Z, y, rng):
    """Fica com todos que chegaram e sorteia o mesmo número dos que não chegaram."""
    sim, nao = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    i = np.r_[sim, rng.choice(nao, len(sim), replace=False)]
    return Z[i], y[i]


def _oversampling(Z, y, rng):
    """Repete, por sorteio, quem chegou até empatar com quem não chegou."""
    sim, nao = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    i = np.r_[nao, sim, rng.choice(sim, len(nao) - len(sim))]
    return Z[i], y[i]


def _smote(Z, y, rng, vizinhos=5):
    """Cria garotos "inventados" entre um que chegou e um dos 5 mais parecidos com ele que também chegaram."""
    sim = Z[y == 1]
    faltam = int((y == 0).sum() - len(sim))
    viz = NearestNeighbors(n_neighbors=vizinhos + 1).fit(sim).kneighbors(sim, return_distance=False)[:, 1:]
    i = rng.integers(0, len(sim), faltam)
    j = viz[i, rng.integers(0, vizinhos, faltam)]
    novos = sim[i] + rng.random((faltam, 1)) * (sim[j] - sim[i])
    return np.vstack([Z, novos]), np.r_[y, np.ones(faltam, dtype=int)]


BALANCEAR = {"undersampling": _undersampling, "oversampling": _oversampling, "SMOTE": _smote}
ATUAL = "sem balancear (modelo atual)"


def prever_balanceado(d: pd.DataFrame, sorteios=10, semente=0, alvo: str = ALVO):
    """Treina a mesma logística sem balancear e com cada técnica. O balanceamento mexe só no TREINO; o teste fica como é.
    Devolve {técnica: matriz sorteios x garotos do teste} e o desfecho do teste (técnicas sem sorteio têm 1 linha)."""
    tr, te = separar(d)
    regua = StandardScaler().fit(preparar(tr)[TODAS])
    Z, Zte = regua.transform(preparar(tr)[TODAS]), regua.transform(preparar(te)[TODAS])
    y, yte = tr[alvo].astype(int).to_numpy(), te[alvo].astype(int).to_numpy()

    def chance(A, b, **k):
        return LogisticRegression(max_iter=2000, C=1.0, **k).fit(A, b).predict_proba(Zte)[:, 1]

    prev = {ATUAL: np.array([chance(Z, y)]), "class_weight='balanced'": np.array([chance(Z, y, class_weight="balanced")])}
    for nome, tecnica in BALANCEAR.items():
        rng = np.random.default_rng(semente)
        prev[nome] = np.array([chance(*tecnica(Z, y, rng)) for _ in range(sorteios)])
    return prev, yte


def medir_balanceamento(prev: dict, y) -> pd.DataFrame:
    """Acerto e chance informada de cada técnica (média dos sorteios)."""
    linhas = []
    for nome, P in prev.items():
        tops = [p >= np.quantile(p, 0.9) for p in P]
        auprc = [average_precision_score(y, p) for p in P]
        linhas.append({"técnica": nome, "AUC": np.mean([roc_auc_score(y, p) for p in P]).round(3),
                       "AUPRC": np.mean(auprc).round(3),
                       "AUPRC: pior e melhor sorteio": f"{min(auprc):.3f} a {max(auprc):.3f}" if len(P) > 1 else "—",
                       "Brier": np.mean([brier_score_loss(y, p) for p in P]).round(3),
                       "10% mais indicados: chance que o modelo diz (%)": round(100 * np.mean([p[t].mean() for p, t in zip(P, tops)]), 1),
                       "10% mais indicados: chegaram de verdade (%)": round(100 * np.mean([y[t].mean() for t in tops]), 1)})
    return pd.DataFrame(linhas)


def ganho_balanceamento(prev: dict, y, n=300, semente=0) -> pd.DataFrame:
    """Diferença para o modelo atual, reamostrando os garotos do teste (intervalo de 95%)."""
    rng = np.random.default_rng(semente)
    idx = [rng.integers(0, len(y), len(y)) for _ in range(n)]
    linhas = []
    medidas_ = {"AUC": roc_auc_score, "AUPRC": average_precision_score}
    base = {m: np.array([f(y[i], prev[ATUAL][0][i]) for i in idx]) for m, f in medidas_.items()}
    for nome, P in prev.items():
        if nome == ATUAL:
            continue
        linha = {"técnica": nome}
        for m, f in medidas_.items():
            dif = np.array([np.mean([f(y[i], p[i]) for p in P]) for i in idx]) - base[m]
            linha |= {f"{m}: diferença": dif.mean().round(3),
                      f"{m}: intervalo de 95%": f"{np.quantile(dif, 0.025):+.3f} a {np.quantile(dif, 0.975):+.3f}"}
        linhas.append(linha)
    return pd.DataFrame(linhas)


def corte_de_50(prev: dict, y) -> pd.DataFrame:
    """Se 'sim' fosse chance de 50% ou mais: quantos cada técnica marca, e o que o modelo ATUAL acerta marcando o mesmo número."""
    atual, linhas = prev[ATUAL][0], []
    ordem = np.argsort(-atual, kind="stable")
    for nome, P in prev.items():
        marcados = int(round(np.mean([(p >= 0.5).sum() for p in P])))
        achados = np.mean([y[p >= 0.5].sum() for p in P])
        linhas.append({"técnica": nome, "garotos marcados": marcados, "dos que chegaram, achou (recall, %)": round(100 * achados / y.sum(), 1),
                       "dos marcados, chegaram (precisão, %)": round(100 * achados / marcados, 1),
                       "recall do modelo atual com o mesmo nº de marcados (%)": round(100 * y[ordem[:marcados]].sum() / y.sum(), 1)})
    return pd.DataFrame(linhas)


def rotulos_sorteados(d: pd.DataFrame, n=200, semente=0, alvo: str = ALVO):
    """Teste de permutação: embaralha o alvo do TREINO e mede o AUC no teste. Se o modelo real ficar acima de todos,
    o resultado não é sorte."""
    rng = np.random.default_rng(semente)
    tr, te = separar(d)
    Xtr, Xte = preparar(tr)[TODAS], preparar(te)[TODAS]
    ytr, yte = tr[alvo].astype(int).values, te[alvo].astype(int).values
    return np.array([roc_auc_score(yte, logistica().fit(Xtr, rng.permutation(ytr)).predict_proba(Xte)[:, 1]) for _ in range(n)])


def pesos(d: pd.DataFrame, alvo: str = ALVO):
    """Pesos da logística com sinais novos, treinada em 2017-2020 (variáveis padronizadas: comparáveis entre si)."""
    tr, _ = separar(d)
    m = logistica().fit(preparar(tr)[TODAS], tr[alvo].astype(int))
    coef = m[-1].coef_[0]
    return pd.DataFrame({"sinal": [NOMES[c] for c in TODAS], "peso": coef}).sort_values("peso")


def calibracao(y, p, faixas=8):
    t = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    t["faixa"] = pd.qcut(t.p, faixas, duplicates="drop")
    return t.groupby("faixa", observed=True).agg(previsto=("p", "mean"), real=("y", "mean"), jogadores=("y", "size")).reset_index()


def nota_final(d: pd.DataFrame, alvo: str = ALVO):
    """Modelo final: logística com sinais novos treinada em TODAS as edições com desfecho (2017-2023).
    Devolve a chance (em %) de chegar longe em até 3 temporadas para todo mundo, inclusive 2024-2026."""
    base = d[d.ultima_copinha.between(TREINO[0], TESTE[1])]
    m = logistica().fit(preparar(base)[TODAS], base[alvo].astype(int))
    return pd.Series(100 * m.predict_proba(preparar(d)[TODAS])[:, 1], index=d.index, name="chance_3t_%").round(1)


def ano_nascimento(d: pd.DataFrame) -> pd.Series:
    """O ogol traz 'AAAA-MM-DD (NN anos)'; o ano são os 4 primeiros caracteres."""
    return pd.to_numeric(d.nascimento.str[:4], errors="coerce")


def nascido_a_partir(ano_copinha: int) -> int:
    """Regra de idade observada nos dados: em toda edição de 2016 a 2026 o mais velho nasceu em (ano - 21).
    Ex.: Copinha 2026 = nascidos a partir de 2005. Conferir no regulamento da FPF de cada ano."""
    return ano_copinha - 21


def motivos(d: pd.DataFrame, n=3, alvo: str = ALVO) -> pd.Series:
    """Os n sinais que mais EMPURRAM a nota para cima (peso x valor padronizado), em texto."""
    base = d[d.ultima_copinha.between(TREINO[0], TESTE[1])]
    m = logistica().fit(preparar(base)[TODAS], base[alvo].astype(int))
    z = m[0].transform(preparar(d)[TODAS]) * m[-1].coef_[0]
    z = pd.DataFrame(z, columns=[NOMES[c] for c in TODAS], index=d.index)
    return z.apply(lambda l: ", ".join(l[l > 0.15].sort_values(ascending=False).index[:n]) or "—", axis=1)


def pre_lista(d: pd.DataFrame, ano: int = 2027) -> pd.DataFrame:
    """Garotos que ainda podem jogar a Copinha `ano` (pela idade), que jogaram uma das 3 últimas e que ainda não
    chegaram longe. Ordenados pela chance do modelo final (treinado em 2017-2023)."""
    nota = nota_final(d)
    porque = motivos(d)
    nasc = ano_nascimento(d)
    ok = d.ultima_copinha.between(ano - 3, ano - 1) & (nasc >= nascido_a_partir(ano)) & ~d.chegou_longe
    if "codigo" not in d:
        d = d.assign(codigo="")
    ok = ok.reindex(d.index)
    t = d[ok].assign(**{"chance_3t_%": nota[ok], "por_que": porque[ok], "nascimento_ano": nasc[ok].astype("Int64")})
    cols = ["codigo", "nome", "nascimento_ano", "setor", "posicao", "time_copinha", "ultima_copinha", "edicoes", "fase_maxima",
            "pct_titular", "minutos", "gols", "assistencias", "hist_clube", "time_da_serie_a", "jogos_prof_antes",
            "clube_recente", "chance_3t_%", "por_que", "ogol"]
    return t.sort_values("chance_3t_%", ascending=False)[cols].reset_index(drop=True)
