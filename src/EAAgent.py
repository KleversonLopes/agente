################################################################################################################
# Author: KCL
# Data: 
# Última alteração:^
# 
# Objetivo: Agente para monitorar e responder eventos disparados pelos dispositivos de controle de acesso
# HIKVISION e CONTROLID
################################################################################################################
import sys, os

from datetime import datetime

from tkinter import messagebox
from flask import Flask, render_template, request, jsonify, Response, send_from_directory
from flask_cors import CORS
import json
from pythonping import ping

# Inicialize o Flask
#app = Flask(__name__, template_folder='templates')
#template_folder = os.path.join(os.path.dirname(__file__),'templates')
template_folder = 'C:\\EAAgent\\templates\\'
#template_folder = 'templates'
app = Flask(__name__, template_folder=template_folder, root_path='\\')

CORS(app)  # Habilitar CORS para todas as rotas da aplicação

# Variável para controlar o estado do Flask
flask_running = True

from apis import ControlId, CtrlIdEvents
from apis import Hikvision, HikEvents

from libs import EAlogging as Log
from libs.notificacao import consoleInfo, consoleError, send, consoleWarn, sendMsgClient
from libs.consts import HIKVISION, CONTROLID, MARCAS, EVENT_GIVE_UP, EVENT_TURN_LEFT, EVENT_TURN_RIGHT, ACESSONAOCONCLUIDO, ACESSOCONCLUIDOBILATERAL, ACESSOCONCLUIDOENTRADA, ACESSOCONCLUIDOSAIDA

from urllib.parse import parse_qs

from data import EasyAccess
import data.parametros as Params

'''
carrega os parametros iniciais para execução da aplicação
'''
#dispositivo = Params.dispositivo
if Params.config is not None:
    devices     = Params.devices
    host        = Params.host
    port        = Params.port
    marca       = ''

SESSION = None
...
####################################################################################

os.system('cls' if os.name == 'nt' else 'clear') or None

# Configuração do logger do Flask
log = Log.logging.getLogger('werkzeug')
log.setLevel(Log.logging.ERROR)  # Define o nível de log para ERROR

# Define um filtro personalizado para ignorar mensagens de log com código de resposta 400
class Ignore400Filter(Log.logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        return "code 400" not in message and "Bad request" not in message
    
# Aplica o filtro personalizado ao logger do Flask
log.addFilter(Ignore400Filter())

############################################################################################################
# para workstations
# rota de conexão, recebe request do cliente para conectar, adiciona o cliente na lista de maquinas ativas
############################################################################################################
@app.route('/cliente/conexao', methods=['POST'])
def cliente_conexao():
    cliente = request.json
    #print(f'/cliente/conexao: {cliente}')
    
    Conectado = False

    for maquina in Params.Clientes:
        if maquina['ip'] == cliente['ip']:
            Conectado = True
            break

    if not Conectado:
        Params.Clientes.append(cliente)
        titulo = 'Agente'
        mensagem = 'Solicitação de conexão concedida.'
        #sendMsgClient(titulo, mensagem)
        Log.logger.info(f'{mensagem} Cliente [{cliente['ip']}]')

    return json.dumps({'status': 'Cliente conectado'}), 200
    #return jsonify({}), 200
...
###############################################################
# Endpoints para receber eventos do dispositivo ControlID
###############################################################
# leitor facial - IDFace
###############################################################
@app.route('/execute_actions.fcgi', methods=['POST'])
def execute_actions():
    evento = request
    print(f'execute_actions - Evento recebido : {evento}\n{evento.host}\n{evento.application()}')
    DICIONARIO = evento.json
    print(f'*** DICIONARIO {DICIONARIO}')
    return jsonify(access_logs=request.get_json()['access_logs']), 200
    #return {"status": "success"}, 200
...
###############################################################
# leitor facial - IDFace
###############################################################
@app.route('/new_biometric_image.fcgi', methods=['POST'])
def new_biometric_image():
    evento = request
    print(f'Evento recebido : {evento}')
    DICIONARIO = evento.json
    print(f'*** CONTROLID - DICIONARIO {DICIONARIO}')
    return jsonify(access_logs=request.get_json()['access_logs']), 200
    #return {"status": "success"}, 200
...
###############################################################
# leitor facial - IDFace - Evento usuário identificado
###############################################################
@app.route('/new_user_identified.fcgi', methods=['POST'])
def new_user_identified():
    RESPOSTA = {}
    STATUSCODE = 0
    evento = request
    DICIONARIO = parse_qs(evento.get_data(as_text=True))
    #print(f'new_user_identified.fcgi - Evento recebido : {evento}')
    try:
        #consoleInfo('new_user_identified',f'{request}')
        DICIONARIO['ip_addr'] = request.remote_addr
        RESPOSTA, STATUSCODE = CtrlIdEvents.TrataEvento(DICIONARIO)
    except Exception as E:
        consoleError('AGENTE', f'Erro ao identificar usuário: {E}')
        consoleError('AGENTE', f'DICIONARIO {DICIONARIO}')
        STATUSCODE = 400
        RESPOSTA = {"erro": "Não foi possível identificar o usuário"}
    finally:
        #print(f'*** new_user_identified:\n{RESPOSTA}, {STATUSCODE}')
        return RESPOSTA, STATUSCODE
...
###############################################################
# leitor facial - IDFace - Evento QR Code
###############################################################
@app.route('/new_qrcode.fcgi', methods=['POST'])
def new_qrcode():
    RESPOSTA = {}
    STATUSCODE = 0
    evento = request
    DICIONARIO = parse_qs(evento.get_data(as_text=True))
    try:
        consoleInfo('DISPOSITIVO',f'new_qrcode: {evento}')
        DICIONARIO['ip_addr'] = request.remote_addr
        RESPOSTA, STATUSCODE = CtrlIdEvents.TrataEvento(DICIONARIO)
    except Exception as E:
        consoleError('AGENTE', f'Erro ao identificar QR Code: {E}')
        consoleError('AGENTE', f'DICIONARIO {DICIONARIO}')
        STATUSCODE = 400
        RESPOSTA = {"erro": "Não foi possível identificar o QR Code"}
    finally:
        #print(f'*** new_user_identified:\n{RESPOSTA}, {STATUSCODE}')
        return RESPOSTA, STATUSCODE
...
###############################################################
# IDUHF - Evento tag veicular identificada
###############################################################
@app.route('/new_uhf_tag.fcgi', methods=['POST'])
def new_uhf_tag():
    RESPOSTA = {}
    STATUSCODE = 0
    evento = request
    print(f'new_uhf_tag.fcgi - Evento recebido : {evento}')
    try:
        DICIONARIO = parse_qs(evento.get_data(as_text=True))
        print(f'new_uhf_tag DICIONARIO: {DICIONARIO}')
        DICIONARIO['ip_addr'] = request.remote_addr
        RESPOSTA, STATUSCODE = CtrlIdEvents.TrataEvento(DICIONARIO)
    except Exception as E:
        consoleError('Erro ao identificar tag', E)
        RESPOSTA = {"erro": "Não foi possível identificar o tag"}
        STATUSCODE = 400
    finally:
        print(f'*** new_uhf_tag:\n{RESPOSTA}, {STATUSCODE}')
        return RESPOSTA, STATUSCODE
...
###################################################################
# leitor facial - IDFace - Solicita imagem de usuário ao servidor
###################################################################
@app.route('/user_get_image.fcgi', methods=['GET'])
def user_get_image():
    RESPOSTA = {}
    STATUSCODE = 0
    evento = request
    try:
        DICIONARIO = parse_qs(evento.get_data(as_text=True))
        RESPOSTA, STATUSCODE = CtrlIdEvents.ImagemUsuario(DICIONARIO)
    except Exception as E:
        consoleError('Erro ao solicitar imagem de usuário', E)
        RESPOSTA = {"erro": "Ao solicitar imagem de usuário"}
        STATUSCODE = 400
    finally:
        #print(f'{RESPOSTA}, {STATUSCODE}')
        return RESPOSTA, STATUSCODE
...
###############################################################
# chaveiro - Evento chaveiro identificado
###############################################################
@app.route('/new_rex_log.fcgi', methods=['POST'])
def new_rex_log():
    DICIONARIO = {}
    consoleInfo('new_rex_log - Evento recebido', request.form)
    evento = request
    try:
        consoleInfo('new_rex_log',f'{request}')
        DICIONARIO = parse_qs(evento.get_data(as_text=True))
        consoleInfo('DICIONARIO', DICIONARIO)
        #print(f'DICIONARIO:\n{DICIONARIO}')
        #Event = CtrlIdEvents.TrataEvento(DICIONARIO, SESSION)
        #if Event == None: return {"erro": "Não foi possível processar o evento"}, 400
    except Exception as E:
        consoleError('Erro ao identificar Chaveiro', E)
        consoleError('DICIONARIO', DICIONARIO)
    finally:
        #return jsonify(access_logs=DICIONARIO['access_logs']), 200
        return {}, 200
...
###############################################################
# Leitor Biométrico - IDFlex
###############################################################
@app.route('/new_biometric_template.fcgi', methods=['POST'])
def new_biometric_template():
    evento = request
    print(f'Evento recebido : {evento}')
    DICIONARIO = evento.json
    print(f'*** CONTROLID - DICIONARIO {DICIONARIO}')
    return jsonify(access_logs=request.get_json()['access_logs']), 200
    #return {"status": "success"}, 200
...
###############################################################
# Leitor cartão/chaveiro de proximidade - IDFlex
###############################################################
@app.route('/new_card.fcgi', methods=['POST'])
def new_card():
    evento = request
    consoleInfo('DISPOSITIVO', f'/new_card.fcgi * Evento recebido * {evento}')
    try:
        DICIONARIO = parse_qs(evento.get_data(as_text=True))
        #print(f'*** CONTROLID - DICIONARIO {DICIONARIO}')
        RESPOSTA, STATUSCODE = CtrlIdEvents.TrataEvento(DICIONARIO)
    except Exception as E:
        consoleError('Erro ao identificar Tag/Cartão', E)
        RESPOSTA = {"erro": "Não foi possível identificar o usuário"}
        STATUSCODE = 400
    finally:
        print(f'RESPOSTA *** {RESPOSTA}')
        return RESPOSTA, STATUSCODE
...
###############################################################
# IDBlock - Catraca
###############################################################
'''
    Este endpoint é exclusivo para a catraca iDBlock e envia eventos de confirmação do giro. Os eventos possíveis são:

    EVENT_TURN_LEFT: Confirmação de giro à esquerda, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
    EVENT_TURN_RIGHT: Confirmação de giro à direita, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
    EVENT_GIVE_UP: Ocorre quando um usuário se identifica na catraca e tem seu acesso autorizado, porém não passa por ela, desistindo assim da realização do acesso/giro.
'''
@app.route('/api/notifications/catra_event', methods=['POST'])
def catra_event():
    try:
        evento = request.json
        #consoleInfo('AGENTE', f'* catra_event * Evento recebido: {evento}')
        CtrlIdEvents.Event_catra(evento)
    except Exception as E:
        consoleError('AGENTE', f'/api/notifications/catra_event Exception = {E}')
    finally:
        return {}, 200
...
##########################################################
# rota acessada pelos dispositivos da control ID
##########################################################
@app.route('/device_is_alive.fcgi', methods=['POST'])
def device_is_alive():
    dip = request.remote_addr # ip do dispositivo que solicitou acesso
    #if dip in ['192.168.0.165', '192.168.0.93']:
    #    consoleInfo('DISPOSITIVO', f'device_is_alive - ip = {dip}')
    #    consoleInfo('DISPOSITIVO', f'request {request}')
    #    consoleInfo('DISPOSITIVO', f'request.json {request.json}')
        
    try:
        ipRegistrado = next((True for device in Params.devices if device['ip'] == dip), False)
    except Exception as E:
        consoleError('DISPOSITIVO',f'device_is_alive.fcgi Exception = {E}')
    finally:
        if not ipRegistrado:
            dusr  = Params.credenciais['usr']
            dpwd  = Params.credenciais['pwd']
            dport = Params.credenciais['port']
            ControlId.RegistraDispositivo(dip)
            ControlId.ConectaDispositivo(dip, dusr, dpwd)
        ...
        return {}, 200
...
###############################################################
# Rota para receber eventos do dispositivo Hikvision
###############################################################
@app.route('/hikivision/event', methods=['POST'])
def hikvision_receive_events():
    STATUS = 200
    RESPOSTA = {}

    # ip do dispositivo que solicitou acesso
    dip = request.remote_addr

    try:
        ipRegistrado = next((True for device in Params.devices if device['ip'] == dip), False)
    except Exception as E:
        consoleError('@ROTA',f'/hikivision/event Exception = {E}')

    if not ipRegistrado:
        dusr  = Params.credenciais['usr']
        dpwd  = Params.credenciais['pwd']
        dport = Params.credenciais['port']
        Hikvision.RegistraDispositivo(dip)
        Hikvision.ConectaDispositivo(dip, dusr, dpwd)
    ...

    #evento = request.json  # Assume que o evento é enviado como JSON pelo dispositivo Hikvision
    evento = request
    #print(f'evento {evento.base_url}')

    # Aqui você pode adicionar lógica para lidar com o evento recebido, como salvar em um banco de dados ou enviar notificações
    dicionario = evento.values.to_dict()
    # Convertendo o valor do dicionário para JSON
    json_str = list(dicionario.values())[0]
    # Removendo espaços em branco em excesso e convertendo para objeto Python
    DICIONARIO = json.loads(json_str.strip())
    #print(f'*** HIKVISION - DICIONARIO {DICIONARIO}')

    #print(f'DICIONARIO : {DICIONARIO}\n')
    #print(f'devices : {devices}\n')
    AccessControllerEvent = HikEvents.getAccessControllerEvent(DICIONARIO)
    AccessControllerEvent['ip'] = DICIONARIO['ipAddress']
    AccessControllerEvent['usr'] = Params.credenciais['usr'] #next((device['usr'] for device in devices if device['ip'] == DICIONARIO['ipAddress']), None)
    AccessControllerEvent['pwd'] = Params.credenciais['pwd'] #next((device['pwd'] for device in devices if device['ip'] == DICIONARIO['ipAddress']), None)
    AccessControllerEvent['door'] = next((device['door'] for device in devices if device['ip'] == DICIONARIO['ipAddress']), None)
    #print(f'AccessControllerEvent : {AccessControllerEvent}\n')

    if not AccessControllerEvent is None:
        RESPOSTA, STATUS = HikEvents.TrataEvento(AccessControllerEvent)
    
    #print('***', RESPOSTA, STATUS)
    return RESPOSTA, STATUS
...
###########################################################################################################
# atualizar os devices com novos dados do banco de dados como: pessoa, cartão, biometria, veiculo, etc
# rota acessada pelo App Easy Access em Delphi 7
###########################################################################################################
@app.route('/easyaccess/updates', methods=('POST','PATCH'))
def EasyAccessUpdates():
    data = request.get_data(as_text=True)
    # essa rotina deverá atualizar todos os dispositivos independente da marca
    # recebe um json do easyaccess com os dados (pessoa, cartão, veiculo, biometria) e atualiza os dispositivos
    # ou seja, aqui vamos buscar todos os dispositivos cadastrados no EAAgent.json e atualizá-los
    for device in Params.devices:
        if device['enabled'] == True:
            ip = device['ip']
            session = device['session']
            #print(f'*** Device *** {device}')
            if device['marca'] == HIKVISION:
                # atualiza dispositivos hikvision
                if session != '': # para o hikvision é para testar se o dispositivo está conectado, valor = 999, veja no Main() abaixo
                    usr = Params.credenciais['usr'] # device['usr']
                    pwd = Params.credenciais['pwd'] # device['pwd']
                    Hikvision.UpdateDevice(ip, usr, pwd, data)
            elif device['marca'] == CONTROLID:
                # atualiza dispositivos controlid
                if session > '':
                    # se session está preenchido testar validade do token e reconectar se necessário
                    session_is_valid = ControlId.SessionIsValid(ip, session)
                    if session_is_valid == None:
                        consoleError('AGENTE', f'Não foi possível validar sessão {ip}: {session}')
                    else:
                        status = 200
                        if session_is_valid == False:
                            msg, status = reconecte()

                        if status == 200:
                            ControlId.UpdateDevice(ip, session, data)

    return {'status':'sucess'}, 200
...
###################################################################################
# rota de home para a aplicação, carrega a pagina de painel de controle do agente
###################################################################################
@app.route('/')
def home():
    #index = template_folder +'index.html'
    #consoleInfo('', index)
    #return render_template(index), 200
    return send_from_directory(template_folder, 'index.html'), 200
...
############################################################
# rota para apresentação dos logs do agente em um browser
############################################################
FileLog = f'./EAAgent.log'

@app.route('/log', methods=['GET'])
def get_Log():
    if not os.path.exists(FileLog):
        return jsonify({'erro': 'Arquivo não encontrado'}), 404
        
    try:
        with open(FileLog, "r") as fileLog:
            content = fileLog.read()

        return Response(content, mimetype='text/plain')
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500    
...
################################################################
# rota para reconectar os dispositivos a aplicação servidora
################################################################
@app.route('/reconecte', methods=['POST'])
def reconecte():
    try:
        consoleWarn('AGENTE','Reconectando dispositivos...')
        consoleInfo('AGENTE', f'request {request}')
        ConectaDispositivos()
        consoleInfo('AGENTE','Dispositivos reconectados com sucesso')
        return jsonify({"message": "Dispositivos reconectados com sucesso"}), 200 
    except Exception as e:
        consoleError('AGENTE', str(e))
        return jsonify({"error": str(e)}), 500
...
############################################################
# rota para ler o arquivo de configurações em json
############################################################
@app.route('/config', methods=['GET'])
def get_config():
    # Autenticação simples (opcional e altamente recomendada)
    #print('request : ', request.headers)
    if request.headers.get('Authorization') == 'Agent@1313':
    #if True:
        data = {
            "agent":{}, 
            "database": {}, 
            "credenciais":{},
            "devices": []
        }
        try:
            with open('EAAgent.json', 'r') as config_file:
                config_data = json.load(config_file)
                data['agent']       = config_data['agent']
                data['database']    = config_data['database']
                data['credenciais'] = config_data['credenciais']
                data['devices']     = config_data['devices']
                #consoleInfo('data', data)
            return jsonify({"data": data}), 200
        except Exception as e:
            return jsonify({"message": str(e)}), 500
    else:
        return jsonify({"error": "Operação não autorizada"}), 401
...
############################################################
# rota para gravar no arquivo as configurações em json
############################################################
@app.route('/config', methods=['POST'])
def save_config():
    new_config = request.json
    new_config['devices'] = Params.devices
    #consoleInfo('new_config', new_config)
    try:
        with open('EAAgent.json', 'w') as config_file:
            json.dump(new_config, config_file, indent=4)
        Params.config = Params.GetParams()
        return jsonify({"message": "Configurações salvas com sucesso"}), 200
    except Exception as e:
        return jsonify({"message": str(e)}), 500
...
############################################################
# rota para adicionar dispositivo
############################################################
@app.route('/adicionar_dispositivo', methods=['POST'])
def adicionar_dispositivo():
    dispositivo = request.json
    #consoleInfo('dispositivo', dispositivo)
    
    dmarca = dispositivo['marca']
    dip    = dispositivo['ip']
    ddoor  = dispositivo['door']

    dusr   = Params.credenciais['usr']
    dpwd   = Params.credenciais['pwd']
    #dport  = Params.credenciais['port']

    if dmarca == HIKVISION:
        Hikvision.RegistraDispositivo(dip, ddoor)
        Hikvision.ConectaDispositivo(dip, dusr, dpwd)

    if dmarca == CONTROLID:
        ControlId.RegistraDispositivo(dip, ddoor)
        ControlId.ConectaDispositivo(dip, dusr, dpwd)

    return {"status":"ok"}, 200
...
#############################################################
# rota para testar dispositivos ativos (on-line)
#############################################################
@app.route('/dispositivos', methods=['GET'])
def Dispositivos():
    '''
        retorna lista de dispositivos de Params.devices para o chamador
        para que o EA teste se o ip dos dispositivos estão ativos através de ping
    '''
    lista = Params.devices # para não ocupar o tempo do agente esta rota passa a lista de devices para o EA para ele testar se estão ativos
    return lista, 200
...
#############################################################
# testa conexão das máquina pelo IP 
#############################################################
def TestaConexaoDispositivo(ip: str) -> bool:
    return True
    #consoleWarn('Testando', f'{ip}')
    #response = ping(ip, verbose=False, count=4)
    #if response.success() is False:
    #    consoleError('Conexão', f'Não estabelecida com {ip}.\n')
    #else:
    #    consoleInfo('Conexão', f'Conectado com dispositivo [{ip}]')
    #
    #return response.success()
...
##################################################
# testa conexão com os dispositivos
##################################################
def ConectaDispositivos():
    global SESSION
    global devices
    STATUS = False
    I = 0
    for device in devices:
        if device['enabled'] == True:
            if TestaConexaoDispositivo(device['ip']):
                #ip  = f"{device['ip']}:{device['port']}"
                ip  = device['ip']
                usr = Params.credenciais['usr'] # device['usr']
                pwd = Params.credenciais['pwd'] # device['pwd']
                marca = device['marca']
                if marca == HIKVISION: 
                    STATUS = Hikvision.ConectaDispositivo(ip, usr, pwd)
                    if STATUS:
                        Params.devices[I]['session'] = '999' # informação temporaria inerente a cada sessão
                if marca == CONTROLID: 
                    STATUS, SESSION, DEVICEID = ControlId.ConectaDispositivo(ip, usr, pwd)
                    if STATUS:
                        Params.devices[I]['session'] = SESSION # informação temporaria inerente a cada sessão
                        Params.devices[I]['device_id'] = DEVICEID # informação temporaria inerente ao dispositivo 
                        #consoleInfo(f'*** device {I} ***\n', Params.devices[I])
            else:
                Params.devices[I]['device_id'] = '000000' # informação temporaria inerente ao dispositivo não conectado
            ...
        ...
        I = I + 1
    ...
    return STATUS
...
#######################################
# rotina principal do agente
#######################################
def Main():
    #consoleInfo('os.path.dirname',os.path.dirname(__file__))
    #consoleInfo('template_folder', template_folder)
    #consoleInfo('os.path.join',os.path.join(os.path.dirname(__file__),'templates'))
    #templates_folder = os.path.join(os.path.dirname(__file__), '/templates')
    #consoleInfo('templates_folder', templates_folder)

    consoleInfo("Agente em execução.", "Aguardando eventos.")
    #send("Agente em execução!\nAguardando eventos.")
    sendMsgClient('Agente em execução!','Aguardando eventos.')
    
    STATUSOK = ConectaDispositivos()
    
    #if not STATUSOK:
    #    consoleError('Conexão:','Nenhum dispositvo conectado na inicialização.')
    #...

    #EasyAccess.AtualizaTabelas() # - a atualização da estrutura do BD será feita pelo EasyAccess

    app.run(host=host, port=port, debug=True)  # Inicia o servidor Flask para aguardar os eventos dos dispositivos de controle de acesso
...
##############################################
# inicia agente
##############################################
if __name__ == '__main__':
    if Params.config is not None:
        Main()
    else:
        consoleError('Conexão','Problemas detectados ao iniciar Easy Access Agent.')
        messagebox.showerror('ERRO GRAVE', 'Problemas detectados ao iniciar Easy Access Agent.')
...
