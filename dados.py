"""Dados: planilha de cada usuário, contagem de usuários, histórico e gráficos."""
import io
import os
import csv
import zipfile
import threading
import datetime
import traceback
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # sem janela, necessário para rodar em servidor
import matplotlib.pyplot as plt
from telebot import types

from config import (bot, ADMIN_ID, ARQUIVO_USUARIOS, COLUNAS_USUARIOS,
                    MESES, GASTOS, LINHAS_PLANILHA)
from excecoes import ErroAmigavel


# ======================================================================
# PLANILHA
# ======================================================================

def arquivo_planilha(mensagem):
    # Usa o id do Telegram (único por usuário), e não o primeiro nome.
    return f"{mensagem.from_user.id}.xlsx"


def carregar_planilha(mensagem):
    try:
        planilha_df = pd.read_excel(arquivo_planilha(mensagem))
    except FileNotFoundError:
        raise ErroAmigavel("Você ainda não tem cadastro. Use /opcao0 primeiro.")
    except PermissionError:
        # No Windows, se a planilha estiver aberta no Excel, o Python não consegue abrir.
        raise ErroAmigavel("Não consegui abrir sua planilha agora (ela está aberta em outro programa?). Tente de novo em instantes.")
    except (zipfile.BadZipFile, ValueError):
        raise ErroAmigavel("Sua planilha parece estar danificada. Fale com o administrador do bot.")

    # Se alguém editar a planilha à mão e apagar uma linha ou coluna, avisa em vez de dar erro.
    faltando = [linha for linha in LINHAS_PLANILHA if linha not in planilha_df.get(" ", pd.Series()).values]
    faltando += [mês for mês in MESES if mês not in planilha_df.columns]
    if faltando:
        raise ErroAmigavel(f"Sua planilha está incompleta (faltando: {', '.join(faltando)}). Fale com o administrador do bot.")

    # Converte os meses para decimal (o Excel devolve colunas só com zeros como
    # inteiros e o pandas recusaria gravar centavos). Textos viram 0.
    planilha_df[MESES] = planilha_df[MESES].apply(pd.to_numeric, errors='coerce').fillna(0).astype(float)
    return planilha_df


def salvar_planilha(mensagem, planilha_df):
    try:
        planilha_df.to_excel(arquivo_planilha(mensagem), index=False)
    except PermissionError:
        raise ErroAmigavel("Não consegui salvar sua planilha (ela está aberta em outro programa?). Nada foi alterado, tente de novo.")


def criar_planilha_vazia():
    # Cada mês tem um zero para cada linha, sempre do mesmo tamanho.
    finanças = {" ": LINHAS_PLANILHA}
    for mês in MESES:
        finanças[mês] = [0.0] * len(LINHAS_PLANILHA)
    return pd.DataFrame(finanças)


def valor_na_planilha(planilha_df, linha, mês):
    return float(planilha_df.loc[planilha_df[" "] == linha, mês].values[0])


def recalcular_saldo_final(planilha_df, mês):
    # Saldo final = depositado - soma dos gastos. Sempre recalculado.
    total_gastos = sum(valor_na_planilha(planilha_df, gasto, mês) for gasto in GASTOS)
    depositado = valor_na_planilha(planilha_df, "Saldo depositado", mês)
    planilha_df.loc[planilha_df[" "] == "Saldo final", mês] = depositado - total_gastos
    return depositado - total_gastos


# ======================================================================
# CONTAGEM DE USUÁRIOS
# ======================================================================

trava_usuarios = threading.Lock()  # evita dois cadastros gravando no arquivo ao mesmo tempo


def ler_usuarios():
    try:
        with open(ARQUIVO_USUARIOS, newline='', encoding='utf-8-sig') as arquivo:
            return list(csv.DictReader(arquivo, delimiter=';'))
    except FileNotFoundError:
        return []


def registrar_usuario(mensagem, email):
    # Acrescenta uma linha no usuarios.csv e devolve quantos usuários existem.
    # O arquivo usa ";" e utf-8-sig para abrir certinho no Excel em português.
    usuario = mensagem.from_user
    with trava_usuarios:
        arquivo_novo = not os.path.exists(ARQUIVO_USUARIOS)
        with open(ARQUIVO_USUARIOS, 'a', newline='', encoding='utf-8-sig' if arquivo_novo else 'utf-8') as arquivo:
            escritor = csv.writer(arquivo, delimiter=';')
            if arquivo_novo:
                escritor.writerow(COLUNAS_USUARIOS)
            escritor.writerow([
                datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
                usuario.id,
                f"{usuario.first_name or ''} {usuario.last_name or ''}".strip(),
                f"@{usuario.username}" if usuario.username else '',
                email,
            ])
        return len(ler_usuarios())


def avisar_admin(texto):
    # O aviso para o admin nunca pode atrapalhar o cadastro do usuário. Se falhar
    # (admin não configurado, ou o admin nunca mandou /start ao bot), o erro só
    # aparece no terminal.
    if ADMIN_ID is None:
        return
    try:
        bot.send_message(ADMIN_ID, texto)
    except Exception as erro:
        print(f"Não consegui avisar o admin: {erro}")


# ======================================================================
# HISTÓRICO DE MOVIMENTAÇÕES
# ======================================================================

def arquivo_historico(mensagem):
    return f"historico_{mensagem.from_user.id}.txt"


def registrar_historico(mensagem, descricao):
    data = datetime.datetime.fromtimestamp(mensagem.date).strftime('%d/%m/%Y %H:%M')
    try:
        with open(arquivo_historico(mensagem), 'a', encoding='utf-8') as arquivo:
            arquivo.write(f"{data} | {descricao}\n")
    except OSError:
        # Se não conseguir gravar o histórico, a operação do usuário continua valendo.
        print(traceback.format_exc())


# ======================================================================
# GRÁFICOS
# ======================================================================

def enviar_grafico_png(chat_id, legenda=None):
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight')
    buffer.seek(0)
    plt.close()
    bot.send_photo(chat_id, photo=buffer, caption=legenda, reply_markup=types.ReplyKeyboardRemove())
