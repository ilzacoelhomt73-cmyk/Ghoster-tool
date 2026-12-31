import requests
import re
import subprocess
import json
import os
import argparse
import shutil
import textwrap
import readchar
import banner
import threading


preto = "\033[30m"
vermelho = "\033[31m"
verde = "\033[32m"
amarelo = "\033[33m"
azul = "\033[34m"
magenta = "\033[35m"
ciano = "\033[36m"
branco = "\033[37m"

preto_forte = "\033[90m"
vermelho_forte = "\033[91m"
verde_forte = "\033[92m"
amarelo_forte = "\033[93m"
azul_forte = "\033[94m"
magenta_forte = "\033[95m"
ciano_forte = "\033[96m"
branco_forte = "\033[97m"

laranja = "\033[38;2;255;170;0m"

reset = "\033[0m"
negrito_on = "\033[1m"

VERMELHO = (160, 231, "▲")
AZUL = (26, 231, "◆")
AMARELO = (178, 16, "●")
VERDE = (28, 231, "■")
ROXO = (91, 231, "★")
CIANO = (30, 231, "✚")
ESTILOS = [VERMELHO, AZUL, AMARELO, VERDE, ROXO, CIANO]

URL = "https://create.kahoot.it/rest/kahoots/"

parser = argparse.ArgumentParser()
parser.add_argument("-u", "--uuid")
parser.add_argument("-n", action="store_true")
args = parser.parse_args()


CINZA = "\033[38;5;245m"

TIPOS = {
    "quiz": "múltipla escolha",
    "multiple_select_quiz": "várias corretas",
    "open_ended": "resposta digitada",
    "jumble": "coloque em ordem",
    "survey": "enquete",
    "content": "slide",
}


def mostrar_pergunta(numero, texto, total, tipo):
    colunas = shutil.get_terminal_size().columns
    largura = max(30, min(colunas - 2, 70))
    selo = f" {numero:02} / {total:02} "
    nome = TIPOS.get(tipo, tipo)
    espaco = " " * max(1, largura - len(selo) - len(nome))
    cheio = round(largura * numero / total)

    print(f"\n\033[48;2;255;170;0m\033[38;5;16m{negrito_on}{selo}{reset}{espaco}{CINZA}{nome}{reset}")
    print(f"{laranja}{'━' * cheio}{CINZA}{'─' * (largura - cheio)}{reset}\n")

    for linha in textwrap.wrap(texto, largura - 4) or [""]:
        print(f"  {negrito_on}{linha}{reset}")

    print()


def mostrar_cartao(posicao, total, card):
    colunas = shutil.get_terminal_size().columns
    largura = max(20, min(colunas - 6, 60))
    barra = f"{laranja}┃{reset}"
    titulo = card.get("title", "sem título")

    print(f"\n{laranja}●{reset} {negrito_on}{posicao}{reset}{CINZA} / {total}{reset}")
    print(barra)

    for linha in textwrap.wrap(titulo, largura) or [""]:
        print(f"{barra}  {negrito_on}{linha}{reset}")

    print(f"{barra}  {CINZA}por {card.get('creator_username', 'desconhecido')}{reset}")
    print(f"{barra}  {CINZA}{card.get('uuid', 'sem uuid')}{reset}")

    for pergunta in card.get("sample_questions", [])[:3]:
        texto = pergunta.get("title") or pergunta.get("question") or "Sem enunciado"
        texto = re.sub(r"<[^>]+>", "", texto)
        print(barra)

        for i, linha in enumerate(textwrap.wrap(texto, largura - 3)):
            marca = f"{laranja}◦{reset}" if i == 0 else " "
            print(f"{barra}  {marca} {linha}")

    print(f"{laranja}┗{'━' * min(largura, colunas - 2)}╸{reset}")


def mostrar_alternativas(escolhas):
    colunas = shutil.get_terminal_size().columns
    largura = max(30, min(colunas - 2, 70))

    for indice, alternativa in enumerate(escolhas):
        resposta = re.sub(r"<[^>]*>", "", alternativa.get("answer", ""))
        correta = alternativa.get("correct", False)
        fundo, cor_texto, simbolo = ESTILOS[indice % len(ESTILOS)]

        chave = resposta.strip().lower()
        if len(escolhas) == 2 and chave in ("falso", "false"):
            fundo, cor_texto, simbolo = VERMELHO
        elif len(escolhas) == 2 and chave in ("verdadeiro", "true"):
            fundo, cor_texto, simbolo = AZUL

        estilo = f"\033[48;5;{fundo}m\033[38;5;{cor_texto}m"
        if correta:
            estilo += negrito_on

        linhas = textwrap.wrap(resposta, largura - 8) or [""]

        for i, linha in enumerate(linhas):
            icone = simbolo if i == 0 else " "
            marca = "✓" if correta and i == 0 else " "
            seta = ""

            if correta and i == 0 and largura + 12 <= colunas:
                seta = f" {verde_forte}{negrito_on}◀ CORRETA{reset}"

            print(f"{estilo}  {icone}  {linha:<{largura - 8}} {marca} {reset}{seta}")

        print()


def esperar_tecla():
    print(
        f"\n{laranja}↵{reset} próximo   {laranja}s{reset} selecionar   {laranja}⌫{reset} anterior ",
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

        dados = resposta.json()
        quizzes = dados.get("entities", [])

        encontrados = []

        for quiz in quizzes:
            card = quiz.get("card", quiz)
            uuid = str(card.get("uuid") or "")

            if uuid.lower().startswith(prefixo.lower()):
                encontrados.append(card)

        if not encontrados:
            print("Nenhum quiz encontrado com esse prefixo.")
            return

        for i, quiz in enumerate(encontrados, 1):
            print(f"\n{i}. {quiz.get('title', 'Sem título')}")
            print(f"UUID: {quiz.get('uuid')}")
            print("-" * 40)

    except requests.RequestException as erro:
        print(f"Erro na busca por UUID: {erro}")


def ExportarRespostas(titulo, perguntas):
    nome_arquivo = re.sub(r'[\\/:*?"<>|]', "", titulo) + ".txt"

    with open(nome_arquivo, "w", encoding="utf-8") as arquivo:
        arquivo.write(f"Quiz: {titulo}\n\n")

        for numero, pergunta in enumerate(perguntas, 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = re.sub(
                r"<[^>]*>", "", pergunta.get("question", "Sem pergunta"))

            arquivo.write(f"[{numero}] {texto}\n")
            arquivo.write(f"Tipo: {tipo}\n")

            for alternativa in pergunta.get("choices", []):
                resposta = re.sub(
                    r"<[^>]*>", "", alternativa.get("answer", ""))
                correta = alternativa.get("correct", False)

                if correta:
                    arquivo.write(f"[CORRETA] {resposta}\n")
                else:
                    arquivo.write(f"[ERRADA] {resposta}\n")

            arquivo.write("\n")

    print(f"{verde_forte}Arquivo exportado: {nome_arquivo}{reset}")


def buscar_por_uuid(quizzes, prefixo):
    encontrados = []

    for quiz in quizzes:
        card = quiz.get("card", quiz)
        uuid = str(card.get("uuid") or "")

        if uuid.lower().startswith(prefixo.lower()):
            encontrados.append(card)

    if not encontrados:
        print("Nenhum quiz encontrado com esse prefixo.")
        return

    print("\nQuizzes encontrados:\n")

    for i, quiz in enumerate(encontrados, 1):
        print(f"{i}. {quiz.get('title', 'Sem título')}")
        print(f"   UUID: {quiz.get('uuid')}")

    try:
        numero = int(input("\nQual o número do quiz: "))

        if 1 <= numero <= len(encontrados):
            PegarRespostas(encontrados[numero - 1].get("uuid"))
        else:
            print("Número inválido.")

    except ValueError:
        print("Digite um número válido.")


def PegarRespostas(quizid):
    url = f"https://play.kahoot.it/rest/kahoots/{quizid}"

    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()

        dados = response.json()

        os.system("clear")
        banner.banner()
        print()
        print(f"\n{laranja}●{reset} {negrito_on}{dados.get('title', 'Sem título')}{reset}")

        print()

        for numero, pergunta in enumerate(dados.get("questions", []), 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = re.sub(
                r"<[^>]*>", "", pergunta.get("question", "Sem pergunta"))

            mostrar_pergunta(numero, texto, len(dados.get("questions", [])), tipo)
            escolhas = pergunta.get("choices", [])

            if escolhas:
                mostrar_alternativas(escolhas)
            else:
                print(f"{branco_forte}Dados disponíveis: {reset}")

                for chave, valor in pergunta.items():
                    if chave not in ("question", "type"):
                        print(f"{chave}: {valor}")

            if not args.n:
                input(
                    f"\n{laranja}↵{reset} {CINZA}próxima pergunta{reset} "
                )

            print()

        exportar = input("Deseja exportar as respostas? (s/n): ").lower()

        if exportar == "s":
            ExportarRespostas(
                dados.get("title", "Sem título"),
                dados.get("questions", [])
            )

    except requests.RequestException as erro:
        print(f"Erro na requisição: {erro}")
    except ValueError:
        print("A resposta recebida não é um JSON válido.")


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
    try:
        while tarefa.is_alive() and len(quizzes) < quantidade:
            print(f"\r{laranja}●{reset} {len(quizzes)} quizzes carregados {CINZA}(Ctrl+C para parar){reset}", end="", flush=True)
            tarefa.join(0.2)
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
            print("Nenhum quiz encontrado")
            return quizzes

        print(f"{amarelo_forte}{len(quizzes)} resultados encontrados{reset}")

        if args.n:
            os.system("clear")
            banner.banner()

            for i, quiz in enumerate(quizzes, 1):
                card = quiz.get("card", quiz)

                titulo = card.get("title", "sem titulo")
                quizid = card.get("uuid", "sem uuid")
                criador = card.get("creator_username", "desconhecido")

                print(f"\n{i}. {titulo}")
                print(f"quizId: {verde_forte}{quizid}{reset}")
                print(f"criador: {amarelo_forte}{criador}{reset}")

            return quizzes

        indice = 0

        while indice < len(quizzes):
            os.system("clear")
            banner.banner()

            quiz = quizzes[indice]
            card = quiz.get("card", quiz)

            quizid = card.get("uuid", "sem uuid")
            total = f"{len(quizzes)}+" if tarefa.is_alive() else len(quizzes)
            mostrar_cartao(indice + 1, total, card)

            escolha = esperar_tecla()

            if escolha == "selecionar":
                PegarRespostas(quizid)
                os.system("clear")
                return quizzes

            elif escolha == "anterior":
                indice = max(0, indice - 1)
                continue

            indice += 1

            if indice >= len(quizzes):
                esperar(tarefa, parar, quizzes, indice + 1)

    except requests.exceptions.RequestException as erro:
        print(f"{vermelho_forte}ERRO NA REQUISIÇÃO: {erro}{reset}")
    except ValueError:
        print(f"{vermelho_forte}RESPOSTA JSON INVÁLIDA{reset}")

    finally:
        parar.set()

    return quizzes


banner.banner()


def main():
    if args.uuid:
        if len(args.uuid) == 36:
            PegarRespostas(args.uuid)
            return

        termo = input("Termo para pesquisar os quizzes: ")
        quizzes = buscar_quizzes(termo)

        if not quizzes:
            return

        buscar_por_uuid(quizzes, args.uuid)
        return

    while True:
        termo = input(f"\n{laranja}❯{reset} {negrito_on}Pesquise no Kahoot:{reset} ")

        if not termo.strip():
            continue

        quizzes = buscar_quizzes(termo)

        if not quizzes:
            continue

        if args.n:
            try:
                numero = int(input("\nQual o número do seu quiz: "))

                if 1 <= numero <= len(quizzes):
                    card = quizzes[numero - 1].get(
                        "card", quizzes[numero - 1])
                    PegarRespostas(card.get("uuid"))
                else:
                    print("Número inválido")

            except ValueError:
                print("Digite um número válido")


if __name__ == "__main__":
    main()
