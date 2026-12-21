r"""Caminhos e padrões visuais do projeto. Os notebooks rodam com a pasta notebooks\ como diretório atual."""
from pathlib import Path

import pandas as pd
import seaborn as sns

PASTA_PROJETO = Path(__file__).resolve().parents[2]
R = PASTA_PROJETO / "relatorios"            # tabelas prontas (CSV ; e vírgula decimal) e planilhas
D = PASTA_PROJETO / "dados"                 # dados coletados (brutos/, manuais/, api_football/)
IMAGENS = R / "imagens"                     # figuras usadas no README

# vereditos das contratações (critério do Felipe) e suas cores fixas
CORES = {"Sucesso": "#2e7d32", "Meio-termo": "#f9a825", "Fracasso": "#c62828", "Ainda cedo": "#9e9e9e"}
ORDEM = list(CORES)

sns.set_theme(style="whitegrid")
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 80)
