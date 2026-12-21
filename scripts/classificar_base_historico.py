"""Monta a tabela "onde estão hoje os jogadores que passaram pela base do Cruzeiro (2018 a 2026)" para o Felipe filtrar.

Entradas (dados/brutos/historico/ e dados/brutos/):
    perfis_cache.jsonl            perfil e carreira de cada jogador (ogol_base_historico.py perfis)
    elenco_base_2018_2023.csv     quem atuou no sub-17 e no sub-20 de 2018 a 2023; ogol_s20_elenco.csv traz 2024 a 2026
    transferencias_base_2018_2023.csv e ogol_transferencias_s20.csv   entradas e saídas (para separar contratado de formado)
    dados/manuais/base_sucessos.csv   a lista do Felipe (22 nomes)
Saída: relatorios/base_historica_hoje.xlsx e .csv

NÃO decide quem é "sucesso": só descreve onde cada um joga hoje (clube, país, jogos na temporada, mercado) para o Felipe filtrar.
Critério dele (17/12/2026): titular na Série A ou em time de mercado forte da Europa; Ucrânia, Japão e parecidos não contam.
A lista de ligas europeias "fortes" está em FORTES (um ponto só para mudar).
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent.parent
H = PASTA / "dados" / "brutos" / "historico"
HOJE = date(2026, 12, 17)
SERIE_A_2026 = {"Athletico Paranaense", "Atlético Mineiro", "Bahia", "Botafogo", "Chapecoense", "Corinthians", "Coritiba", "Flamengo", "Fluminense",
                "Grêmio", "Internacional", "Mirassol", "Palmeiras", "Red Bull Bragantino", "Remo", "Santos", "São Paulo", "Vasco", "Vitória", "Cruzeiro"}
ALIAS = {"Athletico-PR": "Athletico Paranaense", "Atlético-MG": "Atlético Mineiro", "Bragantino": "Red Bull Bragantino", "RB Bragantino": "Red Bull Bragantino",
         "Vasco da Gama": "Vasco", "Botafogo-RJ": "Botafogo"}
FORTES = {"GB", "ENG", "ES", "IT", "DE", "FR", "PT", "NL"}          # mercados europeus que contam (proposta; o Felipe pode mudar)
EUROPA = {"GB", "ENG", "SCO", "WAL", "NIR", "ES", "IT", "DE", "FR", "PT", "NL", "BE", "UA", "RU", "TR", "GR", "CH", "AT", "SE", "NO", "DK", "PL", "CZ", "HR", "RS", "BG", "RO", "CY",
          "HU", "SK", "SI", "FI", "IE", "AZ", "BY", "KZ", "GE", "AL", "BA", "ME", "MK", "LT", "LV", "EE", "IS", "LU", "MT", "AM", "MD", "XK"}
PAISES = {"BR": "Brasil", "PT": "Portugal", "ES": "Espanha", "IT": "Itália", "DE": "Alemanha", "FR": "França", "NL": "Holanda", "BE": "Bélgica",
          "UA": "Ucrânia", "RU": "Rússia", "TR": "Turquia", "GR": "Grécia", "CH": "Suíça", "AT": "Áustria", "SE": "Suécia", "NO": "Noruega",
          "DK": "Dinamarca", "PL": "Polônia", "CZ": "Tchéquia", "HR": "Croácia", "RS": "Sérvia", "BG": "Bulgária", "RO": "Romênia", "CY": "Chipre",
          "GB": "Reino Unido (Inglaterra, Escócia ou Gales: conferir o clube)", "AZ": "Azerbaijão", "JP": "Japão", "KR": "Coreia do Sul",
          "CN": "China", "US": "Estados Unidos", "MX": "México", "AR": "Argentina", "UY": "Uruguai", "CL": "Chile", "CO": "Colômbia",
          "PY": "Paraguai", "PE": "Peru", "EC": "Equador", "BO": "Bolívia", "VE": "Venezuela", "SA": "Arábia Saudita", "QA": "Catar",
          "AE": "Emirados Árabes", "IL": "Israel", "TH": "Tailândia", "ID": "Indonésia", "IN": "Índia", "AU": "Austrália", "ENG": "Inglaterra", "SCO": "Escócia", "WAL": "País de Gales", "NIR": "Irlanda do Norte", "JO": "Jordânia", "CA": "Canadá", "MA": "Marrocos", "EG": "Egito", "KW": "Kuwait", "BH": "Bahrein", "OM": "Omã", "MT": "Malta", "HU": "Hungria", "SK": "Eslováquia", "SI": "Eslovênia", "FI": "Finlândia", "IE": "Irlanda", "GE": "Geórgia", "KZ": "Cazaquistão", "BY": "Belarus", "AM": "Armênia", "LT": "Lituânia", "LV": "Letônia", "EE": "Estônia", "MD": "Moldávia", "BA": "Bósnia", "ME": "Montenegro", "MK": "Macedônia do Norte", "AL": "Albânia", "VN": "Vietnã", "MY": "Malásia", "HK": "Hong Kong", "SV": "El Salvador", "CR": "Costa Rica", "GT": "Guatemala", "HN": "Honduras", "PA": "Panamá", "AO": "Angola", "ZA": "África do Sul"}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn").strip()


def inteiro(x):
    m = re.sub(r"\D", "", str(x))
    return int(m) if m else 0


def nome_time(eq):
    return re.split(r"\s*\(E\)|\s*\[", eq)[0].strip()


def clube_do_titulo(t):
    p = [x.strip() for x in t.split(" - ")]
    return p[1] if len(p) >= 3 and not p[1].startswith("Informa") else "sem clube"


def carregar_perfis():
    linhas = (H / "perfis_cache.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in linhas if l.strip()]


def base_do_cruzeiro():
    a = pd.read_csv(H / "elenco_base_2018_2023.csv")
    b = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_s20_elenco.csv")
    b = b.rename(columns={"categoria": "categoria"})
    x = pd.concat([a[["categoria", "ano", "jogador", "jogos", "gols", "minutos", "link"]], b[["categoria", "ano", "jogador", "jogos", "gols", "minutos", "link"]]])
    x = x.drop_duplicates(["categoria", "ano", "link"])
    ent = pd.concat([
        pd.read_csv(H / "transferencias_base_2018_2023.csv")[["categoria", "sentido", "outro_clube", "tipo", "data", "link"]],
        pd.read_csv(PASTA / "dados" / "brutos" / "ogol_transferencias_s20.csv")[["categoria", "sentido", "outro_clube", "tipo", "data", "link"]]])
    ent = ent[(ent.sentido == "entrada") & (ent.tipo != "Volta de Empréstimo") & (ent.outro_clube != "Cruzeiro")].dropna(subset=["link"])
    return x, ent.sort_values("data").drop_duplicates("link").set_index("link")


def linha_jogador(r, base, entradas):
    carr = r["carreira"]
    clube = clube_do_titulo(r["titulo"])
    prof = [c for c in carr if not re.search(r"\[S\d+\]", c["equipe"])]                     # sem [S17], [S20]...: time profissional
    atual = next((c for c in prof if nome_time(c["equipe"]) == clube), prof[0] if prof else None)
    nasc = re.match(r"(\d{4})-(\d{2})-(\d{2})", r["nascimento"])
    idade = None
    if nasc:
        d0 = date(int(nasc[1]), int(nasc[2]), int(nasc[3]))
        idade = round((HOJE - d0).days / 365.25, 1)
    alt = re.match(r"(\d+)\s*cm", r["altura_peso"])
    pro_cru = sum(inteiro(c["jogos"]) for c in prof if nome_time(c["equipe"]) == "Cruzeiro" and "(E)" not in c["equipe"])
    pro_total = sum(inteiro(c["jogos"]) for c in prof)
    pais = atual["pais_clube"].upper() if atual else ""
    nome_clube = ALIAS.get(nome_time(atual["equipe"]), nome_time(atual["equipe"])) if atual else ""
    ativo = clube != "sem clube" and r["situacao"].lower().startswith("em atividade")
    if not ativo:
        mercado = "Sem clube ou fora de atividade"
    elif not prof:
        mercado = "Só base (sem jogo profissional no ogol)"
    elif pais == "BR":
        mercado = "Série A 2026" if nome_clube in SERIE_A_2026 else "Brasil (outra divisão ou estadual)"
    elif pais in FORTES:
        mercado = "Europa: mercado forte"
    elif pais in EUROPA:
        mercado = "Europa: outros mercados"
    else:
        mercado = "Outros mercados"
    passagens = base[base.link == r["link"]]
    cat = ", ".join(f"{c} {a}" for c, a in sorted(zip(passagens.categoria, passagens.ano), key=lambda t: (t[1], t[0])))
    ent = entradas.loc[r["link"]] if r["link"] in entradas.index else None
    return {
        "Jogador": r["titulo"].split(" - ")[0], "Nome completo": r["nome_completo"], "Nascimento": r["nascimento"][:10], "Idade hoje": idade,
        "Posição": r["posicao"], "Pé": r["pe"], "Altura (cm)": int(alt[1]) if alt else None, "Nacionalidade": r["nacionalidade"],
        "Passagens pela base do Cruzeiro": cat, "Primeiro ano na base": int(passagens.ano.min()) if len(passagens) else None,
        "Último ano na base": int(passagens.ano.max()) if len(passagens) else None, "Minutos na base (S17+S20)": int(passagens.minutos.sum()) if len(passagens) else 0,
        "Origem": f"Contratado ({ent.outro_clube}, {ent.data})" if ent is not None else "Formado ou sem registro de entrada",
        "Clube hoje (ogol)": clube, "Clube (nome padronizado)": nome_clube, "Emprestado?": "Sim" if atual and "(E)" in atual["equipe"] else "Não",
        "Dono do passe": (re.findall(r"\[([^\]]+)\]", atual["equipe"]) or [""])[-1] if atual and "(E)" in atual["equipe"] else "",
        "País do clube (código)": pais, "País do clube": PAISES.get(pais, pais), "Mercado (provisório)": mercado,
        "Temporada mais recente": atual["temporada"] if atual else "", "Jogos na temporada mais recente": inteiro(atual["jogos"]) if atual else None,
        "Gols": inteiro(atual["gols"]) if atual else None, "Assistências": inteiro(atual["assistencias"]) if atual else None,
        "Jogos profissionais na carreira (ogol)": pro_total, "Jogos pelo Cruzeiro profissional": pro_cru,
        "Últimas passagens": " | ".join(f"{c['temporada']} {c['equipe']} ({c['jogos']})" for c in prof[:4]),
        "Situação (ogol)": r["situacao"], "ogol": r["link"],
    }


def selecoes():
    """Jogos por seleções (ogol_selecoes.py). Devolve uma linha por link; vazio se a coleta ainda não existe."""
    f = PASTA / "dados" / "brutos" / "selecoes" / "equipes_jogadores.csv"
    if not f.exists():
        return pd.DataFrame(columns=["ogol"])
    d = pd.read_csv(f, dtype=str)
    d = d[d.secao.str.startswith("Seleção", na=False)].copy()
    d["j"] = pd.to_numeric(d.jogos, errors="coerce").fillna(0).astype(int)
    d["g"] = pd.to_numeric(d.gols, errors="coerce").fillna(0).astype(int)
    d["categoria"] = d.categoria.fillna("Olímpica")          # sem rótulo no ogol = seleção olímpica (ex.: /equipe/brasil/23545)
    base = d[d.secao.str.contains("Outras")]
    princ = d[d.secao.str.contains("Profissionais")]
    out = pd.DataFrame({"ogol": sorted(set(d.link))}).set_index("ogol")
    out["Seleção de base (categorias)"] = base.groupby("link").apply(lambda x: ", ".join(f"{e} {c} ({j})" for e, c, j in zip(x.equipe, x.categoria, x.j)))
    out["Jogos em seleção de base"] = base.groupby("link").j.sum()
    out["Gols em seleção de base"] = base.groupby("link").g.sum()
    out["Jogos pela seleção principal"] = princ.groupby("link").j.sum()
    out["Seleção principal"] = princ.groupby("link").equipe.first()
    return out.reset_index()


def main():
    base, entradas = base_do_cruzeiro()
    tab = pd.DataFrame([linha_jogador(r, base, entradas) for r in carregar_perfis()])
    sel = selecoes()
    tab["ogol"] = tab.ogol.str.rstrip("/")
    tab = tab.merge(sel, on="ogol", how="left")
    for c in ["Jogos em seleção de base", "Gols em seleção de base", "Jogos pela seleção principal"]:
        if c in tab:
            tab[c] = tab[c].fillna(0).astype(int)
    if "Jogos em seleção de base" in tab:
        tab["Foi à seleção de base?"] = (tab["Jogos em seleção de base"] > 0).map({True: "Sim", False: "Não"})
    tab = tab.sort_values(["Mercado (provisório)", "Jogos na temporada mais recente"], ascending=[True, False])
    hoje = tab[tab["Mercado (provisório)"] != "Sem clube ou fora de atividade"]
    res = (tab.groupby(["Mercado (provisório)", "País do clube"]).size().rename("Jogadores").reset_index().sort_values(["Mercado (provisório)", "Jogadores"], ascending=[True, False]))
    lista = pd.read_csv(PASTA / "dados" / "manuais" / "base_sucessos.csv", sep=";")
    lig = []
    cols = ["Jogador", "Nascimento", "Passagens pela base do Cruzeiro", "Clube hoje (ogol)", "Emprestado?", "Dono do passe", "País do clube", "Mercado (provisório)",
            "Temporada mais recente", "Jogos na temporada mais recente", "ogol"]
    for _, l in lista.iterrows():
        apelido = {"Kaiki Bruno": "Kaiki", "Otávio": "Otávio Costa"}.get(l["Jogador"], l["Jogador"])     # nome no ogol diferente do da lista
        m = tab[tab.Jogador.map(norm) == norm(apelido)]
        if m.empty:
            lig.append({"Nome da lista": l["Jogador"], "Clube hoje (segundo a lista)": l["Clube hoje (segundo a lista)"], "Achado na base 2018-2026": "NÃO"})
        for _, x in m.iterrows():
            lig.append({"Nome da lista": l["Jogador"], "Clube hoje (segundo a lista)": l["Clube hoje (segundo a lista)"], "Achado na base 2018-2026": "Sim", **x[cols].to_dict()})
    lig = pd.DataFrame(lig)
    texto = [
        "ONDE ESTÃO HOJE OS JOGADORES QUE PASSARAM PELA BASE DO CRUZEIRO (2018 a 2026) — para o Felipe filtrar",
        "",
        "Fonte: ogol (página de cada jogador). 'Hoje' = 17/12/2026. Clube hoje = o que o ogol mostra no título da página; se o jogador está emprestado, aparece o clube onde joga e o dono do passe.",
        "Mercado (provisório): Série A 2026 = os 20 clubes do Brasileirão 2026; 'Europa: mercado forte' = Inglaterra/Reino Unido, Espanha, Itália, Alemanha, França, Portugal e Holanda (lista em FORTES no script; muda em um ponto só).",
        "Critério do Felipe: titular na Série A ou em mercado forte da Europa. A coluna 'Jogos na temporada mais recente' é só o NÚMERO DE JOGOS do ogol, não diz se foi titular. Para os que sobrarem no filtro, buscamos minutos e titularidades.",
        "'Reino Unido' junta Inglaterra, Escócia e Gales: conferir o clube antes de contar como mercado forte.",
        "Origem: 'Contratado' = há registro de entrada por transferência na base do Cruzeiro (de outro clube). 'Formado ou sem registro' = não há entrada registrada na base (formado na casa ou antes de 2018).",
        "Atenção: quem está hoje no elenco profissional do Cruzeiro aparece como 'Série A 2026' mesmo com 0 jogos (garotos só inscritos). Filtre por 'Jogos na temporada mais recente'.",
        "Lista do Felipe: homônimos aparecem em mais de uma linha; o certo é conferir pelo nascimento. 'NÃO' = não passou pelo sub-17/sub-20 do Cruzeiro entre 2018 e 2026 no ogol (saiu antes de 2018 ou de categoria mais nova).",
        "Seleções: jogos por seleções de base (S15 a S23) e principal, da página 'equipes' de cada jogador no ogol. 0 = nenhum jogo registrado (pode ter sido convocado sem entrar em campo).",
        "Limite: o ogol só guarda nome e país do clube na carreira, não a divisão; só no Brasil separamos a Série A. Jogos pelo Cruzeiro profissional = temporadas sem [S..] e sem (E) no clube Cruzeiro.",
    ]
    with pd.ExcelWriter(PASTA / "relatorios" / "base_historica_hoje.xlsx", engine="openpyxl") as w:
        pd.DataFrame({"Leia primeiro": texto}).to_excel(w, sheet_name="Leia primeiro", index=False)
        hoje.to_excel(w, sheet_name="Em time profissional hoje", index=False)
        tab.to_excel(w, sheet_name="Todos", index=False)
        res.to_excel(w, sheet_name="Resumo por mercado", index=False)
        lig.to_excel(w, sheet_name="Lista do Felipe", index=False)
    tab.to_csv(PASTA / "relatorios" / "base_historica_hoje.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")
    formatar(PASTA / "relatorios" / "base_historica_hoje.xlsx")
    print(len(tab), "jogadores |", len(hoje), "em time profissional hoje")
    print(tab["Mercado (provisório)"].value_counts().to_string())
    print(res.to_string(index=False))
    br = tab[(tab["País do clube (código)"] == "BR") & (tab["Mercado (provisório)"] == "Brasil (outra divisão ou estadual)")]["Clube (nome padronizado)"].value_counts().head(25)
    print("Clubes do Brasil fora da lista da Série A 2026 (conferir nomes):", br.to_dict())


def formatar(path):
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = load_workbook(path)
    for ws in wb.worksheets:
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3864")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "B2" if ws.title != "Leia primeiro" else "A2"
        if ws.title != "Leia primeiro":
            ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            w = max(len(str(c.value)) if c.value is not None else 0 for c in col[:100])
            ws.column_dimensions[col[0].column_letter].width = min(max(10, w + 2), 60 if ws.title != "Leia primeiro" else 150)
    ws = wb["Leia primeiro"]
    for row in ws.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(path)


if __name__ == "__main__":
    main()
