import requests
import re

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

reset = "\033[0m"

URL = "https://create.kahoot.it/rest/kahoots/"


def ExportarRespostas(titulo, perguntas):
    nome_arquivo = re.sub(r'[\\/:*?"<>|]', "", titulo) + ".txt"

    with open(nome_arquivo, "w", encoding="utf-8") as arquivo:
        arquivo.write(f"Quiz: {titulo}\n\n")

        for numero, pergunta in enumerate(perguntas, 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = re.sub(r"<[^>]*>", "", pergunta.get("question", "Sem pergunta"))

            arquivo.write(f"[{numero}] {texto}\n")
            arquivo.write(f"Tipo: {tipo}\n")

            for alternativa in pergunta.get("choices", []):
                resposta = re.sub(r"<[^>]*>", "", alternativa.get("answer", ""))
                correta = alternativa.get("correct", False)

                if correta:
                    arquivo.write(f"[CORRETA] {resposta}\n")
                else:
                    arquivo.write(f"[ERRADA] {resposta}\n")

            arquivo.write("\n")

    print(f"{verde_forte}Arquivo exportado: {nome_arquivo}{reset}")


def PegarRespostas(quizid):
    url = f"https://play.kahoot.it/rest/kahoots/{quizid}"

    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()

        dados = response.json()

        print(f"\nQuiz: {dados.get('title', 'Sem título')}\n")

        for numero, pergunta in enumerate(dados.get("questions", []), 1):
            tipo = pergunta.get("type", "desconhecido")
            texto = re.sub(r"<[^>]*>", "", pergunta.get("question", "Sem pergunta"))
            print(f"{ciano_forte}[{numero}] {texto}{reset}")
            print(f"{amarelo_forte}Tipo: {tipo}{reset}")

            escolhas = pergunta.get("choices", [])

            if escolhas:
                for alternativa in escolhas:
                    resposta = re.sub(r"<[^>]*>", "", alternativa.get("answer", ""))
                    correta = alternativa.get("correct", False)

                    if correta:
                        print(f"{verde_forte}[ + ] {resposta}{reset}")
                    else:
                        print(f"{vermelho}[ - ] {resposta}{reset}")

            else:
                print(f"{branco_forte}Dados disponíveis: {reset}")

                for chave, valor in pergunta.items():
                    if chave not in ("question", "type"):
                        print(f"{chave}: {valor}")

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


def buscar_quizzes(termo, limite=20):

    parametros = {
        "query": termo,
        "limit": limite,
        "cursor": 0,
        "orderBy": "relevance"
    }

    quizzes = []

    try:
        resposta = requests.get(
            URL,
            params=parametros,
            timeout=15
        )

        resposta.raise_for_status()
        dados = resposta.json()

        quizzes = dados.get("entities", [])

        if not quizzes:
            print("nenhum quiz encontrado")
            return quizzes

        print(f"{amarelo_forte}{len(quizzes)} resultados encontrados{reset}")

        for numero, quiz in enumerate(quizzes, 1):
            card = quiz.get("card", quiz)

            titulo = card.get("title", "sem titulo")
            quizid = card.get("uuid", "sem uuid")

            print(f"{numero}. {titulo}")
            print(f"quizId: {verde_forte}{quizid}{reset}")
            print("-" * 40)

    except requests.exceptions.RequestException:
        print(f"{vermelho_forte}ERRO NA REQUISIÇÃO{reset}")

    return quizzes


def main():
    while True:

        termo = input("pesquise no kahoot: ")

        if not termo.strip():
            print("digite alguma coisa")
            continue

        quizzes = buscar_quizzes(termo)

        if not quizzes:
            continue

        try:
            numero = int(input("qual o numero de seu quiz: "))

            if numero < 1 or numero > len(quizzes):
                print("número inválido")
                continue

            quiz_escolhido = quizzes[numero - 1]

            card = quiz_escolhido.get("card", quiz_escolhido)
            quizid = card.get("uuid")

            PegarRespostas(quizid)

        except ValueError:
            print("digite um número válido")


if __name__ == "__main__":
    main()
