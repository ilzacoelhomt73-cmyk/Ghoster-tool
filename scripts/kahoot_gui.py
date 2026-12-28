import html
import queue
import re
import threading
import traceback
from pathlib import Path

import customtkinter as ctk
import requests
from PIL import Image

URL_BUSCA = "https://create.kahoot.it/rest/kahoots/"
URL_QUIZ = "https://play.kahoot.it/rest/kahoots/{}"
LOGO = Path(__file__).with_name("logo.png")
UUID_RE = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.I)

FUNDO, CARTAO, BORDA = "#1b0b38", "#2b1457", "#47278a"
TEXTO, SUAVE, ROXO, ROXO_H = "#ffffff", "#bcaee0", "#8b4dff", "#a374ff"
CERTA = "#26890c"
# (cor, símbolo) na ordem das alternativas do Kahoot
ALTERNATIVAS = [("#e21b3c", "▲"), ("#1368ce", "◆"),
                ("#d89e00", "●"), ("#26890c", "■")]


def limpar(texto):
    return html.unescape(re.sub(r"<[^>]*>", "", str(texto or ""))).strip()


def buscar_json(url, params=None):
    resposta = requests.get(url, params=params, timeout=15)
    resposta.raise_for_status()
    return resposta.json()


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=FUNDO)
        self.title("Kahoot Respostas")
        self.geometry("900x760")
        self.minsize(640, 600)
        self.fila = queue.Queue()
        self.pedido = 0
        self.resultados = []
        self.quiz = None

        self.logo = None
        if LOGO.exists():
            img = Image.open(LOGO).convert("RGBA")
            self.proporcao = img.width / img.height
            self.logo = ctk.CTkImage(img, size=self.tamanho(190))
        self.rotulo_logo = ctk.CTkLabel(
            self, image=self.logo, text="" if self.logo else "Kahoot Respostas",
            font=self.fonte(34, "bold"), text_color=TEXTO)
        self.rotulo_logo.pack(pady=(48, 20))

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", padx=60)
        barra.grid_columnconfigure(0, weight=1)
        self.busca = self.campo(barra, "Nome do quiz, link ou UUID", 50)
        self.busca.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.botao(barra, "Buscar", self.buscar, 120, 50).grid(row=0, column=1)
        self.prefixo = self.campo(barra, "Filtrar por início do UUID (opcional)", 34)
        self.prefixo.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(8, 0))
        for campo in (self.busca, self.prefixo):
            campo.bind("<Return>", lambda e: self.buscar())

        self.status = ctk.CTkLabel(self, text="Pesquise um quiz para começar.",
                                   text_color=SUAVE, font=self.fonte(14))
        self.status.pack(pady=8)
        self.acoes = ctk.CTkFrame(self, fg_color="transparent")
        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.area.pack(fill="both", expand=True, padx=40, pady=(0, 20))

        # rolagem do mouse no Linux
        self.bind_all("<Button-4>", lambda e: self.rolar(-3), add="+")
        self.bind_all("<Button-5>", lambda e: self.rolar(3), add="+")
        self.after(100, self.verificar_fila)
        self.busca.focus()

    def report_callback_exception(self, tipo, valor, tb):
        # mostra só o primeiro erro, com o motivo e a linha
        if getattr(self, "erro_mostrado", False):
            return
        self.erro_mostrado = True
        print(f"ERRO: {tipo.__name__}: {str(valor)[:500]}", flush=True)
        for quadro in traceback.extract_tb(tb)[-8:]:
            print(f"  {quadro.filename}, linha {quadro.lineno}, em {quadro.name}",
                  flush=True)

    # ---------- componentes ----------
    def fonte(self, tamanho, peso="normal"):
        return ctk.CTkFont(size=tamanho, weight=peso)

    def tamanho(self, altura):
        largura = min(int(altura * self.proporcao), 420)
        return largura, int(largura / self.proporcao)

    def campo(self, pai, dica, altura):
        return ctk.CTkEntry(pai, placeholder_text=dica, height=altura,
                            corner_radius=12, border_width=2, fg_color=CARTAO,
                            border_color=BORDA, text_color=TEXTO,
                            font=self.fonte(15))

    def botao(self, pai, texto, comando, largura=140, altura=38):
        return ctk.CTkButton(pai, text=texto, command=comando, width=largura,
                             height=altura, corner_radius=12, fg_color=ROXO,
                             hover_color=ROXO_H, font=self.fonte(14, "bold"))

    def texto(self, pai, conteudo, tamanho=14, cor=TEXTO, peso="normal"):
        rotulo = ctk.CTkLabel(pai, text=conteudo, text_color=cor, anchor="w",
                              justify="left", wraplength=430, font=self.fonte(tamanho, peso))
        rotulo.pack(fill="x", padx=16, pady=3)
        return rotulo

    def cartao(self):
        quadro = ctk.CTkFrame(self.area, fg_color=CARTAO, corner_radius=14)
        quadro.pack(fill="x", padx=10, pady=6)
        return quadro

    def rolar(self, passos):
        canvas = self.area._parent_canvas
        if canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(passos, "units")

    def limpar_tela(self):
        for widget in self.area.winfo_children() + self.acoes.winfo_children():
            widget.destroy()
        self.acoes.pack_forget()
        self.area._parent_canvas.yview_moveto(0)

    def compactar(self):
        if self.logo:
            self.logo.configure(size=self.tamanho(80))
        self.rotulo_logo.pack_configure(pady=(14, 8))

    # ---------- rede em segundo plano ----------
    def em_segundo_plano(self, funcao, ao_terminar, mensagem):
        self.pedido += 1
        numero = self.pedido
        self.status.configure(text=mensagem)

        def tarefa():
            try:
                self.fila.put((numero, ao_terminar, funcao(), None))
            except (requests.RequestException, ValueError) as erro:
                self.fila.put((numero, ao_terminar, None, erro))

        threading.Thread(target=tarefa, daemon=True).start()

    def verificar_fila(self):
        # reagenda primeiro: um erro na tela não pode parar a fila
        self.after(100, self.verificar_fila)
        while not self.fila.empty():
            numero, ao_terminar, dados, erro = self.fila.get()
            if numero != self.pedido:
                continue
            if erro:
                self.status.configure(text=f"Falha na requisição: {erro}"[:110])
            else:
                ao_terminar(dados)

    # ---------- busca ----------
    def buscar(self):
        termo = self.busca.get().strip()
        if not termo:
            self.status.configure(text="Digite o nome, link ou UUID do quiz.")
            return
        achado = UUID_RE.search(termo)
        if achado:
            self.abrir(achado.group())
            return
        params = {"query": termo, "cursor": 0, "limit": 30,
                  "orderBy": "relevance", "searchCluster": 1,
                  "includeExtendedCounters": False}
        self.em_segundo_plano(lambda: buscar_json(URL_BUSCA, params),
                              self.receber_busca, "Buscando…")

    def receber_busca(self, dados):
        prefixo = self.prefixo.get().strip().lower()
        cards = [q.get("card", q) for q in dados.get("entities", [])]
        self.resultados = [c for c in cards
                           if str(c.get("uuid", "")).lower().startswith(prefixo)]
        self.mostrar_resultados()

    def mostrar_resultados(self):
        self.pedido += 1
        self.compactar()
        self.limpar_tela()
        total = len(self.resultados)
        self.status.configure(text=f"{total} quizzes encontrados" if total
                              else "Nenhum quiz encontrado. Tente outro termo.")
        for card in self.resultados:
            quadro = self.cartao()
            self.botao(quadro, "Ver respostas",
                       lambda u=card.get("uuid"): self.abrir(u)
                       ).pack(side="right", padx=14, pady=14)
            info = ctk.CTkFrame(quadro, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, pady=8)
            self.texto(info, limpar(card.get("title")) or "Sem título", 16, peso="bold")
            self.texto(info, f"Criador: {card.get('creator_username', 'desconhecido')}",
                       13, SUAVE)
            self.texto(info, str(card.get("uuid", "")), 12, SUAVE)

    # ---------- respostas ----------
    def abrir(self, uuid):
        self.em_segundo_plano(lambda: buscar_json(URL_QUIZ.format(uuid)),
                              self.mostrar_quiz, "Carregando respostas…")

    def mostrar_quiz(self, dados):
        self.quiz = dados
        self.compactar()
        self.limpar_tela()
        self.status.configure(text=limpar(dados.get("title"))[:90] or "Sem título")
        self.acoes.pack(before=self.area._parent_frame, pady=(0, 6))
        if self.resultados:
            self.botao(self.acoes, "Voltar", self.mostrar_resultados
                       ).pack(side="left", padx=5)
        self.botao(self.acoes, "Exportar respostas", self.exportar
                   ).pack(side="left", padx=5)

        for numero, pergunta in enumerate(dados.get("questions", []), 1):
            quadro = self.cartao()
            enunciado = limpar(pergunta.get("question") or pergunta.get("title"))
            self.texto(quadro, f"{numero}. {enunciado or 'Sem pergunta'}", 17, peso="bold")
            self.texto(quadro, f"Tipo: {pergunta.get('type', 'desconhecido')}", 12, SUAVE)
            escolhas = pergunta.get("choices", [])
            for i, alt in enumerate(escolhas):
                cor, simbolo = ALTERNATIVAS[i % 4]
                # verdadeiro/falso: a cor depende do texto, não da posição
                resposta = limpar(alt.get("answer")).lower()
                if len(escolhas) == 2 and resposta in ("falso", "false"):
                    cor, simbolo = ALTERNATIVAS[0]  # vermelho
                elif len(escolhas) == 2 and resposta in ("verdadeiro", "true"):
                    cor, simbolo = ALTERNATIVAS[1]  # azul
                certa = alt.get("correct", False)
                linha = ctk.CTkFrame(quadro, corner_radius=8,
                                     fg_color=CERTA if certa else FUNDO)
                linha.pack(fill="x", padx=12, pady=3)
                ctk.CTkLabel(linha, text=simbolo, width=38, height=34,
                             corner_radius=6, fg_color=cor, text_color=TEXTO
                             ).pack(side="left", padx=4, pady=4)
                ctk.CTkLabel(linha, text="✓ Correta" if certa else "", width=80,
                             text_color=TEXTO, font=self.fonte(13, "bold")
                             ).pack(side="right", padx=6)
                self.texto(linha, limpar(alt.get("answer")) or "(imagem)",
                           14, TEXTO if certa else SUAVE)
            if not escolhas:
                self.texto(quadro, "Esta questão não tem alternativas.", 13, SUAVE)
            ctk.CTkFrame(quadro, height=6, fg_color="transparent").pack()

    def exportar(self):
        titulo = limpar(self.quiz.get("title")) or "Sem título"
        caminho = ctk.filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Texto", "*.txt")],
            initialfile=re.sub(r'[\\/:*?"<>|]', "", titulo) + ".txt")
        if not caminho:
            return
        linhas = [f"Quiz: {titulo}", ""]
        for n, p in enumerate(self.quiz.get("questions", []), 1):
            linhas += [f"[{n}] {limpar(p.get('question') or p.get('title'))}",
                       f"Tipo: {p.get('type', 'desconhecido')}"]
            for a in p.get("choices", []):
                marca = "CORRETA" if a.get("correct") else "ERRADA"
                linhas.append(f"[{marca}] {limpar(a.get('answer'))}")
            linhas.append("")
        try:
            Path(caminho).write_text("\n".join(linhas), encoding="utf-8")
            self.status.configure(text=f"Respostas exportadas para {caminho}"[:110])
        except OSError as erro:
            self.status.configure(text=f"Não foi possível salvar: {erro}"[:110])


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    App().mainloop()
