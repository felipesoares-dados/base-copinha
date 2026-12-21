"""Terceiro modelo: o ritmo de progresso dos jovens da base (grupo A contratados desde 29/04/2024; grupo B já estavam na base).

Cada jovem é comparado com ele mesmo, em períodos de 91 dias desde a chegada (A) ou desde 29/04/2024 (B):
  - minutos por nível (sub-17, sub-20, Copinha, profissional do Cruzeiro, outro clube);
  - nível mais alto em que jogou em cada período (1 sub-17, 2 sub-20 ou Copinha, 3 profissional do Cruzeiro; outro clube não entra na escala do Cruzeiro);
  - tendência: últimos 182 dias contra os 182 anteriores (minutos e nível).
Marcos em dias desde a chegada: 1º jogo na base, 1º jogo no sub-20, 1ª relação no profissional, estreia, 500 minutos, titular no profissional.

Entradas: dados/manuais/base_grupos.csv, base_contratados.csv, dados/brutos/ogol_jogos_base_todos.csv, relatorios/base_metricas.csv
Saídas:   relatorios/ritmo_base.xlsx, ritmo_base.csv, ritmo_base.html (grupo A)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calcular_metricas import SELECOES        # noqa: E402

PASTA = Path(__file__).resolve().parent.parent
R = PASTA / "relatorios"
FIM = pd.Timestamp("2026-12-02")             # último jogo da base nos dados
INICIO = pd.Timestamp("2024-04-29")
BASE = {"S17": "Sub-17", "S20": "Sub-20", "CSP": "Copinha"}
NIVEL = {"Sub-17": 1, "Sub-20": 2, "Copinha": 2, "Profissional": 3}        # só níveis do Cruzeiro; outro clube não entra na escala
NOMES_NIVEL = {0: "Sem jogos", 1: "Sub-17", 2: "Sub-20", 3: "Profissional"}
PER = 91
JAN = 182
LIM = 0.25


CONF = {}
MIN_NIVEL = 90        # um nível só conta numa janela com 90 minutos ou mais nele (evita "subir" por 9 minutos)


def nivel_max(x):
    m = x[x.nivel.isin(NIVEL)].groupby("nivel").minutos.sum()
    return max([NIVEL[n] for n, v in m.items() if v >= MIN_NIVEL], default=0)


def nivel_do_jogo(r):
    if r.equipe == "Cruzeiro":
        return BASE.get(r.competicao, "Profissional")
    return "Outro clube (base)" if r.competicao in BASE else "Outro clube (profissional)"


def main():
    grupos = pd.read_csv(PASTA / "dados" / "manuais" / "base_grupos.csv", sep=";")
    cf = PASTA / "dados" / "brutos" / "ogol_base_conferencia.csv"
    global CONF
    CONF = dict(pd.read_csv(cf).fillna("").set_index("link")["Clube atual (ogol)"]) if cf.exists() else {}
    contr = pd.read_csv(PASTA / "dados" / "manuais" / "base_contratados.csv", sep=";")
    bm = pd.read_csv(R / "base_metricas.csv", sep=";", decimal=",", encoding="utf-8-sig")
    jogos = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_jogos_base_todos.csv")
    jogos["jid"] = jogos.ogol.astype("string").str.rstrip("/").str.split("/").str[-1]
    jogos["data"] = pd.to_datetime(jogos.data)
    jogos = jogos[~jogos.equipe.isin(SELECOES)]
    jogos["nivel"] = jogos.apply(nivel_do_jogo, axis=1)
    jogos = jogos[jogos.data <= FIM]
    assert len(bm) == len(grupos) and (bm.Jogador.values == grupos.jogador.values).all()     # mesma ordem (há nomes repetidos)
    linhas, periodos, cards = [], [], []
    for g, (_, b) in zip(grupos.to_dict("records"), bm.iterrows()):
        nome = g["jogador"]
        jid = g["link"].rstrip("/").split("/")[-1]
        ini = pd.Timestamp(b["Chegada"] if g["grupo"] == "A" else b["Medido desde"])
        j = jogos[(jogos.jid == jid) & (jogos.data >= ini)].sort_values("data")
        u = j[~j.nao_utilizado]
        meses = (FIM - ini).days / 30.4
        npd = max(1, int(np.ceil((FIM - ini).days / PER)))
        u = u.assign(p=((u.data - ini).dt.days // PER).clip(upper=npd - 1))
        porp = []
        for p in range(npd):
            x = u[u.p == p]
            lin = {"Grupo": g["grupo"], "Jogador": nome, "Período": p + 1, "Início": (ini + pd.Timedelta(days=PER * p)).date(),
                   "Jogos": len(x), "Minutos": int(x.minutos.sum())}
            for n in ("Sub-17", "Sub-20", "Copinha", "Profissional", "Outro clube (base)", "Outro clube (profissional)"):
                lin[f"Min. {n}"] = int(x[x.nivel == n].minutos.sum())
            lin["Nível mais alto"] = max([NIVEL[n] for n in x.nivel.unique() if n in NIVEL], default=0)
            periodos.append(lin)
            porp.append(lin)
        # tendência
        rec = u[u.data > FIM - pd.Timedelta(days=JAN)]
        ant = u[(u.data > FIM - pd.Timedelta(days=2 * JAN)) & (u.data <= FIM - pd.Timedelta(days=JAN))]
        m_rec, m_ant = int(rec.minutos.sum()), int(ant.minutos.sum())
        n_rec = nivel_max(rec)
        n_ant = nivel_max(ant)
        m_rec_o = int(rec[rec.nivel.str.startswith("Outro clube")].minutos.sum())
        j_rec_c = int((rec.equipe == "Cruzeiro").sum())
        m_rec_ob = int(rec[rec.nivel == "Outro clube (base)"].minutos.sum())
        completo = (FIM - ini).days >= 2 * JAN
        if not completo:
            tend, simb = "Menos de 12 meses de janela", "…"
        elif m_rec == 0 and m_ant == 0:
            tend, simb = "Sem jogos nos dois períodos", "…"
        elif m_rec_o > 0 and m_rec_o == m_rec:
            tend, simb = "Jogando em outro clube (" + ("base" if m_rec_ob >= m_rec_o / 2 else "profissional") + ")", "●"
        elif n_rec > n_ant:
            tend, simb = f"Subiu de nível ({NOMES_NIVEL[n_ant]} para {NOMES_NIVEL[n_rec]})", "▲"
        elif m_rec == 0:
            tend, simb = "Sem jogos nos últimos 182 dias (jogava antes)", "▼"
        elif n_rec < n_ant:
            tend, simb = f"Desceu de nível ({NOMES_NIVEL[n_ant]} para {NOMES_NIVEL[n_rec]})", "▼"
        elif m_ant == 0:
            tend, simb = "Minutos crescendo (antes sem jogar)", "▲"
        elif m_rec / m_ant >= 1 + LIM:
            tend, simb = "Minutos crescendo", "▲"
        elif m_rec / m_ant <= 1 - LIM:
            tend, simb = "Minutos caindo", "▼"
        else:
            tend, simb = "Minutos estáveis", "●"
        # marcos (dias desde a chegada)
        def dias(d):
            return None if d is None or pd.isna(d) else int((d - ini).days)
        base_u = u[u.nivel.isin(["Sub-17", "Sub-20", "Copinha"]) & (u.equipe == "Cruzeiro")]
        pro = j[(j.equipe == "Cruzeiro") & (j.nivel == "Profissional")]
        pro_u = pro[~pro.nao_utilizado]
        acum = u[u.nivel.isin(["Sub-17", "Sub-20", "Copinha", "Profissional"]) & (u.equipe == "Cruzeiro")].assign(c=lambda d: d.minutos.cumsum())
        d500 = acum[acum.c >= 500].data.min() if (acum.c >= 500).any() else None
        s20 = u[(u.nivel == "Sub-20") & (u.equipe == "Cruzeiro")]
        tit = pro_u[pro_u.titular]
        cat = str(b["Categoria"]) if "Categoria" in b else ""
        linhas.append({
            "Grupo": g["grupo"], "Jogador": nome, "Categoria": cat, "Posição": b["Posição"], "Chegada ou medido desde": ini.date(), "Meses na janela": round(meses, 1),
            "Degrau (escada)": b["Degrau (nome)"], "Tendência": tend,
            "Minutos últimos 182 dias": m_rec, "Minutos 182 dias anteriores": m_ant,
            "Nível mais alto (últimos 182 dias)": NOMES_NIVEL[n_rec], "Nível mais alto (182 dias anteriores)": NOMES_NIVEL[n_ant],
            "Jogos totais (todos os níveis)": len(u), "Minutos totais": int(u.minutos.sum()),
            "Dias até o 1º jogo na base": dias(base_u.data.min()) if len(base_u) else None,
            "Dias até o 1º jogo no sub-20": dias(s20.data.min()) if len(s20) else None,
            "Dias até a 1ª relação no profissional": dias(pro.data.min()) if len(pro) else None,
            "Dias até a estreia no profissional": dias(pro_u.data.min()) if len(pro_u) else None,
            "Dias até 500 minutos (base + profissional)": dias(d500),
            "Dias até o 1º jogo como titular no profissional": dias(tit.data.min()) if len(tit) else None,
            "Jogos pelo Cruzeiro nos últimos 182 dias": j_rec_c,
            "Último jogo pelo Cruzeiro (qualquer nível)": (lambda c: c.data.max().date() if len(c) else None)(u[u.equipe == "Cruzeiro"]),
            "Clube mais recente (jogos)": (lambda c: c.sort_values("data").equipe.iloc[-1] if len(c) else "")(u),
            "Saída do sub-20": b["Saída do sub-20"] if isinstance(b["Saída do sub-20"], str) else "",
            "Clube atual (página do jogador, 17/12)": CONF.get(g["link"], ""),
            "Saiu do Cruzeiro (página do jogador)": ("" if g["link"] not in CONF else ("Não" if CONF[g["link"]] == "Cruzeiro" else "Sim")),
        })
        if g["grupo"] == "A":
            cards.append({"nome": nome, "ver": b["Degrau (nome)"], "pos": b["Posição"], "cat": cat, "ini": str(ini.date()), "meses": round(meses, 1),
                          "tend": tend, "simb": simb, "saida": b["Saída do sub-20"] if isinstance(b["Saída do sub-20"], str) else "",
                          "p": [{"i": q["Período"], "d": str(q["Início"]), "j": q["Jogos"], "m17": q["Min. Sub-17"], "m20": q["Min. Sub-20"] + q["Min. Copinha"],
                                 "mo": q["Min. Outro clube (base)"] + q["Min. Outro clube (profissional)"], "mp": q["Min. Profissional"]} for q in porp]})
    df = pd.DataFrame(linhas)
    per = pd.DataFrame(periodos)
    escrever(df, per, resumir(df))
    df.to_csv(R / "ritmo_base.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    gerar_html(cards)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(resumir(df).round(2).to_string(index=False))
    a = df[df.Grupo == "A"]
    print(a.Tendência.value_counts().to_dict())


def resumir(df):
    def bloco(nome, x):
        n = len(x)
        d = {"Grupo": nome, "Jogadores": n}
        for k, col in (("1º jogo no sub-20", "Dias até o 1º jogo no sub-20"), ("1ª relação no profissional", "Dias até a 1ª relação no profissional"),
                       ("Estreia no profissional", "Dias até a estreia no profissional"), ("500 minutos", "Dias até 500 minutos (base + profissional)"),
                       ("1º titular no profissional", "Dias até o 1º jogo como titular no profissional")):
            d[f"{k}: % que chegou"] = x[col].notna().mean() if n else None
            d[f"{k}: dias (mediana de quem chegou)"] = x[col].median() if x[col].notna().any() else None
        d["% sem jogo pelo Cruzeiro nos últimos 182 dias"] = (x["Jogos pelo Cruzeiro nos últimos 182 dias"] == 0).mean() if n else None
        t = x.Tendência
        d["Subiu de nível"] = int(t.str.startswith("Subiu").sum())
        d["Minutos crescendo"] = int(t.str.startswith("Minutos crescendo").sum())
        d["Minutos estáveis"] = int((t == "Minutos estáveis").sum())
        d["Minutos caindo, desceu ou parou de jogar"] = int((t.str.startswith("Minutos caindo") | t.str.startswith("Desceu") | t.str.startswith("Sem jogos nos últimos")).sum())
        d["Jogando em outro clube"] = int(t.str.startswith("Jogando em outro clube").sum())
        d["Sem jogos nos dois períodos ou janela curta"] = int((t.str.startswith("Sem jogos nos dois") | t.str.startswith("Menos")).sum())
        return d
    a, b = df[df.Grupo == "A"], df[df.Grupo == "B"]
    jg = "Jogos totais (todos os níveis)"
    out = [bloco("A: todos", a), bloco("A: 12 meses ou mais na janela", a[a["Meses na janela"] >= 12]),
           bloco("A: 12 meses ou mais e 10+ jogos", a[(a["Meses na janela"] >= 12) & (a[jg] >= 10)]), bloco("A: menos de 12 meses", a[a["Meses na janela"] < 12]),
           bloco("B: já estavam na base", b)]
    return pd.DataFrame(out)


def escrever(df, per, res):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    leia = pd.DataFrame({"Leia primeiro": [
        "Terceiro modelo: o ritmo de progresso dos jovens da base do Cruzeiro. Dados do ogol.com.br até 02/12/2026 (último jogo da base nos dados).",
        "Grupo A = contratados para o sub-20 ou sub-17 desde 29/04/2024; Grupo B = quem já estava na base (medido desde 29/04/2024), para comparação.",
        "Cada jovem é comparado com ele mesmo: períodos de 91 dias desde a chegada, minutos por nível (sub-17, sub-20, Copinha, profissional do Cruzeiro, outro clube).",
        "Tendência: minutos e nível dos últimos 182 dias contra os 182 anteriores. 'Subiu de nível' = jogou 90 minutos ou mais num nível mais alto (1 sub-17, 2 sub-20 ou Copinha, 3 profissional do Cruzeiro; outro clube não entra na escala). 'Minutos crescendo ou caindo' = variação de 25% ou mais. O limiar é provisório. Quem tem menos de 12 meses de janela não tem os dois períodos.",
        "A janela termina em 02/12/2026. Nos últimos 182 dias entram o fim de temporada e o recesso, então parte da queda de minutos é calendário e não rendimento.",
        "Marcos em dias desde a chegada: 1º jogo na base, 1º jogo no sub-20, 1ª relação no profissional, estreia, 500 minutos (base + profissional) e 1º jogo como titular no profissional.",
        "Conferência de 17/12: reli a página de cada jogador do grupo A sem jogo pelo Cruzeiro nos últimos 182 dias (coluna 'Clube atual (página do jogador)'). Das 33 páginas lidas, 29 mostram o jogador em outro clube ou sem clube e 3 ainda no Cruzeiro (Ricardo, Felipe Goto e Lucas Emerick); nenhuma contradiz a lista de saídas. Seis saídas não estavam na lista de transferências do ogol. A leitura dos elencos de base achou 1 contratado que faltava (Pedro Amaral, goleiro, chegou em 02/12/2024), já incluído.",
        "Limites: o ogol não traz estatísticas detalhadas nem notas na base (sub-17 não tem nota); poucos casos, então o resultado é descritivo. Sub-17 não é profissional: 15 jogadores do grupo A não têm jogo registrado na base.",
    ]})
    cab = PatternFill("solid", fgColor="1F3B6E")
    with pd.ExcelWriter(R / "ritmo_base.xlsx", engine="openpyxl") as xw:
        leia.to_excel(xw, sheet_name="Leia primeiro", index=False)
        res.to_excel(xw, sheet_name="Resumo por grupo", index=False)
        df[df.Grupo == "A"].to_excel(xw, sheet_name="Contratados (A)", index=False)
        df[df.Grupo == "B"].to_excel(xw, sheet_name="Comparação (B)", index=False)
        per.to_excel(xw, sheet_name="Períodos de 91 dias", index=False)
        wb = xw.book
        for w in wb.worksheets:
            if w.title == "Leia primeiro":
                w.column_dimensions["A"].width = 150
                for row in w.iter_rows(min_row=2):
                    row[0].alignment = Alignment(wrap_text=True, vertical="top")
                continue
            for i, c in enumerate(w[1], 1):
                c.font = Font(bold=True, color="FFFFFF"); c.fill = cab; c.alignment = Alignment(wrap_text=True, vertical="center")
                w.column_dimensions[get_column_letter(i)].width = 22 if i <= 2 else 15
                if "% que chegou" in str(c.value) or str(c.value).startswith("% sem jogo"):
                    for cel in w[get_column_letter(i)][1:]:
                        cel.number_format = "0%"
            w.row_dimensions[1].height = 62
            w.freeze_panes = "C2"
        for nome in ("Contratados (A)", "Comparação (B)"):
            w = wb[nome]
            for i, c in enumerate(w[1], 1):
                if c.value in ("Tendência", "Saída do sub-20"):
                    w.column_dimensions[get_column_letter(i)].width = 42


def gerar_html(cards):
    modelo = (PASTA / "scripts" / "modelo_ritmo_base.html").read_text(encoding="utf-8")
    (R / "ritmo_base.html").write_text(modelo.replace("__DADOS__", json.dumps(cards, ensure_ascii=False, separators=(",", ":"))), encoding="utf-8")


if __name__ == "__main__":
    main()
