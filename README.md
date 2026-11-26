# Telegram-finances-bot
Program to organize your finances with a telegram bot.

## Rodar no seu computador

```bash
pip install -r requirements.txt
```

Crie um arquivo `token.txt` (ao lado do `bot_financas.py`) com o token do @BotFather e rode:

```bash
python bot_financas.py
```

## Hospedar de graça na PythonAnywhere

1. Crie uma conta gratuita em pythonanywhere.com (não pede cartão).
2. Abra um console **Bash** (aba *Consoles*) e rode:
   ```bash
   git clone https://github.com/gabrielweyne/telegram-finances-bot.git
   ```
   ```bash
   cd telegram-finances-bot && pip install --user pyTelegramBotAPI
   ```
   (pandas, openpyxl, matplotlib e flask já vêm instalados lá.)
3. Ainda no console, salve o token (troque pelo seu):
   ```bash
   echo "SEU_TOKEN_AQUI" > ~/telegram-finances-bot/token.txt
   ```
4. Aba *Web* → **Add a new web app** → *Manual configuration* → escolha a mesma versão do Python do console (`python3 --version`).
5. Na página do web app, clique no link do **WSGI configuration file**, apague tudo e coloque:
   ```python
   import sys
   sys.path.insert(0, '/home/SEU_USUARIO/telegram-finances-bot')
   from flask_app import app as application
   ```
6. Clique em **Reload**. Depois abra no navegador, uma única vez:
   `https://SEU_USUARIO.pythonanywhere.com/configurar-webhook`
7. Mande `/menu` para o bot no Telegram. 🎉

**Importante:** no plano gratuito, a PythonAnywhere desativa o site se você não clicar em
*"Run until 3 months from today"* na aba *Web* de tempos em tempos (eles mandam email avisando).

Os dados dos usuários ficam na pasta `dados/` (planilhas, histórico e `usuarios.csv`).
Para atualizar o código depois: `git pull` no console e **Reload** na aba *Web*.
