"""Exceções e utilitários: erros personalizados, decoradores de proteção,
perguntas ao usuário, validação de opções e de valores em reais."""
import functools
import traceback
import re
import datetime
import unicodedata
from telebot import types

from config import bot, COMANDOS, MESES, VALOR_MAXIMO


# ======================================================================
# TRATAMENTO DE EXCEÇÕES
# ======================================================================

class ErroAmigavel(Exception):
    # Erro "esperado", cuja mensagem pode ser mostrada direto ao usuário
    # (ex: "Você ainda não tem cadastro").
    pass


class ValorInvalido(ErroAmigavel):
    # O usuário digitou algo que não é um valor válido
    # (ex: "100rxst", "abc", um sticker, um número negativo...).
    pass


def protegido(funcao):
    # Envolve cada função do bot com um try/except:
    #  - ErroAmigavel: mostra a mensagem do erro ao usuário;
    #  - qualquer outro erro: mostra uma mensagem genérica e imprime o erro
    #    completo no terminal, para você poder investigar.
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
    # Usado nas funções que recebem a RESPOSTA do usuário (as registradas com
    # register_next_step_handler). Além da proteção acima, se o usuário mandar
    # um comando no lugar da resposta (ex: /menu ou /cancelar), a pergunta é
    # abandonada e o comando é executado.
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


# ======================================================================
# PERGUNTAS, VALIDAÇÃO DE OPÇÕES E DE VALORES
# ======================================================================

def teclado(opcoes, colunas=3):
    # Botões de teclado em vez de "/Saúde": o Telegram só aceita letras sem
    # acento, números e "_" em comandos, então o texto chegava cortado.
    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True,
                                       row_width=min(colunas, len(opcoes)))
    markup.add(*[types.KeyboardButton(opcao) for opcao in opcoes])
    return markup


def perguntar(chat_id, texto, proxima_etapa, *args, opcoes=None):
    # Envia uma pergunta e registra qual função vai receber a resposta.
    markup = teclado(opcoes) if opcoes else types.ReplyKeyboardRemove()
    mensagem = bot.send_message(chat_id, texto, reply_markup=markup)
    bot.register_next_step_handler(mensagem, proxima_etapa, *args)


def perguntar_de_novo(mensagem, aviso, proxima_etapa, *args, opcoes=None):
    # Quando a resposta é inválida, explica o erro e pergunta de novo, na mesma etapa.
    perguntar(mensagem.chat.id, f"{aviso}\nTente de novo, ou envie /cancelar para desistir.",
              proxima_etapa, *args, opcoes=opcoes)


def normalizar(texto):
    # "  /SAÚDE " -> "saude"; "Despesas_adicionais" -> "despesas adicionais"
    texto = (texto or '').replace('/', '').replace('_', ' ').strip().lower()
    texto = unicodedata.normalize('NFKD', texto)
    return ''.join(letra for letra in texto if not unicodedata.combining(letra))


def escolher_opcao(texto, opcoes):
    # Confere se o que o usuário mandou é uma das opções. Aceita sem acento e
    # com maiúsculas/minúsculas. Devolve o nome certo da opção, ou None.
    for opcao in opcoes:
        if normalizar(texto) == normalizar(opcao):
            return opcao
    return None


def ler_valor(texto, aceitar_zero=False):
    # O texto precisa ter o formato de um valor em reais:
    #   100 | 100,50 | 100.50 | 1.000 | 1.000,50 | R$ 1.000,50
    # Se não tiver, levanta ValorInvalido explicando o problema.
    if not texto:
        raise ValorInvalido("Não recebi nenhum número. Envie apenas o valor, por exemplo: 150,50")

    original = texto.strip()
    texto = original.replace('R$', '').replace(' ', '')

    if texto.startswith('-'):
        raise ValorInvalido("O valor não pode ser negativo. Envie um valor positivo, por exemplo: 150,50")

    if re.fullmatch(r'\d+([.,]\d{1,2})?', texto):
        # 100 | 100,5 | 100.50
        valor = float(texto.replace(',', '.'))
    elif re.fullmatch(r'\d{1,3}(\.\d{3})+(,\d{1,2})?', texto):
        # 1.000 | 1.000.000,50  (ponto separando milhar)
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
