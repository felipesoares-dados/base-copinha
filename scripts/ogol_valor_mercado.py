"""Coleta o histórico de valor de mercado e de transferências de cada contratação, na página /valor-de-mercado do ogol.

O ogol permite a coleta (robots.txt só bloqueia /zzmap_v3.php). Leitura direta com requests, pausa de 3 s entre páginas;
se aparecer a verificação da Cloudflare ("Attention Required"), o script para em vez de insistir.

Entrada:  relatorios/contratacoes_cruzeiro_pedrinho.csv (coluna "ogol")
Saídas:   dados/brutos/ogol_valor_mercado.csv        (jogador, data, equipe, valor em euros)
          dados/brutos/ogol_transferencias_jogador.csv (jogador, data, valor, ids dos clubes)
"""
import html
import json
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

PASTA = Path(__file__).resolve().parent.parent
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) estudo-contratacoes-cruzeiro"}
PAUSA = 3


def extrair_lista(texto, nome):
    """Pega o array JSON de `const <nome> = [...]` contando colchetes."""
    m = re.search(r"const\s+" + nome + r"\s*=\s*\[", texto)
    if not m:
        return []
    ini = m.end() - 1
    nivel = 0
    for i in range(ini, len(texto)):
        if texto[i] == "[":
            nivel += 1
        elif texto[i] == "]":
            nivel -= 1
            if nivel == 0:
                return json.loads(texto[ini:i + 1])
    return []


def main():
    lista = pd.read_csv(PASTA / "relatorios" / "contratacoes_cruzeiro_pedrinho.csv", sep=";")
    extra = PASTA / "dados" / "manuais" / "jogadores_extra.csv"
    nomes = list(zip(lista.Jogador, lista.ogol))
    if extra.exists():
        e = pd.read_csv(extra, sep=";")
        nomes += list(zip(e.Jogador, e.ogol))
    mercado, transf = [], []
    for nome, url in nomes:
        r = requests.get(url.rstrip("/") + "/valor-de-mercado", headers=HEADERS, timeout=30)
        if r.status_code != 200 or "Attention Required" in r.text[:3000]:
            print("PARANDO: resposta inesperada", r.status_code, nome)
            sys.exit(1)
        md = extrair_lista(r.text, "marketData")
        td = extrair_lista(r.text, "transferData")
        for x in md:
            mercado.append({"jogador": nome, "data": x["date"], "equipe": html.unescape(x["team"]),
                            "valor_eur": float(x["value"])})
        for x in td:
            transf.append({"jogador": nome, "data": x["data_transferencia"],
                           "valor_eur": float(x["valor_transferencia"] or 0),
                           "equipe_origem_id": x["fk_equipa_origem"], "equipe_destino_id": x["fk_equipa_destino"]})
        print(f"{nome}: {len(md)} valores de mercado, {len(td)} transferências")
        time.sleep(PAUSA)
    pd.DataFrame(mercado).to_csv(PASTA / "dados" / "brutos" / "ogol_valor_mercado.csv", index=False, encoding="utf-8")
    pd.DataFrame(transf).to_csv(PASTA / "dados" / "brutos" / "ogol_transferencias_jogador.csv", index=False, encoding="utf-8")
    print("pronto:", len(mercado), "valores,", len(transf), "transferências")


if __name__ == "__main__":
    main()
