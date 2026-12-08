"""Importa as contribuições mensais das notas fiscais do Banco Central."""
import re
from datetime import date
from io import BytesIO
from urllib.error import HTTPError
from urllib.request import urlopen

import pandas as pd
from pypdf import PdfReader

BASE = "https://www.bcb.gov.br/content/estatisticas/hist_estatisticasfiscais/"
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
NUM = r"[+-]?\s*\d+(?:,\s*\d+)?"
FATORES = {"juros": "juros nominais", "primario": "primári", "pib": "pib nominal",
           "cambio": "cambial", "externa": "dívida externa"}


def numero(texto):
    return float(texto.replace(" ", "").replace(",", "."))


def extrair(texto, mes, anterior, fonte):
    texto = " ".join(texto.lower().replace("−", "-").split())
    nome = MESES[mes.month - 1]
    saldo = re.search(r"a dlsp [^.%]{0,100}?(" + NUM + r")\s*% do pib", texto)
    if not saldo:
        raise ValueError(f"Saldo da DLSP ausente em {fonte}")
    trecho, separador, bruta = texto[saldo.end():].partition("a dbgg")
    mensal = re.split(r"\b(?:no ano|no acumulado do ano|em doze meses)\b", trecho)[0]
    nivel = re.search(r"(" + NUM + r")\s*% do pib", bruta)
    if not separador or not nivel or not re.search(r"\bem " + nome + r"\b", mensal[:150]):
        raise ValueError(f"Competência ou DBGG não reconhecida em {fonte}")
    registro = dict(competencia=str(mes), inicial=anterior, final=numero(saldo[1]),
                    dbgg=numero(nivel[1]), fonte=fonte)
    inicio = 0
    for valor in re.finditer(r"\(\s*(" + NUM + r")\s*p\.\s*p\.\)", mensal):
        descricao = mensal[inicio:valor.start()]
        chaves = [k for k, termo in FATORES.items() if termo in descricao]
        if len(chaves) != 1 or chaves[0] in registro:
            raise ValueError(f"Contribuição ambígua em {fonte}: {descricao}")
        registro[chaves[0]] = numero(valor[1])
        inicio = valor.end()
    if any(termo in mensal and chave not in registro for chave, termo in FATORES.items()):
        raise ValueError(f"Fator mencionado sem contribuição reconhecida em {fonte}")
    if not FATORES.keys() & registro.keys():
        raise ValueError(f"Contribuições mensais ausentes em {fonte}")
    return registro


def baixar(url):
    with urlopen(url, timeout=60) as resposta:
        pdf = PdfReader(BytesIO(resposta.read()))
    return " ".join(p.extract_text() or "" for p in pdf.pages)


def atualizar_boletins(origem, destino, hoje=None, carregar=baixar):
    tabela = pd.read_csv(origem).sort_values("competencia")
    if tabela.empty or tabela.competencia.duplicated().any():
        raise ValueError("Histórico de boletins vazio ou duplicado")
    atual = pd.Period(hoje or date.today(), freq="M")
    ultimo = pd.Period(tabela.competencia.iloc[-1], freq="M")
    anterior = tabela.final.iloc[-1]
    novos = []
    for mes in pd.period_range(ultimo + 1, atual - 1, freq="M"):
        publicacao = mes + 1
        url = BASE + publicacao.strftime("%Y%m") + "_Texto_de_estatisticas_fiscais.pdf"
        try:
            texto = carregar(url)
        except HTTPError as erro:
            if erro.code == 404 and publicacao == atual:
                print(f"Boletim de {mes} ainda indisponível.")
                break
            raise
        registro = extrair(texto, mes, anterior, url)
        novos.append(registro)
        anterior = registro["final"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    if novos:
        tabela = pd.concat([tabela, pd.DataFrame(novos)], ignore_index=True)
        tabela.sort_values("competencia", ascending=False).to_csv(destino, index=False)
    else:
        destino.write_bytes(origem.read_bytes())
