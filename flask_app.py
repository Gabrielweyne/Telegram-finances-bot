"""Versão webhook do bot, para hospedar na PythonAnywhere (ou em qualquer servidor WSGI).

O Telegram envia cada mensagem para https://SEU_USUARIO.pythonanywhere.com/webhook
e este arquivo repassa para os comandos definidos em bot_financas.py.
"""
import hashlib

import telebot
from flask import Flask, request, abort

from bot_financas import bot

app = Flask(__name__)

# Senha que o Telegram manda junto com cada mensagem, para ninguém mais conseguir falar com o webhook.
SEGREDO = hashlib.sha256(bot.token.encode()).hexdigest()[:32]


@app.route('/')
def inicio():
    return 'Bot de finanças funcionando.'


@app.route('/webhook', methods=['POST'])
def webhook():
    if request.headers.get('X-Telegram-Bot-Api-Secret-Token') != SEGREDO:
        abort(403)
    update = telebot.types.Update.de_json(request.get_data(as_text=True))
    bot.process_new_updates([update])
    return 'ok'


@app.route('/configurar-webhook')
def configurar_webhook():
    """Abra esta página uma vez no navegador depois de publicar o site."""
    url = f"https://{request.host}/webhook"
    bot.remove_webhook()
    bot.set_webhook(url=url, secret_token=SEGREDO, drop_pending_updates=True)
    return f'Webhook configurado para {url}'
