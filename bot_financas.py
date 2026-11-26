import io
import os
import re
import csv
import threading
import functools
import unicodedata
import zipfile
import telebot
from telebot import types
import pandas as pd
import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import math
import traceback
from zoneinfo import ZoneInfo


PASTA_DO_BOT = os.path.dirname(os.path.abspath(__file__))


def _ler_token():
    token = os.environ.get('BOT_TOKEN')
    if token:
        return token.strip()
    try:
        with open(os.path.join(PASTA_DO_BOT, 'token.txt'), encoding='utf-8') as arquivo:
            return arquivo.read().strip()
    except FileNotFoundError:
        raise SystemExit("Token não encontrado. Defina a variável de ambiente BOT_TOKEN "
                         "ou crie um arquivo token.txt com o token do bot.")


# Contas gratuitas da PythonAnywhere só acessam a internet pelo proxy deles.
if 'PYTHONANYWHERE_DOMAIN' in os.environ:
    telebot.apihelper.proxy = {'https': 'http://proxy.server:3128'}

# threaded=False: no modo webhook cada mensagem é respondida dentro da própria requisição.
bot = telebot.TeleBot(_ler_token(), threaded=False)

_admin = os.environ.get('ADMIN_ID', '1240604356').strip()
ADMIN_ID = int(_admin) if _admin else None

FUSO = ZoneInfo(os.environ.get('FUSO_HORARIO', 'America/Sao_Paulo'))

PASTA_DADOS = os.environ.get('PASTA_DADOS', os.path.join(PASTA_DO_BOT, 'dados'))
os.makedirs(PASTA_DADOS, exist_ok=True)

# Guarda em disco em que pergunta cada usuário está, para não perder conversas quando o site reinicia.
bot.enable_save_next_step_handlers(delay=1, filename=os.path.join(PASTA_DADOS, 'etapas.save'))

ARQUIVO_USUARIOS = os.path.join(PASTA_DADOS, 'usuarios.csv')
COLUNAS_USUARIOS = ['data', 'id', 'nome', 'usuario', 'email']
trava_usuarios = threading.Lock()
trava_grafico = threading.Lock()


MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]


GASTOS = ["Academia", "Uber", "Saúde", "Streaming", "Igreja", "Roupa",
          "Lazer", "Comida", "Gasolina", "Despesas adicionais"]

LINHAS_PLANILHA = ["Saldo depositado", "Saldo final"] + GASTOS + ["Observações"]

ITENS_CORRIGIVEIS = ["Saldo depositado"] + GASTOS


COMANDOS = {'start', 'menu', 'cancelar', 'usuarios', 'opcao0', 'opcao1', 'opcao2', 'opcao3', 'opcao4',
            'opcao5', 'opcao6', 'opcao7', 'opcao71', 'opcao72', 'opcao8','opcao9'}

VALOR_MAXIMO = 1_000_000_000_000  



class ErroAmigavel(Exception):
    pass


class ValorInvalido(ErroAmigavel):
    pass


def protegido(funcao):
    @functools.wraps(funcao)
    def envolvida(mensagem, *args, **kwargs):
        try:
            return funcao(mensagem, *args, **kwargs)
        except ErroAmigavel as erro:
            bot.send_message(mensagem.chat.id, str(erro), reply_markup=types.ReplyKeyboardRemove())
        except Exception:
            print(traceback.format_exc())
            try:
                bot.send_message(mensagem.chat.id, "Ops, ocorreu um erro inesperado. Tente de novo pelo /menu.",
                                 reply_markup=types.ReplyKeyboardRemove())
            except Exception:
                print(traceback.format_exc())
    return envolvida


def etapa(funcao):
    @functools.wraps(funcao)
    def envolvida(mensagem, *args, **kwargs):
        texto = mensagem.text or ''
        if texto.startswith('/'):
            comando = texto[1:].split()[0].split('@')[0].lower() if len(texto) > 1 else ''
            if comando in COMANDOS:
                bot.process_new_messages([mensagem])
                return
        return funcao(mensagem, *args, **kwargs)
    return protegido(envolvida)


def perguntar(chat_id, texto, proxima_etapa, *args, opcoes=None):
    markup = teclado(opcoes) if opcoes else types.ReplyKeyboardRemove()
    mensagem = bot.send_message(chat_id, texto, reply_markup=markup)
    bot.register_next_step_handler(mensagem, proxima_etapa, *args)


def perguntar_de_novo(mensagem, aviso, proxima_etapa, *args, opcoes=None):
    perguntar(mensagem.chat.id, f"{aviso}\nTente de novo, ou envie /cancelar para desistir.",
              proxima_etapa, *args, opcoes=opcoes)


def teclado(opcoes, colunas=3):
    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True, row_width=min(colunas, len(opcoes)))
    markup.add(*[types.KeyboardButton(opcao) for opcao in opcoes])
    return markup


def normalizar(texto):
    texto = (texto or '').replace('/', '').replace('_', ' ').strip().lower()
    texto = unicodedata.normalize('NFKD', texto)
    return ''.join(letra for letra in texto if not unicodedata.combining(letra))


def escolher_opcao(texto, opcoes):
    for opcao in opcoes:
        if normalizar(texto) == normalizar(opcao):
            return opcao
    return None


def ler_valor(texto, aceitar_zero=False):
    if not texto:
        raise ValorInvalido("Não recebi nenhum número. Envie apenas o valor, por exemplo: 150,50")

    original = texto.strip()
    texto = original.replace('R$', '').replace(' ', '')

    if texto.startswith('-'):
        raise ValorInvalido("O valor não pode ser negativo. Envie um valor positivo, por exemplo: 150,50")

    if re.fullmatch(r'\d+([.,]\d{1,2})?', texto):
        valor = float(texto.replace(',', '.'))
    elif re.fullmatch(r'\d{1,3}(\.\d{3})+(,\d{1,2})?', texto):
        valor = float(texto.replace('.', '').replace(',', '.'))
    else:
        raise ValorInvalido(f'"{original}" não é um valor válido. Use apenas números, por exemplo: 150 ou 150,50')

    if valor == 0 and not aceitar_zero:
        raise ValorInvalido("O valor precisa ser maior que zero.")
    if valor > VALOR_MAXIMO:
        raise ValorInvalido("Esse valor é grande demais. Confira se digitou certo.")
    return valor



def data_da_mensagem(mensagem):
    return datetime.datetime.fromtimestamp(mensagem.date, tz=FUSO)


def arquivo_planilha(mensagem):
    return os.path.join(PASTA_DADOS, f"{mensagem.from_user.id}.xlsx")


def arquivo_historico(mensagem):
    return os.path.join(PASTA_DADOS, f"historico_{mensagem.from_user.id}.txt")


def carregar_planilha(mensagem):
    try:
        planilha_df = pd.read_excel(arquivo_planilha(mensagem))
    except FileNotFoundError:
        raise ErroAmigavel("Você ainda não tem cadastro. Use /opcao0 primeiro.")
    except PermissionError:
        raise ErroAmigavel("Não consegui abrir sua planilha agora (ela está aberta em outro programa?). Tente de novo em instantes.")
    except (zipfile.BadZipFile, ValueError):
        raise ErroAmigavel("Sua planilha parece estar danificada. Fale com o administrador do bot.")
    faltando = [linha for linha in LINHAS_PLANILHA if linha not in planilha_df.get(" ", pd.Series()).values]
    faltando += [mês for mês in MESES if mês not in planilha_df.columns]
    if faltando:
        raise ErroAmigavel(f"Sua planilha está incompleta (faltando: {', '.join(faltando)}). Fale com o administrador do bot.")

    planilha_df[MESES] = planilha_df[MESES].apply(pd.to_numeric, errors='coerce').fillna(0).astype(float)
    return planilha_df


def salvar_planilha(mensagem, planilha_df):
    try:
        planilha_df.to_excel(arquivo_planilha(mensagem), index=False)
    except PermissionError:
        raise ErroAmigavel("Não consegui salvar sua planilha (ela está aberta em outro programa?). Nada foi alterado, tente de novo.")


#CONTAGEM DE USUARIOS


def ler_usuarios():
    try:
        with open(ARQUIVO_USUARIOS, newline='', encoding='utf-8-sig') as arquivo:
            return list(csv.DictReader(arquivo, delimiter=';'))
    except FileNotFoundError:
        return []


def registrar_usuario(mensagem, email):
    usuario = mensagem.from_user
    with trava_usuarios:
        arquivo_novo = not os.path.exists(ARQUIVO_USUARIOS)
        with open(ARQUIVO_USUARIOS, 'a', newline='', encoding='utf-8-sig' if arquivo_novo else 'utf-8') as arquivo:
            escritor = csv.writer(arquivo, delimiter=';')
            if arquivo_novo:
                escritor.writerow(COLUNAS_USUARIOS)
            escritor.writerow([
                datetime.datetime.now(FUSO).strftime('%Y-%m-%d %H:%M'),
                usuario.id,
                f"{usuario.first_name or ''} {usuario.last_name or ''}".strip(),
                f"@{usuario.username}" if usuario.username else '',
                email,
            ])
        return len(ler_usuarios())

    
def avisar_admin(texto):
    if ADMIN_ID is None:
        return
    try:
        bot.send_message(ADMIN_ID, texto)
    except Exception as erro:
        print(f"Não consegui avisar o admin: {erro}")









def registrar_historico(mensagem, descricao):
    data = data_da_mensagem(mensagem).strftime('%d/%m/%Y %H:%M')
    try:
        with open(arquivo_historico(mensagem), 'a', encoding='utf-8') as arquivo:
            arquivo.write(f"{data} | {descricao}\n")
    except OSError:
        print(traceback.format_exc())



def valor_na_planilha(planilha_df, linha, mês):
    return float(planilha_df.loc[planilha_df[" "] == linha, mês].values[0])








def mes_atual(mensagem):
    return MESES[data_da_mensagem(mensagem).month - 1]


def recalcular_saldo_final(planilha_df, mês):
    total_gastos = sum(valor_na_planilha(planilha_df, gasto, mês) for gasto in GASTOS)
    depositado = valor_na_planilha(planilha_df, "Saldo depositado", mês)
    planilha_df.loc[planilha_df[" "] == "Saldo final", mês] = depositado - total_gastos
    return depositado - total_gastos


def enviar_grafico_png(chat_id, desenhar, legenda=None):
    # O pyplot não é seguro entre threads; o bot atende várias mensagens ao mesmo tempo.
    with trava_grafico:
        try:
            desenhar()
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight')
        finally:
            plt.close('all')
    buffer.seek(0)
    bot.send_photo(chat_id, photo=buffer, caption=legenda, reply_markup=types.ReplyKeyboardRemove())







@bot.message_handler(commands=['start', 'menu'])
def responder(mensagem):
    texto = '''Olá, esse é o menu de opções, o que você deseja fazer?
/opcao0 para caso nunca tenha usado o bot
/opcao1 para mostrar saldo
/opcao2 para mostrar gastos que teve no mês ou meses anteriores
/opcao3 para adicionar saldo
/opcao4 para registrar uma despesa
/opcao5 para ver a sua planilha
/opcao6 corrigir um valor enviado errado
/opcao7 fazer uma analise dos gastos mensais
/opcao8 área de investimentos
/opcao9 ver o histórico das suas movimentações
/cancelar para desistir de uma operação no meio
'''
    bot.reply_to(mensagem, texto, reply_markup=types.ReplyKeyboardRemove())

@bot.message_handler(commands=['cancelar'])
@protegido
def cancelar(mensagem):
    bot.clear_step_handler_by_chat_id(mensagem.chat.id)
    bot.send_message(mensagem.chat.id, "Operação cancelada. Use /menu para ver as opções.",
                     reply_markup=types.ReplyKeyboardRemove())






@bot.message_handler(commands=['opcao0'])
@protegido
def opcao0(mensagem):
    perguntar(mensagem.chat.id, 'Seja bem vindo(a) ao bot finanças. Informe seu email para criarmos um cadastro para você.', cadastro)


@etapa
def cadastro(mensagem):
    email = (mensagem.text or '').strip()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        perguntar_de_novo(mensagem, f'"{email}" não parece um email válido. Exemplo: nome@gmail.com', cadastro)
        return
    arquivo = arquivo_planilha(mensagem)
    if os.path.exists(arquivo):
        bot.send_message(mensagem.chat.id, "Você já tem cadastro! Use /menu para ver as opções.")
        return

    finanças = {" ": LINHAS_PLANILHA}
    for mês in MESES:
        finanças[mês] = [0.0] * len(LINHAS_PLANILHA)

    planilha_df = pd.DataFrame(finanças)
    salvar_planilha(mensagem, planilha_df)
    bot.send_message(mensagem.chat.id, f"Seu email é {email}. Cadastro criado! Use /opcao3 para adicionar saldo.")
    registrar_historico(mensagem, "Cadastro criado")

    try:
        total = registrar_usuario(mensagem, email)
    except Exception:
        print(traceback.format_exc())
        return
    usuario = mensagem.from_user
    arroba = f" (@{usuario.username})" if usuario.username else ""
    nome = f"{usuario.first_name or ''} {usuario.last_name or ''}".strip()
    avisar_admin(f"Novo usuário cadastrado: {nome}{arroba}\nTotal de usuários: {total}")



@bot.message_handler(commands=['usuarios'])
@protegido
def usuarios(mensagem):
    if ADMIN_ID is None or mensagem.from_user.id != ADMIN_ID:
        bot.reply_to(mensagem, "O comando /usuarios não existe. Use /menu para ver as opções.")
        return

    lista = ler_usuarios()
    if not lista:
        bot.send_message(mensagem.chat.id, "Ainda não há nenhum usuário cadastrado.")
        return

    hoje = datetime.date.today()
    datas = []
    for usuario in lista:
        try:
            datas.append(datetime.datetime.strptime(usuario['data'], '%Y-%m-%d %H:%M').date())
        except (KeyError, ValueError):
            pass  
    hoje_total = sum(1 for data in datas if data == hoje)
    semana_total = sum(1 for data in datas if (hoje - data).days < 7)

    ultimos = "\n".join(f"• {u.get('data', '')} — {u.get('nome', '')} {u.get('usuario', '')}".rstrip()
                         for u in lista[-5:])
    bot.send_message(mensagem.chat.id,
                     f" Total de usuários: {len(lista)}\n"
                     f"Hoje: {hoje_total}\n"
                     f"Últimos 7 dias: {semana_total}\n\n"
                     f"Últimos cadastros:\n{ultimos}")
    with open(ARQUIVO_USUARIOS, 'rb') as arquivo:
        bot.send_document(mensagem.chat.id, arquivo, visible_file_name="usuarios.csv")




@bot.message_handler(commands=['opcao1'])
@protegido
def opcao1(mensagem):
    planilha_df = carregar_planilha(mensagem)
    mês = mes_atual(mensagem)
    saldo = valor_na_planilha(planilha_df, "Saldo final", mês)
    bot.send_message(mensagem.chat.id, f'Esse é o seu saldo atual ({mês}): R$ {saldo:.2f}')




@bot.message_handler(commands=['opcao2'])
@protegido
def opcao2(mensagem):
    carregar_planilha(mensagem)  
    perguntar(mensagem.chat.id, "De qual mês você quer saber os gastos?", mostrar_gastos, opcoes=MESES)


@etapa
def mostrar_gastos(mensagem):
    mês = escolher_opcao(mensagem.text, MESES)
    if mês is None:
        perguntar_de_novo(mensagem, "Esse mês não existe. Escolha um dos botões.", mostrar_gastos, opcoes=MESES)
        return
    planilha_df = carregar_planilha(mensagem)
    texto = f"Esses foram seus gastos em {mês}:\n"
    total = 0
    for gasto in GASTOS:
        valor = valor_na_planilha(planilha_df, gasto, mês)
        total += valor
        texto += f"{gasto}: R$ {valor:.2f}\n"
    texto += f"\nTotal: R$ {total:.2f}"
    bot.send_message(mensagem.chat.id, texto, reply_markup=types.ReplyKeyboardRemove())






@bot.message_handler(commands=['opcao3'])
@protegido
def opcao3(mensagem):
    carregar_planilha(mensagem)
    perguntar(mensagem.chat.id, "Digite quanto você deseja adicionar ao saldo:", processar_saldo)


@etapa
def processar_saldo(mensagem):
    try:
        valor = ler_valor(mensagem.text)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), processar_saldo)
        return

    planilha_df = carregar_planilha(mensagem)
    mês = mes_atual(mensagem)
    planilha_df.loc[planilha_df[" "] == "Saldo depositado", mês] += valor
    saldo = recalcular_saldo_final(planilha_df, mês)
    salvar_planilha(mensagem, planilha_df)
    registrar_historico(mensagem, f"Depósito: +R$ {valor:.2f} | Saldo: R$ {saldo:.2f}")  
    bot.send_message(mensagem.chat.id, f"Esse é o seu saldo atual, após o depósito: R$ {saldo:.2f}")

    

@bot.message_handler(commands=['opcao4'])
@protegido
def opcao4(mensagem):
    carregar_planilha(mensagem)
    perguntar(mensagem.chat.id, "Qual foi o seu gasto?", despesas, opcoes=GASTOS)


@etapa
def despesas(mensagem):
    gasto = escolher_opcao(mensagem.text, GASTOS)
    if gasto is None:
        perguntar_de_novo(mensagem, "Esse gasto não existe. Escolha um dos botões.", despesas, opcoes=GASTOS)
        return
    perguntar(mensagem.chat.id, f'Qual foi a sua despesa com {gasto}? Digite o valor positivo.\nExemplo: R$1000', valor_despesa, gasto)


@etapa
def valor_despesa(mensagem, gasto):
    try:
        valor_gasto = ler_valor(mensagem.text)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), valor_despesa, gasto)
        return
    planilha_df = carregar_planilha(mensagem)
    mês = mes_atual(mensagem)
    planilha_df.loc[planilha_df[" "] == gasto, mês] += valor_gasto
    saldo_final = recalcular_saldo_final(planilha_df, mês)
    salvar_planilha(mensagem, planilha_df)
    registrar_historico(mensagem, f"Despesa com {gasto}: -R$ {valor_gasto:.2f} | Saldo: R$ {saldo_final:.2f}")
    bot.send_message(mensagem.chat.id, f'Computamos na planilha seu gasto de R$ {valor_gasto:.2f} com {gasto}')
    aviso = "\n Atenção: seu saldo está negativo!" if saldo_final < 0 else ""
    bot.send_message(mensagem.chat.id, f'Seu saldo atual é R$ {saldo_final:.2f}{aviso}')


@bot.message_handler(commands=['opcao5'])
@protegido
def opcao5(mensagem):
    arquivo = arquivo_planilha(mensagem)
    if not os.path.exists(arquivo):
        raise ErroAmigavel("Você ainda não tem cadastro. Use /opcao0 primeiro.")
    with open(arquivo, 'rb') as planilha:
        bot.send_document(mensagem.chat.id, planilha, visible_file_name="financas.xlsx", caption="Aqui está a sua planilha.")




@bot.message_handler(commands=['opcao6'])
@protegido
def corrigindo_erro(mensagem):
    carregar_planilha(mensagem)
    perguntar(mensagem.chat.id, "Que pena que você cometeu um erro, vamos corrigir. Seu erro foi em que mês?",
              descobrir_mês, opcoes=MESES)


@etapa
def descobrir_mês(mensagem):
    mês = escolher_opcao(mensagem.text, MESES)
    if mês is None:
        perguntar_de_novo(mensagem, "Esse mês não existe. Escolha um dos botões.", descobrir_mês, opcoes=MESES)
        return
    perguntar(mensagem.chat.id, f"Perfeito, então foi no mês {mês}. Foi um erro em qual item?",
              descobrir_erro, mês, opcoes=ITENS_CORRIGIVEIS)


@etapa
def descobrir_erro(mensagem, mês):
    item = escolher_opcao(mensagem.text, ITENS_CORRIGIVEIS)
    if item is None:
        perguntar_de_novo(mensagem, "Esse item não existe. Escolha um dos botões.", descobrir_erro, mês, opcoes=ITENS_CORRIGIVEIS)
        return
    planilha_df = carregar_planilha(mensagem)
    valor_antigo = valor_na_planilha(planilha_df, item, mês)
    perguntar(mensagem.chat.id, f"O valor de {item} em {mês} é R$ {valor_antigo:.2f}. Você tem certeza que quer trocar?",
              validar_resposta, mês, item, opcoes=["Sim", "Não"])


@etapa
def validar_resposta(mensagem, mês, item):
    resposta = escolher_opcao(mensagem.text, ["Sim", "Não"])
    if resposta is None:
        perguntar_de_novo(mensagem, 'Responda apenas "Sim" ou "Não".', validar_resposta, mês, item, opcoes=["Sim", "Não"])
        return
    if resposta == 'Não':
        bot.send_message(mensagem.chat.id, "Certo, nada foi alterado. Para voltar ao menu aperte /start",
                         reply_markup=types.ReplyKeyboardRemove())
        return
    perguntar(mensagem.chat.id, "Qual valor deve ser colocado então?", valor_correto, mês, item)


@etapa
def valor_correto(mensagem, mês, item):
    try:
        novo_valor = ler_valor(mensagem.text, aceitar_zero=True)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), valor_correto, mês, item)
        return

    planilha_df = carregar_planilha(mensagem)
    valor_antigo = valor_na_planilha(planilha_df, item, mês)
    planilha_df.loc[planilha_df[" "] == item, mês] = novo_valor
    saldo_final = recalcular_saldo_final(planilha_df, mês)
    salvar_planilha(mensagem, planilha_df)
    registrar_historico(mensagem, f"Correção de {item} ({mês}): R$ {valor_antigo:.2f} -> R$ {novo_valor:.2f}")
    bot.send_message(mensagem.chat.id, f"Pronto! {item} em {mês} agora é R$ {novo_valor:.2f}.\nSeu saldo final de {mês} ficou R$ {saldo_final:.2f}")





@bot.message_handler(commands=['opcao7'])
@protegido
def opcao7(mensagem):
    texto = 'Escolha entre as opções \n/opcao71 Comparação entre os gastos de um mês \n/opcao72 Comparação de um gasto em vários meses'
    bot.send_message(mensagem.chat.id, texto)


@bot.message_handler(commands=['opcao71'])
@protegido
def opcao71(mensagem):
    carregar_planilha(mensagem)
    perguntar(mensagem.chat.id, "De qual mês você quer saber o gasto?", descobrir_mês_e_enviar_imagem, opcoes=MESES)


@etapa
def descobrir_mês_e_enviar_imagem(mensagem):
    mês = escolher_opcao(mensagem.text, MESES)
    if mês is None:
        perguntar_de_novo(mensagem, "Esse mês não existe. Escolha um dos botões.", descobrir_mês_e_enviar_imagem, opcoes=MESES)
        return
    planilha_df = carregar_planilha(mensagem)
    valores_gastos = [valor_na_planilha(planilha_df, gasto, mês) for gasto in GASTOS]

    if sum(valores_gastos) == 0:
        bot.send_message(mensagem.chat.id, f"Você não registrou gastos em {mês}. Use /opcao4 para registrar.",
                         reply_markup=types.ReplyKeyboardRemove())
        return

    def desenhar():
        plt.figure(figsize=(10, 5))
        barras = plt.bar(GASTOS, valores_gastos)
        plt.bar_label(barras, fmt='%.2f')
        plt.xticks(rotation=45, ha='right')
        plt.ylabel('Valores (R$)')
    enviar_grafico_png(mensagem.chat.id, desenhar, f"Aqui está o gráfico dos seus gastos de {mês}:")


@bot.message_handler(commands=['opcao72'])
@protegido
def opcao72(mensagem):
    carregar_planilha(mensagem)
    num_mês = data_da_mensagem(mensagem).month
    perguntar(mensagem.chat.id, "Vamos comparar o seu gasto durante o ano. Qual gasto você quer saber?",
              enviar_grafico, num_mês, opcoes=GASTOS)


@etapa
def enviar_grafico(mensagem, num_mês):
    gasto = escolher_opcao(mensagem.text, GASTOS)
    if gasto is None:
        perguntar_de_novo(mensagem, "Esse gasto não existe. Escolha um dos botões.", enviar_grafico, num_mês, opcoes=GASTOS)
        return
    planilha_df = carregar_planilha(mensagem)

    meses_planilha = MESES[:num_mês]
    valores_meses = [valor_na_planilha(planilha_df, gasto, mês) for mês in meses_planilha]

    def desenhar():
        plt.figure(figsize=(10, 5))
        plt.plot(meses_planilha, valores_meses, marker='o', color='b', linestyle='-')
        plt.title(f"Gastos com {gasto}")
        plt.xlabel('Meses')
        plt.ylabel('Valores (R$)')
        plt.xticks(rotation=45, ha='right')
        plt.grid(True)
    enviar_grafico_png(mensagem.chat.id, desenhar)



@bot.message_handler(commands=['opcao8'])
@protegido
def opcao8(mensagem):
    perguntar(mensagem.chat.id, "Qual é a sua meta de patrimônio? \nExemplo: R$100000", descobrindo_valor)


@etapa
def descobrindo_valor(mensagem):
    try:
        meta = ler_valor(mensagem.text)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), descobrindo_valor)
        return
    perguntar(mensagem.chat.id, "Quanto você tem inicialmente?", descobrindo_patrimonio_inicial, meta)


@etapa
def descobrindo_patrimonio_inicial(mensagem, meta):
    try:
        patrimonio_inicial = ler_valor(mensagem.text, aceitar_zero=True)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), descobrindo_patrimonio_inicial, meta)
        return

    if patrimonio_inicial >= meta:
        bot.reply_to(mensagem, f"Parabéns! Você já atingiu a sua meta de R$ {meta:.2f}.")
        return

    perguntar(mensagem.chat.id, "Quanto você está disposto a investir mensalmente?",
              descobrindo_valor_mensal, meta, patrimonio_inicial)


@etapa
def descobrindo_valor_mensal(mensagem, meta, patrimonio_inicial):
    try:
        valor_mensal = ler_valor(mensagem.text, aceitar_zero=True)
    except ValorInvalido as erro:
        perguntar_de_novo(mensagem, str(erro), descobrindo_valor_mensal, meta, patrimonio_inicial)
        return

    if valor_mensal == 0 and patrimonio_inicial == 0:
        perguntar_de_novo(mensagem, "Com aporte mensal zero e sem valor inicial, a meta nunca é atingida. Informe um valor mensal maior que zero.",
                          descobrindo_valor_mensal, meta, patrimonio_inicial)
        return

    montante = patrimonio_inicial
    meses_necessarios = 0
    LIMITE_MESES = 1200
    while montante < meta and meses_necessarios < LIMITE_MESES:
        montante = montante * 1.01 + valor_mensal
        meses_necessarios += 1

    if montante < meta:
        perguntar_de_novo(mensagem, "Com esses valores, a meta não seria atingida em até 100 anos. Informe um aporte mensal maior.",
                          descobrindo_valor_mensal, meta, patrimonio_inicial)
        return

    quantidade_anos = math.ceil(meses_necessarios / 12)
    ano_da_mensagem = data_da_mensagem(mensagem).year

    anos, com_juros, sem_juros = [], [], []
    montante_com_juros = patrimonio_inicial
    montante_sem_juros = patrimonio_inicial

    for ano in range(quantidade_anos):
        for _ in range(12):
            montante_com_juros = montante_com_juros * 1.01 + valor_mensal
            montante_sem_juros = montante_sem_juros + valor_mensal
        anos.append(ano_da_mensagem + ano)
        com_juros.append(montante_com_juros)
        sem_juros.append(montante_sem_juros)

    def desenhar():
        plt.figure()
        plt.plot(anos, com_juros, marker='o', label='Com juros (1%/mês)')
        plt.plot(anos, sem_juros, marker='o', linestyle='--', label='Sem juros')
        plt.axhline(y=meta, color='r', linestyle=':', label='Meta')
        plt.title("Crescimento Patrimonial com Juros Compostos")
        plt.xlabel("Anos")
        plt.ylabel("Patrimônio (R$)")
        plt.legend()
        plt.grid(True)
    enviar_grafico_png(mensagem.chat.id, desenhar, f"Nessas condições, sua meta de R${meta:.2f} seria atingida em ~{meses_necessarios} meses (por volta de {quantidade_anos} ano(s)).")


@bot.message_handler(commands=['opcao9'])
@protegido
def opcao9(mensagem):
    caminho_historico = arquivo_historico(mensagem)
    if not os.path.exists(caminho_historico):
        bot.send_message(mensagem.chat.id, "Você ainda não tem movimentações registradas. "
                                           "Use /opcao3 para adicionar saldo ou /opcao4 para registrar uma despesa.")
        return

    with open(caminho_historico, encoding='utf-8') as arquivo:
        linhas = arquivo.read().splitlines()

    ultimas = linhas[-20:]
    bot.send_message(mensagem.chat.id, f" Suas últimas {len(ultimas)} movimentações (de {len(linhas)} no total):\n\n"
                                       + "\n".join(ultimas))
    if len(linhas) > 20:
        with open(caminho_historico, 'rb') as arquivo:
            bot.send_document(mensagem.chat.id, arquivo, visible_file_name="historico.txt",
                              caption="Aqui está o seu histórico completo.")


            



@bot.message_handler(func=lambda mensagem: True,
                     content_types=['text', 'photo', 'sticker', 'document', 'audio', 'voice', 'video', 'location', 'contact'])
@protegido
def mensagem_desconhecida(mensagem):
    if mensagem.content_type == 'text' and (mensagem.text or '').startswith('/'):
        bot.reply_to(mensagem, f"O comando {mensagem.text.split()[0]} não existe. Use /menu para ver as opções.")
    else:
        bot.reply_to(mensagem, "Não entendi. Use /menu para ver o que posso fazer.")





bot.load_next_step_handlers(filename=os.path.join(PASTA_DADOS, 'etapas.save'))


if __name__ == '__main__':
    # Para rodar no seu computador (sem webhook).
    bot.remove_webhook()
    bot.threaded = True
    bot.infinity_polling()
