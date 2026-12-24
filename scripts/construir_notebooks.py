"""Gera os notebooks do projeto Base_Copinha (pasta notebooks\\). ATENÇÃO: recria os arquivos; se editar um à mão, salve com outro nome.

Os notebooks só LEEM os CSVs prontos de relatorios\\ e dados\\ (nada é coletado nem recalculado aqui).
Para executar: Futebol_Preditivo\\.venv\\Scripts\\python.exe -X utf8 -E scripts\\executar_notebooks.py   (usa pandas, seaborn, scikit-learn e jupyter_client desse ambiente)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "notebooks"
PASTA.mkdir(exist_ok=True)


def md(texto: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip("\n").splitlines(keepends=True)}


def py(codigo: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": codigo.strip("\n").splitlines(keepends=True)}


FILTRO = sys.argv[1:]          # ex.: python scripts\construir_notebooks.py Passo_09  -> recria só esse (os outros mantêm as saídas)


def salvar(nome: str, celulas: list[dict]) -> None:
    if FILTRO and not any(f in nome for f in FILTRO):
        return
    nb = {"cells": celulas, "nbformat": 4, "nbformat_minor": 4,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}}}
    (PASTA / nome).write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print("criado", nome)


INICIO = r"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import PercentFormatter

from src.auxiliares import ler                      # CSVs de relatorios\ (; e vírgula decimal)
from src.config import CORES, D, ORDEM, R           # caminhos e cores do projeto (notebooks/src/config.py)
from src.graficos import calor_com_nomes, pontos_com_nomes, salvar_figura
from src.ids import codigos                          # código J00001 no lugar do nome (tabela em relatorios/quem_e_quem.csv, fora do GitHub)
"""


# ---------------------------------------------------------------------------------------------------------------
COPINHA_INICIO = r"""
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

AZUL, CINZA = "#1a73e8", "#9aa0a6"
cop = pd.read_csv(D / "tratados" / "copinha_jogadores.csv")        # 1 linha por jogador (scripts\copinha_onde_esta.py)
jogos = pd.read_csv(D / "brutos" / "copinha" / "jogadores_jogos.csv")
jogos = jogos[jogos.ano.between(2018, 2023) & (jogos.fase != "1ª Fase")]     # este passo usa só as fases finais de 2018 a 2023
cop["nome"] = codigos(cop.nome, cop.link, "Copinha")                 # publica por código, não por nome
x = cop[cop.jogos_fases_finais > 0].copy()                          # quem entrou em campo nas fases finais
print(f"{len(cop):,} jogadores relacionados | {len(x):,} entraram em campo | {x.chegou_longe.sum():,} chegaram longe".replace(",", "."))
"""

salvar("Passo_01_copinha_quem_chega_longe.ipynb", [
    md("""
# Passo 01 — Copinha: o que os garotos já mostravam e quem chegou longe

**Pergunta:** olhando só o que se via na Copinha (idade, minutos, time, fase, gols), dá para separar quem depois virou titular na elite?

**"Chegou longe"** = alguma temporada depois da Copinha com **15+ jogos** num clube da Série A daquele ano ou de uma liga forte da Europa
(Inglaterra, Espanha, Itália, Alemanha, França, Portugal, Holanda). A definição é ajustável no script.

| Etapa | Seção |
|---|---|
| 1. Coleta | o que veio do ogol |
| 2. Tratamento | minutos e gols a partir do texto da escalação; o desfecho |
| 3. Nulos | o que falta, e o vazio que denuncia o futuro (vazamento) |
| 4. Outliers | gols por 90 com poucos minutos |
| 5. Exploração | taxas por sinal; anos com pouco tempo para chegar |
| 6. Variáveis | o que entra e o que saiu |
| 7. Modelo x modelo burro | validação cruzada |
| 8. Validação no tempo | treina nas Copinhas antigas, testa nas novas |
| 9. Resultado | pesos, calibração e lista |
| 10. Limites | |
"""),
    py(INICIO + COPINHA_INICIO),
    md("""
## 1. Coleta

Fonte: ogol (páginas públicas, robots.txt respeitado, pausa de 3 s). Fases finais da Copinha (da 2ª fase à final) de 2018 a 2023
(2021 não teve Copinha). De cada jogo: a escalação com titulares, reservas e o texto dos lances. De cada jogador: o perfil e a carreira.
"""),
    py(r"""
cob = jogos.groupby("ano").agg(jogos=("jogo", "nunique"), participacoes=("link", "size"), jogadores=("link", "nunique"),
                                 titulares=("titular", "sum"))
cob["% titulares nas participações"] = (100 * cob.titulares / cob.participacoes).round(0)
cob
"""),
    md("""
**Atenção a 2018:** quase só titulares registrados (o ogol tinha menos reservas cadastrados naquele ano). Isso aparece no desfecho: ver seção 5.

## 2. Tratamento

- **Minutos:** o texto da escalação marca quem entrou (código 7) e quem saiu (código 8) com o minuto. Titular sem saída = jogo inteiro.
- **Gols:** minuto sem código = gol; `(pen.)` marca pênalti; `(g.c.)` é gol contra e vai para o adversário. **Assistências:** minutos depois da letra `B` (2.048 de 2.051 caem num gol do próprio time). Conferência: os gols somados batem com o placar em **100%** dos 313 jogos (823 gols + 24 gols contra = 847 reais). A primeira versão do leitor contava gol contra e assistência como gol (860 contados, 95,8% dos jogos batiam); corrigido em 20/12/2026.
- **Desfecho:** da carreira de cada jogador (64 mil linhas de temporada), conta os jogos em clube da Série A **daquele ano** (pelos jogos da Série A)
  ou de liga forte europeia, só nas temporadas **depois** da última Copinha dele.

## 3. Nulos
"""),
    py(r"""
cols = ["idade_na_copinha", "pct_titular", "trimestre_nascimento", "gols_p90_copinha", "altura_cm", "posicao"]
nul = pd.DataFrame({"% vazio": (100 * x[cols].isna().mean()).round(1)})
nul["% vazio entre quem chegou longe"] = (100 * x[x.chegou_longe][cols].isna().mean()).round(1)
nul["% vazio entre quem não chegou"] = (100 * x[~x.chegou_longe][cols].isna().mean()).round(1)
nul
"""),
    md("""
- **Gols por 90** vazio = jogou menos de 90 minutos (de propósito: ver seção 4). No modelo, vira 0.
- **Altura** é o problema. Ela vem do perfil **atual** do ogol, e o perfil só é completado quando o jogador vira profissional.
  Está vazia em 45% de quem não chegou longe e em 6% de quem chegou. O **vazio da altura conta o futuro**: é vazamento de informação.

Quanto isso enganaria um modelo? Teste: o mesmo modelo, com e sem um aviso de "altura vazia".
"""),
    py(r"""
def matriz(d, cols, setor=True):
    partes = [d[cols], d.time_da_serie_a.astype(int).rename("time_da_serie_a"),
              pd.get_dummies(d.trimestre_nascimento.astype(str), prefix="tri", dtype=int)]
    if setor:
        partes.append(pd.get_dummies(d.setor, prefix="setor", dtype=int))
    return pd.concat(partes, axis=1)

x["gols_p90_copinha"] = x.gols_p90_copinha.fillna(0)
x["altura_vazia"] = x.altura_cm.isna().astype(int)
x["altura_cm"] = x.altura_cm.fillna(x.altura_cm.median())
y = x.chegou_longe.astype(int).to_numpy()
BASE = ["idade_na_copinha", "minutos_copinha", "gols_p90_copinha", "pct_titular", "fase_maxima", "edicoes"]
cv = StratifiedKFold(5, shuffle=True, random_state=42)
modelo = lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5))

def auc(cols, setor=True):
    p = cross_val_predict(modelo(), matriz(x, cols, setor), y, cv=cv, method="predict_proba")[:, 1]
    return round(roc_auc_score(y, p), 3)

pd.DataFrame({"versão": ["sinais da época (sem altura)", "+ altura (vazio = mediana)", "+ aviso 'altura vazia'"],
              "AUC": [auc(BASE), auc(BASE + ["altura_cm"]), auc(BASE + ["altura_cm", "altura_vazia"])]})
"""),
    md("""
Com o aviso de "altura vazia", o modelo "melhora" de 0,78 para 0,83 — **melhora falsa**: ele está lendo o futuro, não a Copinha.
A versão antiga (altura preenchida com a mediana) quase não usava o vazio (0,781 x 0,779). **Decisão: a altura saiu do modelo.**

## 4. Outliers
"""),
    py(r"""
print("idade na Copinha:", x.idade_na_copinha.min(), "a", x.idade_na_copinha.max(), "anos  | altura:",
      cop.altura_cm.min(), "a", cop.altura_cm.max(), "cm  -> nada impossível")
cop.sort_values("gols_p90_copinha", ascending=False)[["nome", "minutos_copinha", "gols_copinha", "gols_p90_copinha", "chegou_longe"]].head(6)
"""),
    md("""
Idade e altura sem valores impossíveis. O outlier é de **amostra pequena**: com só 90 minutos, 3 gols viram 3,0 por 90.
Por isso o "por 90" só existe com 90+ minutos, e o peso dele no modelo é pequeno. A seção 5 mostra o efeito.

## 5. Exploração
"""),
    py(r"""
x["faixa_minutos"] = pd.cut(x.minutos_copinha, [-1, 89, 269, 449, 10_000], labels=["até 89", "90–269", "270–449", "450+"])
x["faixa_idade"] = pd.cut(x.idade_na_copinha, [0, 18, 19, 20, 30], labels=["até 18", "18–19", "19–20", "20+"])
x["time"] = np.where(x.time_da_serie_a, "time da Série A", "outro time")
fig, eixos = plt.subplots(1, 4, figsize=(15, 3.6), sharey=True, layout="constrained")
base = 100 * y.mean()
for ax, (col, titulo) in zip(eixos, [("faixa_minutos", "Minutos na Copinha"), ("time", "Time na Copinha"),
                                     ("faixa_idade", "Idade na Copinha"), ("primeira_copinha", "Ano da 1ª Copinha")]):
    t = x.groupby(col, observed=True).chegou_longe.agg(["mean", "size"])
    ax.bar(t.index.astype(str), 100 * t["mean"], color=AZUL, width=0.6)
    ax.axhline(base, color=CINZA, linestyle="--", linewidth=1)
    for i, (v, n) in enumerate(zip(100 * t["mean"], t["size"])):
        ax.text(i, v + 0.8, f"{v:.0f}%", ha="center", fontsize=9)
    ax.set_title(titulo); ax.tick_params(axis="x", labelrotation=20)
eixos[0].set_ylabel("% que chegou longe"); eixos[0].yaxis.set_major_formatter(PercentFormatter())
eixos[-1].text(0.02, base + 1, f"média {base:.0f}%", color=CINZA, fontsize=8, transform=eixos[-1].get_yaxis_transform())
salvar_figura(fig, "copinha_taxas")
plt.show()
"""),
    md("""
- **Minutos** são o sinal mais forte: quem jogou 450+ minutos nas fases finais chegou longe muito mais que quem quase não jogou.
- **Time da Série A** na Copinha: a estrutura do clube pesa.
- **Mais novo** chega mais longe: jogar a Copinha com 17–18 anos é sinal de talento acima da idade.
- **Ano:** 2018 parece melhor porque só tem titulares registrados; 2023 parece pior porque esses garotos tiveram só 3 temporadas
  para chegar (dado **censurado**: o desfecho ainda não aconteceu). Nenhum dos dois é efeito real.

## 6. Variáveis

| Entra | Por quê |
|---|---|
| idade, minutos, % titular, fase máxima, nº de Copinhas | o que se via no torneio |
| gols por 90 (0 abaixo de 90 min) | produção, sem inflar amostra pequena |
| time da Série A, trimestre de nascimento, setor | contexto |

**Saiu:** altura (vazamento, seção 3). **Cuidado não resolvido:** o setor também vem do perfil atual (posição de hoje), mas está preenchido para todos e muda pouco.

## 7. Modelo x modelo burro

Regressão logística (dá peso a cada sinal e é fácil de explicar) contra o **modelo burro**, que dá a todos a mesma chance (13%).
Validação cruzada em 5 partes: cada jogador é previsto por um modelo que não o viu.
"""),
    py(r"""
X = matriz(x, BASE)
p = cross_val_predict(modelo(), X, y, cv=cv, method="predict_proba")[:, 1]
p0 = cross_val_predict(DummyClassifier(strategy="prior"), X, y, cv=cv, method="predict_proba")[:, 1]
x["prob"] = p
k = int(round(0.1 * len(x)))
pd.DataFrame({"medida": ["AUC (0,5 = sorte)", "Brier (menor = melhor)", "% que chegou longe entre os 10% mais bem avaliados"],
              "modelo": [round(roc_auc_score(y, p), 3), round(brier_score_loss(y, p), 4), round(100 * x.nlargest(k, "prob").chegou_longe.mean(), 1)],
              "modelo burro": [round(roc_auc_score(y, p0), 3), round(brier_score_loss(y, p0), 4), round(100 * y.mean(), 1)]})
"""),
    md("""
## 8. Validação no tempo

A validação cruzada mistura anos. O teste mais honesto é o do uso real: **treinar nas Copinhas de 2018–2020 e prever 2022–2023**,
como se estivéssemos em 2021 olhando para frente.
"""),
    py(r"""
antigo = (x.primeira_copinha <= 2020).to_numpy()
m = modelo().fit(X[antigo], y[antigo])
pt = m.predict_proba(X[~antigo])[:, 1]
kt = int(round(0.1 * (~antigo).sum()))
top = np.argsort(-pt)[:kt]
print(f"teste 2022–2023: {(~antigo).sum():,} jogadores | AUC {roc_auc_score(y[~antigo], pt):.3f} | "
      f"chegaram longe: {100 * y[~antigo].mean():.1f}% no geral x {100 * y[~antigo][top].mean():.1f}% nos 10% mais bem avaliados".replace(",", "."))
"""),
    md("""
Treinado só no passado, o modelo mantém o desempenho nas Copinhas seguintes. Os 10% que ele mais indica chegaram longe 4 vezes mais que a média.

## 9. Resultado

**Pesos** (variáveis padronizadas: comparáveis entre si; positivo = aumenta a chance):
"""),
    py(r"""
m = modelo().fit(X, y)
pesos = pd.Series(m[-1].coef_[0], index=X.columns).sort_values()
pesos = pesos[~pesos.index.str.startswith(("tri_", "setor_"))]
fig, ax = plt.subplots(figsize=(6.5, 3.4))
ax.barh(pesos.index, pesos.values, color=np.where(pesos > 0, AZUL, CINZA), height=0.6)
ax.axvline(0, color="#5f6368", linewidth=0.8)
ax.set_xlabel("peso no modelo (azul aumenta a chance, cinza diminui)")
salvar_figura(fig, "copinha_pesos")
plt.show()
"""),
    md("""
Time da Série A e idade pesam mais; minutos, titularidade e ir longe no torneio vêm em seguida. Mais Copinhas disputadas pesa contra
(quem precisou de várias edições era, em geral, mais velho para a categoria).

**Calibração:** quando o modelo diz 30%, chegam uns 30%?
"""),
    py(r"""
x["faixa_prob"] = pd.qcut(x.prob, 10, labels=False) + 1
cal = x.groupby("faixa_prob").agg(previsto=("prob", "mean"), real=("chegou_longe", "mean"), jogadores=("prob", "size"))
fig, ax = plt.subplots(figsize=(5, 4.6))
ax.plot([0, 0.6], [0, 0.6], color=CINZA, linestyle="--", linewidth=1, label="calibração perfeita")
ax.plot(cal.previsto, cal.real, color=AZUL, marker="o", markersize=8, markeredgecolor="white", linewidth=2, label="modelo (10 grupos)")
ax.xaxis.set_major_formatter(PercentFormatter(1)); ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.set_xlabel("chance prevista"); ax.set_ylabel("chegou longe de verdade"); ax.legend(frameon=False)
salvar_figura(fig, "copinha_calibracao")
plt.show()
"""),
    md("""
A lista completa (com clube atual e a chance que o modelo dava na época) está em `relatorios/copinha_onde_estao.xlsx`.

## 10. Limites

- **Censura:** os garotos de 2022–2023 ainda podem chegar; o desfecho deles vai mudar.
- **2018** tem quase só titulares registrados.
- **Não há estatística individual de base** (passes, duelos): o modelo vê trajetória, idade, time e minutos — não o futebol jogado.
- **Setor e altura vêm do perfil de hoje.** A altura saiu; o setor ficou (preenchido para todos), mas é a posição atual.
- É um **filtro para olhar primeiro**, não um veredito: 13% chegam longe na média; mesmo entre os mais bem avaliados, metade não chega.
"""),
])



# ---------------------------------------------------------------- Passo 02
salvar("Passo_02_base_do_cruzeiro_contratados_x_formados.ipynb", [
    md("""
# Passo 02 — A base do Cruzeiro: os contratados avançam?

**Grupo A:** 49 jogadores contratados para a base desde 29/04/2024. **Grupo B:** 83 que já estavam na base e tiveram 10 jogos ou mais no sub-20.
**Escada:** só base → relacionado no profissional → estreou → chegou a 500 minutos → virou titular (5 jogos ou mais).

**Atenção antes de comparar:** os dois grupos não estão na mesma idade.
- No grupo A, **32 dos 49 vieram para o sub-17** (garotos de 15 a 17 anos, ainda a 2 ou 3 anos da idade de subir) e só 17 para o sub-20.
- O grupo B foi escolhido por já ter 10 ou mais jogos no **sub-20**, ou seja, já estava na porta do profissional.
- Por isso os gráficos separam o grupo A em **sub-17** e **sub-20**: a comparação mais justa com o grupo B é a dos contratados para o sub-20.
- Quase metade do grupo A (23) já saiu do clube, e a exposição mediana é de 19 meses (o grupo B é medido por 31 meses, desde 29/04/2024).
"""),
    py(INICIO),
    md("""
## Jogos da base (sub-17, sub-20 e outros) por ano

Esta é a tabela que alimenta o segundo modelo. Hoje ela cobre **só 2024, 2025 e 2026**: só a gestão Pedrinho.
"""),
    py(r"""
b = pd.read_csv(D / "brutos" / "ogol_jogos_base_todos.csv", parse_dates=["data"])
b["ano"] = b.data.dt.year
# siglas do ogol -> nome (conferido pelos times e pelas datas de cada sigla)
COMPETICOES = {"S20": "Brasileiro Sub-20", "S17": "Brasileiro Sub-17", "CSP": "Copinha (Copa São Paulo, janeiro)",
               "D1": "1ª divisão (Série A ou liga principal de outro país)", "D2": "2ª divisão de outro país (Portugal, Japão...)",
               "SB": "Série B do Brasil"}
top = b.competicao.value_counts().head(6).index
t = (b[b.competicao.isin(top)].groupby(["ano", "competicao"]).size().unstack(fill_value=0)
     .reindex(columns=list(COMPETICOES)).rename(columns=COMPETICOES))
ax = t.plot.bar(stacked=True, figsize=(10, 4.5), rot=0, colormap="tab20c", width=0.6)
ax.set_ylabel("Participações em jogos\n(1 jogador em 1 jogo = 1)"); ax.set_xlabel("ano")
ax.set_title("Jogos dos 129 garotos da base por ano e competição")
ax.legend(title="Competição", bbox_to_anchor=(1.01, 1), loc="upper left", frameon=False)
plt.show()
print(f"{b.jogador.nunique()} jogadores | {len(b)} linhas jogador-jogo | de {b.data.min():%d/%m/%Y} a {b.data.max():%d/%m/%Y}")
print("Linhas com nota do ogol: sub-20 {:.0%}, sub-17 {:.0%}".format(b[b.competicao == "S20"].nota.notna().mean(), b[b.competicao == "S17"].nota.notna().mean()))
"""),
    md("""
**Como ler:** cada barra soma as participações em jogos dos 129 garotos (grupos A e B) naquele ano. Um garoto num jogo conta 1;
10 garotos no mesmo jogo contam 10. A maior parte é **Brasileiro Sub-20 e Sub-17**; a **Copinha** aparece no começo de cada ano.
**1ª e 2ª divisão** são jogos no profissional: do Cruzeiro na Série A e de garotos emprestados ou vendidos (Santa Clara, Feirense...).
A **Série B** é de garotos emprestados a times como Avaí, América Mineiro e Athletico. 2026 vai até 15/12.
Só as 6 competições com mais jogos aparecem; as outras (estaduais, amistosos, torneios internacionais) somam 9% das linhas.
"""),
    md("""
## Até que ano dá para voltar com a base do Cruzeiro?

Sondagem feita no ogol em 17/12/2026: soma de **minutos** na página "Jogadores" da equipe, por temporada. Onde a soma é zero ou muito baixa, o ogol só guarda jogos e gols (sem minutos).
Para o jogo a jogo de um jogador, o ogol tem a mesma profundidade (testado em 2019).
"""),
    py(r"""
sond = pd.DataFrame({
    "ano": [2013, 2016, 2017, 2018, 2019, 2021, 2022, 2023],
    "Sub-20": [990, 5402, 17755, 32225, 47490, 32590, 45666, 43178],
    "Sub-17": [0, 0, 0, 3842, 25582, 31031, 30568, 29461],
}).set_index("ano")
ax = sond.plot.bar(figsize=(8, 4), rot=0, color=["#1565c0", "#ef6c00"])
ax.set_ylabel("Minutos somados no elenco"); ax.set_title("Cobertura de minutos do ogol nas categorias de base do Cruzeiro")
ax.axhline(20000, ls="--", c="gray", lw=1); ax.text(7.45, 20500, "20 mil: cobertura boa", ha="right", fontsize=8)
plt.show()
"""),
    md("""
**Leitura:** sub-20 com minutos confiáveis a partir de **2018** (2017 parcial); sub-17 a partir de **2019** (2018 parcial).
Isso dá cerca de **seis temporadas de história** antes da gestão Pedrinho (2018 a 2023) para ver quem da base chegou ao profissional.

**Faltam ainda:** um jeito de saber se cada jogador antigo era "contratado" ou "formado na casa" (as páginas de transferências do ogol de 2018 a 2023 resolvem isso), a data de nascimento (para a idade em cada jogo) e o desfecho de cada um (minutos no profissional, venda, valor de mercado).
"""),
    py(r"""
b = ler("base_metricas.csv")
b["Jogador"] = codigos(b.Jogador, contexto="Base do Cruzeiro")       # publica por código, não por nome
GRUPOS = ["A: contratados para o sub-17", "A: contratados para o sub-20", "B: já estavam (10+ jogos no sub-20)"]
b["Grupo (nome)"] = np.where(b.Grupo == "B", GRUPOS[2], np.where(b.Categoria == "S17", GRUPOS[0], GRUPOS[1]))
ordem = ["Só base", "Relacionado no profissional", "Estreou no profissional", "Chegou a 500 minutos", "Virou titular"]
t = pd.crosstab(b["Grupo (nome)"], b["Degrau (nome)"]).reindex(index=GRUPOS, columns=ordem, fill_value=0)
cores_degrau = dict(zip(ordem, plt.cm.YlGnBu(np.linspace(0.08, 1, len(ordem)))))
fig, ax = plt.subplots(figsize=(13, 9))
t.plot.barh(stacked=True, color=[cores_degrau[k] for k in ordem], ax=ax, width=0.3, edgecolor="white")
for i, (g, l) in enumerate(t.iterrows()):
    ax.text(l.sum() + 1, i, f"{int(l.sum())} jogadores", va="center", fontsize=8)
    # quem subiu algum degrau: nomes logo abaixo da barra, do degrau mais alto para o mais baixo
    y = i - 0.22
    for k in ordem[:0:-1]:
        nomes = sorted(b[(b["Grupo (nome)"] == g) & (b["Degrau (nome)"] == k)].Jogador)
        if nomes:
            ax.text(0, y, f"{k} ({len(nomes)}): " + ", ".join(nomes), fontsize=7.5, va="top", color="#263238",
                    bbox=dict(boxstyle="round,pad=0.2", fc=cores_degrau[k], ec="none", alpha=0.25))
            y -= 0.09
ax.set_ylim(-0.75, len(t) - 0.5); ax.set_xlim(0, t.sum(axis=1).max() * 1.12)
ax.set_xlabel("Jogadores"); ax.set_ylabel("")
ax.set_title("Até onde cada grupo chegou na escada (o grupo A separado pela categoria em que chegou; código de quem subiu ao menos um degrau)", fontsize=11)
ax.legend(title="Degrau mais alto", loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
plt.show()
print((t.div(t.sum(axis=1), axis=0) * 100).round(0).astype(int).astype(str) + "%")
"""),
    md("**Legenda:** os percentuais acima são a fração de cada grupo em cada degrau (soma 100% por linha). Abaixo, quem subiu ao menos um degrau, com os números no profissional do Cruzeiro."),
    py(r"""
col = ["Grupo (nome)", "Jogador", "Categoria", "Degrau (nome)", "Relacionado no profissional (jogos)", "Jogos no profissional",
       "Minutos no profissional", "Jogos como titular no profissional", "Saída do sub-20"]
quem = b[b["Degrau (nome)"] != "Só base"].assign(_o=lambda x: x["Degrau (nome)"].map({k: i for i, k in enumerate(ordem)}))
quem.sort_values(["Grupo (nome)", "_o", "Minutos no profissional"], ascending=[True, False, False])[col].fillna("").reset_index(drop=True)
"""),
    md("""
**Por que o grupo A está tão baixo?** Antes de concluir que contratar para a base não funciona, veja a composição do grupo A:
a maioria veio para o **sub-17** (garotos de 15 a 17 anos, que ainda têm 2 ou 3 anos até a idade de subir) e quase metade já saiu do clube.
O grupo B foi filtrado por quem tinha 10 ou mais jogos no sub-20, ou seja, já estava perto da idade de subir.
"""),
    py(r"""
a = b[b.Grupo == "A"].copy()
a["Saiu do clube"] = a["Saída do sub-20"].fillna("").ne("").map({True: "saiu", False: "está no clube"})
display(pd.crosstab([a.Categoria, a["Saiu do clube"]], a["Degrau (nome)"]).reindex(columns=ordem, fill_value=0).assign(Total=lambda x: x.sum(axis=1)))
print(f"Grupo A: {len(a)} jogadores | sub-17: {(a.Categoria == 'S17').sum()} | sub-20: {(a.Categoria == 'S20').sum()} | já saíram: {(a['Saiu do clube'] == 'saiu').sum()}"
      f" | meses de exposição (mediana): {a['Meses de exposição'].median():.0f}")
"""),
    py(r"""
fig, ax = plt.subplots(figsize=(10, 6))
for g, cor in zip(GRUPOS, ["#ffb74d", "#e65100", "#1565c0"]):
    x = b[b["Grupo (nome)"] == g]
    ax.scatter(x["Meses de exposição"], x["Minutos na base"], s=40, c=cor, alpha=.8, label=f"{g} ({len(x)})")
    # nome só de quem estreou no profissional; no grupo B todos têm a mesma exposição, então os nomes alternam de lado
    # e são empurrados para não encavalar
    ult = {1: -1e9, -1: -1e9}
    for k, (_, l) in enumerate(x[x["Degrau (nome)"].isin(ordem[2:])].sort_values("Minutos na base").iterrows()):
        lado = 1 if (not g.startswith("B") or k % 2 == 0) else -1
        yt = max(l["Minutos na base"], ult[lado] + 260)
        ult[lado] = yt
        ax.annotate(l.Jogador, (l["Meses de exposição"], l["Minutos na base"]), xytext=(l["Meses de exposição"] + lado * 0.6, yt),
                    textcoords="data", fontsize=7, va="center", ha="left" if lado > 0 else "right",
                    arrowprops=dict(arrowstyle="-", color="lightgray", lw=0.6))
ax.set_xlabel("Meses de exposição (desde a chegada ou desde 29/04/2024)"); ax.set_ylabel("Minutos na base")
ax.set_title("Exposição e minutos na base (com código: estreou no profissional)"); ax.legend(fontsize=8)
plt.show()
"""),
    md("## Os contratados por ano de chegada"),
    py(r"""
a = b[b.Grupo == "A"]
t = pd.crosstab([a["Ano de chegada"].astype("Int64"), a.Categoria.map({"S17": "sub-17", "S20": "sub-20"})],
                a["Degrau (nome)"]).reindex(columns=ordem, fill_value=0)
t["Total"] = t.sum(axis=1)
t
"""),
    md("## Ritmo recente da base (últimos 182 dias contra os 182 anteriores)"),
    py(r"""
r = ler("ritmo_base.csv")
t = pd.crosstab(r["Tendência"], r.Grupo)
t.loc[t.sum(axis=1).sort_values().index].plot.barh(figsize=(9, 5), color=["#ef6c00", "#1565c0"])
plt.xlabel("Jogadores"); plt.title("Tendência dos jogadores da base por grupo (A = contratados, B = já estavam)")
plt.show()
"""),
    md("""
**Atenção:** quem aparece como "jogando em outro clube" saiu do Cruzeiro; o ritmo dele já não é medido contra o Cruzeiro. Contratados há menos de 12 meses (17 do grupo A) ainda não têm janela completa.
O grupo B é mais velho de casa e tem mais tempo de exposição: a comparação A x B é **descritiva** e precisa de ajuste por tempo (idade de entrada, meses de exposição) antes de virar conclusão.
"""),
])


# ---------------------------------------------------------------- Passo 03
salvar("Passo_03_selecao_de_base.ipynb", [
    md("""
# Passo 03 — Seleção de base é sinal de sucesso?

Para cada jogador, o ogol lista os jogos por **seleções** (página "equipes"): principal e de base (S15, S17, S20, S23).
Pergunta: entre os 461 que passaram pelo sub-17/sub-20 do Cruzeiro de 2018 a 2026, **quem jogou por seleção de base chega mais longe** (Série A 2026 ou Europa forte)?

**Cuidados:** "foi à seleção" = pelo menos 1 jogo registrado no ogol (convocação sem entrar em campo não conta). O mercado de hoje é provisório
(Série A = 20 clubes de 2026; Europa forte = Inglaterra, Espanha, Itália, Alemanha, França, Portugal, Holanda; Portugal inclui divisões de baixo).
Jogadores de 2024 a 2026 ainda são muito novos: entram numa conta à parte.
"""),
    py(INICIO + r"""
t = ler("base_historica_hoje.csv")
t["Jogador"] = codigos(t.Jogador, t.ogol, "Base do Cruzeiro")       # publica por código, não por nome
t["Geração"] = np.where(t["Último ano na base"] <= 2023, "Saiu da base até 2023", "Na base em 2024-2026")
t["Chegou longe"] = t["Mercado (provisório)"].isin(["Série A 2026", "Europa: mercado forte"])
# 'Série A 2026' inclui garotos só inscritos no profissional do Cruzeiro: exige 5+ jogos na temporada
t["Chegou longe (5+ jogos)"] = t["Chegou longe"] & (t["Jogos na temporada mais recente"].fillna(0) >= 5)
t["Seleção de base"] = t["Foi à seleção de base?"]
print(t.groupby(["Geração", "Seleção de base"]).size().unstack().to_string())
"""),
    md("## Quem foi à seleção de base chega mais longe?"),
    py(r"""
from scipy.stats import fisher_exact
linhas = []
for ger, g in t.groupby("Geração"):
    for alvo in ["Chegou longe", "Chegou longe (5+ jogos)"]:
        tab = pd.crosstab(g["Seleção de base"], g[alvo]).reindex(index=["Sim", "Não"], columns=[True, False], fill_value=0)
        odds, p = fisher_exact(tab.values)
        for sel in ["Sim", "Não"]:
            n = tab.loc[sel].sum()
            linhas.append({"Geração": ger, "Critério": alvo, "Seleção de base": sel, "Jogadores": n,
                           "Chegaram": tab.loc[sel, True], "% que chegou": round(100 * tab.loc[sel, True] / n, 1) if n else np.nan, "p (Fisher)": round(p, 3)})
res = pd.DataFrame(linhas)
display(res)
fig, ax = plt.subplots(figsize=(9, 4))
x = res[res["Critério"] == "Chegou longe (5+ jogos)"]
sns.barplot(data=x, x="Geração", y="% que chegou", hue="Seleção de base", hue_order=["Sim", "Não"], palette={"Sim": "#1f4e79", "Não": "#b0b7c3"}, ax=ax)
for c in ax.containers:
    ax.bar_label(c, fmt="%.0f%%", padding=2)
ax.set_ylabel("% hoje na Série A ou Europa forte (5+ jogos)"); ax.set_xlabel("")
ax.set_title("Base do Cruzeiro: foi à seleção de base x onde está hoje"); ax.legend(title="Jogou por seleção de base")
plt.show()
"""),
    md("""
**Como ler:** cada barra é a % de jogadores daquele grupo que hoje joga (5+ jogos na temporada) na Série A 2026 ou num mercado forte da Europa.
*p (Fisher)* < 0,05 = a diferença entre quem foi e quem não foi à seleção dificilmente é acaso.
"""),
    md("## Onde estão hoje os que jogaram por seleção de base"),
    py(r"""
cols = ["Jogador", "Idade hoje", "Posição", "Seleção de base (categorias)", "Clube hoje (ogol)", "País do clube", "Mercado (provisório)",
        "Jogos na temporada mais recente", "Jogos pelo Cruzeiro profissional", "Jogos pela seleção principal"]
t[t["Seleção de base"] == "Sim"].sort_values(["Mercado (provisório)", "Jogos na temporada mais recente"], ascending=[True, False])[cols]
"""),
])


# ---------------------------------------------------------------- Passo 04
salvar("Passo_04_copinha_modelo_ampliado.ipynb", [
    md("""
# Passo 04 — Copinha ampliada: todas as fases, 2015 a 2026, e a pré-lista 2027

**Pergunta:** com o que se via na Copinha, dá para apontar quem vai chegar longe, e com que confiança?

**"Chegou longe em até 3 temporadas"** = alguma temporada com **15+ jogos** num clube da Série A daquele ano ou de liga forte da Europa
(Inglaterra, Espanha, Itália, Alemanha, França, Portugal, Holanda), no ano da última Copinha dele ou nos 2 seguintes.
Times B e times de base não contam. A janela é igual para todas as edições: assim a Copinha de 2023 não sai prejudicada por ser recente.

**O que mudou em relação ao Passo 01:** todas as fases (não só as finais), 11 edições, assistências, força recente do clube,
peso nos minutos do time e jogos profissionais antes da Copinha.

| Etapa | Seção |
|---|---|
| 1. Coleta | 2.293 jogos do ogol, 2015 a 2026 |
| 2. Tratamento | leitor da escalação, histórico do clube, desfecho |
| 3. Nulos | o que falta e por quê |
| 4. Outliers | gols por 90 com poucos minutos; jogos profissionais |
| 5. Exploração | taxas por sinal |
| 6. Variáveis | antigas x novas |
| 7. Modelo x modelo burro | e x a melhor variável sozinha |
| 8. Validação no tempo | treina em 2017-2020, testa em 2022-2023; sorte ou sinal? AUPRC e teste de balanceamento |
| 9. Resultado | pesos, calibração e a pré-lista 2027 |
| 10. Limites | |
"""),
    py(INICIO + r"""
from src import copinha_modelo as cm

AZUL, CINZA, LARANJA = "#1a73e8", "#9aa0a6", "#e8710a"
d = cm.carregar()                                                    # 1 linha por jogador com perfil no ogol
d["codigo"] = codigos(d.nome, d.link, "Copinha")                     # publica por código; nomes só na planilha local
jogos = pd.read_parquet(D / "tratados" / "copinha_ampliada_jogos.parquet")   # 1 linha por jogador por jogo
print(f"{len(d):,} jogadores com perfil | {jogos.jogo.nunique():,} jogos | {jogos.ano.nunique()} edições".replace(",", "."))
"""),
    md("""
## 1. Coleta

Fonte: ogol (páginas públicas, robots.txt respeitado, pausa de 3 s entre páginas), scripts `ogol_copinha.py` e `copinha_tabela_ampliada.py`.
De cada jogo: escalação (titulares e reservas) e o texto dos lances. De cada jogador: perfil e carreira por temporada.
Em 2026 o ogol só listava a última rodada da 1ª fase nas páginas de grupo; os outros 128 jogos vieram do calendário da edição.
"""),
    py(r"""
por_jogo = jogos.drop_duplicates("jogo")
cob = por_jogo.groupby("ano").agg(jogos=("jogo", "size"), placar_confere=("placar_confere", "mean"))
cob["jogadores"] = jogos.groupby("ano").link.nunique()
cob["placar_confere"] = (100 * cob.placar_confere).round(1)
cob.rename(columns={"placar_confere": "% jogos em que os gols lidos batem com o placar"})
"""),
    md("""
- **2015 e 2016** têm poucas escalações completas no ogol (gols batem em ~35% dos jogos): ficam **fora do modelo**.
- **2017** perdeu 46 jogos da 1ª fase; **2018** tem quase só titulares. Ficam no treino, com esse aviso.
- **2019 a 2026**: gols batem com o placar em 99,6 a 100% dos jogos.

## 2. Tratamento

- **Escalação → números.** Texto do tipo `7 46'` (entrou aos 46), `8 78'` (saiu aos 78), minuto sem letra = gol, `(pen.)` = pênalti,
  `(g.c.)` = gol contra (vai para o adversário), minutos depois da letra `B` = assistências.
- **Placar antes de cada gol** (perdendo, empatando, ganhando), montado pela ordem dos gols do jogo.
- **Força recente do clube na Copinha:** média de (fase atingida + 1) nas **2 edições anteriores**, com 0 quando o clube não jogou.
  0 = não jogou nenhuma; 1 = caiu na 1ª fase; 7 = foi à final. Vem do título de todos os jogos, então não falta para ninguém.
- **Fase atingida:** também vem do título de todos os jogos (corrigido em 23/12/2026). Antes vinha só dos jogos com escalação, e 19 campanhas
  de 2017 e 2018 ficavam abaixo da fase real. A correção mudou a fase de 116 garotos de 2017 a 2023, e nenhuma nota da pré-lista mudou mais de 0,8 ponto.
- **Desfecho:** temporadas da carreira a partir do ano da última Copinha. Jogos **antes** dela viram sinal (`jogos profissionais antes`).
"""),
    py(r"""
base = d[d.ultima_copinha.between(2015, 2026)]
des = base.groupby("ultima_copinha").agg(jogadores=("link", "size"), em_3_temporadas=(cm.ALVO, "mean"),
                                          ate_hoje=("chegou_longe", "mean"), temporadas_observadas=("anos_de_observacao", "first"))
des[["em_3_temporadas", "ate_hoje"]] = (100 * des[["em_3_temporadas", "ate_hoje"]].astype(float)).round(1)
des.rename(columns={"em_3_temporadas": "% chegou longe em 3 temporadas", "ate_hoje": "% chegou longe até hoje"})
"""),
    md("""
**Por que o alvo é "em 3 temporadas":** "até hoje" cai de 14% (2017) para 0,4% (2026) só porque os mais novos tiveram menos tempo.
Com a janela fixa de 3 temporadas, 2017 a 2023 ficam comparáveis (6,6% a 4,3%). 2025 e 2026 ainda não completaram as 3 temporadas:
não entram no treino nem no teste, só recebem nota. 2024 fecha a janela só quando a temporada europeia 2026/27 acabar.

## 3. Nulos
"""),
    py(r"""
mod = d[d.ultima_copinha.between(cm.TREINO[0], cm.TESTE[1])]
cols = ["idade_na_copinha", "trimestre_nascimento", "setor", "hist_clube", "gols_p90", "assistencias_p90", "pct_minutos_time", "jogos_prof_antes"]
nul = pd.DataFrame({"% vazio": (100 * mod[cols].isna().mean()).round(1)})
nul["% vazio (chegou longe)"] = (100 * mod[mod[cm.ALVO] == True][cols].isna().mean()).round(1)
nul["% vazio (não chegou)"] = (100 * mod[mod[cm.ALVO] == False][cols].isna().mean()).round(1)
nul
"""),
    md("""
- **Gols e assistências por 90** vazios = jogou menos de 90 minutos na Copinha (de propósito: ver seção 4). No modelo, viram 0.
  O vazio é maior em quem não chegou, mas isso é informação da época (pouco minuto), não do futuro.
- **Idade e trimestre** faltam em 0,1% (perfil sem data): recebem a mediana.
- **Histórico do clube** não falta: na primeira versão (só jogos com escalação) faltava para 30%, quase todo 2017.
- **Altura ficou fora**, como no Passo 01: vem do perfil de hoje e é preenchida quando o jogador vira profissional (vazamento).

## 4. Outliers
"""),
    py(r"""
o = mod.assign(faixa_minutos=pd.cut(mod.minutos, [-1, 0, 89, 270, 2000], labels=["0", "1-89", "90-270", "271+"]))
pd.DataFrame({"jogadores": o.groupby("faixa_minutos", observed=True).size(),
              "gols por 90 sem corte (máximo)": (90 * o.gols / o.minutos.where(o.minutos > 0)).groupby(o.faixa_minutos, observed=True).max().round(1),
              "gols por 90 usado (máximo)": o.groupby("faixa_minutos", observed=True).gols_p90.max().round(2),
              "jogos profissionais antes (máximo)": o.groupby("faixa_minutos", observed=True).jogos_prof_antes.max()})
"""),
    md("""
- **Gols por 90 com poucos minutos explode** (1 gol em 10 minutos = 9 por 90). Por isso só é calculado com **90+ minutos**;
  abaixo disso fica vazio e o modelo usa 0.
- **Jogos profissionais antes** vai de 0 a 81 (garoto que já era do profissional e voltou para a Copinha). No modelo entra em **log**,
  para um caso de 81 jogos não puxar a régua sozinho. Minutos também entram em log.

## 5. Exploração

Taxa de quem chegou longe em 3 temporadas, nas Copinhas de 2017 a 2023, por sinal.
"""),
    py(r"""
fig, axs = plt.subplots(1, 3, figsize=(14, 3.8), sharey=True)
faixas = pd.cut(mod.hist_clube, [-0.1, 0, 1, 2, 3, 8], labels=["0", "até 1", "1-2", "2-3", "3+"])
for ax, (grupo, titulo) in zip(axs, [(faixas, "força do clube na Copinha (2 ed. antes)"),
                                     (mod.fase_maxima, "fase que o time atingiu (0 = 1ª fase, 6 = final)"),
                                     (mod.time_da_serie_a.map({True: "Série A", False: "fora da Série A"}), "clube da Série A naquele ano")]):
    t = mod.groupby(grupo, observed=True)[cm.ALVO].agg(["mean", "size"])
    ax.bar(t.index.astype(str), t["mean"], color=AZUL, width=0.6)
    for i, (m, n) in enumerate(zip(t["mean"], t["size"])):
        ax.text(i, m + 0.004, f"{m:.0%}\n(n={n:,})".replace(",", "."), ha="center", fontsize=8)
    ax.set_title(titulo, fontsize=10); ax.yaxis.set_major_formatter(PercentFormatter(1)); ax.grid(axis="x", visible=False)
axs[0].set_ylabel("chegou longe em 3 temporadas")
fig.tight_layout(); salvar_figura(fig, "copinha_ampliada_taxas"); plt.show()

print(mod.groupby("setor")[cm.ALVO].mean().mul(100).round(1).rename("% por setor").to_string())
"""),
    md("""
- **O clube pesa muito:** de 1,3% (clube que não jogou as 2 Copinhas anteriores) a 17,6% (clube que costuma ir longe).
- **Fase atingida e Série A** contam a mesma história: garoto de time grande que vai longe na Copinha tem mais vitrine e mais caminho.
- **Goleiro** chega bem menos em 3 temporadas (um titular por time, e goleiro amadurece mais tarde).

## 6. Variáveis

Tudo é medido **até a última Copinha** do garoto (nada do futuro).
"""),
    py(r"""
pd.DataFrame({"sinal": [cm.NOMES[c] for c in cm.TODAS],
              "grupo": ["Passo 01" if c in cm.ANTIGAS else "novo" for c in cm.TODAS]})
"""),
    md("""
## 7. Modelo x modelo burro e 8. Validação no tempo

**Treino:** últimas Copinhas de 2017 a 2020. **Teste:** 2022 e 2023 (não teve Copinha em 2021). O modelo nunca vê o teste.
Comparamos com o **modelo burro** (todo mundo com a mesma chance) e com a **melhor variável sozinha** (escolhida no treino).

- **AUC:** de 0,5 (sorteio) a 1 (separa perfeito). **Brier:** erro da chance prevista (menor é melhor).
- **AUPRC:** nota de 0 a 1 que só olha para quem chegou longe. O sorteio não faz 0,5, e sim a média do teste (0,043). Detalhes na seção 8b.
- **10% mais indicados:** se o clube olhasse só os 10% com maior nota, quantos chegaram longe.
"""),
    py(r"""
tr, te = cm.separar(d)
print(f"treino: {len(tr):,} garotos, {int(tr[cm.ALVO].sum())} chegaram longe | teste: {len(te):,}, {int(te[cm.ALVO].sum())}".replace(",", "."))
tab, prev = cm.comparar(d)
tab
"""),
    py(r"""
y = prev.y
media, baixo, alto, pct = cm.ganho_bootstrap(y, prev["logística, sinais novos"], prev["logística, sinais do Passo 01"])
print(f"Sinais novos x sinais do Passo 01: AUC +{media:.3f} (95%: {baixo:+.3f} a {alto:+.3f}); novos ganham em {pct:.0%} das reamostragens")
media, baixo, alto, pct = cm.ganho_bootstrap(y, prev["árvores com reforço, sinais novos"], prev["logística, sinais novos"])
print(f"Árvores x logística: AUC {media:+.3f} (95%: {baixo:+.3f} a {alto:+.3f})")

sorteio = cm.rotulos_sorteados(d, n=200)
real = tab.set_index("modelo").loc["logística, sinais novos", "AUC"]
fig, ax = plt.subplots(figsize=(7, 3.2))
ax.hist(sorteio, bins=25, color=CINZA, label="200 modelos treinados com o desfecho embaralhado")
ax.axvline(real, color=AZUL, linewidth=2, label=f"modelo real (AUC {real:.3f})")
ax.set_xlabel("AUC no teste (2022-2023)"); ax.set_ylabel("modelos"); ax.legend(frameon=False, fontsize=8)
salvar_figura(fig, "copinha_ampliada_sorteio"); plt.show()
print(f"maior AUC com desfecho embaralhado: {sorteio.max():.3f}")
"""),
    md("""
**Leitura:**

- O modelo com sinais novos chega a **AUC 0,811** no teste, contra 0,765 da melhor variável sozinha e 0,500 do modelo burro.
- Entre os **10% mais indicados, 23,5% chegaram longe**: 5,5 vezes a média (4,3%).
- **Os sinais novos ajudam pouco:** +0,014 de AUC e ganham em 94% das reamostragens, mas o intervalo de 95% encosta no zero (−0,002 a +0,031).
  Entre os 10% mais indicados, os dois conjuntos acertam quase igual (23,5% x 23,3%): o ganho está no meio da lista, não no topo.
- **As árvores com reforço não ganham da logística.** Fica a logística: mais simples, explicável, e os pesos se leem direto.
- **Não é sorte:** com o desfecho embaralhado, nenhum dos 200 modelos passou de 0,75 (o modelo de verdade fica em 0,81).
  (A nuvem cinza é larga porque um peso sorteado ainda "acerta" ou "erra" na direção dos sinais fortes.)

Mesmo teste com o desfecho **"até hoje"** (sem janela fixa), para conferir que a conclusão não depende da escolha do alvo:
"""),
    py(r"""
cm.comparar(d, alvo="chegou_longe")[0]
"""),
    md("""
Mesma ordem: logística com sinais novos (0,804) acima dos sinais do Passo 01 (0,795), da variável sozinha (0,747) e do burro.

## 8b. Poucos casos positivos: a AUPRC e o balanceamento

Só 5 de cada 100 garotos chegam longe: as classes são **desbalanceadas**. Isso pede dois cuidados.

**1. A medida.** O AUC também dá pontos por acertar quem *não* chega, que é quase todo mundo. A **AUPRC** (área da curva precisão x recall) só olha para quem chegou:

- **Recall:** de todos que chegaram longe, quantos o modelo achou.
- **Precisão:** dos que o modelo indicou, quantos chegaram longe.
"""),
    py(r"""
from sklearn.metrics import average_precision_score, precision_recall_curve

nome_so = tab.modelo[1]                                              # a melhor variável sozinha
fig, ax = plt.subplots(figsize=(7, 4.2))
for nome, cor, rotulo in [("logística, sinais novos", AZUL, "modelo"), (nome_so, LARANJA, "só a força do clube")]:
    precisao, recall, _ = precision_recall_curve(y, prev[nome])
    vale = recall >= 0.05                                            # com menos de 5% achados são poucos garotos: a linha só treme
    ax.plot(recall[vale], precisao[vale], color=cor, linewidth=2, label=f"{rotulo} (AUPRC {average_precision_score(y, prev[nome]):.3f})".replace("0.", "0,"))
ax.axhline(y.mean(), color=CINZA, linestyle="--", linewidth=1.5, label=f"sorteio ({y.mean():.3f})".replace("0.", "0,"))
ax.xaxis.set_major_formatter(PercentFormatter(1)); ax.yaxis.set_major_formatter(PercentFormatter(1)); ax.set_ylim(0, 1)
ax.set_xlabel("recall: de todos que chegaram longe, quantos foram achados")
ax.set_ylabel("precisão: dos indicados,\nquantos chegaram longe"); ax.legend(frameon=False)
salvar_figura(fig, "copinha_ampliada_precisao_recall"); plt.show()

media, baixo, alto, pct = cm.ganho_bootstrap(y, prev["logística, sinais novos"], prev["logística, sinais do Passo 01"], medida=average_precision_score)
print(f"Sinais novos x sinais do Passo 01: AUPRC {media:+.3f} (95%: {baixo:+.3f} a {alto:+.3f})")
"""),
    md("""
O modelo faz **0,306**, 7 vezes o sorteio (0,043) e o dobro da força do clube sozinha (0,153).

**Um cuidado:** por essa medida, os sinais do Passo 01 ficam na frente dos sinais novos (0,331 x 0,306), ao contrário do AUC.
A diferença cabe na sorte (o intervalo de 95% passa pelo zero), e com o desfecho "até hoje" a ordem se inverte (0,330 x 0,348).
Reforça a leitura da seção 7: os sinais novos ajudam pouco, e o que o modelo sabe já estava quase todo no Passo 01.

**2. O treino.** Uma ideia comum é **balancear**: fazer o treino ter o mesmo peso dos dois lados. Testamos quatro técnicas,
sempre só no treino (o teste fica com a proporção real):

- **class_weight='balanced':** cada garoto que chegou vale mais na conta.
- **Undersampling:** joga fora, por sorteio, a maioria dos que não chegaram.
- **Oversampling:** repete, por sorteio, os que chegaram.
- **SMOTE:** cria garotos inventados, parecidos com os que chegaram.

As três últimas dependem de sorteio: cada número é a média de 10 sorteios. Elas estão escritas em `copinha_modelo.py`, em poucas linhas,
e foram conferidas com a biblioteca `imbalanced-learn`.
"""),
    py(r"""
bal, y_bal = cm.prever_balanceado(d)
medidas_bal = cm.medir_balanceamento(bal, y_bal)
medidas_bal
"""),
    py(r"""
cm.ganho_balanceamento(bal, y_bal)                                   # diferença para o modelo atual
"""),
    py(r"""
diz, foi = medidas_bal.columns[-2:]
fig, ax = plt.subplots(figsize=(8, 3.4))
r = medidas_bal.iloc[::-1].reset_index(drop=True)
ax.hlines(r.index, r[foi], r[diz], color="#dadce0", linewidth=3, zorder=1)
ax.scatter(r[diz], r.index, color=LARANJA, marker="D", s=70, zorder=2, label="chance que o modelo diz")
ax.scatter(r[foi], r.index, color=AZUL, s=80, zorder=2, label="chegaram de verdade")
for i, l in r.iterrows():
    ax.text(l[diz] + 2.5, i, f"{l[diz]:.0f}%", va="center", fontsize=9); ax.text(l[foi] - 2.5, i, f"{l[foi]:.0f}%", va="center", ha="right", fontsize=9)
ax.set_yticks(r.index, r["técnica"]); ax.set_xlim(0, 100); ax.set_ylim(-0.6, len(r) - 0.4); ax.xaxis.set_major_formatter(PercentFormatter(100))
ax.set_xlabel("os 10% mais indicados de cada técnica, no teste (quanto mais perto os dois pontos, melhor)"); ax.grid(axis="y", visible=False)
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncols=2)
salvar_figura(fig, "copinha_ampliada_balanceamento"); plt.show()
"""),
    py(r"""
cm.corte_de_50(bal, y_bal)
"""),
    md("""
**Leitura: o modelo fica sem balancear.**

- **O acerto não melhora.** Com class_weight, oversampling e SMOTE, a diferença de AUC e de AUPRC cabe na sorte. O undersampling piora na média e muda muito de um sorteio para outro
  (AUPRC de 0,14 a 0,33): ele joga fora quase 90% do treino.
- **A chance deixa de ser verdadeira.** Entre os 10% mais indicados chegam de 20% a 25%. O modelo atual diz 28%; os balanceados dizem de 81% a 89%.
  Na pré-lista, a nota é lida como chance: ela precisa ser de verdade.
- **O recall alto é só outro corte.** Com "sim" a partir de 50%, o class_weight acha 69% dos que chegaram, contra 15% do modelo atual, porque marca 640 garotos em vez de 47.
  O modelo atual, marcando os mesmos 640, acha 68%. Para achar mais, basta olhar mais nomes da lista.

**Quando balancear faria sentido:** se o modelo tivesse que responder só "sim" ou "não" e deixar passar um caso custasse caro, como num exame médico.

## 9. Resultado

**Pesos** da logística (variáveis padronizadas, então dá para comparar o tamanho entre elas). Positivo = aumenta a chance.
"""),
    py(r"""
p = cm.pesos(d)
fig, ax = plt.subplots(figsize=(7, 6))
ax.barh(p.sinal, p.peso, color=[AZUL if v > 0 else LARANJA for v in p.peso], height=0.6)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("peso (azul = aumenta a chance; laranja = diminui)"); ax.grid(axis="y", visible=False)
salvar_figura(fig, "copinha_ampliada_pesos"); plt.show()
"""),
    md("""
- **Time da Série A, % titular e força do clube** são os maiores pesos.
- **Idade pesa contra:** com o resto igual, o garoto mais novo na Copinha tem mais chance.
- **Minutos (log) aparece negativo** porque anda junto com % titular e % dos minutos do time: os três dividem o mesmo efeito.
  Lidos juntos, jogar muito ajuda. Não leia um peso sozinho quando os sinais são parecidos.

**Calibração:** quando o modelo diz 20%, chegam uns 20%?
"""),
    py(r"""
cal = cm.calibracao(y, prev["logística, sinais novos"])
fig, ax = plt.subplots(figsize=(5, 4.6))
lim = cal[["previsto", "real"]].max().max() * 1.1
ax.plot([0, lim], [0, lim], color=CINZA, linestyle="--", linewidth=1, label="calibração perfeita")
ax.plot(cal.previsto, cal.real, color=AZUL, marker="o", markersize=8, markeredgecolor="white", linewidth=2, label="modelo (8 grupos, teste)")
ax.xaxis.set_major_formatter(PercentFormatter(1)); ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.set_xlabel("chance prevista"); ax.set_ylabel("chegou longe de verdade"); ax.legend(frameon=False)
salvar_figura(fig, "copinha_ampliada_calibracao"); plt.show()
cal.assign(previsto=lambda t: (100 * t.previsto).round(1), real=lambda t: (100 * t.real).round(1))
"""),
    md("""
Calibração boa: no grupo de maior nota o modelo previa 24,1% e chegaram 21,2% (um pouco otimista no topo). Nos grupos baixos, tudo fica perto de 1-2%.

### A pré-lista da Copinha 2027

**Quem entra:** jogou uma das 3 últimas Copinhas (2024-2026), ainda tem idade e ainda não chegou longe.
**Regra de idade:** em toda edição de 2016 a 2026 o mais velho nasceu em (ano − 21). Para 2027: **nascidos a partir de 2006**
(conferir no regulamento da FPF). **Nota:** modelo final treinado em 2017-2023, aplicado à última Copinha de cada garoto.
O elenco de 2027 ainda não saiu: quem não for inscrito simplesmente não aparece na Copinha.
"""),
    py(r"""
lista = cm.pre_lista(d, 2027)
lista.to_csv(R / "copinha_pre_lista_2027.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
print(f"{len(lista):,} garotos na pré-lista | chance 20%+: {(lista['chance_3t_%'] >= 20).sum()} | 10%+: {(lista['chance_3t_%'] >= 10).sum()}".replace(",", "."))
lista.head(20)[["codigo", "nascimento_ano", "setor", "time_copinha", "ultima_copinha", "fase_maxima", "pct_titular", "chance_3t_%", "por_que"]]
"""),
    md("""
O topo é dominado por **clubes grandes que foram longe em 2026** (Cruzeiro, Corinthians, Grêmio, São Paulo, Palmeiras).
É o que os dados dizem: o clube e a vitrine pesam mais que qualquer número individual que a Copinha mostra.
Por isso, a lista mais útil para um scout é a **de fora da Série A**, onde o garoto não tem o clube grande empurrando:
"""),
    py(r"""
garimpo = lista[~lista.time_da_serie_a].head(20)
fig, ax = plt.subplots(figsize=(8, 6.5))
r = garimpo.iloc[::-1]
ax.barh(r.codigo + " (" + r.time_copinha + ")", r["chance_3t_%"], color=AZUL, height=0.6)
for i, v in enumerate(r["chance_3t_%"]):
    ax.text(v + 0.3, i, f"{v:.0f}%", va="center", fontsize=8)
ax.set_xlabel("chance de chegar longe em até 3 temporadas (%)"); ax.grid(axis="y", visible=False)
ax.set_title("Pré-lista 2027: os 20 primeiros de clubes fora da Série A", fontsize=10)
salvar_figura(fig, "copinha_pre_lista_garimpo"); plt.show()
garimpo[["codigo", "nascimento_ano", "setor", "time_copinha", "ultima_copinha", "pct_titular", "gols", "assistencias", "chance_3t_%", "por_que"]]
"""),
    md("""
A pré-lista completa (com nome, link do ogol e o "por quê" de cada nota) está em `relatorios/copinha_pre_lista_2027.csv`.
**Publicação:** no notebook cada garoto aparece por **código** (J00001...). A tabela código → nome (`relatorios/quem_e_quem.csv`)
e as planilhas com nomes ficam só no computador do autor, fora do GitHub: muitos desses garotos são menores de idade.

## 10. Limites

- **A Copinha não mostra o futebol jogado.** Sem passes, duelos ou vídeo, o modelo vê trajetória: idade, clube, minutos, fase, gols.
  Ele diz **onde olhar primeiro**, não quem é bom. Mesmo entre os 10% mais indicados, 3 de cada 4 não chegam em 3 temporadas.
- **O clube pesa muito.** Parte do que o modelo "acerta" é a porta que o clube grande abre, não o talento do garoto.
- **Setor vem da posição de hoje** no perfil do ogol (a altura saiu por isso).
- **2017 e 2018 têm buracos** na coleta (ver seção 1). **2015-2016** ficaram fora.
- **Regra de idade de 2027** foi deduzida dos dados; conferir no regulamento.
- **Teste ao vivo:** a Copinha 2027 (2 a 25/01) e as temporadas 2027-2029 vão dizer se a pré-lista acertou.
"""),
])
