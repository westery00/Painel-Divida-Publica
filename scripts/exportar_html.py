"""Gera um painel portátil com séries e gráficos incorporados, sem rede."""
import base64
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from analise_divida import TOTAL, AnaliseDivida
from analisador_dados import AnalisadorDados
from fonte_dados import FonteDados
from fatores import decompor
from series_sgs import PERCENTUAIS, MONETARIAS
from config import EVENTOS

analise = AnaliseDivida(AnalisadorDados(FonteDados().carregar_tudo()))
reais = analise.tabela("real")
pib = analise.tabela("porcentagem")
macro = RAIZ / "dados" / "macro"


def ler(nome):
    return pd.read_csv(macro / f"{nome}.csv", index_col="data", parse_dates=True)["valor"]


fatores = decompor(reais[TOTAL].dropna(), pib[TOTAL], ler("juros"), ler("primario"))
tabela = pd.concat([pib.add_prefix("p:"), reais.add_prefix("r:"), fatores.add_prefix("f:"),
                    ler("dbgg").rename("DBGG"), (1 + ler("ipca") / 100).cumprod().rename("IPCA")], axis=1)
tabela = tabela.loc[analise.completa("porcentagem").index]
tabela.index = tabela.index.strftime("%Y-%m")
payload = json.loads(tabela.to_json(orient="split", force_ascii=False))
cobertura = []
for tipo, mapa in [("porcentagem", PERCENTUAIS), ("real", MONETARIAS)]:
    for nome, grupo in analise.analisador.get_df_limpo().query("tipo == @tipo").groupby("categoria"):
        cobertura.append([nome, tipo, mapa[nome], grupo.data.min().strftime("%Y-%m"),
                          grupo.data.max().strftime("%Y-%m"), grupo.data.nunique()])
payload["cobertura"] = cobertura
payload["boletins"] = json.loads(pd.read_csv(RAIZ / "dados" / "boletins" / "mensal.csv").to_json(orient="records"))
payload["eventos"] = EVENTOS
payload["coleta"] = (macro / "coleta.txt").read_text().strip()
dados = json.dumps(payload, ensure_ascii=False).encode()
conteudo = base64.b64encode(gzip.compress(dados, mtime=0)).decode()
modelo = (RAIZ / "scripts" / "painel.html.in").read_text(encoding="utf-8")
(RAIZ / "Painel-Divida-Publica.html").write_text(modelo.replace("__DADOS__", conteudo), encoding="utf-8")
