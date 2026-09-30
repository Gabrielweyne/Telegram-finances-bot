
import os
import telebot




bot = telebot.TeleBot(_ler_token())





COLUNAS_USUARIOS = ['data', 'id', 'nome', 'usuario', 'email']

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

# As opções mostradas ao usuário são exatamente os nomes das linhas da planilha.
GASTOS = ["Academia", "Uber", "Saúde", "Streaming", "Igreja", "Roupa",
          "Lazer", "Comida", "Gasolina", "Despesas adicionais"]

LINHAS_PLANILHA = ["Saldo depositado", "Saldo final"] + GASTOS + ["Observações"]

ITENS_CORRIGIVEIS = ["Saldo depositado"] + GASTOS


COMANDOS = {'start', 'menu', 'cancelar', 'meuid', 'usuarios',
            'opcao0', 'opcao1', 'opcao2', 'opcao3', 'opcao4', 'opcao5', 'opcao6',
            'opcao7', 'opcao71', 'opcao72', 'opcao8', 'opcao9'}

VALOR_MAXIMO = 1_000_000_000_000  
