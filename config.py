"""Configurações e constantes do bot. Todos os outros arquivos importam daqui."""
import os
import telebot


def _ler_token():
    # O token NÃO fica mais escrito no código. Ele vem da variável de ambiente
    # BOT_TOKEN ou de um arquivo token.txt (que não deve ser compartilhado).
    token = os.environ.get('BOT_TOKEN')
    if token:
        return token.strip()
    try:
        with open('token.txt', encoding='utf-8') as arquivo:
            return arquivo.read().strip()
    except FileNotFoundError:
        raise SystemExit("Token não encontrado. Crie um arquivo token.txt com o token do bot "
                         "ou defina a variável de ambiente BOT_TOKEN.")


bot = telebot.TeleBot(_ler_token())

# CONTAGEM DE USUÁRIOS: id do Telegram do dono do bot. Ele recebe um aviso a
# cada cadastro e é o único que pode usar o /usuarios. (Use /meuid para descobrir.)
ADMIN_ID = 1240604356

ARQUIVO_USUARIOS = 'usuarios.csv'
COLUNAS_USUARIOS = ['data', 'id', 'nome', 'usuario', 'email']

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

# As opções mostradas ao usuário são exatamente os nomes das linhas da planilha.
GASTOS = ["Academia", "Uber", "Saúde", "Streaming", "Igreja", "Roupa",
          "Lazer", "Comida", "Gasolina", "Despesas adicionais"]

LINHAS_PLANILHA = ["Saldo depositado", "Saldo final"] + GASTOS + ["Observações"]

ITENS_CORRIGIVEIS = ["Saldo depositado"] + GASTOS

# Todos os comandos que o bot conhece. Usado para saber se o usuário quer sair
# de uma pergunta no meio (ex: digitou /menu em vez de responder o valor).
COMANDOS = {'start', 'menu', 'cancelar', 'meuid', 'usuarios',
            'opcao0', 'opcao1', 'opcao2', 'opcao3', 'opcao4', 'opcao5', 'opcao6',
            'opcao7', 'opcao71', 'opcao72', 'opcao8', 'opcao9'}

VALOR_MAXIMO = 1_000_000_000_000  # 1 trilhão; acima disso é quase certo que foi erro de digitação
