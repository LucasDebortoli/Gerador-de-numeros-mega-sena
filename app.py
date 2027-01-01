"""Gerador de números da Mega da Virada: interface gráfica."""

import math
import random
import sys
import tempfile
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

from analise import analisar
from nucleo import (ALEATORIO, HISTORICO, MAX_POR_JOGO, NOMES_TIPOS, POR_JOGO, PRECO_SIMPLES, VERSAO, Historico,
                    JogosSalvos, Simulacao, combinacoes, explicar, exportar, exportar_texto,
                    ler_dezenas, numero, porcentagem, premios, reais, testar_numeros)

VERDE, VERDE_ESCURO = "#209869", "#12573d"
FUNDO, TEXTO, SUAVE, DOURADO = "#f5f7f6", "#1d2b25", "#5c6b64", "#f2c230"
MAX_JOGOS = 50
BOLAS_POR_LINHA = 10
NOMES_PREMIOS = {6: ("sena", "senas"), 5: ("quina", "quinas"), 4: ("quadra", "quadras")}

NOMES_CRITERIOS = {"pares": "Números pares", "coluna": "Na mesma coluna", "linha": "Na mesma linha",
                   "seguidas": "Números seguidos", "datas": "De 1 a 31 (datas)", "soma": "Soma das dezenas",
                   "espacamento": "Distância sempre igual"}


def inteiro(texto, minimo, maximo):
    """Converte para inteiro; None se não for um número dentro dos limites."""
    try:
        valor = int(texto)
    except ValueError:
        return None
    return valor if minimo <= valor <= maximo else None


class Volante(ttk.Frame):
    """Grade de 1 a 60 para marcar números, com copiar, exportar e limpar."""

    def __init__(self, pai, app, ao_clicar):
        super().__init__(pai)
        self.ao_clicar = ao_clicar
        self.marcados, self.botoes = {}, {}
        grade = ttk.Frame(self)
        grade.pack()
        for d in range(1, 61):
            self.marcados[d] = tk.BooleanVar()
            self.botoes[d] = tk.Checkbutton(
                grade, text=f"{d:02d}", variable=self.marcados[d], indicatoron=False, width=3, pady=3, relief="flat",
                offrelief="flat", bd=1, bg="white", fg=TEXTO, selectcolor=VERDE_ESCURO, activebackground="#dfe6e2",
                activeforeground=TEXTO, font=(app.fonte, 10, "bold"), command=lambda d=d: self._clicar(d))
            self.botoes[d].grid(row=(d - 1) // 10, column=(d - 1) % 10, padx=2, pady=2)
        acoes = ttk.Frame(self)
        acoes.pack(anchor="w", pady=(8, 0))
        for texto, comando in (("Copiar", lambda: app.copiar(self._como_jogo())),
                               ("Exportar", lambda: app.exportar(self._como_jogo())),
                               ("Limpar", lambda: self.definir((), avisar=True))):
            ttk.Button(acoes, text=texto, command=comando).pack(side="left", padx=(0, 8))

    def numeros(self):
        return [d for d, v in self.marcados.items() if v.get()]

    def _como_jogo(self):
        numeros = self.numeros()
        return [{"dezenas": numeros}] if numeros else []

    def definir(self, dezenas, avisar=False):
        for d, marcado in self.marcados.items():
            marcado.set(d in dezenas)
            self._pintar(d)
        if avisar:
            self.ao_clicar()

    def _pintar(self, d):
        frente, fundo = ("white", VERDE) if self.marcados[d].get() else (TEXTO, "#dfe6e2")
        self.botoes[d].configure(fg=frente, activeforeground=frente, activebackground=fundo)

    def _clicar(self, d):
        if len(self.numeros()) > MAX_POR_JOGO:
            self.marcados[d].set(False)
            messagebox.showinfo("Limite", f"O máximo é {MAX_POR_JOGO} números.")
        self._pintar(d)
        self.ao_clicar()


class App(tk.Tk):
    def __init__(self, arquivo_jogos=None):
        super().__init__()
        self.title(f"Gerador da Mega da Virada {VERSAO}")
        self.geometry("980x720")
        self.minsize(900, 620)
        self.configure(bg=FUNDO)
        self.fonte = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        self.fonte_mono = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

        self.historico = Historico()
        self.salvos = JogosSalvos(arquivo_jogos)
        self.resultado = None
        self.simulacao = None

        self._estilo()
        self.abas = ttk.Notebook(self)
        self.notificacao = ttk.Label(self, style="Aviso.TLabel")
        self.notificacao.pack(side="bottom", anchor="w", padx=16, pady=(0, 6))
        self._apagar_aviso = None
        self.abas.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        edicoes = len(self.historico.concursos)
        self.media_geral = sum(self.historico.frequencia.values()) / 60
        self.geradores = {}
        self._aba_gerador(HISTORICO, "Gerar com estatística", "Gerar jogos com estatística",
                          f"Dezenas aleatórias, com pesos tirados das {edicoes} edições anteriores da Mega da "
                          "Virada. Jogos com uma combinação que já foi sorteada são descartados.")
        self._aba_gerador(ALEATORIO, "Aleatório puro", "Gerar jogos totalmente aleatórios",
                          "Sem usar o histórico: as 60 dezenas têm a mesma chance. A discrepância mostra o quanto "
                          "cada jogo difere do sorteio mais parecido (0% = contém o sorteio, 100% = nenhuma dezena em comum).")
        self._aba_testar()
        self._aba_analisar()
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
        s.configure("Aviso.TLabel", foreground="#1a7a50", font=(self.fonte, 10, "bold"))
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

    # --- Copiar e exportar ---------------------------------------------------
    def copiar(self, jogos):
        if not jogos:
            messagebox.showinfo("Copiar", "Selecione os números ou jogos que quer copiar.")
            return
        self.clipboard_clear()
        self.clipboard_append(exportar_texto(jogos))
        self._notificar(f"{len(jogos)} jogo(s) copiado(s)")

    def exportar(self, jogos):
        if not jogos:
            messagebox.showinfo("Exportar", "Selecione os números ou jogos que quer exportar.")
            return
        caminho = filedialog.asksaveasfilename(
            title="Exportar jogos", defaultextension=".csv", initialfile="meus_jogos.csv",
            filetypes=[("Planilha CSV", "*.csv"), ("Texto", "*.txt")])
        if not caminho:
            return
        try:
            exportar(caminho, jogos)
        except OSError as erro:
            messagebox.showerror("Não foi possível exportar", str(erro))
            return
        self._notificar(f"{len(jogos)} jogo(s) exportado(s) para {caminho}")

    def _notificar(self, texto):
        """Mostra uma confirmação no rodapé por alguns segundos."""
        self.notificacao.configure(text=texto)
        if self._apagar_aviso:
            self.after_cancel(self._apagar_aviso)
        self._apagar_aviso = self.after(6000, lambda: self.notificacao.configure(text=""))

    def _painel(self, pai):
        """Título e texto ao lado do volante, com quebra de linha conforme a largura."""
        lado = ttk.Frame(pai)
        lado.pack(side="left", fill="both", expand=True, padx=(20, 0))
        titulo = ttk.Label(lado, font=(self.fonte, 13, "bold"), foreground=VERDE_ESCURO, justify="left")
        titulo.pack(anchor="w", fill="x")
        detalhe = ttk.Label(lado, justify="left")
        detalhe.pack(anchor="w", fill="x", pady=(6, 12))
        lado.bind("<Configure>", lambda e: [r.configure(wraplength=max(e.width - 4, 100)) for r in (titulo, detalhe)])
        return lado, titulo, detalhe

    def _tabela(self, pai, colunas, **opcoes):
        """Tabela com barra de rolagem; colunas = (id, título, largura)."""
        quadro = ttk.Frame(pai)
        quadro.pack(fill="both", expand=True)
        tabela = ttk.Treeview(quadro, columns=[c[0] for c in colunas], show="headings", **opcoes)
        for coluna, titulo, largura in colunas:
            tabela.heading(coluna, text=titulo)
            tabela.column(coluna, width=largura, anchor="center")
        barra = ttk.Scrollbar(quadro, command=tabela.yview)
        tabela.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        tabela.pack(fill="both", expand=True)
        return tabela

    # --- Abas Gerar com estatística e Aleatório puro -------------------------
    def _aba_gerador(self, tipo, nome, titulo, descricao):
        aba = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text=nome)
        ttk.Label(aba, text=titulo, style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(aba, style="Suave.TLabel", text=descricao, wraplength=780,
                  justify="left").pack(anchor="w", pady=(2, 12))
        linha = ttk.Frame(aba)
        linha.pack(fill="x", pady=(0, 12))
        ttk.Label(linha, text="Quantidade de jogos:").pack(side="left")
        quantidade = tk.StringVar(value="5")
        ttk.Spinbox(linha, from_=1, to=MAX_JOGOS, width=5, textvariable=quantidade).pack(side="left", padx=8)
        ttk.Label(linha, text="Dezenas por jogo:").pack(side="left", padx=(12, 0))
        dezenas = tk.StringVar(value=str(POR_JOGO))
        ttk.Spinbox(linha, from_=POR_JOGO, to=MAX_POR_JOGO, width=5, textvariable=dezenas).pack(side="left", padx=8)
        ttk.Button(linha, text="Gerar e salvar", style="Principal.TButton",
                   command=lambda: self.gerar(tipo)).pack(side="left", padx=(12, 0))
        custo = ttk.Label(aba, style="Suave.TLabel")
        custo.pack(anchor="w", pady=(0, 10))

        def atualizar_custo(*_):
            n, k = inteiro(quantidade.get(), 1, MAX_JOGOS), inteiro(dezenas.get(), POR_JOGO, MAX_POR_JOGO)
            if n is None or k is None:
                custo.configure(text=f"Use de 1 a {MAX_JOGOS} jogos, com {POR_JOGO} a {MAX_POR_JOGO} dezenas.")
                return
            c = combinacoes(k)
            custo.configure(text=f"Para apostar: {reais(c * PRECO_SIMPLES)} por jogo ({numero(c)} combinação(ões) "
                                 f"de 6), {reais(n * c * PRECO_SIMPLES)} no total. Chance da sena por jogo: "
                                 f"1 em {numero(math.comb(60, 6) / c)}.")
        quantidade.trace_add("write", atualizar_custo)
        dezenas.trace_add("write", atualizar_custo)
        atualizar_custo()
        aviso = ttk.Label(aba, style="Suave.TLabel", wraplength=780,
                          text="Os jogos gerados são salvos automaticamente.")
        aviso.pack(anchor="w", side="bottom", pady=(10, 0))
        quadro, area = self._texto(aba, cursor="arrow")
        area.tag_configure("forte", font=(self.fonte, 11, "bold"))
        area.tag_configure("suave", font=(self.fonte, 10), foreground=SUAVE, spacing3=12)
        quadro.pack(fill="both", expand=True)
        self.geradores[tipo] = (quantidade, dezenas, area, aviso)

    def gerar(self, tipo):
        quantidade, dezenas, area, aviso = self.geradores[tipo]
        n, k = inteiro(quantidade.get(), 1, MAX_JOGOS), inteiro(dezenas.get(), POR_JOGO, MAX_POR_JOGO)
        if n is None or k is None:
            messagebox.showwarning("Valor inválido", f"Informe de 1 a {MAX_JOGOS} jogos, com {POR_JOGO} a "
                                                     f"{MAX_POR_JOGO} dezenas cada.")
            return
        sortear = self.historico.gerar_aleatorio if tipo == ALEATORIO else self.historico.gerar
        try:
            novos = self.salvos.adicionar(sortear(n, dezenas=k), tipo)
            self.parar_simulacao()  # a lista mudou
        except OSError as erro:
            messagebox.showerror("Não foi possível salvar", str(erro))
            return
        area.configure(state="normal")
        area.delete("1.0", "end")
        for jogo in novos:
            area.insert("end", f"Jogo {jogo['id']}\n")
            area.window_create("end", window=self._bolas(area, jogo["dezenas"]))
            area.insert("end", "\n")
            if tipo == ALEATORIO:
                self._inserir_comparacao(area, jogo["dezenas"])
        area.configure(state="disabled")
        aviso.configure(text=f"{n} jogo(s) salvo(s) em {self.salvos.caminho}")
        self.listar_salvos()
        self.mostrar_matematica(novos[0])

    def _inserir_comparacao(self, area, dezenas):
        c = self.historico.comparar(dezenas)
        area.insert("end", f"Discrepância: {c['discrepancia']:.0f}%\n", "forte")
        if c["maior"] == 6:
            detalhe = f"Contém as 6 dezenas sorteadas em {max(c['parecidos'])}!"
        elif c["maior"] == 0:
            detalhe = "Nenhuma dezena em comum com qualquer sorteio."
        else:
            edicao = max(c["parecidos"])
            comuns = " ".join(f"{d:02d}" for d in c["parecidos"][edicao])
            detalhe = f"Mais parecido com {edicao}: {c['maior']} em comum ({comuns})"
            outros = len(c["parecidos"]) - 1
            if outros:
                detalhe += f", empatado com {outros} outra(s) edição(ões)"
            detalhe += "."
        area.insert("end", f"{detalhe} Suas dezenas já saíram {numero(c['media_frequencia'], 1)} vez(es) em média "
                    f"(média geral: {numero(self.media_geral, 1)}).\n", "suave")

    def _bolas(self, pai, dezenas):
        raio = 20
        linhas = math.ceil(len(dezenas) / BOLAS_POR_LINHA)
        tela = tk.Canvas(pai, width=BOLAS_POR_LINHA * 52, height=linhas * 48 + 2, bg="white", highlightthickness=0)
        for i, d in enumerate(dezenas):
            x, y = 24 + i % BOLAS_POR_LINHA * 52, raio + 3 + i // BOLAS_POR_LINHA * 48
            tela.create_oval(x - raio, y - raio, x + raio, y + raio, fill=VERDE_ESCURO, outline="")
            tela.create_text(x, y, text=f"{d:02d}", fill="white", font=(self.fonte, 13, "bold"))
        return tela

    # --- Aba Testar números --------------------------------------------------
    def _aba_testar(self):
        aba = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text="Testar números")
        ttk.Label(aba, text="Testar meus números", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(aba, text=f"Marque de {POR_JOGO} a {MAX_POR_JOGO} números para ver se batem com algum jogo que "
                            "você gerou.", style="Suave.TLabel").pack(anchor="w", pady=(2, 12))
        topo = ttk.Frame(aba)
        topo.pack(fill="x", pady=(0, 12))
        self.volante_teste = Volante(topo, self, self._numeros_teste_mudaram)
        self.volante_teste.pack(side="left", anchor="n")
        lado, self.veredito, self.detalhe = self._painel(topo)
        ttk.Button(lado, text="Sortear 6 números", style="Principal.TButton",
                   command=self.sortear_teste).pack(anchor="w")
        self.botao_repetir = ttk.Button(lado, text="Repetir até um jogo sair", command=self.alternar_simulacao)
        self.botao_repetir.pack(anchor="w", pady=(8, 0))
        self.tabela_teste = self._tabela(aba, (
            ("id", "Jogo", 60), ("tipo", "Tipo", 130), ("total", "Em comum", 100),
            ("comuns", "Números em comum", 260), ("resultado", "Resultado", 220)), height=5)
        self.tabela_teste.tag_configure("bate", background=DOURADO)

    def alternar_simulacao(self):
        """Começa a repetir sorteios ou, se já estiver repetindo, para."""
        if self.simulacao:
            self.parar_simulacao()
            return
        if not self.salvos.jogos:
            messagebox.showinfo("Nenhum jogo salvo", "Gere jogos primeiro para ter com o que comparar.")
            return
        self.definir_teste(())
        self.simulacao = Simulacao(self.salvos.jogos)
        self.botao_repetir.configure(text="Parar")
        self._avancar_simulacao(self.simulacao)

    def _avancar_simulacao(self, sim):
        """Trabalha em fatias curtas, para a janela continuar respondendo."""
        if sim is not self.simulacao:
            return  # foi parada
        acertou, limite = False, time.perf_counter() + 0.05
        while not acertou and time.perf_counter() < limite:
            if sim.preparando:
                sim.preparar()
            else:
                acertou = sim.sortear(20000)
        if acertou:
            self._encerrar_simulacao()
            self.definir_teste(sim.resultado)
            sorteados = set(sim.resultado)
            ids = [str(j["id"]) for j in self.salvos.jogos if sorteados <= set(j["dezenas"])]
            quais = f"o jogo {ids[0]}" if len(ids) == 1 else "os jogos " + ", ".join(ids)
            self._mostrar_veredito(f"Saiu {quais}, após {numero(sim.sorteios)} sorteio(s)",
                                   "Números sorteados: " + " ".join(f"{d:02d}" for d in sim.resultado) + ".\n"
                                   + self._resumo_simulacao(sim))
            return
        if sim.preparando:
            self._mostrar_veredito("Preparando os jogos...", "")
        else:
            self._mostrar_veredito(f"Sorteando: {numero(sim.sorteios)}", self._resumo_simulacao(sim))
        self.after(5, self._avancar_simulacao, sim)

    def _resumo_simulacao(self, sim):
        acumulada = sim.chance_acumulada
        acumulada = "mais de 99,99%" if acumulada > 0.9999 else porcentagem(acumulada)
        return (f"Chance por sorteio: {porcentagem(sim.chance)} (1 em {numero(1 / sim.chance)}).\n"
                f"Chance de sair em até {numero(sim.sorteios)} sorteio(s): {acumulada}.")

    def _encerrar_simulacao(self):
        self.simulacao = None
        self.botao_repetir.configure(text="Repetir até um jogo sair")

    def parar_simulacao(self):
        sim = self.simulacao
        if not sim:
            return
        self._encerrar_simulacao()
        if sim.sorteios:
            self._mostrar_veredito(f"Parado: nenhum jogo saiu em {numero(sim.sorteios)} sorteio(s)",
                                   self._resumo_simulacao(sim))
        else:
            self.testar()

    def _numeros_teste_mudaram(self):
        self.parar_simulacao()
        self.testar()

    def definir_teste(self, dezenas):
        self.volante_teste.definir(dezenas)
        self.testar()

    def sortear_teste(self):
        self.parar_simulacao()
        self.definir_teste(random.SystemRandom().sample(range(1, 61), POR_JOGO))

    def testar(self):
        """Refaz a comparação; chamado ao marcar um número e quando os jogos salvos mudam."""
        numeros = self.volante_teste.numeros()
        self.tabela_teste.delete(*self.tabela_teste.get_children())
        if not self.salvos.jogos:
            self._mostrar_veredito("Nenhum jogo salvo", "Gere jogos primeiro para ter com o que comparar.")
            return
        if len(numeros) < POR_JOGO:
            self._mostrar_veredito(f"{len(numeros)} de {POR_JOGO} números marcados",
                                   f"Marque mais {POR_JOGO - len(numeros)} para testar, ou sorteie.")
            return

        resultado = testar_numeros(numeros, self.salvos.jogos)
        premiados = 0
        for r in resultado:
            n = len(r["comuns"])
            if r["igual"]:
                texto = "Bate: jogo igual"
            elif r["bate"]:
                texto = f"Bate: {numero(combinacoes(n))} combinação(ões)"
            else:
                # Com 6 números marcados, eles valem como um sorteio: 4 ou 5 em comum dão prêmio.
                ganhos = premios(len(r["jogo"]["dezenas"]), n) if len(numeros) == POR_JOGO else {}
                texto = self._texto_premios(ganhos).capitalize() if ganhos else "Não bate"
                premiados += bool(ganhos)
            jogo = r["jogo"]
            self.tabela_teste.insert("", "end", tags=() if texto == "Não bate" else ("bate",), values=(
                jogo["id"], NOMES_TIPOS[jogo["tipo"]], n,
                "  ".join(f"{d:02d}" for d in r["comuns"]) or "-", texto))

        escolhidos = f"Seus {len(numeros)} números: " + " ".join(f"{d:02d}" for d in numeros) + "."
        batem = [r for r in resultado if r["bate"]]
        if batem:
            ids = ", ".join(str(r["jogo"]["id"]) for r in batem[:5]) + (" e outros" if len(batem) > 5 else "")
            self._mostrar_veredito(f"Bate com {len(batem)} de {len(resultado)} jogo(s)",
                                   f"{escolhidos}\nTêm 6 ou mais números iguais aos do(s) jogo(s) {ids}.")
        else:
            melhor = resultado[0]
            n = len(melhor["comuns"])
            parecido = (f"O mais parecido é o jogo {melhor['jogo']['id']}, com {n} em comum." if n
                        else "Nenhum jogo tem números em comum com eles.")
            titulo = (f"Não bate por inteiro, mas {premiados} jogo(s) teria(m) quadra ou quina" if premiados
                      else f"Não bate com nenhum dos {len(resultado)} jogo(s)")
            self._mostrar_veredito(titulo, f"{escolhidos}\n{parecido}")

    @staticmethod
    def _texto_premios(ganhos):
        return " + ".join(f"{numero(q)} {NOMES_PREMIOS[n][q > 1]}" for n, q in ganhos.items())

    def _mostrar_veredito(self, titulo, detalhe):
        self.veredito.configure(text=titulo)
        self.detalhe.configure(text=detalhe)

    # --- Aba Analisar jogo ---------------------------------------------------
    def _aba_analisar(self):
        aba = self.aba_analisar = ttk.Frame(self.abas, padding=16)
        self.abas.add(aba, text="Analisar jogo")
        ttk.Label(aba, text="Meu jogo foge do padrão?", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(aba, text=f"Marque um jogo seu, de {POR_JOGO} a {MAX_POR_JOGO} números, para comparar com o que "
                            "ocorre em jogos ao acaso.", style="Suave.TLabel").pack(anchor="w", pady=(2, 12))
        topo = ttk.Frame(aba)
        topo.pack(fill="x", pady=(0, 12))
        self.volante_analise = Volante(topo, self, self.analisar)
        self.volante_analise.pack(side="left", anchor="n")
        _, self.titulo_analise, self.detalhe_analise = self._painel(topo)
        self.tabela_analise = self._tabela(aba, (
            ("criterio", "Critério", 170), ("valor", "No seu jogo", 270), ("comum", "Mais comum", 100),
            ("chance", "Jogos tão extremos", 150), ("avaliacao", "Avaliação", 180)), height=7, selectmode="none")
        self.tabela_analise.tag_configure("fora", background="#fbeec2")
        self.tabela_analise.tag_configure("muito", background=DOURADO)
        self.analisar()

    def analisar(self):
        numeros = self.volante_analise.numeros()
        self.tabela_analise.delete(*self.tabela_analise.get_children())
        if len(numeros) < POR_JOGO:
            self.titulo_analise.configure(text=f"{len(numeros)} de {POR_JOGO} números marcados")
            self.detalhe_analise.configure(text=f"Marque mais {POR_JOGO - len(numeros)} para ver a análise.")
            return
        analise = analisar(numeros)
        cores = {"Fora do padrão": ("fora",), "Muito fora do padrão": ("muito",)}
        for c in analise["criterios"]:
            if c["nome"] == "espacamento":
                valor, comum = ("Sim" if c["valor"] else "Não"), "Não"
            elif c["nome"] == "seguidas" and c["valor"] == 1:
                valor, comum = "Nenhum", "Nenhum" if c["comum"] == 1 else c["comum"]
            else:
                valor, comum = str(c["valor"]), "Nenhum" if c["nome"] == "seguidas" and c["comum"] == 1 else c["comum"]
                if 0 < len(c["dezenas"]) <= 10:
                    valor += "  (" + " ".join(f"{d:02d}" for d in c["dezenas"]) + ")"
            self.tabela_analise.insert("", "end", iid=c["nome"], tags=cores.get(c["avaliacao"], ()), values=(
                NOMES_CRITERIOS[c["nome"]], valor, comum, porcentagem(c["chance"]), c["avaliacao"]))

        chance = f"{numero(analise['chance'] * 100, 1)}%" if analise["chance"] >= 0.001 else "Menos de 0,1%"
        texto = f"{chance} dos jogos ao acaso fogem tanto do padrão quanto este."
        fora = sorted((c for c in analise["criterios"] if c["avaliacao"] in cores), key=lambda c: c["chance"])
        if fora and analise["avaliacao"] in cores:
            texto += " Pesou mais: " + ", ".join(NOMES_CRITERIOS[c["nome"]].lower() for c in fora[:3]) + "."
        elif fora:
            texto += " Algum critério destacado é normal: são sete, e é comum um deles ser incomum."
        texto += "\n\nA chance de ganhar é a mesma de qualquer outro jogo do mesmo tamanho."
        if analise["avaliacao"] in cores:
            texto += (" O risco é outro: datas, sequências e desenhos no volante costumam ser escolhidos por mais "
                      "gente, e aí o prêmio é dividido.")
        self.titulo_analise.configure(text=analise["avaliacao"])
        self.detalhe_analise.configure(text=texto)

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
        self.veredito_conferencia = ttk.Label(aba, font=(self.fonte, 12, "bold"), foreground=VERDE_ESCURO)
        self.veredito_conferencia.pack(anchor="w", pady=(0, 10))

        rodape = ttk.Frame(aba)
        rodape.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(rodape, text="Ver a matemática", command=self.ver_matematica).pack(side="left")
        ttk.Button(rodape, text="Excluir selecionados", command=self.excluir).pack(side="left", padx=8)
        ttk.Button(rodape, text="Copiar", command=lambda: self.copiar(self.jogos_selecionados())).pack(side="left")
        ttk.Button(rodape, text="Exportar",
                   command=lambda: self.exportar(self.jogos_selecionados())).pack(side="left", padx=8)
        ttk.Button(rodape, text="Selecionar todos",
                   command=lambda: self.tabela.selection_set(self.tabela.get_children())).pack(side="left")
        self.resumo = ttk.Label(rodape, style="Suave.TLabel")
        self.resumo.pack(side="right")

        quadro = ttk.Frame(aba)
        quadro.pack(fill="both", expand=True)
        self.tabela = ttk.Treeview(quadro, columns=("id", "data", "tipo", "acertos", "premio", "dezenas"), show="headings")
        for coluna, titulo, largura in (("id", "Jogo", 50), ("data", "Gerado em", 130), ("tipo", "Tipo", 115),
                                        ("acertos", "Acertos", 165), ("premio", "Prêmio", 150),
                                        ("dezenas", "Dezenas", 180)):
            self.tabela.heading(coluna, text=titulo)
            self.tabela.column(coluna, width=largura, minwidth=largura, stretch=coluna == "dezenas",
                               anchor="w" if coluna == "dezenas" else "center")
        self.tabela.tag_configure("premiado", background=DOURADO)
        barra = ttk.Scrollbar(quadro, command=self.tabela.yview)
        barra_h = ttk.Scrollbar(quadro, orient="horizontal", command=self.tabela.xview)
        self.tabela.configure(yscrollcommand=barra.set, xscrollcommand=barra_h.set)
        barra.pack(side="right", fill="y")
        barra_h.pack(side="bottom", fill="x")
        self.tabela.pack(fill="both", expand=True)
        self.tabela.bind("<Double-1>", self._duplo_clique)

    def listar_salvos(self):
        self.tabela.delete(*self.tabela.get_children())
        premiados = 0
        # Com jogos maiores, a coluna Dezenas cresce e a tabela rola para o lado.
        maior = max((len(j["dezenas"]) for j in self.salvos.jogos), default=POR_JOGO)
        largura = tkfont.Font(font=(self.fonte, 10)).measure("  ".join(["00"] * maior)) + 30
        self.tabela.column("dezenas", width=max(180, largura), minwidth=max(180, largura))
        sorteadas = set(self.resultado or ())
        # Ao conferir, os jogos com mais acertos vêm primeiro; empates, do mais novo para o mais velho.
        for jogo in sorted(self.salvos.jogos, key=lambda j: (len(sorteadas & set(j["dezenas"])), j["id"]),
                           reverse=True):
            data = datetime.fromisoformat(jogo["gerado_em"]).strftime("%d/%m/%Y %H:%M")
            acertos, premio, tag = "-", "-", ()
            if self.resultado:
                certas = sorted(sorteadas & set(jogo["dezenas"]))
                acertos = str(len(certas))
                if certas:
                    acertos += "  (" + " ".join(f"{d:02d}" for d in certas) + ")"
                ganhos = premios(len(jogo["dezenas"]), len(certas))
                if ganhos:
                    premio = self._texto_premios(ganhos)
                    tag = ("premiado",)
                    premiados += 1
            self.tabela.insert("", "end", iid=str(jogo["id"]), tags=tag, values=(
                jogo["id"], data, NOMES_TIPOS[jogo["tipo"]],
                acertos, premio, "  ".join(f"{d:02d}" for d in jogo["dezenas"])))
        resumo = f"{len(self.salvos.jogos)} jogo(s) salvo(s)"
        if self.resultado:
            resumo += f", {premiados} premiado(s)"
        self.resumo.configure(text=resumo)
        self.veredito_conferencia.configure(text=self._veredito_conferencia(premiados))
        self.testar()

    def _veredito_conferencia(self, premiados):
        if not self.salvos.jogos:
            return "Nenhum jogo salvo para conferir."
        if not self.resultado:
            return "Aguardando as 6 dezenas do sorteio."
        sorteio = "Sorteio " + " ".join(f"{d:02d}" for d in self.resultado) + ": "
        if premiados:
            return sorteio + f"{premiados} jogo(s) premiado(s)!"
        melhor = max(len(set(j["dezenas"]) & set(self.resultado)) for j in self.salvos.jogos)
        return sorteio + f"nenhum jogo premiado. Maior número de acertos: {melhor}."

    def conferir(self):
        try:
            self.resultado = ler_dezenas(self.sorteadas.get())
        except ValueError as erro:
            messagebox.showwarning("Resultado inválido", f"{erro}\nExemplo: 09 13 21 32 33 59")
            return
        self.listar_salvos()
        self.tabela.yview_moveto(0)

    def limpar_conferencia(self):
        self.resultado = None
        self.sorteadas.set("")
        self.listar_salvos()

    def jogos_selecionados(self):
        """Jogos marcados na tabela, na ordem em que foram gerados."""
        ids = {int(i) for i in self.tabela.selection()}
        return [j for j in self.salvos.jogos if j["id"] in ids]

    def excluir(self):
        ids = [int(i) for i in self.tabela.selection()]
        if not ids:
            messagebox.showinfo("Excluir", "Selecione os jogos que quer excluir.")
            return
        if not messagebox.askyesno("Excluir", f"Excluir {len(ids)} jogo(s)? Não dá para desfazer."):
            return
        try:
            self.salvos.excluir(ids)
            self.parar_simulacao()  # a lista mudou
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
        self.abas.select(self.aba_mat)

    # --- Aba Matemática ------------------------------------------------------
    def _aba_matematica(self):
        aba = self.aba_mat = ttk.Frame(self.abas, padding=16)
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
        app.gerar(HISTORICO)
        app.geradores[ALEATORIO][1].set("20")
        app.gerar(ALEATORIO)
        assert app.geradores[ALEATORIO][2].get("1.0", "end").count("Discrepância") == 5
        app.sorteadas.set(" ".join(map(str, app.salvos.jogos[0]["dezenas"])))
        app.conferir()
        app.update()
        assert app.tabela.set("1", "premio") == "1 sena"
        assert app.tabela.set(app.tabela.get_children()[0], "acertos").startswith("6")
        assert "premiado(s)!" in app.veredito_conferencia["text"]
        jogo = app.salvos.jogos[0]["dezenas"]
        app.definir_teste(jogo[:5] + [next(d for d in range(1, 61) if d not in jogo)])
        assert "1 quina" in {app.tabela_teste.set(i, "resultado").lower() for i in app.tabela_teste.get_children()}
        assert len(app.tabela.set("6", "dezenas").split()) == 20
        assert len(JogosSalvos(app.salvos.caminho).jogos) == 10
        app.definir_teste(app.salvos.jogos[0]["dezenas"])
        assert app.veredito["text"].startswith("Bate com")
        assert app.tabela_teste.set(app.tabela_teste.get_children()[0], "resultado") == "Bate: jogo igual"
        app.sortear_teste()
        assert len(app.tabela_teste.get_children()) == 10
        app.alternar_simulacao()  # os jogos de 20 dezenas saem em poucas centenas de sorteios
        while app.simulacao:
            app.update()
        assert app.veredito["text"].startswith("Saiu"), app.veredito["text"]
        assert app.tabela_teste.set(app.tabela_teste.get_children()[0], "resultado").startswith("Bate")
        app.volante_analise.definir([3, 13, 23, 33, 43, 53], avisar=True)
        assert app.titulo_analise["text"] == "Muito fora do padrão"
        assert app.tabela_analise.set("coluna", "valor") == "6  (03 13 23 33 43 53)"
        app.tabela.selection_set("1", "2")
        copiado = []  # não mexe na área de transferência de quem roda o teste
        app.clipboard_clear, app.clipboard_append = copiado.clear, copiado.append
        app.copiar(app.jogos_selecionados())
        assert copiado == [exportar_texto(app.salvos.jogos[:2])]
        destino = Path(pasta) / "jogos.csv"
        exportar(destino, app.jogos_selecionados())
        assert len(destino.read_text(encoding="utf-8-sig").splitlines()) == 3
        assert "38.760 jogos" in app.area_mat.get("1.0", "end")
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
