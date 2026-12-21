"""Coleta o histórico da base do Cruzeiro (sub-17 e sub-20) de 2018 a 2023, ANTES da gestão Pedrinho, para o modelo da base.

Fonte: ogol.com.br (robots.txt só bloqueia /zzmap_v3.php); requests com pausa de 3 s; para se o site responder estranho.
Uso (na pasta do projeto):
    python -X utf8 scripts/ogol_base_historico.py lista     transferências e elencos de 2018 a 2023 (sub-17 e sub-20)   (~2 min)
    python -X utf8 scripts/ogol_base_historico.py perfis    perfil e carreira de cada jogador (retoma de onde parou)    (~30 a 40 min)
    python -X utf8 scripts/ogol_base_historico.py converter transforma o cache em CSV

Saídas em dados/brutos/historico/:
    transferencias_base_2018_2023.csv   entradas e saídas de cada categoria, por temporada
    elenco_base_2018_2023.csv           quem atuou em cada categoria e temporada (jogos, gols, minutos)
    perfis_cache.jsonl                  cache bruto (um jogador por linha)
    perfis_base_2018_2023.csv           nascimento, nacionalidade, posição, pé, altura, clube atual
    carreira_base_2018_2023.csv         carreira completa de cada jogador (temporada, equipe, jogos, gols, assistências)
"""
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PASTA = Path(__file__).resolve().parent.parent
SAIDA = PASTA / "dados" / "brutos" / "historico"
SAIDA.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro", "Accept-Language": "pt-BR,pt;q=0.9"}
BASE = "https://www.ogol.com.br"
TIMES = {"S20": "/equipe/cruzeiro/27021", "S17": "/equipe/cruzeiro/27022"}
ANOS = range(2018, 2024)                      # epoca_id = ano - 1871


def pegar(url):
    r = requests.get(BASE + url if url.startswith("/") else url, headers=H, timeout=40)
    time.sleep(3)
    if r.status_code != 200 or "Attention Required" in r.text[:3000]:
        print("PARANDO: resposta inesperada", r.status_code, url, flush=True)
        sys.exit(1)
    return BeautifulSoup(r.text, "lxml")


def link_jogador(tr):
    for a in tr.find_all("a", href=True):
        if re.match(r"/jogador/[^/]+/\d+$", a["href"]):
            return BASE + a["href"]
    return None


def lista():
    trans, elen = [], []
    for cat, p in TIMES.items():
        for ano in ANOS:
            ep = ano - 1871
            s = pegar(f"{p}/transferencias?epoca_id={ep}")
            for k, tb in enumerate(s.find_all("table")[:2]):
                for tr in tb.find_all("tr")[1:]:
                    c = [x.get_text(" ", strip=True) for x in tr.find_all("td")]
                    if len(c) >= 5:
                        trans.append({"categoria": cat, "ano": ano, "sentido": "entrada" if k == 0 else "saida", "jogador": c[0],
                                      "outro_clube": c[1], "valor": c[2], "tipo": c[3], "data": c[4], "link": link_jogador(tr)})
            s = pegar(f"{p}/jogadores?epoca_stats_id={ep}")
            n0 = len(elen)
            for tb in s.find_all("table"):
                cab = [c.get_text(strip=True) for c in tb.find_all("tr")[0].find_all(["th", "td"])] if tb.find_all("tr") else []
                if "GM" in cab and "J" in cab and len(tb.find_all("tr")) > 3:
                    for tr in tb.find_all("tr")[1:]:
                        c = [x.get_text(" ", strip=True) for x in tr.find_all("td")]
                        if len(c) >= 12 and link_jogador(tr):
                            elen.append({"categoria": cat, "ano": ano, "jogador": c[2], "posicao": c[3], "jogos": int(re.sub(r"\D", "", c[4]) or 0),
                                         "gols": int(re.sub(r"\D", "", c[5]) or 0), "minutos": int(re.sub(r"\D", "", c[9]) or 0), "link": link_jogador(tr)})
                    break
            print(cat, ano, "transferências:", sum(1 for t in trans if t["categoria"] == cat and t["ano"] == ano), "| elenco:", len(elen) - n0, flush=True)
    pd.DataFrame(trans).drop_duplicates(["categoria", "ano", "sentido", "jogador", "data", "outro_clube"]).to_csv(
        SAIDA / "transferencias_base_2018_2023.csv", index=False, encoding="utf-8")
    e = pd.DataFrame(elen)
    e.to_csv(SAIDA / "elenco_base_2018_2023.csv", index=False, encoding="utf-8")
    print("jogadores distintos no elenco:", e.link.nunique(), "| linhas jogador-temporada-categoria:", len(e))


def valor_depois(linhas, rotulo):
    for i, t in enumerate(linhas[:-1]):
        if t == rotulo:
            return linhas[i + 1]
    return ""


def perfil(link):
    s = pegar(link)
    linhas = s.get_text("\n", strip=True).split("\n")
    r = {"link": link, "titulo": s.title.string if s.title else "",
         "nome_completo": valor_depois(linhas, "Nome"), "nascimento": valor_depois(linhas, "Data de Nascimento"),
         "nacionalidade": valor_depois(linhas, "Nacionalidade"), "posicao": valor_depois(linhas, "Posição"),
         "pe": valor_depois(linhas, "Pé preferencial"), "altura_peso": valor_depois(linhas, "Altura / Peso"),
         "situacao": valor_depois(linhas, "Situação"), "carreira": []}
    tb = s.find("table", class_="career")
    ano = ""
    if tb:
        for tr in tb.find_all("tr")[1:]:
            td = tr.find_all("td")
            if len(td) < 6:
                continue
            if td[1].get_text(strip=True):
                ano = td[1].get_text(strip=True)
            m = re.search(r"flag:([A-Za-z]{2,3})", str(td[2])) or re.search(r"bandeiras/flag_\d+_([a-z]{2,3})_", str(td[2]))   # Inglaterra/Escócia vêm como imagem
            a = td[2].find("a", href=True)
            r["carreira"].append({"temporada": ano, "equipe": td[2].get_text(" ", strip=True), "pais_clube": m.group(1) if m else "",
                                  "equipe_link": a["href"] if a else "", "jogos": td[3].get_text(strip=True),
                                  "gols": td[4].get_text(strip=True), "assistencias": td[5].get_text(strip=True)})
    return r


def perfis():
    e = pd.read_csv(SAIDA / "elenco_base_2018_2023.csv")
    links = list(dict.fromkeys(e.link))
    recente = PASTA / "dados" / "brutos" / "ogol_s20_elenco.csv"          # base de 2024 a 2026 (coletada antes)
    if recente.exists():
        links += [l for l in dict.fromkeys(pd.read_csv(recente).link.dropna()) if l not in links]
    cache = SAIDA / "perfis_cache.jsonl"
    feitos = set()
    if cache.exists():
        feitos = {json.loads(l)["link"] for l in cache.read_text(encoding="utf-8").splitlines() if l.strip()}
    falta = [l for l in links if l not in feitos]
    print(f"{len(links)} jogadores; {len(feitos)} já coletados; faltam {len(falta)}", flush=True)
    with open(cache, "a", encoding="utf-8") as f:
        for i, l in enumerate(falta, 1):
            f.write(json.dumps(perfil(l), ensure_ascii=False) + "\n")
            f.flush()
            if i % 25 == 0:
                print(f"  {i}/{len(falta)}", flush=True)
    converter()


def converter():
    cache = SAIDA / "perfis_cache.jsonl"
    reg = [json.loads(l) for l in cache.read_text(encoding="utf-8").splitlines() if l.strip()]
    pd.DataFrame([{k: v for k, v in r.items() if k != "carreira"} for r in reg]).to_csv(SAIDA / "perfis_base_2018_2023.csv", index=False, encoding="utf-8")
    carr = [{"link": r["link"], **c} for r in reg for c in r["carreira"]]
    pd.DataFrame(carr).to_csv(SAIDA / "carreira_base_2018_2023.csv", index=False, encoding="utf-8")
    print("perfis:", len(reg), "| linhas de carreira:", len(carr))


if __name__ == "__main__":
    {"lista": lista, "perfis": perfis, "converter": converter}[sys.argv[1]]()
