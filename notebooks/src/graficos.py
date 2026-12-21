"""Ajudantes de gráficos."""
from .config import IMAGENS


def salvar_figura(fig, nome, dpi=150):
    """Grava a figura em relatorios\\imagens\\<nome>.png (as figuras do README saem daqui)."""
    IMAGENS.mkdir(parents=True, exist_ok=True)
    fig.savefig(IMAGENS / f"{nome}.png", dpi=dpi, bbox_inches="tight")


def pontos_com_nomes(ax, d, x, y, ordem, cores, nome="Jogador", tamanho=70, fonte=7):
    """Pontos por grupo (como o stripplot do seaborn) com o nome de cada jogador ao lado.

    Dentro de cada grupo os pontos são ordenados pelo valor e alternam esquerda/direita; o nome vai para o lado de fora.
    Nomes do mesmo lado que ficariam encavalados são empurrados para cima (com um traço fino até o ponto)."""
    vals = d[y].dropna()
    folga = (vals.max() - vals.min()) * 0.05 if len(vals) > 1 else 1
    for i, g in enumerate(ordem):
        s = d[d[x] == g].dropna(subset=[y]).sort_values(y)
        ultimo = {-1: -1e9, 1: -1e9}
        for k, (_, l) in enumerate(s.iterrows()):
            lado = 1 if k % 2 == 0 else -1
            xi = i + lado * 0.07
            ax.scatter(xi, l[y], s=tamanho, color=cores[g], edgecolor="white", zorder=3)
            yt = max(l[y], ultimo[lado] + folga)
            ultimo[lado] = yt
            ax.annotate(str(l[nome]), (xi, l[y]), xytext=(i + lado * 0.16, yt), textcoords="data", fontsize=fonte,
                        ha="left" if lado > 0 else "right", va="center",
                        arrowprops=dict(arrowstyle="-", color="lightgray", lw=0.6) if yt != l[y] else None)
    ax.set_xticks(range(len(ordem)))
    ax.set_xticklabels(ordem)
    ax.set_xlim(-0.75, len(ordem) - 0.25)


def calor_com_nomes(ax, d, linhas, colunas, ordem_colunas, nome="Jogador", por_linha=2, fonte=7, cmap="Blues"):
    """Mapa de calor de contagem com os nomes dentro de cada quadrado. Devolve a tabela 'quem é quem' (nomes completos)."""
    import pandas as pd
    import seaborn as sns
    t = pd.crosstab(d[linhas], d[colunas]).reindex(columns=ordem_colunas, fill_value=0)
    grupos = d.groupby([linhas, colunas])[nome].apply(lambda s: sorted(s.astype(str)))
    rotulo = t.astype(object).copy()
    quem = t.astype(object).copy()
    for r in t.index:
        for c in t.columns:
            ns = grupos.get((r, c), [])
            partes = [", ".join(ns[k:k + por_linha]) for k in range(0, len(ns), por_linha)]
            rotulo.loc[r, c] = "\n".join([f"{t.loc[r, c]}"] + partes)
            quem.loc[r, c] = ", ".join(ns) if ns else "—"
    sns.heatmap(t, annot=rotulo, fmt="", cmap=cmap, cbar=False, linewidths=.5, ax=ax, annot_kws={"fontsize": fonte})
    return quem
