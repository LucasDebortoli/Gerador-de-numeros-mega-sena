"""Gerador de números da Mega da Virada: interface gráfica."""

import sys
import tempfile
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import font as tkfont, messagebox, ttk

from nucleo import Historico, JogosSalvos, explicar, ler_dezenas

VERDE, VERDE_ESCURO = "#209869", "#12573d"
FUNDO, TEXTO, SUAVE, DOURADO = "#f5f7f6", "#1d2b25", "#5c6b64", "#f2c230"
MAX_JOGOS = 50


class App(tk.Tk):
    def __init__(self, arquivo_jogos=None):
        super().__init__()
        self.title("Gerador da Mega da Virada")
        self.geometry("860x680")
        self.minsize(720, 520)
        self.configure(bg=FUNDO)
        self.fonte = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        self.fonte_mono = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

        self.historico = Historico()
        self.salvos = JogosSalvos(arquivo_jogos)
        self.resultado = None

        self._estilo()
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=12, pady=12)
        self._aba_gerar()
        self._aba_salvos()
        self._aba_matematica()
        self.listar_salvos()
        self.mostrar_matematica(self.salvos.jogos[-1] if self.salvos.jogos else None)

    def _estilo(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=FUNDO, foreground=TEXTO, font=(self.fonte, 10))
        s.configure("TNotebook", borderwidth=0)
        s.configure("TNotebook.Tab", padding=(18, 8))
        s.map("TNotebook.Tab", padding=[("selected", (18, 8))], expand=[("selected", (0, 0, 0, 0))],
              background=[("selected", FUNDO), ("!selected", "#dfe6e2")])
        s.configure("Titulo.TLabel", font=(self.fonte, 15, "bold"), foreground=VERDE_ESCURO)
        s.configure("Suave.TLabel", foreground=SUAVE)
        s.configure("Principal.TButton", background=VERDE_ESCURO, foreground="white",
                    font=(self.fonte, 10, "bold"), padding=(16, 7))
        s.map("Principal.TButton", background=[("active", VERDE)])
        s.configure("TButton", padding=(12, 6))
        altura = tkfont.Font(font=(self.fonte, 10)).metrics("linespace") + 10
        s.configure("Treeview", rowheight=altura, background="white", fieldbackground="white")
        s.configure("Treeview.Heading", font=(self.fonte, 10, "bold"))

    def _texto(self, pai, **opcoes):
        """Área de texto rolável, somente leitura."""
        quadro = ttk.Frame(pai)
        texto = tk.Text(quadro, wrap="word", relief="flat", bg="white", fg=TEXTO, padx=20, pady=14,
                        font=(self.fonte, 11), state="disabled", **opcoes)
        barra = ttk.Scrollbar(quadro, command=texto.yview)
        texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        texto.pack(fill="both", expand=True)
        return quadro, texto

    # --- Aba Gerar -----------------------------------------------------------
    def _aba_gerar(self):
        aba = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text="Gerar")
        ttk.Label(aba, text="Gerar jogos", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(aba, style="Suave.TLabel",
                  text=f"Dezenas aleatórias, com pesos tirados das {len(self.historico.concursos)} "
                       "edições anteriores da Mega da Virada.").pack(anchor="w", pady=(2, 12))
        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=(0, 12))
        ttk.Label(linha, text="Quantidade de jogos:").pack(side="left")
        self.quantidade = tk.StringVar(value="5")
        ttk.Spinbox(linha, from_=1, to=MAX_JOGOS, width=5, textvariable=self.quantidade).pack(side="left", padx=8)
        ttk.Button(linha, text="Gerar e salvar", style="Principal.TButton", command=self.gerar).pack(side="left")
        self.aviso = ttk.Label(aba, style="Suave.TLabel", wraplength=780,
                               text="Os jogos gerados são salvos automaticamente.")
        self.aviso.pack(anchor="w", side="bottom", pady=(10, 0))
        quadro, self.area_jogos = self._texto(aba, cursor="arrow")
        quadro.pack(fill="both", expand=True)

    def gerar(self):
        try:
            n = int(self.quantidade.get())
            if not 1 <= n <= MAX_JOGOS:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Quantidade inválida", f"Informe um número de 1 a {MAX_JOGOS}.")
            return
        try:
            novos = self.salvos.adicionar(self.historico.gerar(n))
        except OSError as erro:
            messagebox.showerror("Não foi possível salvar", str(erro))
            return
        area = self.area_jogos
        area.configure(state="normal")
        area.delete("1.0", "end")
        for jogo in novos:
            area.insert("end", f"Jogo {jogo['id']}\n")
            area.window_create("end", window=self._bolas(area, jogo["dezenas"]))
            area.insert("end", "\n")
        area.configure(state="disabled")
        self.aviso.configure(text=f"{n} jogo(s) salvo(s) em {self.salvos.caminho}")
        self.listar_salvos()
        self.mostrar_matematica(novos[0])

    def _bolas(self, pai, dezenas):
        raio = 20
        tela = tk.Canvas(pai, width=6 * 52, height=2 * raio + 10, bg="white", highlightthickness=0)
        for i, d in enumerate(dezenas):
            x, y = 24 + i * 52, raio + 3
            tela.create_oval(x - raio, y - raio, x + raio, y + raio, fill=VERDE_ESCURO, outline="")
            tela.create_text(x, y, text=f"{d:02d}", fill="white", font=(self.fonte, 13, "bold"))
        return tela

    # --- Aba Jogos salvos ----------------------------------------------------
    def _aba_salvos(self):
        aba = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text="Jogos salvos")
        ttk.Label(aba, text="Conferir jogos", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(aba, text="Digite as 6 dezenas sorteadas para ver quantos acertos cada jogo teve.",
                  style="Suave.TLabel").pack(anchor="w", pady=(2, 12))
        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=(0, 12))
        self.sorteadas = tk.StringVar()
        campo = ttk.Entry(linha, textvariable=self.sorteadas, width=26, font=(self.fonte_mono, 12))
        campo.pack(side="left")
        campo.bind("<Return>", lambda _: self.conferir())
        ttk.Button(linha, text="Conferir", style="Principal.TButton", command=self.conferir).pack(side="left", padx=8)
        ttk.Button(linha, text="Limpar", command=self.limpar_conferencia).pack(side="left")

        rodape = ttk.Frame(aba)
        rodape.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(rodape, text="Ver a matemática", command=self.ver_matematica).pack(side="left")
        ttk.Button(rodape, text="Excluir selecionados", command=self.excluir).pack(side="left", padx=8)
        self.resumo = ttk.Label(rodape, style="Suave.TLabel")
        self.resumo.pack(side="right")

        quadro = ttk.Frame(aba)
        quadro.pack(fill="both", expand=True)
        self.tabela = ttk.Treeview(quadro, columns=("id", "data", "dezenas", "acertos"), show="headings")
        for coluna, titulo, largura in (("id", "Jogo", 60), ("data", "Gerado em", 150),
                                        ("dezenas", "Dezenas", 260), ("acertos", "Acertos", 180)):
            self.tabela.heading(coluna, text=titulo)
            self.tabela.column(coluna, width=largura, anchor="center")
        self.tabela.tag_configure("premiado", background=DOURADO)
        barra = ttk.Scrollbar(quadro, command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabela.pack(fill="both", expand=True)
        self.tabela.bind("<Double-1>", self._duplo_clique)

    def listar_salvos(self):
        self.tabela.delete(*self.tabela.get_children())
        premiados = 0
        for jogo in reversed(self.salvos.jogos):
            data = datetime.fromisoformat(jogo["gerado_em"]).strftime("%d/%m/%Y %H:%M")
            acertos, tag = "-", ()
            if self.resultado:
                certas = sorted(set(jogo["dezenas"]) & set(self.resultado))
                acertos = str(len(certas))
                if certas:
                    acertos += "  (" + " ".join(f"{d:02d}" for d in certas) + ")"
                if len(certas) >= 4:
                    acertos += "  " + {4: "QUADRA", 5: "QUINA", 6: "SENA"}[len(certas)]
                    tag = ("premiado",)
                    premiados += 1
            self.tabela.insert("", "end", iid=str(jogo["id"]), tags=tag, values=(
                jogo["id"], data, "  ".join(f"{d:02d}" for d in jogo["dezenas"]), acertos))
        resumo = f"{len(self.salvos.jogos)} jogo(s) salvo(s)"
        if self.resultado:
            resumo += f", {premiados} premiado(s)"
        self.resumo.configure(text=resumo)

    def conferir(self):
        try:
            self.resultado = ler_dezenas(self.sorteadas.get())
        except ValueError as erro:
            messagebox.showwarning("Resultado inválido", f"{erro}\nExemplo: 09 13 21 32 33 59")
            return
        self.listar_salvos()

    def limpar_conferencia(self):
        self.resultado = None
        self.sorteadas.set("")
        self.listar_salvos()

    def excluir(self):
        ids = [int(i) for i in self.tabela.selection()]
        if not ids:
            messagebox.showinfo("Excluir", "Selecione os jogos que quer excluir.")
            return
        if not messagebox.askyesno("Excluir", f"Excluir {len(ids)} jogo(s)? Não dá para desfazer."):
            return
        try:
            self.salvos.excluir(ids)
        except OSError as erro:
            messagebox.showerror("Não foi possível excluir", str(erro))
            return
        self.listar_salvos()
        self.mostrar_matematica(self.salvos.jogos[-1] if self.salvos.jogos else None)

    def _duplo_clique(self, evento):
        if self.tabela.identify_row(evento.y):
            self.ver_matematica()

    def ver_matematica(self):
        selecao = self.tabela.selection()
        if not selecao:
            messagebox.showinfo("Matemática", "Selecione um jogo na lista.")
            return
        self.mostrar_matematica(next(j for j in self.salvos.jogos if j["id"] == int(selecao[0])))
        self.abas.select(2)

    # --- Aba Matemática ------------------------------------------------------
    def _aba_matematica(self):
        aba = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text="Matemática")
        ttk.Label(aba, text="A matemática por trás dos números", style="Titulo.TLabel").pack(anchor="w", pady=(0, 10))
        quadro, self.area_mat = self._texto(aba)
        quadro.pack(fill="both", expand=True)
        a = self.area_mat
        a.tag_configure("titulo", font=(self.fonte, 13, "bold"), foreground=VERDE_ESCURO, spacing1=14, spacing3=6)
        a.tag_configure("texto", spacing3=6)
        a.tag_configure("destaque", font=(self.fonte, 11, "bold"), spacing3=6)
        a.tag_configure("formula", font=(self.fonte_mono, 11), lmargin1=20, lmargin2=20, spacing1=2, spacing3=6)
        a.tag_configure("tabela", font=(self.fonte_mono, 10), lmargin1=20, lmargin2=20, spacing3=3)

    def mostrar_matematica(self, jogo):
        a = self.area_mat
        a.configure(state="normal")
        a.delete("1.0", "end")
        for estilo, texto in explicar(self.historico, jogo):
            a.insert("end", texto + "\n", estilo)
        a.configure(state="disabled")
        a.yview_moveto(0)


def autoteste():
    """Percorre o fluxo principal numa pasta temporária (usado para validar o executável)."""
    with tempfile.TemporaryDirectory() as pasta:
        app = App(Path(pasta) / "jogos.json")
        app.gerar()
        app.sorteadas.set(" ".join(map(str, app.salvos.jogos[0]["dezenas"])))
        app.conferir()
        app.update()
        assert "SENA" in app.tabela.set("1", "acertos")
        assert len(JogosSalvos(app.salvos.caminho).jogos) == 5
        assert "720" in app.area_mat.get("1.0", "end")
        app.destroy()


def main():
    if "--autoteste" in sys.argv:
        try:
            autoteste()
        except Exception:
            sys.exit(1)
        return
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # texto nítido em telas com escala
        except (AttributeError, OSError):
            pass
    App().mainloop()


if __name__ == "__main__":
    main()
