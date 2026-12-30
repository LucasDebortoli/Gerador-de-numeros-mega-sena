"""Gerador de números da Mega da Virada: interface gráfica."""

import math
import random
import sys
import tempfile
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import font as tkfont, messagebox, ttk

from nucleo import (ALEATORIO, HISTORICO, MAX_POR_JOGO, POR_JOGO, PRECO_SIMPLES, VERSAO, Historico, JogosSalvos,
                    Simulacao, combinacoes, explicar, ler_dezenas, numero, porcentagem, premios, reais,
                    testar_numeros)

VERDE, VERDE_ESCURO = "#209869", "#12573d"
FUNDO, TEXTO, SUAVE, DOURADO = "#f5f7f6", "#1d2b25", "#5c6b64", "#f2c230"
MAX_JOGOS = 50
BOLAS_POR_LINHA = 10
NOMES_PREMIOS = {6: ("sena", "senas"), 5: ("quina", "quinas"), 4: ("quadra", "quadras")}


def inteiro(texto, minimo, maximo):
    """Converte para inteiro; None se não for um número dentro dos limites."""
    try:
        valor = int(texto)
    except ValueError:
        return None
    return valor if minimo <= valor <= maximo else None


class App(tk.Tk):
    def __init__(self, arquivo_jogos=None):
        super().__init__()
        self.title(f"Gerador da Mega da Virada {VERSAO}")
        self.geometry("960x700")
        self.minsize(720, 520)
        self.configure(bg=FUNDO)
        self.fonte = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        self.fonte_mono = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"

        self.historico = Historico()
        self.salvos = JogosSalvos(arquivo_jogos)
        self.resultado = None
        self.simulacao = None

        self._estilo()
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=12, pady=12)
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
        volante = ttk.Frame(topo)
        volante.pack(side="left")
        self.marcados, self.botoes = {}, {}
        for d in range(1, 61):
            self.marcados[d] = tk.BooleanVar()
            botao = tk.Checkbutton(volante, text=f"{d:02d}", variable=self.marcados[d], indicatoron=False, width=3,
                                   pady=3, relief="flat", offrelief="flat", bd=1, bg="white", fg=TEXTO,
                                   selectcolor=VERDE_ESCURO, activebackground="#dfe6e2",
                                   font=(self.fonte, 10, "bold"), command=lambda d=d: self._marcar(d))
            botao.grid(row=(d - 1) // 10, column=(d - 1) % 10, padx=2, pady=2)
            self.botoes[d] = botao

        lado = ttk.Frame(topo)
        lado.pack(side="left", fill="both", expand=True, padx=(20, 0))
        self.veredito = ttk.Label(lado, font=(self.fonte, 13, "bold"), foreground=VERDE_ESCURO, justify="left")
        self.veredito.pack(anchor="w", fill="x")
        self.detalhe = ttk.Label(lado, justify="left")
        self.detalhe.pack(anchor="w", fill="x", pady=(6, 12))
        lado.bind("<Configure>", lambda e: [r.configure(wraplength=max(e.width - 4, 100))
                                            for r in (self.veredito, self.detalhe)])
        acoes = ttk.Frame(lado)
        acoes.pack(anchor="w")
        ttk.Button(acoes, text="Sortear 6 números", style="Principal.TButton",
                   command=self.sortear_teste).pack(side="left")
        ttk.Button(acoes, text="Limpar", command=self.limpar_teste).pack(side="left", padx=8)
        self.botao_repetir = ttk.Button(lado, text="Repetir até um jogo sair", command=self.alternar_simulacao)
        self.botao_repetir.pack(anchor="w", pady=(8, 0))

        quadro = ttk.Frame(aba)
        quadro.pack(fill="both", expand=True)
        self.tabela_teste = ttk.Treeview(quadro, columns=("id", "tipo", "total", "comuns", "resultado"),
                                         show="headings", height=5)
        for coluna, titulo, largura in (("id", "Jogo", 60), ("tipo", "Tipo", 130), ("total", "Em comum", 100),
                                        ("comuns", "Números em comum", 260), ("resultado", "Resultado", 220)):
            self.tabela_teste.heading(coluna, text=titulo)
            self.tabela_teste.column(coluna, width=largura, anchor="center")
        self.tabela_teste.tag_configure("bate", background=DOURADO)
        barra = ttk.Scrollbar(quadro, command=self.tabela_teste.yview)
        self.tabela_teste.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabela_teste.pack(fill="both", expand=True)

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

    def _marcar(self, dezena):
        self.parar_simulacao()
        if sum(v.get() for v in self.marcados.values()) > MAX_POR_JOGO:
            self.marcados[dezena].set(False)
            messagebox.showinfo("Limite", f"O máximo é {MAX_POR_JOGO} números.")
        self.testar()

    def definir_teste(self, dezenas):
        for d, marcado in self.marcados.items():
            marcado.set(d in dezenas)
        self.testar()

    def limpar_teste(self):
        self.parar_simulacao()
        self.definir_teste(())

    def sortear_teste(self):
        self.parar_simulacao()
        self.definir_teste(random.SystemRandom().sample(range(1, 61), POR_JOGO))

    def testar(self):
        """Refaz a comparação; chamado ao marcar um número e quando os jogos salvos mudam."""
        numeros = [d for d, v in self.marcados.items() if v.get()]
        for d, botao in self.botoes.items():
            cor = "white" if self.marcados[d].get() else TEXTO
            botao.configure(fg=cor, activeforeground=TEXTO)
        self.tabela_teste.delete(*self.tabela_teste.get_children())
        if not self.salvos.jogos:
            self._mostrar_veredito("Nenhum jogo salvo", "Gere jogos primeiro para ter com o que comparar.")
            return
        if len(numeros) < POR_JOGO:
            self._mostrar_veredito(f"{len(numeros)} de {POR_JOGO} números marcados",
                                   f"Marque mais {POR_JOGO - len(numeros)} para testar, ou sorteie.")
            return

        resultado = testar_numeros(numeros, self.salvos.jogos)
        for r in resultado:
            n = len(r["comuns"])
            if r["igual"]:
                texto = "Bate: jogo igual"
            elif r["bate"]:
                texto = f"Bate: {numero(combinacoes(n))} combinação(ões)"
            else:
                texto = "Não bate"
            jogo = r["jogo"]
            self.tabela_teste.insert("", "end", tags=("bate",) if r["bate"] else (), values=(
                jogo["id"], "Aleatório puro" if jogo["tipo"] == ALEATORIO else "Com estatística", n,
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
            self._mostrar_veredito(f"Não bate com nenhum dos {len(resultado)} jogo(s)", f"{escolhidos}\n{parecido}")

    def _mostrar_veredito(self, titulo, detalhe):
        self.veredito.configure(text=titulo)
        self.detalhe.configure(text=detalhe)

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
        for jogo in reversed(self.salvos.jogos):
            data = datetime.fromisoformat(jogo["gerado_em"]).strftime("%d/%m/%Y %H:%M")
            acertos, premio, tag = "-", "-", ()
            if self.resultado:
                certas = sorted(set(jogo["dezenas"]) & set(self.resultado))
                acertos = str(len(certas))
                if certas:
                    acertos += "  (" + " ".join(f"{d:02d}" for d in certas) + ")"
                ganhos = premios(len(jogo["dezenas"]), len(certas))
                if ganhos:
                    premio = " + ".join(f"{numero(q)} {NOMES_PREMIOS[n][q > 1]}" for n, q in ganhos.items())
                    tag = ("premiado",)
                    premiados += 1
            self.tabela.insert("", "end", iid=str(jogo["id"]), tags=tag, values=(
                jogo["id"], data, "Aleatório puro" if jogo["tipo"] == ALEATORIO else "Com estatística",
                acertos, premio, "  ".join(f"{d:02d}" for d in jogo["dezenas"])))
        resumo = f"{len(self.salvos.jogos)} jogo(s) salvo(s)"
        if self.resultado:
            resumo += f", {premiados} premiado(s)"
        self.resumo.configure(text=resumo)
        self.testar()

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
