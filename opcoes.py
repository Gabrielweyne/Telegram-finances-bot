"""Todas as opções (comandos) do bot. Execute: python opcoes.py

A ordem dos handlers importa: o telebot usa o primeiro que combinar, então a
resposta para "mensagem desconhecida" fica sempre por ÚLTIMO."""
import os
import re
import math
import datetime
import traceback
import matplotlib.pyplot as plt
from telebot import types

from config import bot, ADMIN_ID, ARQUIVO_USUARIOS, MESES, GASTOS, ITENS_CORRIGIVEIS
from excecoes import (ErroAmigavel, ValorInvalido, protegido, etapa, perguntar,
                      perguntar_de_novo, escolher_opcao, ler_valor, mes_atual)
from dados import (arquivo_planilha, carregar_planilha, salvar_planilha,
                   criar_planilha_vazia, valor_na_planilha, recalcular_saldo_final,
                   ler_usuarios, registrar_usuario, avisar_admin,
                   arquivo_historico, registrar_historico, enviar_grafico_png)


# ======================================================================
# MENU: /start, /menu, /cancelar
# ======================================================================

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
    # Desiste da pergunta em andamento.
    bot.clear_step_handler_by_chat_id(mensagem.chat.id)
    bot.send_message(mensagem.chat.id, "Operação cancelada. Use /menu para ver as opções.",
                     reply_markup=types.ReplyKeyboardRemove())


# ======================================================================
# CADASTRO: /opcao0, /meuid, /usuarios
# ======================================================================

@bot.message_handler(commands=['opcao0'])
@protegido
def opcao0(mensagem):
    perguntar(mensagem.chat.id, 'Seja bem vindo(a) ao bot finanças. Informe seu email para criarmos um cadastro para você.', cadastro)


@etapa
def cadastro(mensagem):
    email = (mensagem.text or '').strip()
    # Confere se tem o formato nome@site.dominio (um sticker chega com texto vazio).
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        perguntar_de_novo(mensagem, f'"{email}" não parece um email válido. Exemplo: nome@gmail.com', cadastro)
        return

    # Se o usuário usar /opcao0 de novo, não recria a planilha zerada.
    if os.path.exists(arquivo_planilha(mensagem)):
        bot.send_message(mensagem.chat.id, "Você já tem cadastro! Use /menu para ver as opções.")
        return

    salvar_planilha(mensagem, criar_planilha_vazia())
    bot.send_message(mensagem.chat.id, f"Seu email é {email}. Cadastro criado! Use /opcao3 para adicionar saldo.")
    registrar_historico(mensagem, "Cadastro criado")

    # Registra o novo usuário e avisa o admin. Fica depois de criar a planilha:
    # se o registro falhar, o usuário já está cadastrado e o erro vai só para o terminal.
    try:
        total = registrar_usuario(mensagem, email)
    except Exception:
        print(traceback.format_exc())
        return
    usuario = mensagem.from_user
    arroba = f" (@{usuario.username})" if usuario.username else ""
    nome = f"{usuario.first_name or ''} {usuario.last_name or ''}".strip()
    avisar_admin(f"🆕 Novo cadastro: {nome}{arroba}\n👥 Total de usuários: {total}")


@bot.message_handler(commands=['meuid'])
@protegido
def meuid(mensagem):
    bot.reply_to(mensagem, f"Seu id do Telegram é: {mensagem.from_user.id}")


@bot.message_handler(commands=['usuarios'])
@protegido
def usuarios(mensagem):
    # Relatório de cadastros, só para o admin. Para os outros, o bot responde
    # como se o comando não existisse.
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
            pass  # linha editada à mão com data inválida: conta no total, mas não por data
    hoje_total = sum(1 for data in datas if data == hoje)
    semana_total = sum(1 for data in datas if (hoje - data).days < 7)

    ultimos = "\n".join(f"• {u.get('data', '')} — {u.get('nome', '')} {u.get('usuario', '')}".rstrip()
                         for u in lista[-5:])
    bot.send_message(mensagem.chat.id,
                     f"👥 Total de usuários: {len(lista)}\n"
                     f"Hoje: {hoje_total}\n"
                     f"Últimos 7 dias: {semana_total}\n\n"
                     f"Últimos cadastros:\n{ultimos}")
    with open(ARQUIVO_USUARIOS, 'rb') as arquivo:
        bot.send_document(mensagem.chat.id, arquivo, visible_file_name="usuarios.csv")


# ======================================================================
# FINANÇAS: /opcao1 a /opcao6
# ======================================================================

# ---------------------------------------------------------------- /opcao1
@bot.message_handler(commands=['opcao1'])
@protegido
def opcao1(mensagem):
    planilha_df = carregar_planilha(mensagem)
    mês = mes_atual(mensagem)
    saldo = valor_na_planilha(planilha_df, "Saldo final", mês)
    bot.send_message(mensagem.chat.id, f'Esse é o seu saldo atual ({mês}): R$ {saldo:.2f}')


# ---------------------------------------------------------------- /opcao2
@bot.message_handler(commands=['opcao2'])
@protegido
def opcao2(mensagem):
    carregar_planilha(mensagem)  # só para avisar logo se o usuário não tiver cadastro
    perguntar(mensagem.chat.id, "De qual mês você quer saber os gastos?", mostrar_gastos, opcoes=MESES)


@etapa
def mostrar_gastos(mensagem):
    mês = escolher_opcao(mensagem.text, MESES)
    if mês is None:
        perguntar_de_novo(mensagem, "Esse mês não existe. Escolha um dos botões.", mostrar_gastos, opcoes=MESES)
        return

    # A planilha é lida depois da pergunta, para os dados estarem atualizados.
    planilha_df = carregar_planilha(mensagem)

    texto = f"Esses foram seus gastos em {mês}:\n"
    total = 0
    for gasto in GASTOS:
        valor = valor_na_planilha(planilha_df, gasto, mês)
        total += valor
        texto += f"{gasto}: R$ {valor:.2f}\n"
    texto += f"\nTotal: R$ {total:.2f}"
    bot.send_message(mensagem.chat.id, texto, reply_markup=types.ReplyKeyboardRemove())


# ---------------------------------------------------------------- /opcao3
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


# ---------------------------------------------------------------- /opcao4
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

    # A planilha é lida só agora, para não sobrescrever operações feitas no meio tempo.
    planilha_df = carregar_planilha(mensagem)
    mês = mes_atual(mensagem)

    # O gasto é SOMADO na linha dele e descontado do saldo final (recalculado).
    planilha_df.loc[planilha_df[" "] == gasto, mês] += valor_gasto
    saldo_final = recalcular_saldo_final(planilha_df, mês)
    salvar_planilha(mensagem, planilha_df)
    registrar_historico(mensagem, f"Despesa com {gasto}: -R$ {valor_gasto:.2f} | Saldo: R$ {saldo_final:.2f}")
    bot.send_message(mensagem.chat.id, f'Computamos na planilha seu gasto de R$ {valor_gasto:.2f} com {gasto}')
    aviso = "\n⚠️ Atenção: seu saldo está negativo!" if saldo_final < 0 else ""
    bot.send_message(mensagem.chat.id, f'Seu saldo atual é R$ {saldo_final:.2f}{aviso}')


# ---------------------------------------------------------------- /opcao5
@bot.message_handler(commands=['opcao5'])
@protegido
def opcao5(mensagem):
    arquivo = arquivo_planilha(mensagem)
    if not os.path.exists(arquivo):
        raise ErroAmigavel("Você ainda não tem cadastro. Use /opcao0 primeiro.")
    with open(arquivo, 'rb') as planilha:
        bot.send_document(mensagem.chat.id, planilha, visible_file_name="financas.xlsx", caption="Aqui está a sua planilha.")


# ---------------------------------------------------------------- /opcao6
# Sequência: mês -> item -> confirmar (Sim/Não) -> novo valor -> grava e recalcula o saldo.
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
        # Zero é permitido: corrigir um gasto lançado por engano para R$ 0.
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


# ======================================================================
# ANÁLISE DOS GASTOS: /opcao7, /opcao71, /opcao72
# ======================================================================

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

    # Cada gasto é buscado pelo nome (e não pela posição da linha).
    valores_gastos = [valor_na_planilha(planilha_df, gasto, mês) for gasto in GASTOS]

    # Um gráfico com tudo zerado não mostra nada; é melhor avisar o usuário.
    if sum(valores_gastos) == 0:
        bot.send_message(mensagem.chat.id, f"Você não registrou gastos em {mês}. Use /opcao4 para registrar.",
                         reply_markup=types.ReplyKeyboardRemove())
        return

    plt.figure(figsize=(10, 5))
    barras = plt.bar(GASTOS, valores_gastos)
    plt.bar_label(barras)
    plt.xticks(rotation=45, ha='right')
    plt.ylabel('Valores (R$)')
    enviar_grafico_png(mensagem.chat.id, f"Aqui está o gráfico dos seus gastos de {mês}:")


@bot.message_handler(commands=['opcao72'])
@protegido
def opcao72(mensagem):
    carregar_planilha(mensagem)
    num_mês = datetime.datetime.fromtimestamp(mensagem.date).month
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

    plt.figure(figsize=(10, 5))
    plt.plot(meses_planilha, valores_meses, marker='o', color='b', linestyle='-')
    plt.title(f"Gastos com {gasto}")
    plt.xlabel('Meses')
    plt.ylabel('Valores (R$)')
    plt.xticks(rotation=45, ha='right')
    plt.grid(True)
    enviar_grafico_png(mensagem.chat.id)


# ======================================================================
# INVESTIMENTOS: /opcao8
# ======================================================================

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
    ano_da_mensagem = datetime.datetime.fromtimestamp(mensagem.date).year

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

    plt.figure()
    plt.plot(anos, com_juros, marker='o', label='Com juros (1%/mês)')
    plt.plot(anos, sem_juros, marker='o', linestyle='--', label='Sem juros')
    plt.axhline(y=meta, color='r', linestyle=':', label='Meta')
    plt.title("Crescimento Patrimonial com Juros Compostos")
    plt.xlabel("Anos")
    plt.ylabel("Patrimônio (R$)")
    plt.legend()
    plt.grid(True)
    enviar_grafico_png(mensagem.chat.id, f"Nessas condições, sua meta de R${meta:.2f} seria atingida em ~{meses_necessarios} meses (por volta de {quantidade_anos} ano(s)).")


# ======================================================================
# HISTÓRICO: /opcao9
# ======================================================================

@bot.message_handler(commands=['opcao9'])
@protegido
def opcao9(mensagem):
    arquivo = arquivo_historico(mensagem)
    if not os.path.exists(arquivo):
        bot.send_message(mensagem.chat.id, "Você ainda não tem movimentações registradas. "
                                           "Use /opcao3 para adicionar saldo ou /opcao4 para registrar uma despesa.")
        return

    with open(arquivo, encoding='utf-8') as f:
        linhas = f.read().splitlines()

    # O Telegram só aceita mensagens de até 4096 caracteres: mostra as últimas 20
    # movimentações e manda o histórico completo como arquivo.
    ultimas = linhas[-20:]
    bot.send_message(mensagem.chat.id, f"📜 Suas últimas {len(ultimas)} movimentações (de {len(linhas)} no total):\n\n"
                                       + "\n".join(ultimas))
    if len(linhas) > 20:
        with open(arquivo, 'rb') as f:
            bot.send_document(mensagem.chat.id, f, visible_file_name="historico.txt",
                              caption="Aqui está o seu histórico completo.")


# ======================================================================
# MENSAGENS DESCONHECIDAS (sempre por último)
# ======================================================================

@bot.message_handler(func=lambda mensagem: True,
                     content_types=['text', 'photo', 'sticker', 'document', 'audio', 'voice', 'video', 'location', 'contact'])
@protegido
def mensagem_desconhecida(mensagem):
    if mensagem.content_type == 'text' and mensagem.text.startswith('/'):
        bot.reply_to(mensagem, f"O comando {mensagem.text.split()[0]} não existe. Use /menu para ver as opções.")
    else:
        bot.reply_to(mensagem, "Não entendi. Use /menu para ver o que posso fazer.")


if __name__ == '__main__':
    print("Bot rodando...")
    bot.infinity_polling()
