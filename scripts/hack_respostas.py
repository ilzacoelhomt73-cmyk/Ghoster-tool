import argparse
import os
import re
import shutil
import textwrap
import threading
import unicodedata

import readchar
import requests

import banner


def rgb(r, g, b):
    return f"\033[38;2;{r};{g};{b}m"


def fundo_rgb(r, g, b):
    return f"\033[48;2;{r};{g};{b}m"


LARANJA = rgb(178, 132, 255)
VERDE_CLARO = rgb(80, 220, 130)
VERMELHO_CLARO = rgb(255, 95, 105)
AMARELO_CLARO = rgb(255, 210, 90)
CINZA = rgb(135, 135, 145)
BRANCO = rgb(255, 255, 255)
PRETO = rgb(20, 20, 25)
RESET = "\033[0m"
NEGRITO = "\033[1m"

VERMELHO = ((226, 27, 60), "▲")
AZUL = ((19, 104, 206), "◆")
AMARELO = ((216, 158, 0), "●")
VERDE = ((38, 137, 12), "■")
ROXO = ((134, 76, 191), "★")
CIANO = ((11, 142, 160), "✚")
ESTILOS = [VERMELHO, AZUL, AMARELO, VERDE, ROXO, CIANO]

URL = "https://create.kahoot.it/rest/kahoots/"

TIPOS = {
    "quiz": "múltipla escolha",
    "multiple_select_quiz": "várias corretas",
    "open_ended": "resposta digitada",
    "jumble": "coloque em ordem",
    "survey": "enquete",
    "content": "slide",
}

parser = argparse.ArgumentParser()
parser.add_argument("-u", "--uuid")
parser.add_argument("-n", action="store_true")
args = parser.parse_args()


def largura_tela(maximo=72):
    colunas = shutil.get_terminal_size().columns
    return max(30, min(colunas - 4, maximo))


def limpar_html(texto):
    return re.sub(r"<[^>]*>", "", str(texto))


def limpar_tela():
    os.system("cls" if os.name == "nt" else "clear")


def cabecalho():
    limpar_tela()
    banner.banner()


def sucesso(texto):
    print(f"\n  {VERDE_CLARO}✔{RESET} {texto}")


def falha(texto):
    print(f"\n  {VERMELHO_CLARO}✖{RESET} {texto}")


def perguntar(texto):
    return input(f"\n  {LARANJA}❯{RESET} {NEGRITO}{texto}{RESET} ")


def selo(texto):
    return f"{fundo_rgb(134, 76, 191)}{BRANCO}{NEGRITO} {texto} {RESET}"


def tecla_visual(tecla, acao):
    return f"{LARANJA}{NEGRITO}[{tecla}]{RESET} {CINZA}{acao}{RESET}"


def largura_texto(texto):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in texto)


def centralizar(texto, largura):
    sobra = max(0, largura - largura_texto(texto))
    return " " * (sobra // 2) + texto + " " * (sobra - sobra // 2)


def painel(linhas, rodape=""):
    largura = largura_tela()
    print(f"  {LARANJA}╔{'═' * largura}╗{RESET}")

    for texto, estilo in linhas:
        print(f"  {LARANJA}║{RESET}{estilo}{centralizar(texto, largura)}{RESET}{LARANJA}║{RESET}")

    if rodape:
        rodape = f" {rodape} "
        resto = largura - len(rodape) - 2
        print(f"  {LARANJA}╚{'═' * resto}{rodape}══╝{RESET}")
    else:
        print(f"  {LARANJA}╚{'═' * largura}╝{RESET}")


def quebrar(texto, estilo, largura):
    return [(linha, estilo) for linha in textwrap.wrap(texto, largura - 4) or [""]]


def titulo_secao(texto):
    print()
    painel([(texto.upper(), NEGRITO + BRANCO)])


def item_lista(numero, card):
    largura = largura_tela()
    titulo = card.get("title", "sem título")
    linhas = textwrap.wrap(titulo, largura - 6) or [""]

    print(f"\n  {selo(f'{numero:>2}')} {NEGRITO}{linhas[0]}{RESET}")

    for linha in linhas[1:]:
        print(f"       {NEGRITO}{linha}{RESET}")

    print(f"       {CINZA}por {card.get('creator_username', 'desconhecido')}{RESET}")
    print(f"       {VERDE_CLARO}{card.get('uuid', 'sem uuid')}{RESET}")


def mostrar_pergunta(numero, texto, total, tipo):
    largura = largura_tela()
    linhas = [("", "")] + quebrar(texto, NEGRITO + BRANCO, largura) + [("", "")]

    print(f"\n  {selo(f'PERGUNTA {numero} DE {total}')} {CINZA}{TIPOS.get(tipo, tipo)}{RESET}")
    painel(linhas)


def mostrar_cartao(posicao, total, card):
    largura = largura_tela()
    linhas = [("", "")]
    linhas += quebrar(card.get("title", "sem título"), NEGRITO + BRANCO, largura)
    linhas += quebrar(f"por {card.get('creator_username', 'desconhecido')}", LARANJA, largura)
    linhas += [(card.get("uuid", "sem uuid"), CINZA), ("", "")]

    print()
    painel(linhas, f"{posicao} de {total}")

    for pergunta in card.get("sample_questions", [])[:3]:
        texto = pergunta.get("title") or pergunta.get("question") or "Sem enunciado"

        for i, linha in enumerate(textwrap.wrap(limpar_html(texto), largura - 4)):
            marca = f"{LARANJA}?{RESET}" if i == 0 else " "
            print(f"   {marca} {linha}")


def mostrar_alternativas(escolhas):
    largura = largura_tela()
    colunas = 2 if largura >= 56 else 1
    celula = (largura + 2 - 2 * (colunas - 1)) // colunas
    blocos = []

    for indice, alternativa in enumerate(escolhas):
        resposta = limpar_html(alternativa.get("answer", ""))
        cor, simbolo = ESTILOS[indice % len(ESTILOS)]
        chave = resposta.strip().lower()

        if len(escolhas) == 2 and chave in ("falso", "false"):
            cor, simbolo = VERMELHO
        elif len(escolhas) == 2 and chave in ("verdadeiro", "true"):
            cor, simbolo = AZUL

        correta = alternativa.get("correct", False)
        linhas = textwrap.wrap(resposta, celula - 4) or [""]
        blocos.append((cor, simbolo, correta, linhas))

    for inicio in range(0, len(blocos), colunas):
        fileira = blocos[inicio:inicio + colunas]
        altura = max(len(bloco[3]) for bloco in fileira)
        saida = [""] * (altura + 2)

        for cor, simbolo, correta, linhas in fileira:
            if correta:
                estilo = f"{fundo_rgb(*cor)}{BRANCO}{NEGRITO}"
            else:
                escura = [valor * 3 // 10 for valor in cor]
                estilo = f"{fundo_rgb(*escura)}{rgb(140, 140, 148)}"

            corpo = [f" {simbolo}" + " " * (celula - 2)]
            corpo += [centralizar(linha, celula) for linha in linhas]
            corpo += [" " * celula] * (altura + 2 - len(corpo))

            for i, linha in enumerate(corpo):
                saida[i] += f"{estilo}{linha}{RESET}  "

        for linha in saida:
            print(f"  {linha}")

        print()


def esperar_tecla():
    print(
        f"\n  {tecla_visual('↵', 'próximo')}   "
        f"{tecla_visual('s', 'selecionar')}   "
        f"{tecla_visual('⌫', 'anterior')} ",
        end="",
        flush=True
    )

    tecla = readchar.readkey()

    if tecla.lower() == "s":
        return "selecionar"

    if tecla in ("\x7f", "\x08", readchar.key.BACKSPACE, readchar.key.DELETE):
        return "anterior"

    return "proximo"


def buscar_uuid(prefixo, limite=100):
    params = {
        "limit": limite,
        "cursor": "",
        "orderBy": "relevance"
    }

    try:
        resposta = requests.get(URL, params=params, timeout=15)
        resposta.raise_for_status()

        encontrados = filtrar_por_uuid(resposta.json().get("entities", []), prefixo)

        if not encontrados:
            falha("Nenhum quiz encontrado com esse prefixo.")
            return

        for i, card in enumerate(encontrados, 1):
            item_lista(i, card)

    except requests.RequestException as erro:
        falha(f"Erro na busca por UUID: {erro}")


def ExportarRespostas(titulo, perguntas):
    nome_arquivo = re.sub(r'[\\/:*?"<>|]', "", titulo) + ".txt"

    with open(nome_arquivo, "w", encoding="utf-8") as arquivo:
        arquivo.write(f"Quiz: {titulo}\n\n")

        for numero, pergunta in enumerate(perguntas, 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = limpar_html(pergunta.get("question", "Sem pergunta"))

            arquivo.write(f"[{numero}] {texto}\n")
            arquivo.write(f"Tipo: {tipo}\n")

            for alternativa in pergunta.get("choices", []):
                resposta = limpar_html(alternativa.get("answer", ""))
                marca = "CORRETA" if alternativa.get("correct", False) else "ERRADA"
                arquivo.write(f"[{marca}] {resposta}\n")

            arquivo.write("\n")

    sucesso(f"Arquivo exportado: {NEGRITO}{nome_arquivo}{RESET}")


def filtrar_por_uuid(quizzes, prefixo):
    cards = [quiz.get("card", quiz) for quiz in quizzes]
    return [
        card for card in cards
        if str(card.get("uuid") or "").lower().startswith(prefixo.lower())
    ]


def buscar_por_uuid(quizzes, prefixo):
    encontrados = filtrar_por_uuid(quizzes, prefixo)

    if not encontrados:
        falha("Nenhum quiz encontrado com esse prefixo.")
        return

    titulo_secao("Quizzes encontrados")

    for i, card in enumerate(encontrados, 1):
        item_lista(i, card)

    try:
        numero = int(perguntar("Qual o número do quiz:"))

        if 1 <= numero <= len(encontrados):
            PegarRespostas(encontrados[numero - 1].get("uuid"))
        else:
            falha("Número inválido.")

    except ValueError:
        falha("Digite um número válido.")


def PegarRespostas(quizid):
    url = f"https://play.kahoot.it/rest/kahoots/{quizid}"

    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()

        dados = response.json()
        perguntas = dados.get("questions", [])
        titulo = dados.get("title", "Sem título")

        cabecalho()
        titulo_secao("Respostas")
        print(f"\n  {NEGRITO}{BRANCO}{titulo}{RESET}")
        print(f"  {CINZA}{len(perguntas)} perguntas{RESET}")

        for numero, pergunta in enumerate(perguntas, 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = limpar_html(pergunta.get("question", "Sem pergunta"))

            mostrar_pergunta(numero, texto, len(perguntas), tipo)
            escolhas = pergunta.get("choices", [])

            if escolhas:
                mostrar_alternativas(escolhas)
            else:
                print(f"   {CINZA}Dados disponíveis:{RESET}")

                for chave, valor in pergunta.items():
                    if chave not in ("question", "type"):
                        print(f"   {LARANJA}{chave}{RESET}: {valor}")

            if not args.n and numero < len(perguntas):
                input(f"  {tecla_visual('↵', 'próxima pergunta')} ")

        if perguntar("Deseja exportar as respostas? (s/n):").lower() == "s":
            ExportarRespostas(titulo, perguntas)

    except requests.RequestException as erro:
        falha(f"Erro na requisição: {erro}")
    except ValueError:
        falha("A resposta recebida não é um JSON válido.")


def baixar_pagina(termo, cursor):
    params = {
        "query": termo,
        "cursor": cursor,
        "limit": 100,
        "topics": "",
        "grades": "",
        "orderBy": "relevance",
        "searchCluster": 1,
        "includeExtendedCounters": False
    }

    resposta = requests.get(URL, params=params, timeout=15)
    resposta.raise_for_status()
    return resposta.json().get("entities", [])


def adicionar(quizzes, vistos, lote):
    novos = 0

    for quiz in lote:
        uuid = quiz.get("card", quiz).get("uuid")

        if uuid not in vistos:
            vistos.add(uuid)
            quizzes.append(quiz)
            novos += 1

    return novos


def carregar_resto(termo, quizzes, vistos, cursor, parar):
    try:
        while cursor and not parar.is_set():
            lote = baixar_pagina(termo, cursor)

            if not adicionar(quizzes, vistos, lote):
                break

            cursor += len(lote)
    except (requests.RequestException, ValueError):
        pass


def esperar(tarefa, parar, quizzes, quantidade):
    quadros = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    passo = 0

    try:
        while tarefa.is_alive() and len(quizzes) < quantidade:
            giro = quadros[passo % len(quadros)]
            print(f"\r  {LARANJA}{giro}{RESET} {len(quizzes)} quizzes carregados {CINZA}(Ctrl+C para parar){RESET}", end="", flush=True)
            tarefa.join(0.1)
            passo += 1
    except KeyboardInterrupt:
        parar.set()

    print()


def buscar_quizzes(termo):
    quizzes = []
    parar = threading.Event()

    try:
        vistos = set()
        lote = baixar_pagina(termo, 0)
        adicionar(quizzes, vistos, lote)
        tarefa = threading.Thread(
            target=carregar_resto,
            args=(termo, quizzes, vistos, len(lote), parar),
            daemon=True
        )
        tarefa.start()

        if args.n or args.uuid:
            esperar(tarefa, parar, quizzes, float("inf"))

        if not quizzes:
            falha("Nenhum quiz encontrado.")
            return quizzes

        sucesso(f"{AMARELO_CLARO}{len(quizzes)}{RESET} resultados encontrados")

        if args.n:
            cabecalho()
            titulo_secao("Resultados")

            for i, quiz in enumerate(quizzes, 1):
                item_lista(i, quiz.get("card", quiz))

            return quizzes

        indice = 0

        while indice < len(quizzes):
            cabecalho()

            quiz = quizzes[indice]
            card = quiz.get("card", quiz)
            total = f"{len(quizzes)}+" if tarefa.is_alive() else len(quizzes)
            mostrar_cartao(indice + 1, total, card)

            escolha = esperar_tecla()

            if escolha == "selecionar":
                PegarRespostas(card.get("uuid", "sem uuid"))
                return quizzes

            if escolha == "anterior":
                indice = max(0, indice - 1)
                continue

            indice += 1

            if indice >= len(quizzes):
                esperar(tarefa, parar, quizzes, indice + 1)

    except requests.exceptions.RequestException as erro:
        falha(f"Erro na requisição: {erro}")
    except ValueError:
        falha("Resposta JSON inválida.")

    finally:
        parar.set()

    return quizzes


def main():
    banner.banner()

    if args.uuid:
        if len(args.uuid) == 36:
            PegarRespostas(args.uuid)
            return

        termo = perguntar("Termo para pesquisar os quizzes:")
        quizzes = buscar_quizzes(termo)

        if quizzes:
            buscar_por_uuid(quizzes, args.uuid)

        return

    while True:
        termo = perguntar("Pesquise no Kahoot:")

        if not termo.strip():
            continue

        quizzes = buscar_quizzes(termo)

        if not quizzes or not args.n:
            continue

        try:
            numero = int(perguntar("Qual o número do seu quiz:"))

            if 1 <= numero <= len(quizzes):
                quiz = quizzes[numero - 1]
                PegarRespostas(quiz.get("card", quiz).get("uuid"))
            else:
                falha("Número inválido.")

        except ValueError:
            falha("Digite um número válido.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(f"\n\n  {LARANJA}●{RESET} Até mais!\n")
