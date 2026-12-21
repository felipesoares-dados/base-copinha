"""Coleta a página /equipes de cada jogador no ogol: clubes (profissional e base) e SELEÇÕES (principal e de base: S15, S17, S20, S23...).

Jogadores: base do Cruzeiro 2018-2026 (perfis_cache.jsonl), contratados da gestão Pedrinho (ogol_jogadores_perfil.csv) e elencos do Artur Jorge.
Saída: dados/brutos/selecoes/equipes_cache.jsonl (retoma de onde parou) e equipes_jogadores.csv (uma linha por jogador x equipe).
Desde 19/12/2026 mora no projeto Base_Copinha; contratados e elencos do Artur vêm do projeto irmão Contratacoes_Cruzeiro,
e o equipes_jogadores.csv é copiado para lá também (o Passo 08 do profissional usa).
Uso: python -X utf8 scripts/ogol_selecoes.py [coletar|converter]
ogol permite (robots.txt não bloqueia /jogador/*/equipes); 3 s entre páginas.
"""
import json, re, sys, time
from pathlib import Path
import pandas as pd, requests
from bs4 import BeautifulSoup

PASTA = Path(__file__).resolve().parent.parent
B = PASTA / "dados" / "brutos"
PRO = PASTA.parent / "Contratacoes_Cruzeiro" / "dados" / "brutos"     # projeto irmão (profissional)
SAIDA = B / "selecoes"
CACHE = SAIDA / "equipes_cache.jsonl"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro", "Accept-Language": "pt-BR"}


def links():
    ls = {}
    for l in (B / "historico" / "perfis_cache.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); ls.setdefault(r["link"].rstrip("/"), "base")
    for f, grupo in [(PRO / "ogol_jogadores_perfil.csv", "contratado"), (PRO / "ogol_artur" / "jogadores_artur_jorge.csv", "artur")]:
        d = pd.read_csv(f)
        col = "link" if "link" in d else [c for c in d.columns if d[c].astype(str).str.contains("ogol.com.br/jogador").any()][0]
        for u in d[col].dropna().astype(str):
            if "/jogador/" in u:
                ls.setdefault(u.rstrip("/"), grupo)
    return ls


def equipes(link):
    r = requests.get(link + "/equipes", headers=H, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    s = BeautifulSoup(r.text, "html.parser")
    linhas = []
    for tb in s.select("table.zztable.stats"):
        sec = tb.find_previous(string=re.compile(r"^\s*(Clube|Seleção)\s*\["))
        secao = re.sub(r"\s+", " ", sec).strip() if sec else ""
        for tr in tb.find_all("tr")[1:]:
            td = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
            a = tr.find("a", href=True)
            if not a or not td or "Total" in td:
                continue
            cat = next((x for x in td if re.fullmatch(r"S\d{2}|B|U\d{2}", x)), "")
            periodo = next((x for x in td if x.startswith("[")), "")
            nums = [x for x in td if re.fullmatch(r"-|\d+", x)]
            j, g, ass = nums[-3:] if len(nums) >= 3 else ("", "", "")
            linhas.append({"secao": secao, "equipe": a.get_text(" ", strip=True), "categoria": cat, "periodo": periodo,
                           "jogos": j, "gols": g, "assistencias": ass, "equipe_link": a["href"]})
    return {"link": link, "titulo": s.title.get_text(" ", strip=True) if s.title else "", "equipes": linhas}


def coletar():
    SAIDA.mkdir(parents=True, exist_ok=True)
    feitos = set()
    if CACHE.exists():
        feitos = {json.loads(l)["link"] for l in CACHE.read_text(encoding="utf-8").splitlines() if l.strip()}
    ls = links(); falta = [u for u in ls if u not in feitos]
    print(len(ls), "jogadores;", len(feitos), "já coletados; faltam", len(falta), flush=True)
    erros = 0
    with CACHE.open("a", encoding="utf-8") as f:
        for i, u in enumerate(falta, 1):
            try:
                r = equipes(u); r["grupo"] = ls[u]
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush(); erros = 0
            except Exception as e:
                erros += 1; print("  erro", u, e, flush=True)
                if erros >= 5:
                    print("5 erros seguidos: parando para não insistir no site"); break
            if i % 25 == 0:
                print(f"  {i}/{len(falta)}", flush=True)
            time.sleep(3)
    converter()


def converter():
    rows = []
    for l in CACHE.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            for e in r["equipes"]:
                rows.append({"link": r["link"], "jogador": r["titulo"].split(" - ")[0], "grupo": r["grupo"], **e})
    d = pd.DataFrame(rows)
    d.to_csv(SAIDA / "equipes_jogadores.csv", index=False, encoding="utf-8")
    (PRO / "selecoes").mkdir(parents=True, exist_ok=True)
    d.to_csv(PRO / "selecoes" / "equipes_jogadores.csv", index=False, encoding="utf-8")     # cópia para o profissional
    sel = d[d.secao.str.startswith("Seleção")]
    print("jogadores:", d.link.nunique(), "| linhas:", len(d), "| com alguma seleção:", sel.link.nunique())
    print(sel.groupby(["equipe", "categoria"]).link.nunique().sort_values(ascending=False).head(15).to_string())


if __name__ == "__main__":
    (converter if sys.argv[1:] == ["converter"] else coletar)()
