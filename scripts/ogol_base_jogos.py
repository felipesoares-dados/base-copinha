"""Coleta os jogos (2024 a 2026) e o valor de mercado dos jogadores do sub-20 do segundo modelo.

Grupo A = dados/manuais/base_contratados.csv (contratados para a base na gestão).
Grupo B = jogadores com 10 jogos ou mais pelo sub-20 ou sub-17 em 2024, 2025 ou 2026 que não estão no grupo A (comparação).
Reaproveita o leitor de páginas de ogol_jogos.py. Leitura direta com requests, pausa de 3 s, retoma de onde parou,
e para se aparecer a verificação da Cloudflare.

Saídas: dados/brutos/ogol_jogos_base/<id>_<epoca>.csv, dados/brutos/ogol_jogos_base_todos.csv, dados/brutos/ogol_valor_mercado_base.csv
        dados/manuais/base_grupos.csv (quem está em A e em B)
"""
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ogol_jogos import HEADERS, ler_pagina          # noqa: E402
from ogol_valor_mercado import extrair_lista        # noqa: E402

PASTA = Path(__file__).resolve().parent.parent
SAIDA = PASTA / "dados" / "brutos" / "ogol_jogos_base"
EPOCAS = (153, 154, 155)                              # 2024, 2025, 2026
PAUSA = 3


def grupos():
    a = pd.read_csv(PASTA / "dados" / "manuais" / "base_contratados.csv", sep=";")
    # fora: renovações de empréstimo de quem já estava antes de 29/04/2024. Entra a exceção abaixo: compra definitiva em 26/12/2024
    a = a[a["Observação"].isna() | (a.Jogador == "José")].rename(columns={"Jogador": "jogador", "ogol": "link"})[["jogador", "link", "Chegada"]]
    a["jogador"] = a.jogador.replace({"José": "Janderson (José)"})
    a["grupo"] = "A"
    e = pd.read_csv(PASTA / "dados" / "brutos" / "ogol_s20_elenco.csv")
    jogos = e.groupby(["link", "jogador"]).jogos.max().reset_index()
    ids_a = set(a.link.str.rstrip("/").str.split("/").str[-1])          # o ogol troca o nome na URL (jose -> janderson), o número é fixo
    b = jogos[(jogos.jogos >= 10) & ~jogos.link.str.rstrip("/").str.split("/").str[-1].isin(ids_a)][["jogador", "link"]].copy()
    b["Chegada"] = None
    b["grupo"] = "B"
    # José/Janderson é contratado da gestão (compra definitiva em 26/12/2024) mesmo com empréstimo anterior
    tudo = pd.concat([a, b], ignore_index=True)
    tudo.to_csv(PASTA / "dados" / "manuais" / "base_grupos.csv", sep=";", index=False, encoding="utf-8")
    return tudo


def main():
    jog = grupos()
    print(jog.grupo.value_counts().to_dict())
    SAIDA.mkdir(parents=True, exist_ok=True)
    sessao = requests.Session()
    sessao.headers.update(HEADERS)
    tarefas = [(r.jogador, r.link, ep) for r in jog.itertuples() for ep in EPOCAS]
    pend = [t for t in tarefas if not (SAIDA / f"{t[1].rstrip('/').split('/')[-1]}_{t[2]}.csv").exists()]
    print(len(tarefas), "páginas de jogos,", len(pend), "pendentes")
    for i, (nome, link, ep) in enumerate(pend, 1):
        jid = link.rstrip("/").split("/")[-1]
        df = None
        for tentativa in range(3):
            r = sessao.get(f"{link}/jogos?epoca_id={ep}", timeout=40)
            time.sleep(PAUSA * (tentativa + 1))
            if "Jogos Realizados" not in r.text[:3000] and "cloudflare" in r.text[:3000].lower():
                print("Cloudflare pediu verificação: parando. Rode de novo mais tarde.")
                sys.exit(1)
            df, res = ler_pagina(r.text, nome, link, ep)
            if df is not None:
                break
        if df is None:
            print(f"  [{i}/{len(pend)}] {nome} {ep}: página inesperada, pulei")
            continue
        df.to_csv(SAIDA / f"{jid}_{ep}.csv", index=False)
        if i % 20 == 0:
            print(f"  [{i}/{len(pend)}] {nome} {ep}: {len(df)} linhas")
    todos = pd.concat([pd.read_csv(f) for f in sorted(SAIDA.glob("*.csv")) if f.stat().st_size > 5], ignore_index=True)
    todos.to_csv(PASTA / "dados" / "brutos" / "ogol_jogos_base_todos.csv", index=False)
    print("jogos consolidados:", len(todos), "de", todos.jogador.nunique(), "jogadores")

    # valor de mercado
    destino = PASTA / "dados" / "brutos" / "ogol_valor_mercado_base.csv"
    feitos = set(pd.read_csv(destino).link) if destino.exists() else set()
    linhas = [] if not destino.exists() else pd.read_csv(destino).to_dict("records")
    for r in jog.itertuples():
        if r.link in feitos:
            continue
        resp = sessao.get(r.link.rstrip("/") + "/valor-de-mercado", timeout=40)
        time.sleep(PAUSA)
        if resp.status_code != 200 or "Attention Required" in resp.text[:3000]:
            print("PARANDO no valor de mercado:", r.jogador, resp.status_code)
            break
        md = extrair_lista(resp.text, "marketData")
        if not md:
            linhas.append({"jogador": r.jogador, "link": r.link, "data": None, "equipe": None, "valor_eur": None})
        for x in md:
            linhas.append({"jogador": r.jogador, "link": r.link, "data": x["date"], "equipe": x["team"], "valor_eur": float(x["value"])})
    pd.DataFrame(linhas).to_csv(destino, index=False, encoding="utf-8")
    print("valor de mercado:", len(linhas), "linhas")


if __name__ == "__main__":
    main()
