"""Confere a base pelas páginas dos jogadores no ogol (segunda leitura, independente das listas de transferências do sub-20/sub-17).

Alvos: (1) os 29 jogadores do elenco de base do ogol que não estão nos grupos A e B;
       (2) os jogadores do grupo A sem jogo pelo Cruzeiro nos últimos 182 dias.
Para cada um guarda: clube atual, nascimento e o bloco 'Transferências' da página (texto).
Saída: dados/brutos/ogol_base_conferencia.csv (pausa de 3 s entre páginas; ogol permite coleta).
"""
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PASTA = Path(__file__).resolve().parent.parent
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro"}

s = pd.read_csv(PASTA / "dados/brutos/ogol_s20_elenco.csv")
g = pd.read_csv(PASTA / "dados/manuais/base_grupos.csv", sep=";")
rb = pd.read_csv(PASTA / "relatorios/ritmo_base.csv", sep=";", decimal=",")
for d in (s, g):
    d["id"] = d.link.str.extract(r"/(\d+)$")
fora = s[~s.id.isin(set(g.id))].drop_duplicates("id")
alvos = [("fora de A/B", r.jogador, r.link) for r in fora.itertuples()]
a = rb[(rb.Grupo.str.startswith("A")) & (rb["Jogos pelo Cruzeiro nos últimos 182 dias"] == 0)]
ga = g[g.grupo == "A"].reset_index(drop=True)
# alinha por posição (há nomes repetidos)
rba = rb[rb.Grupo.str.startswith("A")].reset_index(drop=True)
assert len(ga) == len(rba)
for i, row in rba.iterrows():
    if row["Jogos pelo Cruzeiro nos últimos 182 dias"] == 0:
        alvos.append(("A sem jogo recente", row.Jogador, ga.loc[i, "link"]))
print(len(alvos), "páginas")
saida = []
for grupo, nome, link in alvos:
    try:
        r = requests.get(link, headers=H, timeout=40)
        if r.status_code != 200 or "Attention Required" in r.text[:2000]:
            print("PARA:", link, r.status_code); break
        sp = BeautifulSoup(r.text, "html.parser")
        txt = sp.get_text(" ", strip=True)
        m = re.search(r"Clube atual\s+(.+?)\s+(Ligações|Agente|Ver mais|Histórico)", txt)
        n = re.search(r"Data de Nascimento\s+(\d{4}-\d{2}-\d{2})", txt)
        t = re.search(r"Transferências\s+(.+?)\s+(Retrospecto|Todas as Transferências|Colaboração|FFHS)", txt)
        saida.append({"Grupo da checagem": grupo, "Jogador": nome, "link": link, "Título": sp.title.get_text()[:80],
                      "Clube atual (ogol)": m.group(1) if m else "", "Nascimento": n.group(1) if n else "",
                      "Transferências (texto da página)": t.group(1)[:700] if t else ""})
    except Exception as e:
        print("erro", link, e)
    time.sleep(3)
pd.DataFrame(saida).to_csv(PASTA / "dados/brutos/ogol_base_conferencia.csv", index=False, encoding="utf-8")
print(len(saida), "salvas")
