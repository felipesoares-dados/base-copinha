"""Segundo modelo: os jogadores contratados para a base estão avançando?

Entradas: dados/manuais/base_grupos.csv, dados/manuais/base_contratados.csv, dados/brutos/ogol_jogos_base_todos.csv,
          dados/brutos/ogol_valor_mercado_base.csv, dados/brutos/ogol_transferencias_s20.csv, dados/brutos/ogol_s20_elenco.csv
Saídas:   relatorios/base_metricas.csv e relatorios/base_metricas.xlsx

A "escada" mede até que degrau cada jovem chegou (posição em 17/12/2026):
  0 só base | 1 relacionado no profissional | 2 estreou | 3 chegou a 500 minutos | 4 virou titular (5 ou mais jogos como titular)
Grupo A = contratados para a base desde 29/04/2024. Grupo B = quem já estava no sub-20 (formados ou contratados antes), com 10 jogos ou mais.
Para comparar justo, cada jogador é medido desde a chegada (A) ou desde 29/04/2024 (B), e o grupo A é dividido pelo ano de chegada.
"""
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent.parent
HOJE = pd.Timestamp("2026-12-17")
INICIO = pd.Timestamp("2024-04-29")
BASE_COMP = {"S20", "S17", "CSP"}           # S20 = Brasileiro sub-20, S17 = Brasileiro sub-17, CSP = Copinha
DEGRAUS = ["Só base", "Relacionado no profissional", "Estreou no profissional", "Chegou a 500 minutos", "Virou titular"]


def main():
    grupos = pd.read_csv(PASTA / "dados" / "manuais" / "base_grupos.csv", sep=";")
    contrat = pd.read_csv(PASTA / "dados" / "manuais" / "base_contratados.csv", sep=";")
    jogos = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_jogos_base_todos.csv")
    merc = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_valor_mercado_base.csv")
    trf = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_transferencias_s20.csv")
    elenco = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_s20_elenco.csv")
    pos = elenco.drop_duplicates("link").set_index("link").posicao
    cheg_a = contrat.set_index("ogol").Chegada
    cat_a = contrat.set_index("ogol").Categoria
    cat_b = elenco.groupby("link").categoria.agg(lambda s: "+".join(sorted(set(s))))
    for tab, col in ((jogos, "ogol"), (merc, "link"), (trf, "link")):
        tab["jid"] = tab[col].astype("string").str.rstrip("/").str.split("/").str[-1]      # o número do jogador não muda, o nome na URL sim
    jogos["data"] = pd.to_datetime(jogos.data)
    merc["data"] = pd.to_datetime(merc.data)
    trf["data"] = pd.to_datetime(trf.data)
    linhas = []
    for g in grupos.to_dict("records"):
        link, nome = g["link"], g["jogador"]
        jid = link.rstrip("/").split("/")[-1]
        cheg = pd.to_datetime(cheg_a.get(link)) if g["grupo"] == "A" and link in cheg_a.index else None
        if nome == "Janderson (José)":
            cheg = pd.Timestamp("2024-12-26")          # compra definitiva; antes foi empréstimo (07/03/2024)
        ini = cheg if cheg is not None and pd.notna(cheg) else INICIO
        j = jogos[(jogos.jid == jid) & (jogos.data >= ini)]
        base = j[(j.equipe == "Cruzeiro") & j.competicao.isin(BASE_COMP)]
        base_u = base[~base.nao_utilizado]
        pro = j[(j.equipe == "Cruzeiro") & ~j.competicao.isin(BASE_COMP)]
        pro_u = pro[~pro.nao_utilizado]
        outros = j[(j.equipe != "Cruzeiro") & ~j.competicao.isin(BASE_COMP)]
        outros_u = outros[~outros.nao_utilizado]
        min_pro, tit_pro = int(pro_u.minutos.sum()), int(pro_u.titular.sum())
        degrau = 0
        if len(pro):
            degrau = 1
        if len(pro_u):
            degrau = 2
        if min_pro >= 500:
            degrau = 3
        if tit_pro >= 5:
            degrau = 4
        d_rel = pro.data.min() if len(pro) else None
        d_est = pro_u.data.min() if len(pro_u) else None
        saidas = trf[(trf.sentido == "saida") & (trf.jid == jid) & (trf.data >= ini)].sort_values("data")
        s = saidas.iloc[-1] if len(saidas) else None
        m = merc[(merc.jid == jid) & merc.data.notna() & (merc.data >= ini - pd.Timedelta(days=60))].sort_values("data")
        v0 = m.valor_eur.iloc[0] / 1e6 if len(m) else None
        v1 = m.valor_eur.iloc[-1] / 1e6 if len(m) else None
        meses = (HOJE - ini).days / 30.4
        linhas.append({
            "Grupo": g["grupo"], "Jogador": nome, "Categoria": cat_a.get(link) if g["grupo"] == "A" else cat_b.get(link), "Posição": pos.get(link), "Chegada" if g["grupo"] == "A" else "Medido desde": ini.date(),
            "Meses de exposição": round(meses, 1),
            "Jogos na base (S20, S17, Copinha)": len(base_u), "Minutos na base": int(base_u.minutos.sum()), "Gols na base": int(base_u.gols.sum()),
            "Gols por 90 na base": base_u.gols.sum() / base_u.minutos.sum() * 90 if base_u.minutos.sum() else None,
            "Relacionado no profissional (jogos)": len(pro), "Estreou no profissional": "Sim" if len(pro_u) else "Não",
            "Jogos no profissional": len(pro_u), "Minutos no profissional": min_pro, "Jogos como titular no profissional": tit_pro,
            "1ª relação (dias desde a chegada)": (d_rel - ini).days if d_rel is not None else None,
            "Estreia (dias desde a chegada)": (d_est - ini).days if d_est is not None else None,
            "Jogos no profissional de outros clubes": len(outros_u),
            "Degrau": degrau, "Degrau (nome)": DEGRAUS[degrau],
            "Saída do sub-20": (f"{s.tipo} · {s.outro_clube} · {s.data.date()}" + (f" · {s.valor}" if s.valor != "-" else "")) if s is not None else "",
            "Valor de mercado no início (M €)": v0, "Valor de mercado atual (M €)": v1,
        })
    df = pd.DataFrame(linhas)
    df["Ano de chegada"] = df.apply(lambda r: pd.Timestamp(r["Chegada"]).year if r["Grupo"] == "A" else None, axis=1)
    df.to_csv(PASTA / "relatorios" / "base_metricas.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    resumo = resumir(df)
    escrever(df, resumo)
    pd.set_option("display.width", 220)
    print(resumo.to_string(index=False))



def resumir(df):
    def bloco(nome, x):
        n = len(x)
        return {"Grupo": nome, "Jogadores": n,
                "Mediana de meses de exposição": x["Meses de exposição"].median(),
                "Mediana de jogos na base": x["Jogos na base (S20, S17, Copinha)"].median(),
                "% relacionado no profissional": (x.Degrau >= 1).mean() if n else None,
                "% estreou": (x.Degrau >= 2).mean() if n else None,
                "% chegou a 500 min": (x.Degrau >= 3).mean() if n else None,
                "% virou titular": (x.Degrau >= 4).mean() if n else None,
                "% saiu do sub-20 ou sub-17 (venda, empréstimo ou fim de contrato)": (x["Saída do sub-20"].fillna("") != "").mean() if n else None}
    a = df[df.Grupo == "A"]
    b = df[df.Grupo == "B"]
    mj = "Jogos na base (S20, S17, Copinha)"
    out = [bloco("A: contratados na gestão (todos)", a), bloco("A: chegaram até 2025 (12 meses ou mais)", a[a["Meses de exposição"] >= 12]),
           bloco("A: 12 meses ou mais e 10+ jogos na base", a[(a["Meses de exposição"] >= 12) & (a[mj] >= 10)]),
           bloco("A: chegaram em 2026 (menos de 12 meses)", a[a["Meses de exposição"] < 12]),
           bloco("B: já estavam na base (comparação)", b), bloco("B: 10+ jogos na base desde 29/04/2024", b[b[mj] >= 10])]
    return pd.DataFrame(out)


def escrever(df, resumo):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    leia = pd.DataFrame({"Leia primeiro": [
        "Segundo modelo: os jogadores contratados para a base do Cruzeiro estão avançando? Dados do ogol.com.br (17/12/2026).",
        "Grupo A = contratados para o sub-20 ou sub-17 desde 29/04/2024 (lista de transferências do sub-20 e do sub-17 no ogol; o Felipe confere). Grupo B = jogadores que já estavam no sub-20 ou sub-17 (formados na base ou contratados antes) com 10 jogos ou mais, para comparação.",
        "Escada: 0 só base, 1 relacionado no profissional (entrou na lista, mesmo sem jogar), 2 estreou, 3 chegou a 500 minutos, 4 virou titular (5 ou mais jogos como titular). Mostra o degrau mais alto que ele alcançou até hoje.",
        "Cada jogador é medido desde a chegada (grupo A) ou desde 29/04/2024 (grupo B). 'Meses de exposição' mostra quanto tempo ele teve para avançar; quem chegou em 2026 ainda não teve tempo.",
        "Só profissional pelo Cruzeiro conta para os degraus (Brasileirão, Copa do Brasil, estaduais e torneios continentais). Sub-20, sub-17 e Copinha contam como base.",
        "Limites: poucos casos (descritivo, não modelo preditivo); o ogol não tem estatísticas detalhadas da base (só jogos, minutos e gols, às vezes nota); o valor de mercado de jovens é estimativa e muitas vezes não existe.",
        "Para conferir: ver aba 'Para conferir' do arquivo metricas_jogadores.xlsx e dados/manuais/base_contratados.csv (quem entrou ou ficou de fora do grupo A).",
    ]})
    caminho = PASTA / "relatorios" / "base_metricas.xlsx"
    cab = PatternFill("solid", fgColor="1F3B6E")
    with pd.ExcelWriter(caminho, engine="openpyxl") as xw:
        resumo.to_excel(xw, sheet_name="Resumo", index=False)
        df[df.Grupo == "A"].dropna(axis=1, how="all").to_excel(xw, sheet_name="Contratados (A)", index=False)
        df[df.Grupo == "B"].dropna(axis=1, how="all").to_excel(xw, sheet_name="Comparação (B)", index=False)
        leia.to_excel(xw, sheet_name="Leia primeiro", index=False)
        wb = xw.book
        wb.move_sheet("Leia primeiro", offset=-3)
        for nome in ("Resumo", "Contratados (A)", "Comparação (B)"):
            w = wb[nome]
            w.freeze_panes = "C2"
            for i, c in enumerate(w[1], 1):
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = cab
                c.alignment = Alignment(wrap_text=True, vertical="center")
                w.column_dimensions[get_column_letter(i)].width = 38 if (i == 1 and nome == "Resumo") or c.value in ("Saída do sub-20", "Degrau (nome)") else 14
                if str(c.value).startswith("%"):
                    for cel in w[get_column_letter(i)][1:]:
                        cel.number_format = "0%"
            w.row_dimensions[1].height = 48
        wl = wb["Leia primeiro"]
        wl.column_dimensions["A"].width = 150
        for row in wl.iter_rows(min_row=2):
            row[0].alignment = Alignment(wrap_text=True, vertical="top")


if __name__ == "__main__":
    main()
