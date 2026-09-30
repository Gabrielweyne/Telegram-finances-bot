
import functools
import traceback
import re
import datetime
import unicodedata
from telebot import types

from config import bot, COMANDOS, MESES, VALOR_MAXIMO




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
                # Se nem a mensagem de erro puder ser enviada (ex: sem internet),
                # não há o que fazer além de registrar no terminal.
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



def teclado(opcoes, colunas=3):
    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True,
                                       row_width=min(colunas, len(opcoes)))
    markup.add(*[types.KeyboardButton(opcao) for opcao in opcoes])
    return markup


def perguntar(chat_id, texto, proxima_etapa, *args, opcoes=None):
    markup = teclado(opcoes) if opcoes else types.ReplyKeyboardRemove()
    mensagem = bot.send_message(chat_id, texto, reply_markup=markup)
    bot.register_next_step_handler(mensagem, proxima_etapa, *args)


def perguntar_de_novo(mensagem, aviso, proxima_etapa, *args, opcoes=None):
    perguntar(mensagem.chat.id, f"{aviso}\nTente de novo, ou envie /cancelar para desistir.",
              proxima_etapa, *args, opcoes=opcoes)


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


def mes_atual(mensagem):
    return MESES[datetime.datetime.fromtimestamp(mensagem.date).month - 1]
