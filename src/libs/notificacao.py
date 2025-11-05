'''
# rotina de notificação do SO
# KCL - 11/01/2024
# update: KCL - 11/06/2024 
#       uso da lib googletrans para traduzir response de dispositivo do inglês
'''

import json
from plyer import notification
import requests
from libs import EAlogging as Log
from googletrans import Translator
from data.parametros import Clientes

translator = Translator()

'''
cores:
    \033[1;20m = branco
    \033[1;30m = preto
    \033[1;31m = vermelho
    \033[1;32m = verde
    \033[1;33m = amarelo
    \033[1;34m = azul
    \033[1;35m = roxo
    \033[1;36m = ciano
    \033[1;37m = cinza
    \033[1;91m = vermelho invertido (pouco usado)
    \033[1;92m = verde invertido    (pouco usado)
    \033[1;93m = amarelo invertido  (pouco usado)
'''
cor = {
    'normal'  : '\033[m',
    'vermelho': '\033[1;31m',
    'azul'    : '\033[1;34m',
    'amarelo' : '\033[1;33m',
    'bamarelo': '\033[1;93m',
}

def send(message: str):
    #translated = translator.translate(message, dest='pt')
    #message = translated.text
    #Log.logger.info(f'{message}')
    notification.notify(
        title='Easy Access Agent', 
        message=message,
        #app_icon='./assets/ecos.ico',
        timeout=10
    )
...

def consoleInfo(titulo='', corpo='vazio'):
    try:
        Log.logger.info(f'{titulo}: {corpo}')
        print(f"{cor['azul']}Informação:{cor['normal']} {titulo}: {corpo}")
    except Exception as E:
        Log.logger.error(f'{titulo}: {corpo}')
        print(f'{cor['vermelho']}Erro:{cor['normal']} : {E}')
    #input('\n<< tecle enter >>')
...

def consoleWarn(titulo: str, corpo: str):
    if titulo is None: titulo = ''
    try:
        Log.logger.warn(f'{titulo}: {corpo}')
        print(f"{cor['bamarelo']}Atenção:{cor['normal']} {titulo}: {corpo}")
    except Exception as E:
        Log.logger.error(f'{titulo}: {corpo}')
        print(f'{cor['vermelho']}Erro:{cor['normal']} : {E}')
    #input('\n<< tecle enter >>')
...

def consoleError(titulo: str, corpo: str):
    if titulo is None: titulo = ''
    #translated = translator.translate(corpo, dest='pt')
    #corpo = translated.text
    try:
        Log.logger.error(f'{titulo}: {corpo}')
        print(f"{cor['vermelho']}Erro:{cor['normal']} {titulo}: {corpo}")
    except Exception as E:
        Log.logger.error(f'{titulo}: {corpo}')
        print(f'{cor['vermelho']}Erro:{cor['normal']} : {E}')
    #input('\n<< tecle enter >>')
...

##############################################################################################
# envia mensagem para cliente em flask via POST
##############################################################################################
def sendMsgClient(title, msg: str) -> dict:
    for cliente in Clientes:
        enviou = False
        response = None

        ip = cliente['ip']
        port = cliente['port']

        urlApi = f'http://{ip}:{port}/notificacao'
        headers = {'Content-Type': 'application/json'}
        body = json.dumps({
            "title": title,
            "message": msg
        })
        #print(f'** body **\n{body}')
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            enviou = True
            consoleInfo(f'CLIENTE {ip}', response.json())
            #if response.status_code != 200:
            #    raise Exception
        except Exception as E:
            #Log.logger.error(f'Erro ao enviar mensagem para o cliente. [{ip}] {E}')
            if not enviou:
                consoleError('AGENTE',f'Erro ao enviar mensagem para estação {ip}')
                consoleError('AGENTE',f'Erro: {E}')
                consoleInfo('AGENTE', Clientes)
                Clientes.remove(cliente)
                consoleInfo('AGENTE', Clientes)
                enviou = True
                
        finally:
            return response
        ...
    ...
...
