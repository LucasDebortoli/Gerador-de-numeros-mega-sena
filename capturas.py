"""Gera as capturas de tela do README (roda no Windows, pelo GitHub Actions)."""

import tempfile
from pathlib import Path

from PIL import ImageGrab

from app import App
from nucleo import ALEATORIO, HISTORICO

saida = Path("capturas")
saida.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as pasta:
    app = App(Path(pasta) / "jogos.json")
    app.geometry("980x720+20+20")
    app.attributes("-topmost", True)
    app.geradores[ALEATORIO][1].set("12")
    app.gerar(ALEATORIO)
    app.gerar(HISTORICO)
    for *_, aviso in app.geradores.values():
        aviso.configure(text="Os jogos gerados são salvos automaticamente.")
    primeiro = app.salvos.jogos[0]["dezenas"]
    outras = [d for d in range(1, 61) if d not in primeiro][:2]
    app.sorteadas.set(" ".join(f"{d:02d}" for d in primeiro[:4] + outras))
    app.conferir()
    app.alternar_simulacao()
    while app.simulacao:
        app.update()
    app.volante_analise.definir([3, 13, 23, 33, 34, 35], avisar=True)
    for i, nome in enumerate(("gerar", "aleatorio", "testar", "analisar", "salvos", "matematica")):
        app.abas.select(i)
        app.update()
        app.after(500)
        app.update()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(saida / f"{nome}.png")
    app.destroy()
