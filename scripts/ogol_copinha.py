"""Copinha (Copa São Paulo de Futebol Júnior) no ogol: quem jogou as fases finais e onde está hoje.

Pergunta do projeto: o que os garotos que chegaram longe (Série A / Europa forte) tinham NA ÉPOCA da Copinha?
Edições 2015-2026 (2021 não houve, pandemia), todas as fases (1ª fase incluída em 19/12/2026; ~255 jogos por edição).
Ordem de coleta: 2026, 2025, 2024 primeiro (lista de observação da Copinha 2027), depois as edições antigas.
A Copinha 2027 (id 229489) só entra depois dos jogos: jogo sem escalação fica no cache e não é lido de novo.

  python -X utf8 scripts/ogol_copinha.py jogos        lista os jogos de cada fase (≈ 40 páginas; abre a página de cada grupo da 1ª fase)
  python -X utf8 scripts/ogol_copinha.py refazer 2026 refaz a lista só desse(s) ano(s) e coleta as escalações e perfis que faltarem
  python -X utf8 scripts/ogol_copinha.py escalacoes   lê cada jogo: jogadores, time, titular/reserva, minuto de entrada
  python -X utf8 scripts/ogol_copinha.py perfis       perfil + carreira de cada jogador (reaproveita o cache da base do Cruzeiro)
  python -X utf8 scripts/ogol_copinha.py converter    tabelas em dados/brutos/copinha/
  python -X utf8 scripts/ogol_copinha.py tudo         as quatro etapas em sequência (pode rodar de novo: continua de onde parou)

Pausa de 3 s entre páginas (robots.txt do ogol respeitado: só páginas públicas de jogo, edição e jogador).
"""
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ogol_base_historico as hist  # noqa: E402  (perfil() e o cache de perfis já baixados)

PASTA = Path(__file__).resolve().parent.parent
SAIDA = PASTA / "dados" / "brutos" / "copinha"
SAIDA.mkdir(parents=True, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro", "Accept-Language": "pt-BR,pt;q=0.9"}
BASE = "https://www.ogol.com.br"
EDICOES = {2015: 75088, 2016: 92915, 2017: 102499, 2018: 119747, 2019: 130001, 2020: 140634, 2022: 161104, 2023: 169976,
           2024: 180577, 2025: 193105, 2026: 209727}
COPINHA_2027 = 229489


def prioridade(ano):
    """Edições recentes primeiro (são a base da lista de 2027); depois as antigas, da mais nova para a mais velha."""
    return (0, -ano) if ano >= 2024 else (1, -ano)
PAUSA = 3
_ultimo = [0.0]


def pegar(url):
    for tentativa in range(4):
        espera = PAUSA - (time.time() - _ultimo[0])
        if espera > 0:
            time.sleep(espera)
        try:
            r = requests.get(url if url.startswith("http") else BASE + url, headers=H, timeout=40)
            _ultimo[0] = time.time()
            if r.status_code == 200:
                return BeautifulSoup(r.text, "html.parser")
            print("  HTTP", r.status_code, url, flush=True)
            if r.status_code in (403, 429):
                time.sleep(120)
        except requests.RequestException as e:
            _ultimo[0] = time.time()
            print("  erro de rede", url, e, flush=True)
            time.sleep(30)
    raise RuntimeError(f"não consegui abrir {url}")


def links_de_jogo(p):
    return sorted({a["href"] for a in p.find_all("a", href=True) if re.match(r"^/jogo/\d{4}-\d\d-\d\d-[^/]+/\d+$", a["href"])})


def jogos(anos=None):
    """Lista os jogos de cada fase. Com `anos`, refaz só essas edições e junta com a lista que já existe."""
    linhas = []
    for ano, ed in EDICOES.items():
        if anos and ano not in anos:
            continue
        s = pegar(f"/edition.php?id_edicao={ed}")
        fases = []
        for a in s.find_all("a", href=True):
            m = re.search(r"[?&]fase=(\d+)", a["href"])
            nome = a.get_text(strip=True)
            if m and "/edicao/" in a["href"] and nome and (nome, m.group(1)) not in fases:
                fases.append((nome, m.group(1)))
        print(ano, "fases:", [f for f, _ in fases], flush=True)
        for nome, fid in fases:
            p = pegar(f"/edition.php?id_edicao={ed}&fase={fid}")
            ls = links_de_jogo(p)
            grupos = sorted({m.group(1) for a in p.find_all("a", href=True) if (m := re.search(r"[?&]grupo=(\d+)", a["href"]))})
            if grupos:                                     # 1ª fase: os jogos ficam na página de cada grupo
                # (20/12/2026: em 2026 a página da fase já mostrava 64 jogos e os grupos não eram abertos; faltavam 128)
                for g in grupos:
                    ls += links_de_jogo(pegar(f"/edition.php?id_edicao={ed}&fase={fid}&grupo={g}"))
                ls = sorted(set(ls))
            print(f"  {nome}: {len(ls)} jogos", flush=True)
            linhas += [{"ano": ano, "edicao_id": ed, "fase": nome, "jogo": l} for l in ls]
    d = pd.DataFrame(linhas).drop_duplicates("jogo")
    if anos and (SAIDA / "lista_jogos.csv").exists():
        antes = pd.read_csv(SAIDA / "lista_jogos.csv")
        d = pd.concat([antes[~antes.ano.isin(anos)], antes[antes.ano.isin(anos)], d]).drop_duplicates("jogo")
        print("lista anterior:", len(antes), "| nova:", len(d))
    d.to_csv(SAIDA / "lista_jogos.csv", index=False, encoding="utf-8")
    print("jogos:", len(d), d.groupby("ano").size().to_dict())


def calendario(anos):
    """Completa a lista pelo calendário da edição (páginas de 50 jogos). 20/12/2026: em 2026 as páginas da 1ª fase só
    mostram a última rodada (64 de 192 jogos); o calendário tem todas. Jogo novo com data até o último jogo conhecido da
    1ª fase = 1ª fase (as fases seguintes já vêm completas)."""
    lista = pd.read_csv(SAIDA / "lista_jogos.csv")
    novos = []
    for ano in anos:
        ed = EDICOES[ano]
        s = pegar(f"/edition.php?id_edicao={ed}")
        cal = next((a["href"] for a in s.find_all("a", href=True) if a["href"].rstrip("/").endswith("/calendario")), None)
        if not cal:
            print(ano, "sem página de calendário", flush=True)
            continue
        links, pagina = set(), 1
        while True:
            p = pegar(cal if pagina == 1 else f"{cal}?fase_in=0&equipa=0&estado=&filtro=&op=calendario&page={pagina}")
            ls = set(links_de_jogo(p)) - links
            if not ls:
                break
            links |= ls
            pagina += 1
        conhecidos = set(lista.jogo)
        fim_1a = lista[(lista.ano == ano) & (lista.fase == "1ª Fase")].jogo.str.split("/").str[2].str[:10].max()
        for l in sorted(links - conhecidos):
            data = l.split("/")[2][:10]
            novos.append({"ano": ano, "edicao_id": ed, "fase": "1ª Fase" if fim_1a and data <= fim_1a else "?", "jogo": l})
        print(f"{ano}: calendário com {len(links)} jogos ({pagina - 1} páginas); novos na lista: {len(links - conhecidos)}", flush=True)
    if novos:
        lista = pd.concat([lista, pd.DataFrame(novos)]).drop_duplicates("jogo")
        lista.to_csv(SAIDA / "lista_jogos.csv", index=False, encoding="utf-8")
    print("jogos:", len(lista), lista.groupby("ano").size().to_dict(), flush=True)


def escalacao(link):
    s = pegar(link)
    titulo = s.title.get_text(" ", strip=True) if s.title else ""
    card = None
    for c in s.find_all("div", class_="card-data"):
        if c.find(string=re.compile(r"^\s*Escalações\s*$")):
            card = c
            break
    out = []
    if card:
        for i_linha, row in enumerate(card.find_all("div", class_="zz-tpl-row")):
            cols = row.find_all("div", class_="zz-tpl-col", recursive=False)
            for lado, col in enumerate(cols[:2]):
                for pl in col.find_all("div", class_="player"):
                    a = pl.find("a", href=re.compile(r"^/jogador/"))
                    if not a:
                        continue
                    txt = pl.get_text(" ", strip=True)
                    out.append({"link": a["href"].split("?")[0], "nome": a.get_text(" ", strip=True), "lado": "casa" if lado == 0 else "fora",
                                "bloco": i_linha, "texto": txt})
    return {"jogo": link, "titulo": titulo, "jogadores": out}


def escalacoes():
    lista = pd.read_csv(SAIDA / "lista_jogos.csv")
    cache = SAIDA / "escalacoes_cache.jsonl"
    feitos = set()
    if cache.exists():
        feitos = {json.loads(l)["jogo"] for l in cache.open(encoding="utf-8")}
    lista = lista.assign(_p=lista.ano.map(prioridade)).sort_values("_p", kind="stable")
    falta = [j for j in lista.jogo if j not in feitos]
    print(f"{len(lista)} jogos; {len(feitos)} já lidos; faltam {len(falta)}", flush=True)
    with cache.open("a", encoding="utf-8") as f:
        for i, j in enumerate(falta, 1):
            r = escalacao(j)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            if i % 20 == 0:
                print(f"  {i}/{len(falta)}", flush=True)


def perfis():
    esc = [json.loads(l) for l in (SAIDA / "escalacoes_cache.jsonl").open(encoding="utf-8")]
    ano_jogo = pd.read_csv(SAIDA / "lista_jogos.csv").set_index("jogo").ano.to_dict()
    ultimo = {}
    for e in esc:
        for p in e["jogadores"]:
            ultimo[p["link"]] = max(ultimo.get(p["link"], 0), ano_jogo.get(e["jogo"], 0))
    links = sorted(ultimo, key=lambda l: (prioridade(ultimo[l]), l))          # jogadores das edições recentes primeiro
    cache = SAIDA / "perfis_cache.jsonl"
    feitos = {}
    for arq in (hist.SAIDA / "perfis_cache.jsonl", cache):            # reaproveita quem já foi baixado na base do Cruzeiro
        if arq.exists():
            for l in arq.open(encoding="utf-8"):
                r = json.loads(l)
                feitos[r["link"].replace(BASE, "")] = r
    falta = [l for l in links if l not in feitos]
    print(f"{len(links)} jogadores; {len(links) - len(falta)} já têm perfil; faltam {len(falta)}", flush=True)
    erros = 0
    with cache.open("a", encoding="utf-8") as f:
        for i, l in enumerate(falta, 1):
            try:
                r = hist.perfil(l)
                r["link"] = l
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                f.flush()
                erros = 0
            except Exception as e:
                erros += 1
                print("  falhou", l, e, flush=True)
                if erros >= 5:
                    print("PAROU: 5 erros seguidos; rode de novo depois", flush=True)
                    return
            if i % 50 == 0:
                print(f"  {i}/{len(falta)}", flush=True)


def converter():
    lista = pd.read_csv(SAIDA / "lista_jogos.csv")
    esc = [json.loads(l) for l in (SAIDA / "escalacoes_cache.jsonl").open(encoding="utf-8")]
    linhas = []
    for e in esc:
        m = re.match(r"(.+?) (\d+)-(\d+).*? (.+?) \((\d\d-\d\d-\d{4})\)", e["titulo"])
        casa, fora = (m.group(1), m.group(4)) if m else ("", "")
        for p in e["jogadores"]:
            tem_minuto = bool(re.search(r"\d+'", p["texto"]))          # no banco, um minuto marcado = entrou em campo
            linhas.append({"jogo": e["jogo"], "link": p["link"], "nome": p["nome"], "time": casa if p["lado"] == "casa" else fora,
                           "titular": p["bloco"] == 0, "jogou": p["bloco"] == 0 or tem_minuto, "texto": p["texto"]})
    j = pd.DataFrame(linhas).merge(lista[["jogo", "ano", "fase"]], on="jogo", how="left")
    j.to_csv(SAIDA / "jogadores_jogos.csv", index=False, encoding="utf-8")
    print("participações:", len(j), "| jogadores únicos:", j.link.nunique(), "| jogos com escalação:", j.jogo.nunique(), "de", len(lista))
    perf = {}
    for arq in (hist.SAIDA / "perfis_cache.jsonl", SAIDA / "perfis_cache.jsonl"):
        if arq.exists():
            for l in arq.open(encoding="utf-8"):
                r = json.loads(l)
                perf[r["link"].replace(BASE, "")] = r
    pf = [{k: v for k, v in perf[l].items() if k != "carreira"} | {"link": l} for l in j.link.unique() if l in perf]
    car = [c | {"link": l} for l in j.link.unique() if l in perf for c in perf[l]["carreira"]]
    pd.DataFrame(pf).to_csv(SAIDA / "perfis.csv", index=False, encoding="utf-8")
    pd.DataFrame(car).to_csv(SAIDA / "carreiras.csv", index=False, encoding="utf-8")
    print("perfis:", len(pf), "| linhas de carreira:", len(car))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    anos = {int(a) for a in sys.argv[2:]} or None
    if cmd == "refazer":                               # refazer 2026: lista desse ano + escalações e perfis novos
        jogos(anos)
        calendario(anos)
        escalacoes()
        perfis()
        converter()
    if cmd in ("jogos", "tudo"):
        jogos(anos)
    if cmd in ("escalacoes", "tudo"):
        escalacoes()
    if cmd in ("perfis", "tudo"):
        perfis()
    if cmd in ("converter", "tudo"):
        converter()
