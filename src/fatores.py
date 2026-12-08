"""Decomposição aditiva da variação mensal da DLSP, em pontos do PIB."""
import pandas as pd


def decompor(divida, percentual, juros, primario):
    pib = divida.div(percentual.where(percentual != 0)) * 100
    fatores = pd.DataFrame({
        "Juros nominais": juros / pib * 100,
        "Resultado primário": primario / pib * 100,
        "Variação do PIB nominal": divida.shift() * (1 / pib - 1 / pib.shift()) * 100,
        "Outros ajustes, inclusive câmbio": (divida.diff() - juros - primario) / pib * 100,
    })
    mensal = divida.index.to_series().diff().dt.days.between(28, 31)
    return fatores.reindex(divida.index).loc[mensal].dropna()
