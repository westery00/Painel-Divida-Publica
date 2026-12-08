"""Regressão da interface: python test/verificar_visual.py."""
import json
from pathlib import Path
from streamlit.testing.v1 import AppTest

raiz = Path(__file__).resolve().parents[1]
app = AppTest.from_file(str(raiz / "src/main.py"), default_timeout=90).run()
assert not app.exception
assert len(app.tabs) == 5

def conferir():
    assert not app.exception
    figuras = app.get("plotly_chart")
    assert len(figuras) >= 10
    for grafico in figuras:
        spec = json.loads(grafico.proto.spec)
        layout = spec["layout"]
        assert layout["dragmode"] is False
        for eixo in ("xaxis", "yaxis"):
            if eixo in layout:
                assert layout[eixo]["fixedrange"] is True
    return len(figuras)

n = conferir()
frequencia = next(r for r in app.radio if r.label == "Frequência")
assert frequencia.value == "Anual"
frequencia.set_value("Mensal").run()
assert conferir() == n
print("OK: cinco abas, gráficos preservados, eixos bloqueados e frequência mensal/anual.")
