"""Automação: para cada jogador, lê no ogol a página de jogos de cada temporada e grava os dados da tabela em arquivo.

Uso (na pasta do projeto):
    python -X utf8 scripts/ogol_jogos.py --jogador "Kaio Jorge"      # um jogador
    python -X utf8 scripts/ogol_jogos.py --todos                      # todos da lista (retomável)

Sem print: um Chrome automatizado é barrado pela verificação anti-robô da Cloudflare do ogol (testado em 17/12/2026), e isso
não se contorna. A leitura direta da página (requests) é servida normalmente e dá os mesmos números, então não há print para apagar.
Se a Cloudflare aparecer também aqui, o script PARA (não insiste). Espera 3 s entre páginas; o robots.txt do ogol permite.

Saída: dados/brutos/ogol_jogos/<id>_<epoca>.csv (um arquivo por jogador e temporada; o que já existe é pulado) e,
no fim, dados/brutos/ogol_jogos_todos.csv com tudo junto.

Conferência: a soma de jogos, minutos e gols lidos na tabela de jogos é comparada com o resumo do próprio ogol.
"""
import argparse
import re
import time

from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PASTA = Path(__file__).resolve().parents[1]
SAIDA = PASTA / "dados" / "brutos" / "ogol_jogos"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro", "Accept-Language": "pt-BR,pt;q=0.9"}
LISTA = PASTA / "relatorios" / "contratacoes_cruzeiro_pedrinho.csv"
EXTRAS = PASTA / "dados" / "manuais" / "jogadores_extra.csv"      # base e outros: colunas Jogador;ogol;Chegada
ESPERA = 3.0
ULTIMA_EPOCA = 2026 - 1871                                       # epoca_id = ano - 1871
COLUNAS = ["jogador", "ogol", "epoca_id", "data", "resultado", "competicao", "fase", "equipe", "lado", "adversario",
           "placar", "minutos", "titular", "nao_utilizado", "entrou", "saiu", "amarelo", "vermelho", "gols", "nota"]


def num(txt):
    m = re.search(r"\d+", txt or "")
    return int(m.group()) if m else 0


def ler_pagina(html, jogador, link, epoca):
    """Devolve (DataFrame de jogos, dict de conferência) ou (None, motivo) se a página não for a esperada."""
    s = BeautifulSoup(html, "lxml")
    titulo = s.title.string if s.title and s.title.string else ""
    if "Jogos Realizados" not in titulo:
        return None, f"título inesperado: {titulo[:60]}"
    tabelas = s.find_all("table")
    if len(tabelas) < 2:
        return pd.DataFrame(columns=COLUNAS), {"jogos_resumo": 0, "jogos_lidos": 0, "ok": True, "gols_ok": True}

    # resumo do ogol: última linha = total (J, ..., M minutos, ..., GM gols)
    total = [c.get_text(" ", strip=True) for c in tabelas[0].find_all("tr")[-1].find_all("td")]
    resumo = {"jogos_resumo": num(total[1]), "min_resumo": num(total[6]), "gols_resumo": num(total[9])}

    linhas = []
    for tr in [x for tb in tabelas[1:] for x in tb.find_all("tr")[1:]]:
        c = [x.get_text(" ", strip=True) for x in tr.find_all("td")]
        if len(c) < 15 or not re.match(r"\d{4}/\d\d/\d\d", c[1]):
            continue
        trocas = c[9]
        nu = c[8] == "NU"
        entrou = re.search(r"7 (\d+)'", trocas)
        saiu = re.findall(r"8 (\d+)'", trocas)
        gols = 0 if c[12] == "-" else num(c[12]) or 1     # 1 gol = ícone sem texto; 2 ou mais = "x2"
        nota = c[14].replace(",", ".")
        linhas.append({
            "jogador": jogador, "ogol": link, "epoca_id": epoca, "data": c[1].replace("/", "-"), "resultado": c[0],
            "competicao": c[2], "fase": c[3], "equipe": c[4], "lado": c[5].strip("()"), "adversario": c[6], "placar": c[7],
            "minutos": 0 if nu else num(c[8]), "titular": (not nu) and entrou is None, "nao_utilizado": nu,
            "entrou": int(entrou.group(1)) if entrou else None, "saiu": int(saiu[-1]) if saiu else None,
            "amarelo": c[10] == "R", "vermelho": c[11] == "R", "gols": gols,
            "nota": float(nota) if re.fullmatch(r"\d+(\.\d+)?", nota) else None,
        })
    df = pd.DataFrame(linhas, columns=COLUNAS)
    usados = df.loc[~df.nao_utilizado.astype(bool)]
    resumo.update({"jogos_lidos": len(usados), "min_lidos": int(usados.minutos.sum()), "gols_lidos": int(usados.gols.sum())})
    resumo["ok"] = resumo["jogos_lidos"] == resumo["jogos_resumo"] and resumo["min_lidos"] == resumo["min_resumo"]
    resumo["gols_ok"] = resumo["gols_lidos"] == resumo["gols_resumo"] or resumo["gols_lidos"] == 0   # goleiro: o resumo traz gols sofridos      # divergência de gols = aviso (ogol é inconsistente)
    return df, resumo


def lista_jogadores():
    df = pd.read_csv(LISTA, sep=";")
    out = df[["Jogador", "ogol", "Chegada"]].copy()
    if EXTRAS.exists():
        out = pd.concat([out, pd.read_csv(EXTRAS, sep=";")[["Jogador", "ogol", "Chegada"]]])
    out["Chegada"] = pd.to_datetime(out.Chegada, errors="coerce")
    return out.drop_duplicates("ogol").reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jogador", help="parte do nome")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--anos-antes", type=int, default=2, help="temporadas antes da chegada (padrão 2)")
    a = ap.parse_args()
    if not (a.jogador or a.todos):
        ap.error("use --jogador NOME ou --todos")

    jog = lista_jogadores()
    if a.jogador:
        jog = jog[jog.Jogador.str.contains(a.jogador, case=False, regex=False)]
    SAIDA.mkdir(parents=True, exist_ok=True)

    tarefas = []
    for r in jog.itertuples():
        ano0 = (r.Chegada.year if pd.notna(r.Chegada) else 2024) - a.anos_antes
        for epoca in range(max(ano0, 2022) - 1871, ULTIMA_EPOCA + 1):
            tarefas.append((r.Jogador, r.ogol, epoca))
    pendentes = [t for t in tarefas if not (SAIDA / f"{t[1].rstrip('/').split('/')[-1]}_{t[2]}.csv").exists()]
    print(f"{len(jog)} jogador(es), {len(tarefas)} páginas, {len(pendentes)} pendentes")
    if not pendentes:
        return consolidar()

    sessao = requests.Session()
    sessao.headers.update(HEADERS)
    problemas = 0
    for i, (nome, link, epoca) in enumerate(pendentes, 1):
        jid = link.rstrip("/").split("/")[-1]
        df = res = None
        for tentativa in range(3):
            r = sessao.get(f"{link}/jogos?epoca_id={epoca}", timeout=40)
            time.sleep(ESPERA * (tentativa + 1))
            if "cloudflare" in r.text[:3000].lower() and "Jogos Realizados" not in r.text[:3000]:
                print("Cloudflare pediu verificação: parando para não insistir. Rode de novo mais tarde.")
                return consolidar()
            df, res = ler_pagina(r.text, nome, link, epoca)
            if df is not None:
                break
            print(f"  [{i}/{len(pendentes)}] {nome} {epoca}: {res} (tentativa {tentativa + 1})")
        if df is None:
            problemas += 1
            continue
        df.to_csv(SAIDA / f"{jid}_{epoca}.csv", index=False)
        marca = ("ok" if res["ok"] else f"DIVERGE {res}") + ("" if res["gols_ok"] else f" | aviso gols {res['gols_lidos']} lidos x {res['gols_resumo']} no resumo")
        print(f"  [{i}/{len(pendentes)}] {nome} {epoca}: {len(df)} linhas | {marca}")
        if not res["ok"]:
            problemas += 1
    print(f"páginas com problema ou divergência: {problemas}")
    consolidar()


def consolidar():
    arqs = sorted(SAIDA.glob("*.csv"))
    if not arqs:
        return
    todos = pd.concat([pd.read_csv(f) for f in arqs], ignore_index=True)
    todos.to_csv(PASTA / "dados" / "brutos" / "ogol_jogos_todos.csv", index=False)
    print(f"consolidado: {len(todos)} linhas de {todos.jogador.nunique()} jogadores")


if __name__ == "__main__":
    main()
