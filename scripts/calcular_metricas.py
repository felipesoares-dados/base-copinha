"""Calcula as métricas intermediárias de cada contratação do Cruzeiro (gestão Pedrinho) com os dados do ogol.

Entradas:  relatorios/contratacoes_cruzeiro_pedrinho.csv   (lista; nomes, chegada, grupo)
           dados/brutos/ogol_jogos_todos.csv               (jogo a jogo de cada jogador)
           dados/brutos/ogol_jogos_cruzeiro.csv            (todos os jogos do time, 2024 a 2026)
Saídas:    relatorios/metricas_jogadores.xlsx e .csv

Definições (só jogos profissionais do Cruzeiro: Brasileirão, Copa do Brasil, Mineiro, Libertadores, Sul-Americana):
- janela do jogador: da data de chegada até o último jogo dele pelo Cruzeiro (ou o fim da temporada, se ainda está no clube);
- presença = jogos em que atuou ÷ jogos do time na janela; % de minutos = minutos ÷ (jogos do time × 90);
- com e sem: pontos por jogo do time nos jogos em que ele atuou x nos jogos da janela em que não atuou.
"""
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parents[1]
SAIDA = PASTA / "relatorios"
PTS = {"V": 3, "E": 1, "D": 0}
MIN_NOTAS_GRUPO = 10          # só entra na média do grupo quem tem ao menos 10 notas
MIN_JOGOS_TECNICO = 5         # só conta o técnico com ao menos 5 jogos do time na janela do jogador
MIN_COM_SEM = 8               # ao menos 8 jogos com e 8 sem para mostrar a diferença com e sem


def papel(jogos_time, pct_min):
    if jogos_time < 10:
        return "Ainda cedo"
    if pct_min >= 0.60:
        return "Titular"
    if pct_min >= 0.30:
        return "Rodízio"
    if pct_min >= 0.10:
        return "Reserva"
    return "Pouco utilizado"


SELECOES = {"Brasil", "Brasil S20", "Equador", "Paraguai", "Colômbia", "Uruguai", "Argentina", "Peru", "Venezuela", "Chile", "Bolívia"}


def main():
    lista = pd.read_csv(SAIDA / "contratacoes_cruzeiro_pedrinho.csv", sep=";")
    lista["Chegada"] = pd.to_datetime(lista.Chegada)
    todos = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_jogos_todos.csv")
    time_ = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_jogos_cruzeiro.csv")

    cond = pd.read_csv(PASTA / "dados" / "manuais" / "condicoes_adversas.csv", sep=";")
    cond["Início"] = cond["Início"].astype("string").where(cond["Início"].notna(), None)
    cond["Fim"] = cond["Fim"].astype("string").where(cond["Fim"].notna(), None)
    cruz = todos[(todos.equipe == "Cruzeiro") & ~todos.competicao.isin(["S20", "CSP"])]
    # jogos do time: a lista do ogol + datas que só aparecem nas linhas dos jogadores (ex.: estadual)
    extras = cruz[~cruz.data.isin(time_.data)].drop_duplicates("data")[["data", "resultado"]]
    jogos_time = pd.concat([time_[["data", "resultado"]], extras]).drop_duplicates("data").sort_values("data")
    jogos_time["pts"] = jogos_time.resultado.map(PTS)
    tec = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_tecnicos_jogos.csv")[["data", "tecnico"]].drop_duplicates("data")
    jogos_time = jogos_time.merge(tec, on="data", how="left")
    jogos_time["tecnico"] = jogos_time.tecnico.fillna("sem dado")
    fim_geral = jogos_time.data.max()
    principais = set(jogos_time.tecnico.value_counts()[lambda s: s >= 10].index)      # interinos (menos de 10 jogos no total) não contam

    linhas = []
    longo = []
    for r in lista.to_dict("records"):
        ini = r["Chegada"].strftime("%Y-%m-%d")
        meu = cruz[(cruz.jogador == r["Jogador"]) & (cruz.data >= ini)]
        antes = todos[(todos.jogador == r["Jogador"]) & (todos.data < ini)
                      & (todos.data >= (r["Chegada"] - pd.Timedelta(days=730)).strftime("%Y-%m-%d"))
                      & ~todos.nao_utilizado]
        fim = fim_geral if r["Clube hoje (ogol)"] == "Cruzeiro" else (meu.data.max() if len(meu) else ini)
        janela = jogos_time[(jogos_time.data >= ini) & (jogos_time.data <= fim)]
        # períodos em que ele jogou por OUTRO clube (empréstimo) dentro da janela não contam como ausência
        fora_clube = todos[(todos.jogador == r["Jogador"]) & (todos.data >= ini) & (todos.data <= fim)
                           & (todos.equipe != "Cruzeiro") & ~todos.equipe.isin(SELECOES)
                           & ~todos.competicao.isin(["S20", "CSP"])]
        n_antes = len(janela)
        for _, g_ in fora_clube.groupby("equipe"):
            janela = janela[~((janela.data >= g_.data.min()) & (janela.data <= g_.data.max()))]
        excl = n_antes - len(janela)
        usados = meu[~meu.nao_utilizado]
        n_time = len(janela)
        # condições adversas declaradas (lesão, doença, disciplina...) vindas de dados/manuais/condicoes_adversas.csv
        datas_afast, datas_adv = set(), set()
        for c_ in cond[(cond.Jogador == r["Jogador"]) & cond["Início"].notna()].to_dict("records"):
            ate = c_["Fim"] if isinstance(c_["Fim"], str) else "9999-12-31"
            dentro = set(janela[(janela.data >= c_["Início"]) & (janela.data <= ate)].data)
            (datas_afast if c_["Afastado"] == "sim" else datas_adv).update(dentro)
        n_disp = n_time - len(datas_afast)
        em_adv = usados[usados.data.isin(datas_adv - datas_afast)]
        fora_adv = usados[~usados.data.isin(datas_adv | datas_afast)]
        pct_disp = usados.minutos.sum() / (n_disp * 90) if n_disp > 0 else None
        com = janela[janela.data.isin(usados.data)]
        sem = janela[~janela.data.isin(usados.data)]
        pct_min = usados.minutos.sum() / (n_time * 90) if n_time else float("nan")
        d26 = jogos_time[(jogos_time.data >= max(ini, "2026-01-01")) & (jogos_time.data <= fim)]
        u26 = usados[usados.data >= "2026-01-01"]
        notas = usados.nota.dropna()
        # disponibilidade: jogo "fora do banco" = nem atuou nem ficou como reserva (lesão, suspensão ou fora da lista)
        relacionado = set(usados.data) | set(meu[meu.nao_utilizado].data)
        blocos, atual = [], 0
        for d_ in janela.data:
            if d_ in relacionado:
                if atual:
                    blocos.append(atual)
                atual = 0
            else:
                atual += 1
        if atual:
            blocos.append(atual)
        fora = n_time - sum(d_ in relacionado for d_ in janela.data)
        em_seq = sum(b for b in blocos if b >= 3)
        por_tec = []
        for nome_tec, g in janela.groupby("tecnico", sort=False):
            u = usados[usados.data.isin(g.data)]
            pm = u.minutos.sum() / (len(g) * 90)
            por_tec.append({"Jogador": r["Jogador"], "Técnico": nome_tec, "De": g.data.min(), "Até": g.data.max(),
                            "Jogos do time": len(g), "Jogos em que atuou": len(u),
                            "% de jogos que atuou": len(u) / len(g), "% dos minutos possíveis": pm,
                            "% titular (dos que atuou)": u.titular.mean() if len(u) else None,
                            "Nota média ogol": u.nota.mean() if u.nota.notna().any() else None, "Gols": int(u.gols.sum()),
                            "Papel": papel(len(g), pm)})
        longo += por_tec
        aval = [x for x in por_tec if x["Jogos do time"] >= MIN_JOGOS_TECNICO and x["Técnico"] in principais]
        usou = [x for x in aval if x["% dos minutos possíveis"] >= 0.30]
        if len(aval) >= 2:
            sobrevive = "Sim" if len(usou) >= 2 else "Não"
        else:
            sobrevive = "Só 1 técnico" if len(aval) == 1 else "Sem dados"
        linhas.append({
            "Nº": r["Nº"], "Chegada": r["Chegada"].date(), "Jogador": r["Jogador"], "Posição": r["Posição"], "Grupo": r["Grupo"],
            "Tipo": r["Tipo"], "Valor pago (M €)": r["Valor pago (M €)"], "Clube hoje": r["Clube hoje (ogol)"],
            "Jogos do time na janela": n_time,
            "Jogos do time excluídos (emprestado)": excl,
            "Jogos em que atuou": len(usados), "Relacionado e não usado": int(meu.nao_utilizado.sum()),
            "Jogos como titular": int(usados.titular.sum()),
            "% de jogos que atuou": len(usados) / n_time if n_time else None,
            "% titular (dos que atuou)": usados.titular.mean() if len(usados) else None,
            "Minutos": int(usados.minutos.sum()),
            "% dos minutos possíveis": pct_min,
            "% dos minutos possíveis em 2026": (u26.minutos.sum() / (len(d26) * 90)) if len(d26) else None,
            "Minutos por jogo atuado": usados.minutos.mean() if len(usados) else None,
            "Nota média ogol": notas.mean() if len(notas) else None, "Jogos com nota": len(notas),
            "Gols": int(usados.gols.sum()),
            "Gols por 90 min": usados.gols.sum() / usados.minutos.sum() * 90 if usados.minutos.sum() else None,
            "Amarelos": int(usados.amarelo.sum()), "Vermelhos": int(usados.vermelho.sum()),
            "Pontos/jogo com ele": com.pts.mean() if len(com) else None,
            "Pontos/jogo sem ele": sem.pts.mean() if len(sem) else None,
            "Jogos sem ele": len(sem),
            "Jogos fora do banco": fora, "% fora do banco": fora / n_time if n_time else None,
            "Maior sequência fora do banco": max(blocos) if blocos else 0,
            "Jogos em sequências de 3+ fora do banco": em_seq,
            "% dos minutos quando relacionado": usados.minutos.sum() / (len(relacionado) * 90) if relacionado else None,
            "Indisponibilidade provável": "Sim" if n_time and em_seq / n_time >= 0.15 else "Não",
            "Diferença com − sem": (com.pts.mean() - sem.pts.mean()) if len(com) >= MIN_COM_SEM and len(sem) >= MIN_COM_SEM else None,
            "Papel": papel(n_time, pct_min) if n_time else "Sem jogos",
            "Jogos em afastamento conhecido": len(datas_afast),
            "% dos minutos quando disponível": pct_disp,
            "Papel quando disponível": papel(n_disp, pct_disp) if pct_disp is not None else "Sem jogos",
            "Jogos atuados com problema declarado": len(em_adv),
            "Nota média com problema declarado": em_adv.nota.mean() if em_adv.nota.notna().any() else None,
            "Nota média sem problema declarado": fora_adv.nota.mean() if fora_adv.nota.notna().any() else None,
            "% titular com problema declarado": em_adv.titular.mean() if len(em_adv) else None,
            "% titular sem problema declarado": fora_adv.titular.mean() if len(fora_adv) else None,
            "Minutos por jogo com problema declarado": em_adv.minutos.mean() if len(em_adv) else None,
            "Minutos por jogo sem problema declarado": fora_adv.minutos.mean() if len(fora_adv) else None,
            "Técnicos avaliados (5+ jogos)": len(aval), "Usado por (30%+ dos minutos)": len(usou),
            "Sobrevive à troca de técnico": sobrevive,
            "Antes: jogos (2 anos)": len(antes), "Antes: minutos": int(antes.minutos.sum()),
            "Antes: nota média": antes.nota.mean() if antes.nota.notna().any() else None,
            "Antes: gols por 90": antes.gols.sum() / antes.minutos.sum() * 90 if antes.minutos.sum() else None,
        })
    df = pd.DataFrame(linhas)
    media_grupo = df[df["Jogos com nota"] >= MIN_NOTAS_GRUPO].groupby("Grupo")["Nota média ogol"].mean()
    df["Nota vs média do grupo"] = df["Nota média ogol"] - df.Grupo.map(media_grupo)
    df = df.sort_values(["Chegada", "Jogador"]).reset_index(drop=True)
    imp = pd.read_csv(PASTA / "dados" / "manuais" / "lesoes_imprensa.csv", sep=";")
    df = df.merge(imp[["Jogador", "Confirmação na imprensa"]], on="Jogador", how="left")
    df["Confirmação na imprensa"] = df["Confirmação na imprensa"].fillna("")
    valor = pd.read_csv(SAIDA / "valor_e_vendas.csv", sep=";", decimal=",")
    df = df.merge(valor[["Jogador", "Situação", "Resultado (M €)", "Tipo de resultado"]].rename(
        columns={"Situação": "Situação financeira", "Resultado (M €)": "Resultado financeiro (M €)"}), on="Jogador", how="left")
    cond_xlsx = pd.read_csv(PASTA / "dados" / "manuais" / "condicoes_adversas.csv", sep=";")
    conferir = pd.read_csv(PASTA / "dados" / "manuais" / "para_conferir.csv", sep=";")
    df["Nº"] = range(1, len(df) + 1)

    df.to_csv(SAIDA / "metricas_jogadores.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    longo = pd.DataFrame(longo)
    ordem = df.set_index("Jogador")["Nº"]
    longo["_o"] = longo.Jogador.map(ordem)
    longo = longo.sort_values(["_o", "De"]).drop(columns="_o")
    seg = jogos_time.assign(bloco=(jogos_time.tecnico != jogos_time.tecnico.shift()).cumsum())
    periodos = seg.groupby("bloco").agg(Técnico=("tecnico", "first"), De=("data", "min"), Até=("data", "max"), Jogos=("data", "size"),
                                        V=("resultado", lambda x: (x == "V").sum()), E=("resultado", lambda x: (x == "E").sum()),
                                        D=("resultado", lambda x: (x == "D").sum())).reset_index(drop=True)
    periodos["Aproveitamento"] = (periodos.V * 3 + periodos.E) / (periodos.Jogos * 3)
    grandes = periodos.groupby("Técnico").Jogos.sum()
    cols = [x for x in periodos.Técnico.drop_duplicates() if grandes[x] >= 10]
    pivot = longo[longo.Técnico.isin(cols)].pivot_table(index="Jogador", columns="Técnico", values="% dos minutos possíveis").reindex(columns=cols)
    pivot = pivot.reindex(df.Jogador).reset_index()
    longo.to_csv(SAIDA / "metricas_por_tecnico.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    periodos.to_csv(SAIDA / "tecnicos_periodos.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    escrever_xlsx(df, media_grupo, longo, pivot, periodos, imp, valor, cond_xlsx, conferir)
    resumo = df[["Jogador", "Jogos do time na janela", "Jogos em que atuou", "% dos minutos possíveis", "Nota média ogol", "Papel"]]
    print(resumo.round(2).to_string())
    print(df.Papel.value_counts().to_dict())


def escrever_xlsx(df, media_grupo, longo, pivot, periodos, imp, valor, cond_xlsx, conferir):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    leia = pd.DataFrame({"Leia primeiro": [
        "Métricas de cada contratação da gestão Pedrinho, calculadas com os jogos do ogol.com.br (17/12/2026).",
        "Só jogos profissionais pelo Cruzeiro: Brasileirão, Copa do Brasil, Mineiro, Libertadores e Sul-Americana. Sub-20 e Copinha ficam de fora.",
        "Janela: da data de chegada até o último jogo do jogador pelo Cruzeiro (ou o fim da temporada, se ainda está no clube).",
        "Empréstimos: jogos do Cruzeiro em que o jogador atuava por outro clube (de sua primeira à última partida lá) saem da janela e aparecem na coluna 'Jogos do time excluídos (emprestado)'. Afeta Christian (6 jogos) e Rodriguinho (19).",
        "% de jogos que atuou = jogos em que entrou em campo ÷ jogos do time na janela. Relacionado e não usado = ficou no banco sem jogar.",
        "% dos minutos possíveis = minutos ÷ (jogos do time × 90). É a medida de confiança do treinador mais simples de comparar.",
        "Papel (regra provisória): Titular ≥ 60% dos minutos possíveis; Rodízio 30% a 60%; Reserva 10% a 30%; Pouco utilizado < 10%; Ainda cedo = menos de 10 jogos do time na janela.",
        "Nota média ogol: nota do ogol por jogo (escala própria, não é a do Sofascore). 'Nota vs média do grupo' compara com a média dos jogadores do mesmo grupo (goleiro, defensor, meio-campista, atacante) com ao menos 10 notas.",
        "Disponibilidade (estimativa de lesões): o ogol não tem histórico de lesões. 'Fora do banco' = jogo do time em que o jogador nem atuou nem ficou como reserva (pode ser lesão, suspensão ou decisão técnica). 'Indisponibilidade provável' = Sim quando 15% ou mais dos jogos da janela caem em sequências de 3 ou mais jogos seguidos fora do banco. Confirme caso a caso (Sofascore e Simonetti Stats mostram ausências).",
        "Confirmação na imprensa: para os 14 marcados com indisponibilidade provável, busca em Itatiaia, Band, Lance, Gazeta Esportiva e outros (17/12/2026). Aba 'Lesões (imprensa)' traz resumo, período e links. Datas de alguns textos são incertas, e a ausência de notícia não prova que não houve lesão.",
        "% dos minutos quando relacionado = minutos ÷ (jogos em que atuou ou ficou no banco × 90): mede a confiança do técnico descontando as ausências.",
        "Pontos/jogo com e sem ele: pontos do time (V=3, E=1, D=0) nos jogos em que ele atuou x nos jogos da janela em que não atuou. A diferença só aparece com ao menos 8 jogos de cada lado e não prova causa: o time muda de adversário e de fase.",
        "Técnicos: quem comandava o time em cada jogo vem das páginas de jogos de cada técnico no ogol (189 jogos, 100% com técnico; conferido com a imprensa nas trocas Diniz, Jardim, Tite e Artur Jorge). Wesley Carvalho aparece como interino.",
        "Sobrevive à troca de técnico: Sim = usado com 30% ou mais dos minutos possíveis por 2 ou mais técnicos (cada um com ao menos 5 jogos do time na janela do jogador; interinos, com menos de 10 jogos no total, não contam); Não = avaliado por 2 ou mais e usado assim por no máximo 1; Só 1 técnico = ainda não passou por uma troca.",
        "Antes: jogos, minutos, nota e gols por 90 nos 2 anos anteriores à chegada (qualquer clube). É o que se sabia do jogador ao contratá-lo.",
        "Gols por 90 e minutos vêm da lista de jogos do ogol. Em poucas temporadas o resumo do ogol difere em 1 ou 2 gols, e em duas (Zé Lucas 2025 e João Costa 2025) em minutos.",
        "Condições declaradas (aba 'Condições declaradas'): lesões com datas, disciplina e problemas de saúde. 'Afastado = sim' tira os jogos da conta ('% dos minutos quando disponível', 'Papel quando disponível'). 'Afastado = não' marca que ele jogou com o problema ('Nota média com problema declarado' contra sem). Linhas sem datas (Kaio Jorge, Fabrício Bruno) ainda não entram na conta; preencha Início e Fim em dados/manuais/condicoes_adversas.csv. Problemas de saúde não física ficam só como categoria geral.",
        "Valor e vendas (aba 'Valor e vendas'): valor pago x valor de mercado do ogol na chegada e agora, pico e preço de venda. Resultado realizado = venda − pago; sem venda = valor de mercado − pago, que não é dinheiro no caixa. Livres e empréstimos têm valor pago zero e salário desconhecido. O valor de mercado do ogol é estimativa.",
        "Aba 'Para conferir': inconsistências e dúvidas que preciso que você confira (Sofascore, Simonetti Stats ou imprensa).",
        "Não há assistências por jogo no ogol, só no resumo da temporada. Não há métrica de torcida: o veredito é seu e fica na planilha da lista.",
    ]})
    caminho = SAIDA / "metricas_jogadores.xlsx"
    with pd.ExcelWriter(caminho, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Métricas", index=False)
        pivot.to_excel(xw, sheet_name="Minutos por técnico", index=False)
        longo.to_excel(xw, sheet_name="Por jogador e técnico", index=False)
        periodos.to_excel(xw, sheet_name="Técnicos", index=False)
        imp.to_excel(xw, sheet_name="Lesões (imprensa)", index=False)
        valor.to_excel(xw, sheet_name="Valor e vendas", index=False)
        cond_xlsx.to_excel(xw, sheet_name="Condições declaradas", index=False)
        conferir.to_excel(xw, sheet_name="Para conferir", index=False)
        leia.to_excel(xw, sheet_name="Leia primeiro", index=False)
        wb = xw.book
        wb.move_sheet("Leia primeiro", offset=-8)
        ws = wb["Métricas"]
        ws.freeze_panes = "E2"
        cab = PatternFill("solid", fgColor="1F3B6E")
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = cab
            c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[1].height = 48
        nomes = [c.value for c in ws[1]]
        for i, nome in enumerate(nomes, 1):
            letra = get_column_letter(i)
            ws.column_dimensions[letra].width = 12 if nome != "Jogador" else 20
            fmt = None
            if nome.startswith("%"):
                fmt = "0%"
            elif nome in ("Nota média ogol", "Antes: nota média", "Nota vs média do grupo", "Gols por 90 min", "Antes: gols por 90",
                          "Pontos/jogo com ele", "Pontos/jogo sem ele", "Diferença com − sem", "Minutos por jogo atuado",
                          "Resultado financeiro (M €)", "Nota média com problema declarado", "Nota média sem problema declarado",
                          "Minutos por jogo com problema declarado", "Minutos por jogo sem problema declarado"):
                fmt = "0.00"
            if fmt:
                for c in ws[letra][1:]:
                    c.number_format = fmt
        papel_cor = {"Titular": "C6EFCE", "Rodízio": "FFEB9C", "Reserva": "FCE4D6", "Pouco utilizado": "F4B6B6", "Ainda cedo": "DDEBF7"}
        col = nomes.index("Papel") + 1
        for lin in range(2, ws.max_row + 1):
            c = ws.cell(lin, col)
            if c.value in papel_cor:
                c.fill = PatternFill("solid", fgColor=papel_cor[c.value])
        for nome_aba, pcts in (("Minutos por técnico", None), ("Por jogador e técnico", ("% de jogos que atuou", "% dos minutos possíveis", "% titular (dos que atuou)")),
                               ("Técnicos", ("Aproveitamento",))):
            w = wb[nome_aba]
            w.freeze_panes = "B2"
            for c in w[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = cab
                c.alignment = Alignment(wrap_text=True, vertical="center")
            for i, c in enumerate(w[1], 1):
                w.column_dimensions[get_column_letter(i)].width = 22 if i <= 2 else 14
                if pcts is None and i > 1 or (pcts and c.value in pcts):
                    for cel in w[get_column_letter(i)][1:]:
                        cel.number_format = "0%"
                if c.value == "Nota média ogol":
                    for cel in w[get_column_letter(i)][1:]:
                        cel.number_format = "0.00"
        wi = wb["Lesões (imprensa)"]
        for c in wi[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = cab
        for letra, larg in (("A", 18), ("B", 22), ("C", 90), ("D", 22), ("E", 70)):
            wi.column_dimensions[letra].width = larg
        for row in wi.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        wv = wb["Valor e vendas"]
        wv.freeze_panes = "B2"
        for i, c in enumerate(wv[1], 1):
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = cab
            c.alignment = Alignment(wrap_text=True, vertical="center")
            wv.column_dimensions[get_column_letter(i)].width = 20 if i in (1, 4, 15) else 14
            fmt = "0%" if c.value in ("Valorização no Cruzeiro (%)",) else "0.00" if ("(M €)" in str(c.value) or "÷" in str(c.value)) else None
            if fmt:
                for cel in wv[get_column_letter(i)][1:]:
                    cel.number_format = fmt
        wv.row_dimensions[1].height = 48
        for nome_aba, larg in (("Condições declaradas", (18, 18, 10, 12, 12, 70, 50, 20, 24)), ("Para conferir", (10, 34, 80, 40, 30))):
            w2 = wb[nome_aba]
            for i, c in enumerate(w2[1]):
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = cab
                w2.column_dimensions[get_column_letter(i + 1)].width = larg[i]
            for row in w2.iter_rows(min_row=2):
                for c in row:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
        wl = wb["Leia primeiro"]
        wl.column_dimensions["A"].width = 150
        for row in wl.iter_rows(min_row=2):
            row[0].alignment = Alignment(wrap_text=True, vertical="top")


if __name__ == "__main__":
    main()
