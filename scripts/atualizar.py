"""Atualiza a base mensal. Execute a partir de qualquer diretório."""
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import urlopen
import csv
import json
import sys
from datetime import date, datetime, timezone
from shutil import copyfile
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from boletins import atualizar_boletins

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import PASTA_DADOS, SERIES, COMPONENTES, SERIE_PRINCIPAL
from series_sgs import MONETARIAS, PERCENTUAIS


def baixar(codigo):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json"
    try:
        resposta = urlopen(url, timeout=90)
    except HTTPError as erro:
        if erro.code != 304:
            raise
        # Uma resposta sem corpo não serve para validar a série completa.
        resposta = urlopen(url + f"&dataFinal={date.today():%d/%m/%Y}", timeout=90)
    with resposta:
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
        boletim = Path("boletins/mensal.csv")
        atualizar_boletins(PASTA_DADOS / boletim, destino / boletim)
        publicar(destino, PASTA_DADOS)


def publicar(preparados, dados):
    """Preserva o histórico e registra somente arquivos de dados com novos bytes."""
    mudancas = []
    for arquivo in sorted(preparados.rglob("*")):
        if arquivo.is_file():
            caminho = arquivo.relative_to(preparados)
            alvo = dados / caminho
            if not alvo.exists() or arquivo.read_bytes() != alvo.read_bytes():
                mudancas.append(caminho)

    arquivos_csv = [c for c in mudancas if c.suffix == ".csv"]
    if arquivos_csv:
        instante = datetime.now(timezone.utc).isoformat(timespec="seconds")
        log = Path("atualizacoes.csv")
        if (dados / log).exists():
            copyfile(dados / log, preparados / log)
        with (preparados / log).open("a", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            if f.tell() == 0:
                escritor.writerow(["instante_utc", "arquivo", "acao"])
            for caminho in arquivos_csv:
                acao = "Atualizado" if (dados / caminho).exists() else "Criado"
                escritor.writerow([instante, caminho.as_posix(), acao])
        mudancas.append(log)

    with TemporaryDirectory(dir=dados) as pasta_backup:
        publicados = []
        try:
            for caminho in mudancas:
                alvo = dados / caminho
                alvo.parent.mkdir(exist_ok=True, parents=True)
                backup = Path(pasta_backup) / caminho
                if alvo.exists():
                    backup.parent.mkdir(exist_ok=True, parents=True)
                    copyfile(alvo, backup)
                (preparados / caminho).replace(alvo)
                publicados.append(caminho)
        except OSError:
            for caminho in reversed(publicados):
                backup = Path(pasta_backup) / caminho
                if backup.exists():
                    backup.replace(dados / caminho)
                else:
                    (dados / caminho).unlink()
            raise
    print(f"Arquivos de dados alterados: {len(arquivos_csv)}")
    for caminho in arquivos_csv:
        print(f"  {caminho.as_posix()}")


if __name__ == "__main__":
    atualizar()
