"""Monta as listas do segundo modelo (a base): quem foi contratado para o sub-20 do Cruzeiro na gestão Pedrinho e quem forma o grupo de comparação.

Fonte: ogol.com.br, equipe "Cruzeiro (S20)" (id 27021): página Transferências e página Jogadores de cada temporada.
O ogol permite a coleta (robots.txt só bloqueia /zzmap_v3.php); leitura direta com requests e pausa de 3 s.

Saídas:
  dados/brutos/ogol_transferencias_s20.csv   todas as entradas e saídas do sub-20 (2023 a 2026), com o link do jogador
  dados/brutos/ogol_s20_elenco.csv           jogadores que atuaram pelo sub-20 em 2024, 2025 e 2026 (jogos, gols, minutos)
  dados/manuais/base_contratados.csv         grupo A: contratados para a base desde 29/04/2024 (o Felipe confere)
"""
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PASTA = Path(__file__).resolve().parent.parent
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro", "Accept-Language": "pt-BR,pt;q=0.9"}
BASE = "https://www.ogol.com.br"
TIMES = {"S20": "/equipe/cruzeiro/27021", "S17": "/equipe/cruzeiro/27022"}     # sub-20 e sub-17 do Cruzeiro no ogol
INICIO_GESTAO = "2024-04-29"
EPOCAS = {2023: 152, 2024: 153, 2025: 154, 2026: 155}     # epoca_id = ano - 1871


def pegar(url):
    r = requests.get(BASE + url, headers=H, timeout=40)
    time.sleep(3)
    if r.status_code != 200 or "Attention Required" in r.text[:3000]:
        print("PARANDO: resposta inesperada", r.status_code, url)
        sys.exit(1)
    return BeautifulSoup(r.text, "lxml")


def link_jogador(tr):
    for a in tr.find_all("a", href=True):
        if re.match(r"/jogador/[^/]+/\d+$", a["href"]):
            return BASE + a["href"]
    return None


def transferencias():
    out = []
    for cat, S20 in TIMES.items():
      for ano, ep in EPOCAS.items():
        s = pegar(f"{S20}/transferencias?epoca_id={ep}")
        for k, tb in enumerate(s.find_all("table")[:2]):
            for tr in tb.find_all("tr")[1:]:
                c = [x.get_text(" ", strip=True) for x in tr.find_all("td")]
                if len(c) >= 5:
                    out.append({"categoria": cat, "epoca": ep, "sentido": "entrada" if k == 0 else "saida", "jogador": c[0], "outro_clube": c[1],
                                "valor": c[2], "tipo": c[3], "data": c[4], "link": link_jogador(tr)})
    return pd.DataFrame(out).drop_duplicates(["categoria", "sentido", "jogador", "data", "outro_clube"])


def elenco():
    out = []
    for cat, S20 in TIMES.items():
      for ano in (2024, 2025, 2026):
        s = pegar(f"{S20}/jogadores?epoca_stats_id={EPOCAS[ano]}")
        for tb in s.find_all("table"):
            cab = [c.get_text(strip=True) for c in tb.find_all("tr")[0].find_all(["th", "td"])] if tb.find_all("tr") else []
            if "GM" in cab and "J" in cab and len(tb.find_all("tr")) > 10:
                for tr in tb.find_all("tr")[1:]:
                    c = [x.get_text(" ", strip=True) for x in tr.find_all("td")]
                    if len(c) >= 12 and link_jogador(tr):
                        out.append({"categoria": cat, "ano": ano, "jogador": c[2], "posicao": c[3], "jogos": int(c[4] or 0), "gols": int(c[5] or 0),
                                    "minutos": int(re.sub(r"\D", "", c[9]) or 0), "link": link_jogador(tr)})
                break
    return pd.DataFrame(out)


def main():
    t = transferencias()
    t.to_csv(PASTA / "dados" / "brutos" / "ogol_transferencias_s20.csv", index=False, encoding="utf-8")
    e = elenco()
    e.to_csv(PASTA / "dados" / "brutos" / "ogol_s20_elenco.csv", index=False, encoding="utf-8")
    print("transferências:", len(t), "| elenco (jogador-ano):", len(e), "| jogadores:", e.link.nunique())

    ent = t[(t.sentido == "entrada") & (t.data >= INICIO_GESTAO)].copy()
    ent = ent[(ent.outro_clube != "Cruzeiro") & (ent.tipo != "Volta de Empréstimo")]
    ent = ent.sort_values("data").drop_duplicates("link")            # primeira entrada na gestão (sub-17 ou sub-20)
    # quem já estava no sub-20 antes de 29/04/2024 (empréstimo renovado) não é contratação nova
    antes = set(t[(t.sentido == "entrada") & (t.data < INICIO_GESTAO) & (t.outro_clube != "Cruzeiro")].jogador)
    ent["observacao"] = ent.jogador.map(lambda n: "já estava no sub-20 antes de 29/04/2024 (empréstimo renovado)" if n in antes else "")
    ent["link"] = ent.link.fillna(ent.jogador.map(e.drop_duplicates("jogador").set_index("jogador").link))
    ent[["jogador", "categoria", "link", "outro_clube", "tipo", "valor", "data", "observacao"]].rename(
        columns={"categoria": "Categoria", "jogador": "Jogador", "link": "ogol", "outro_clube": "Veio de", "tipo": "Tipo", "valor": "Valor", "data": "Chegada",
                 "observacao": "Observação"}).to_csv(PASTA / "dados" / "manuais" / "base_contratados.csv", sep=";", index=False, encoding="utf-8")
    print(ent[["jogador", "categoria", "outro_clube", "tipo", "data", "observacao"]].to_string(index=False, max_colwidth=36))


if __name__ == "__main__":
    main()
