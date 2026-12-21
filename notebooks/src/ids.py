"""Código de jogador (J00001, J00002...) no lugar do nome, para publicar sem expor os garotos.

A tabela que liga código -> nome fica em relatorios/quem_e_quem.csv, que NÃO vai para o GitHub (.gitignore).
O código é fixo: quem já tem código mantém; quem aparece pela primeira vez recebe o próximo número.
Chave: o link do ogol quando existe (o mesmo número de jogador no fim do link = o mesmo código); senão "nome:<nome>|<contexto>" (tabelas da base do Cruzeiro sem link).
"""
from __future__ import annotations

import re

import pandas as pd

from .config import R

ARQUIVO = R / "quem_e_quem.csv"
COLUNAS = ["codigo", "nome", "contexto", "ogol", "chave"]


def _ler() -> pd.DataFrame:
    if ARQUIVO.exists():
        return pd.read_csv(ARQUIVO, sep=";", dtype=str, encoding="utf-8-sig").fillna("")
    return pd.DataFrame(columns=COLUNAS)


def codigos(nomes, links=None, contexto: str = "") -> pd.Series:
    """Devolve o código de cada jogador, na mesma ordem e índice de `nomes`. Grava os novos no quem_e_quem.csv."""
    nomes = pd.Series(nomes).astype(str)
    if links is not None:
        links = pd.Series(links, index=nomes.index).fillna("").astype(str).str.replace("https://www.ogol.com.br", "", regex=False)
        chaves = links.where(links != "", "nome:" + nomes + "|" + contexto)
    else:
        links = pd.Series("", index=nomes.index)
        chaves = "nome:" + nomes + "|" + contexto
    tab = _ler()
    conhecidas = dict(zip(tab.chave, tab.codigo))
    # o número do ogol (fim do link) é o que identifica o jogador; o apelido no link muda de jogo para jogo
    por_numero = {}
    for chave, cod in sorted(zip(tab.chave, tab.codigo), key=lambda x: x[1]):
        m = re.search(r"^/jogador/.*/(\d+)$", chave)
        if m:
            por_numero.setdefault(m[1], cod)
    for chave in set(chaves):
        m = re.search(r"^/jogador/.*/(\d+)$", chave)
        if chave not in conhecidas and m and m[1] in por_numero:
            conhecidas[chave] = por_numero[m[1]]
    proximo = int(tab.codigo.str[1:].astype(int).max()) + 1 if len(tab) else 1
    novas = []
    for chave, nome, link in sorted(set(zip(chaves, nomes, links)) - {(c, n, l) for c, n, l in zip(chaves, nomes, links) if c in conhecidas}):
        if chave in conhecidas:
            continue
        conhecidas[chave] = f"J{proximo:05d}"
        url = f"https://www.ogol.com.br{link}" if link.startswith("/") else link
        novas.append({"codigo": conhecidas[chave], "nome": nome, "contexto": contexto, "ogol": url, "chave": chave})
        proximo += 1
    if novas:
        R.mkdir(parents=True, exist_ok=True)
        pd.concat([tab, pd.DataFrame(novas)], ignore_index=True)[COLUNAS].to_csv(ARQUIVO, sep=";", index=False, encoding="utf-8-sig")
    return chaves.map(conhecidas)
