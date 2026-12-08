"""Atualiza a base mensal. Execute a partir de qualquer diretório."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import csv
import json
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import PASTA_DADOS, SERIES, COMPONENTES, SERIE_PRINCIPAL
from series_sgs import MONETARIAS, PERCENTUAIS


def baixar(codigo):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json"
    with urlopen(url, timeout=90) as resposta:
        dados = pd.DataFrame(json.load(resposta))
    meses = pd.to_datetime(dados.data, format="%d/%m/%Y")
    serie = pd.Series(pd.to_numeric(dados.valor).values, index=meses).sort_index()
    esperado = pd.date_range(serie.index.min(), serie.index.max(), freq="MS")
    if not serie.index.equals(esperado) or serie.isna().any():
        raise ValueError(f"Série SGS {codigo} incompleta")
    return codigo, serie


def atualizar(carregar=baixar):
    codigos = [*MONETARIAS.values(), *PERCENTUAIS.values(), 433, 13762, 4616, 4649]
    with ThreadPoolExecutor(max_workers=8) as pool:
        series = dict(pool.map(carregar, codigos))
    with TemporaryDirectory(dir=PASTA_DADOS) as pasta:
        destino = Path(pasta)
        for tipo, arquivos in SERIES.items():
            mapa = PERCENTUAIS if tipo == "porcentagem" else MONETARIAS
            categorias = {}
            for arquivo, meta in arquivos.items():
                historico = pd.read_csv(PASTA_DADOS / tipo / arquivo, sep=";", decimal=",")
                historico.index = pd.to_datetime(historico.data, format="%d/%m/%Y")
                nova = series[mapa[meta.categoria]]
                completa = pd.concat([historico.valor[historico.index < nova.index.min()], nova])
                if completa.index.max() < historico.index.max():
                    raise ValueError(f"Fonte desatualizada: {arquivo}")
                categorias[meta.categoria] = completa
                caminho = destino / tipo / arquivo
                caminho.parent.mkdir(exist_ok=True)
                completa.rename("valor").to_csv(caminho, index_label="data", date_format="%d/%m/%Y", sep=";", decimal=",",
                                                float_format="%.2f", quoting=csv.QUOTE_ALL)
            tabela = pd.DataFrame(categorias)[[SERIE_PRINCIPAL, *COMPONENTES]].dropna()
            erro = tabela[SERIE_PRINCIPAL] - tabela[COMPONENTES].sum(axis=1)
            if tabela.empty or erro.abs().max() > (0.04 if tipo == "porcentagem" else 0.1):
                raise ValueError(f"Falha na reconciliação: {tipo}")
        macro = destino / "macro"
        macro.mkdir()
        for codigo, nome in [(433, "ipca"), (13762, "dbgg"), (4616, "juros"), (4649, "primario")]:
            series[codigo].rename("valor").to_csv(macro / f"{nome}.csv", index_label="data")
        (macro / "coleta.txt").write_text(date.today().isoformat())
        for arquivo in destino.rglob("*"):
            if arquivo.is_file():
                alvo = PASTA_DADOS / arquivo.relative_to(destino)
                alvo.parent.mkdir(exist_ok=True)
                arquivo.replace(alvo)


if __name__ == "__main__":
    atualizar()
