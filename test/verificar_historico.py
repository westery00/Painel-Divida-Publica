"""Verifica criação, revisão, repetição da coleta e recuperação após falha."""
import csv
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from atualizar import publicar

with TemporaryDirectory() as pasta:
    base = Path(pasta)
    dados = base / "dados"
    dados.mkdir()

    def coleta(valor, dia):
        with TemporaryDirectory(dir=base) as tmp:
            macro = Path(tmp) / "macro"
            macro.mkdir()
            (macro / "ipca.csv").write_text(valor)
            (macro / "coleta.txt").write_text(dia)
            publicar(Path(tmp), dados)

    coleta("1", "dia 1")
    coleta("2", "dia 2")
    log = dados / "atualizacoes.csv"
    anterior = log.read_bytes()
    coleta("2", "dia 3")
    assert log.read_bytes() == anterior
    with log.open(newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    assert [r["acao"] for r in linhas] == ["Criado", "Atualizado"]
    assert all(r["arquivo"] == "macro/ipca.csv" for r in linhas)

    substituir = Path.replace
    def falhar_no_log(origem, destino):
        if destino == log:
            raise OSError("falha simulada")
        return substituir(origem, destino)

    with patch.object(Path, "replace", falhar_no_log):
        try:
            coleta("3", "dia 4")
        except OSError:
            pass
        else:
            raise AssertionError("A falha deveria interromper a publicação")
    assert (dados / "macro/ipca.csv").read_text() == "2"
    assert (dados / "macro/coleta.txt").read_text() == "dia 3"
    assert log.read_bytes() == anterior
print("Histórico de atualizações validado.")
