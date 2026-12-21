"""Planilha local da pré-lista 2027 (com nomes) e a tabela código -> jogador, a partir das saídas do Passo 04.

Entradas: relatorios/copinha_pre_lista_2027.csv (Passo 04) e relatorios/quem_e_quem.csv (notebooks/src/ids.py).
Saídas (fora do GitHub): relatorios/copinha_pre_lista_2027.xlsx e relatorios/quem_e_quem.xlsx.
Uso:  python -X utf8 scripts\\pre_lista_excel.py
"""
from pathlib import Path

import pandas as pd

R = Path(__file__).resolve().parents[1] / "relatorios"

LEIA = [
    "Pré-lista da Copinha 2027 (Base_Copinha, Passo 04). Arquivo LOCAL: tem nomes, não vai para o GitHub.",
    "codigo = o mesmo código que aparece nos notebooks publicados (J00001...). Tabela completa: quem_e_quem.xlsx.",
    "Quem entra: jogou a Copinha 2024, 2025 ou 2026, nasceu em 2006 ou depois (regra observada nos dados; conferir na FPF) e ainda não chegou longe.",
    "chance_3t_% = chance de ter uma temporada com 15+ jogos na Série A ou em liga forte da Europa em até 3 temporadas (modelo treinado em 2017-2023).",
    "É um filtro para olhar primeiro, não um veredito: entre os 10% mais indicados no teste, 1 em cada 4 chegou longe.",
    "por_que = os sinais que mais aumentaram a nota. Aba \"Fora da Série A\": só garotos de clubes fora da Série A.",
    "Um jogador = um número do ogol (o fim do link). O ogol muda o apelido do link de jogo para jogo; a tabela junta tudo pelo número.",
]


def _formatar(ws, df):
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "C2"
    for i, col in enumerate(df.columns, start=1):
        larg = min(60, max(len(str(col)), int(df[col].astype(str).str.len().quantile(0.9)) if len(df) else 8) + 2)
        ws.column_dimensions[ws.cell(1, i).column_letter].width = larg


def main():
    lista = pd.read_csv(R / "copinha_pre_lista_2027.csv", sep=";", decimal=",", encoding="utf-8-sig")
    fora = lista[~lista.time_da_serie_a.astype(bool)]
    with pd.ExcelWriter(R / "copinha_pre_lista_2027.xlsx", engine="openpyxl") as w:
        pd.DataFrame({"Como ler": LEIA}).to_excel(w, sheet_name="Leia antes", index=False)
        w.sheets["Leia antes"].column_dimensions["A"].width = 140
        for nome, df in (("Pré-lista", lista), ("Fora da Série A", fora)):
            df.to_excel(w, sheet_name=nome, index=False)
            _formatar(w.sheets[nome], df)
    q = pd.read_csv(R / "quem_e_quem.csv", sep=";", dtype=str, encoding="utf-8-sig").fillna("")
    with pd.ExcelWriter(R / "quem_e_quem.xlsx", engine="openpyxl") as w:
        q.drop(columns="chave").drop_duplicates("codigo").to_excel(w, sheet_name="Código → jogador", index=False)
        _formatar(w.sheets["Código → jogador"], q.drop(columns="chave"))
    print(f"pré-lista: {len(lista)} | fora da Série A: {len(fora)} | códigos: {q.codigo.nunique()}")


if __name__ == "__main__":
    main()
