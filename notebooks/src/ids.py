"""Código de jogador (J00001, J00002...) no lugar do nome, para publicar sem expor os garotos.

A tabela que liga código -> nome fica em relatorios/quem_e_quem.csv, que NÃO vai para o GitHub (.gitignore).
O código é fixo: quem já tem código mantém; quem aparece pela primeira vez recebe o próximo número.
Chave: o link do ogol quando existe; senão "nome:<nome>|<contexto>" (tabelas da base do Cruzeiro sem link).
"""
from __future__ import annotations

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
