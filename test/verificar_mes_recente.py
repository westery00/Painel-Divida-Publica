"""Confere a competência comum mais recente diretamente nos CSVs e nas abas."""
from pathlib import Path
import sys

import pandas as pd
from streamlit.testing.v1 import AppTest

raiz = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(raiz / "src"))
from config import SERIES
from indicador import formatar_mes

datas = []
for tipo, arquivos in SERIES.items():
    for nome in arquivos:
        serie = pd.read_csv(raiz / "dados" / tipo / nome, sep=";", decimal=",").dropna()
        datas.append(set(pd.to_datetime(serie.data, format="%d/%m/%Y")))
mes = max(set.intersection(*datas))
boletins = pd.read_csv(raiz / "dados/boletins/mensal.csv")
ultimo = boletins.competencia.max()
app = AppTest.from_file(str(raiz / "src/main.py"), default_timeout=90).run()
assert not app.exception, app.exception
visao, _, _, variacao, dados = app.tabs
esperado = f"Séries setoriais (SGS) até {formatar_mes(mes)} · Boletim fiscal até {formatar_mes(pd.Timestamp(ultimo))}"
assert any(c.value == esperado for c in visao.caption), esperado
tabela = next(t.value for t in dados.dataframe if "Data" in t.value.columns)
assert pd.Timestamp(tabela.iloc[0]["Data"]) == mes
assert visao.get("plotly_chart") and variacao.get("plotly_chart")
print(f"Painel validado com séries até {mes:%Y-%m} e boletim até {ultimo}.")
