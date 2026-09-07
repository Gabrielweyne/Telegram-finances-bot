import io
import telebot
import pandas as pd
import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import math
import traceback


bot = telebot.TeleBot('PRIVATE TOKEN')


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
'''
    bot.reply_to(mensagem, texto)

@bot.message_handler(commands=['opcao0'])
def opcao0(mensagem):
    boas_vindas='''Seja bem vindo(a) ao bot de finanças.\nAqui você adicionará seu saldo, quanto você gasta de despesa, e também a área do investimento.Você gostaria de adicionar algum saldo inicial ?'''
    mensagem=bot.send_message(mensagem.chat.id, 'Seja bem vindo(a) ao bot finanças. Informe seu email para criarmos um cadastro para você.')
    bot.register_next_step_handler(mensagem, cadastro)




@bot.message_handler(commands=['opcao1'])
def opcao1(mensagem):
    #Opção 1 está errada! Usasse o dicionario finanças, mas ele não é global.
    nome=mensagem.from_user.first_name
    planilha_df=pd.read_excel(f"{nome}.xlsx")
    numero_do_mês = datetime.datetime.fromtimestamp(mensagem.date).month
#temos que descobrir o mês.
    meses=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]
    mês=meses[numero_do_mês-1]

    
    saldo=planilha_df.loc[planilha_df[" "] == "Saldo final", f"{mês}"].iloc[0]
    bot.send_message(mensagem.chat.id, f'Esse é o seu saldo atual: R$ {saldo:.2f}')

@bot.message_handler(commands=['opcao2'])
def opcao2(mensagem):
    def mostrar_gastos(mensagem):
        texto=''
        mês= mensagem.text.replace('/', '')
        bot.send_message(mensagem.chat.id, "Esses foram seus gastos:")
        for i in range(len(planilha_df[" "])):
            gasto=planilha_df[" "][i]
            valor_do_gasto=planilha_df.loc[planilha_df[" "]==gasto,mês].values[0]
            texto=texto+ f"{gasto}: R$ {valor_do_gasto:.2f}\n"
        bot.send_message(mensagem.chat.id,texto)
    #ler na planilha e mostrar. (CHECK)
    nome=mensagem.from_user.first_name
    planilha_df=pd.read_excel(f"{nome}.xlsx")
    numero_do_mês=datetime.datetime.fromtimestamp(mensagem.date).month
    mensagem=bot.send_message(mensagem.chat.id, "De qual mês você quer saber os gastos ? \n/Janeiro \n/Fevereiro \n/Março \n/Abril \n/Maio \n/Junho \n/Julho \n/Agosto \n/Setembro \n/Outubro \n/Novembro \n/Dezembro")
    bot.register_next_step_handler(mensagem,mostrar_gastos)

@bot.message_handler(commands=['opcao3'])
def opcao3(mensagem):
    #CHECK OBSERVAÇÃO DE ERRO GROTESCO, TIRAR BOT SALDO=MENSAGEM.TEXT
    #digitando o saldo, a gente coloca na planilha
    mensagem=bot.send_message(mensagem.chat.id, "Digite quanto você deseja adicionar ao saldo:")
    #'''observação, essa função bot.register_next_step_handler serve para receber a mensagem e gerar uma função. Portanto, para tudo precisamos criar uma função.'''
    bot.register_next_step_handler(mensagem,processar_saldo)
def processar_saldo(mensagem):
    try:
        valor=float(mensagem.text.replace(',','.'))
        if valor<=0:
            bot.send_message(mensagem.chat.id, "Valor inválido!")
        else:
            numero_do_mês=datetime.datetime.fromtimestamp(mensagem.date).month
            meses=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]
            mês=meses[numero_do_mês-1]
            nome=mensagem.from_user.first_name
            planilha_df = pd.read_excel(f"{nome}.xlsx")
            planilha_df.loc[planilha_df[" "] =="Saldo depositado",mês]=planilha_df.loc[planilha_df[" "] =="Saldo depositado",mês]+valor
            planilha_df.loc[planilha_df[" "] =="Saldo final",mês]=planilha_df.loc[planilha_df[" "] =="Saldo final",mês]+valor
            planilha_df.to_excel(f"{nome}.xlsx", index=False)
            df=pd.read_excel(f"{nome}.xlsx")
            x=planilha_df.loc[planilha_df[" "] == "Saldo final", mês].values[0]
            bot.send_message(mensagem.chat.id, f"Esse é o seu saldo atual, após o deposito: {x}")
                
    except FileNotFoundError:
        bot.send_message(mensagem.chat.id, "Você ainda não tem cadastro. Use /opcao0 primeiro.")
    

@bot.message_handler(commands=['opcao4'])
def opcao4(mensagem):
    texto='''Digite qual foi seu gasto:
/Saúde
/Comida
/Uber
/Gasolina
/Academia
/Lazer
/Roupa
/Streaming
/Igreja
/Despesa_adicional
'''
    mensagem=bot.send_message(mensagem.chat.id, texto)
    bot.register_next_step_handler(mensagem,despesas)

    #O codigo está errado aqui, vamos fazer diferente ! Vamos ler a planilha pelo modo read do pandas.(CHECK)
def despesas(mensagem):
    gasto = mensagem.text.replace('/','')

    nome=mensagem.from_user.first_name
    planilha_df=pd.read_excel(f"{nome}.xlsx")
    numero_do_mês=datetime.datetime.fromtimestamp(mensagem.date).month
    meses=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]
    mês=meses[numero_do_mês-1]



    
    def valor_despesa(mensagem):
        valor_gasto = mensagem.text.replace('R$','').replace('-', '').strip()
        valor_gasto=int(valor_gasto)
    
        planilha_df.loc[planilha_df[" "] == f"{gasto}", f"{mês}"]=planilha_df.loc[planilha_df[" "] == f"{gasto}", f"{mês}"]- valor_gasto

        planilha_df.loc[planilha_df[" "] == "Saldo final", f"{mês}"]=planilha_df.loc[planilha_df[" "] == "Saldo final", f"{mês}"]- valor_gasto
        '''Essa linha aqui em cima é para o Saldo Final'''
        Saldo_final=planilha_df.loc[planilha_df[" "] == "Saldo final", f"{mês}"].values[0]
        bot.send_message(mensagem.chat.id,f'Computamos na planilha seu gasto com {gasto}')
        bot.send_message(mensagem.chat.id,f'Seu saldo atual é {Saldo_final}')
        planilha_df.to_excel(f"{nome}.xlsx", index=False)
    

    mensagem=bot.send_message(mensagem.chat.id,f'Qual foi a sua despesa com {gasto}. Favor digite o valor positivo \nExemplo: R$1000')
    bot.register_next_step_handler(mensagem,valor_despesa)

    



'''@bot.message_handler(commands=['opcao6'])
def opcao5(mensagem):
    #enviar planilha'''

@bot.message_handler(commands=['opcao6'])#a opção está muito errada, não sei corrigir ela, vou estudar cálculo.
def corrigindo_erro(mensagem):
    def descobrir_erro(mensagem,mês):
            gasto=mensagem.text.replace('/','')
            if (gasto=='Saldo_depositado'):
                gasto='Saldo depositado'
                nome=mensagem.from_user.first_name
                planilha_df=pd.read_excel(f"{nome}.xlsx")
                saldo_antigo=planilha_df.loc[planilha_df[' ']=="Saldo depositado",f"{mês}"].values[0]
                mensagem=bot.send_message(mensagem.chat.id,f"Esse é saldo que estava antes de você querer alterar. Você tem certeza que quer trocar ?\n/Sim.\n/Não.")
                bot.register_next_step_handler(mensagem,validar_resposta)
                valor_para_trocar=bot.register_next_step_handler(mensagem,valor_correto)
                planilha_df.loc[planilha_df[' ']==["Saldo depositado",f"{mês}"]]=valor_para_trocar
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=valor_para_trocar
                '''Agora, vamos corrigir, pegar os valores de despesa e tirar do valor de Saldo final.'''
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Academia",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Uber",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Saúde",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Streaming",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Igreja",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Lazer",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Roupa",f"{mês}"]]
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-planilha_df.loc[planilha_df[' ']==["Comida",f"{mês}"]]

                
                saldo_final=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]].values[0]
                bot.send_message(mensagem.chat.id,f"Então, o seu saldo final foi {saldo_final}")
                
                planilha_df.to_excel(f"{nome}.xlsx",index=False)
                

                
            else:
                nome=mensagem.from_user.first_name
                planilha_df=pd.read_excel(f"{nome}.xlsx")
                despesa_antiga=planilha_df.loc[planilha_df[' ']==f"{gasto}",f"{mês}"].values[0]
                mensagem=bot.send_message(mensagem.chat.id,f"Esse é saldo que estava antes de você querer alterar. Você tem certeza que quer trocar ?\n/Sim.\n/Não.")
                bot.register_next_step_handler(mensagem,validar_resposta)
                valor_para_trocar=bot.register_next_step_handler(mensagem,valor_correto)
                planilha_df.loc[planilha_df[' ']==[f"{gasto}",f"{mês}"]]=valor_para_trocar
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]+despesa_antiga
                planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]=planilha_df.loc[planilha_df[' ']==["Saldo final",f"{mês}"]]-valor_para_trocar
                
                planilha_df.to_excel(f"{nome}.xlsx",index=False)
    
    def descobrir_mês(mensagem):
        mês= mensagem.text.replace('/', '')
        texto=f'''Perfeito, então foi no mês {mês}, foi um erro em qual estrutura ?
/Saldo_depositado

/Saúde
/Comida
/Uber
/Gasolina
/Academia
/Lazer
/Roupa
/Streaming
/Igreja
/Despesa_adicional'''
        bot.send_message(mensagem.chat.id,texto)
        bot.register_next_step_handler(mensagem,descobrir_erro,mês)

    
    
    def validar_resposta(mensagem):
        resposta=mensagem.text.replace('/', '')
        if (resposta=='Sim'):
            mensagem=bot.send_message(mensagem.chat.id, "Qual valor deve ser colocado então ?")
        else:
            mensagem=bot.send_message(mensagem.chat.id, "Certo, então, para reiniciar o bot aperte no start.\n/start")
    def valor_correto(mensagem):
        return mensagem.text.replace('R$', '')
        
    texto='''Que pena que você cometeu um erro, vamos corrigir. Seu erro foi em que mês ?
/Janeiro
/Fevereiro
/Março
/Abril
/Maio
/Junho
/Julho
/Agosto
/Setembro
 /Outubro
/Novembro
/Dezembro'''
        
    mensagem=bot.send_message(mensagem.chat.id, texto)
    bot.register_next_step_handler(mensagem,descobrir_mês)
    
    
                
                
                
                
                
def cadastro(mensagem):
    email=mensagem.text
    bot.send_message(mensagem.chat.id, f"Seu email é {email}")
    ''' saber nome da pessoa por id'''
    finanças={
        " ":["Saldo depositado","Saldo final","Academia","Uber","Saúde","Streaming","Igreja","Roupa","Lazer","Observações","Comida","Gasolina","Despesas adicionais"],
        "Janeiro":[0,0,0,0,0,0,0,0,0,0],
        "Fevereiro":[0,0,0,0,0,0,0,0,0,0],
        "Março":[0,0,0,0,0,0,0,0,0,0],
        "Abril":[0,0,0,0,0,0,0,0,0,0],
        "Maio":[0,0,0,0,0,0,0,0,0,0],
        "Junho":[0,0,0,0,0,0,0,0,0,0],
        "Julho":[0,0,0,0,0,0,0,0,0,0],
        "Agosto":[0,0,0,0,0,0,0,0,0,0],
        "Setembro":[0,0,0,0,0,0,0,0,0,0],
        "Outubro":[0,0,0,0,0,0,0,0,0,0],
        "Novembro":[0,0,0,0,0,0,0,0,0,0],
        "Dezembro":[0,0,0,0,0,0,0,0,0,0],
        }
    nome=mensagem.from_user.first_name
    planilha_df=pd.DataFrame(finanças)
    planilha_df.to_excel(f"{nome}.xlsx",index=False)

    



@bot.message_handler(commands=['opcao7'])
def opcao7 (mensagem):
    #aqui vamos montar diversos gráficos para apresentar as despesas.
    texto='Escolha entre as opções \n/opcao71 Comparação entre os gastos de um mês \n/opcao72 Comparação de um gasto em vários meses'
    bot.send_message(mensagem.chat.id,texto)
    
@bot.message_handler(commands=['opcao71'])
def opcao71(mensagem):
    def descobrir_mês_e_enviar_imagem(mensagem):
            mês=mensagem.text.replace('/', '')
            gastos=["Academia","Uber","Saúde","Streaming","Igreja","Roupa","Lazer"]
            valores_gastos=[]
            nome=mensagem.from_user.first_name
            planilha_df=pd.read_excel(f"{nome}.xlsx")
            for i in range(2, len(planilha_df)):
                valor = planilha_df[mês][i]
                valores_gastos.append(valor)
                
            barras=plt.bar(gastos,valores_gastos)
            plt.bar_label(barras)
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight')
            buffer.seek(0)
            plt.close()
            
            bot.send_photo(mensagem.chat.id, photo=buffer, caption=f"Aqui está o gráfico dos seus gastos de {mês}:")
    mensagem=bot.send_message(mensagem.chat.id,"De qual mês você quer saber o gasto ?  \n/Janeiro \n/Fevereiro \n/Março \n/Abril \n/Maio \n/Junho \n/Julho \n/Agosto \n/Setembro \n/Outubro \n/Novembro \n/Dezembro")
    bot.register_next_step_handler(mensagem,descobrir_mês_e_enviar_imagem)


@bot.message_handler(commands=['opcao72'])            
def opcao72(mensagem):
    num_mês = datetime.datetime.fromtimestamp(mensagem.date).month
    
    # Próximo passo enviado ao usuário
    mensagem=bot.send_message(mensagem.chat.id,"Vamos comparar o seu gasto durante o ano. Qual gasto você quer saber? \n/Academia\n/Uber\n/Saúde\n/Streaming\n/Igreja\n/Roupa\n/Lazer")
    bot.register_next_step_handler(mensagem, enviar_grafico, num_mês)


    def enviar_grafico(mensagem, num_mês):
        meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", 
                 "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
        
        gasto = mensagem.text.replace('/', '').strip()
        nome = mensagem.from_user.first_name
        
        try:
            planilha_df = pd.read_excel(f"{nome}.xlsx")
        except FileNotFoundError:
            bot.reply_to(mensagem, f"Não encontrei a planilha `{nome}.xlsx`.")
            return

        meses_planilha = []
        valores_meses = []
        coluna_gastos = planilha_df.columns[0]

        planilha_df[coluna_gastos] = planilha_df[coluna_gastos].astype(str).str.strip().str.capitalize()
        gasto_busca = gasto.capitalize()

        for i in range(0, num_mês):
            coluna_mes = meses[i]
            if coluna_mes in planilha_df.columns:
                filtro = planilha_df.loc[planilha_df[coluna_gastos] == gasto_busca, coluna_mes].values
                
                
                valor = filtro[0] if len(filtro) > 0 else 0
            else:
                valor = 0

            meses_planilha.append(coluna_mes)
            valores_meses.append(valor)

        plt.figure()
        plt.plot(meses_planilha, valores_meses, marker='o', color='b', linestyle='-')
        plt.title(f"Gastos com {gasto_busca}")
        plt.xlabel('Meses')
        plt.ylabel('Valores (R$)')
        plt.grid(True)

        buffer = io.BytesIO()
        plt.savefig(buffer, format='png', bbox_inches='tight')
        buffer.seek(0)
        plt.close()

        bot.send_photo(mensagem.chat.id, photo=buffer)



@bot.message_handler(commands=['opcao8'])
def opcao8(mensagem):
    mensagem = bot.send_message(mensagem.chat.id, "Qual é a sua meta de patrimônio? \nExemplo: R$100000")
    bot.register_next_step_handler(mensagem, descobrindo_valor)


def descobrindo_valor(mensagem):
    try:
        meta = float(mensagem.text.replace('R$', '').replace(',', '.').strip())
        if meta <= 0:
            bot.reply_to(mensagem, "A meta precisa ser maior que zero. Vamos tentar de novo, use /opcao8.")
            return
    except ValueError:
        bot.reply_to(mensagem, "Valor inválido. Vamos tentar de novo, use /opcao8.")
        return

    mensagem = bot.send_message(mensagem.chat.id, "Quanto você tem inicialmente?")
    bot.register_next_step_handler(mensagem, descobrindo_patrimonio_inicial, meta)


def descobrindo_patrimonio_inicial(mensagem, meta):
    try:
        patrimonio_inicial = float(mensagem.text.replace('R$', '').replace(',', '.').strip())
        if patrimonio_inicial < 0:
            bot.reply_to(mensagem, "O valor não pode ser negativo. Vamos tentar de novo, use /opcao8.")
            return
    except ValueError:
        bot.reply_to(mensagem, "Valor inválido. Vamos tentar de novo, use /opcao8.")
        return

    mensagem = bot.send_message(mensagem.chat.id, "Quanto você está disposto a investir mensalmente?")
    bot.register_next_step_handler(mensagem, descobrindo_valor_mensal, meta, patrimonio_inicial)


def descobrindo_valor_mensal(mensagem, meta, patrimonio_inicial):
    try:
        valor_mensal = float(mensagem.text.replace('R$', '').replace(',', '.').strip())
    except ValueError:
        bot.reply_to(mensagem, "Valor inválido. Vamos tentar de novo, use /opcao8.")
        return

    try:
        if valor_mensal <= 0 and patrimonio_inicial * 0.01 <= 0:
            bot.reply_to(mensagem, "Com aporte mensal zero e sem juros sobre o valor inicial, a meta nunca é atingida. Informe um valor mensal maior que zero.")
            return

        montante = patrimonio_inicial
        meses_necessarios = 0
        LIMITE_MESES = 1200
        while montante < meta and meses_necessarios < LIMITE_MESES:
            montante = montante * 1.01 + valor_mensal
            meses_necessarios += 1

        if meses_necessarios >= LIMITE_MESES:
            bot.reply_to(mensagem, "Com esses valores, a meta não seria atingida em um prazo razoável. Tente um aporte mensal maior.")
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

        buffer = io.BytesIO()
        plt.savefig(buffer, format='png', bbox_inches='tight')
        buffer.seek(0)
        plt.close()

        bot.send_photo(mensagem.chat.id,photo=buffer,caption=f"Nessas condições, sua meta de R${meta:.2f} seria atingida em ~{meses_necessarios} meses (por volta de {quantidade_anos} ano(s)).")

        buffer.close()

    except Exception as e:
        # Isso vai te mostrar o erro exato direto no Telegram
        erro_detalhado = traceback.format_exc()
        print(erro_detalhado)  # ainda tenta imprimir no console
        bot.send_message(mensagem.chat.id, f"Ocorreu um erro:\n`{str(e)}`", parse_mode="Markdown")


#sonho da opção9, criar um arquivo para historico de transações

        
    
bot.polling()
