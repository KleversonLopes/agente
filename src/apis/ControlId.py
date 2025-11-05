#
# Fica escutando a porta do ISAPI para opoerar sob os eventos do equipamento de controle de acesso
# e dispara um sinal quando ocorrer algum desses eventos. Ou seja, ele é capaz de responder
# Ações de novo cadastro, atualização de dados, exclusão de registro - CRUD; 
# cancelamento de registro, liberação de acesso, saída de pessoa controle de acesso
#
# 14/12/2023 - KCL
#

import json
import requests
from  libs.notificacao import consoleInfo, consoleError, consoleWarn, send, sendMsgClient
import xmltodict
from libs import EAlogging as Log

from libs.consts import DESTROY, CREATE, MODIFY, CONTROLID
from data import parametros as Params
from data import EasyAccess
from base64 import  b64encode, b64decode

def MostraMensagens(MSG:str, tipo = 'I' ) -> None :
    #send(MSG)
    if tipo == "I":
        consoleInfo('', MSG)
        #Log.logging.info(MSG)
    else:
        consoleError('', MSG)
        #Log.logging.error(MSG)
...

BASE16 = 65536 # 2^16
BASE32 = 4294967296 # 2^32
'''
# função para transformar hexadecimal em wiegand para uso em dispositivo ControlID
'''
def HexToWG26(HEXADECIMAL: str):
    # Converte o valor hexadecimal para um número decimal
    DECIMAL = int(HEXADECIMAL, 16)
    AREA = int(DECIMAL / BASE16)
    CODIGO = (DECIMAL % BASE16)
    WG = (AREA + (CODIGO / 100000))
    #print(f'WG = {WG}')
    return WG
...

'''
Tabela de Erros do diospositivo
'''
DEVICEERROR = {
    8: 'Baixa nitidez da foto', # Low sharpness
}

'''
# calcula o card_value de uma tag com código hexadecimal
'''
def HexToCardValue(HEXADECIMAL: str):
    try:
        DECIMAL = int(HEXADECIMAL, 16)
        AREA = int(DECIMAL / BASE16)
        CODIGO = (DECIMAL % BASE16)
        CARDVALUE = (AREA * BASE32) + CODIGO
    except Exception as E:
        consoleError('Calculo CARDVALUE', f'{E}')
        CARDVALUE = 0
    finally:
        #print(AREA, BASE32, CODIGO)
        #print(f'CARDVALUE = {CARDVALUE}')
        return CARDVALUE
...
##############################################################################
# registra o ip do dispositivo na lista de dispositivos de acesso do sistema 
# que é recebido por @app.route('/device_is_alive.fcgi', methods=['POST'])
##############################################################################
def RegistraDispositivo(ip: str, door: int = 1):
    try:
        dispositivo = {
            "marca": CONTROLID,
            "enabled": True,
            "ip": f"{ip}",
            "door": door,
            "antena": False,
            "posicao": "E",
            "acesso": "catra",
            "giro": "",
            "session": "",
            "device_id": ""
        }
        Params.config['devices'].append(dispositivo)
        Params.UpdateParams(Params.config)
    except Exception as E:
        print(f'Exception {E}')
...

def ConectaDispositivo(ip, usr, pwd) -> bool | str:
    AUTHENTICATED, SESSION =  getAutentication(ip, usr, pwd)
    DEVICEID = None
    #Log.logging.info(f"Autenticação: {js['DeviceInfo']['model']} - {js['DeviceInfo']['serialNumber']}")
    if AUTHENTICATED:
        ## armazena as capacidades do dispositivo para consultas de suporte
        ACCESSCONTROL_CAPABILITIES =  getAccessControlCapabilities(ip, SESSION)
        #consoleInfo('', ACCESSCONTROL_CAPABILITIES)
        #print('*** ACCESSCONTROL_CAPABILITIES ***\n', ACCESSCONTROL_CAPABILITIES)
        consoleInfo('Serial', ACCESSCONTROL_CAPABILITIES['serial'])
        #Log.logging.info(f"Serial = {ACCESSCONTROL_CAPABILITIES['serial']}")

        try:
            DEVICEID = ACCESSCONTROL_CAPABILITIES['device_id']
        except:
            DEVICEID = ['***']

        consoleInfo('Device ID', DEVICEID)
        #Log.logging.info(f"Device ID = {DEVICEID}")

        #consoleInfo('IP', ACCESSCONTROL_CAPABILITIES['network']['ip'])
        #Log.logging.info(f"IP = {ACCESSCONTROL_CAPABILITIES['network']['ip']}")
        
        OnlineOk = ACCESSCONTROL_CAPABILITIES['online']

        if (not OnlineOk):
            OnlineOk = ConfiguraDeviceOnLine(ip, SESSION)
            if OnlineOk:
                ActiveMonitor(ip, SESSION)
        ...

        consoleInfo('Online', OnlineOk)
    else:
        id, terminal = EasyAccess.LerTerminalAcesso(ip)
        consoleError('ControlID', f'Não autenticou dispositivo [{terminal} - {ip}]')
    ...
    return AUTHENTICATED, SESSION, DEVICEID
...

def ConfiguraDeviceOnLine(ip, SESSION: str):
    deviceIds = CreateDevices(ip, SESSION, Params.agentName, f'{Params.agentIp}:{Params.port}')
    onLine = False
    if (deviceIds > []):
        #Params.deviceIds += f"{ID},"
        # atualiza as informações de configuração com  os dados retornados pela API
        #mParams.SetAgentID(ip, deviceIds)
        if SetServerDevice(ip, SESSION, deviceIds):
            onLine = ActiveOnLineMode(ip, SESSION)
    
    return onLine
...
#########################################################################################
# ativa o modo on-line do dispositivo da controlId
#########################################################################################
def ActiveOnLineMode(ip, session: str) -> bool:
    urlApi = f'http://{ip}/set_configuration.fcgi?session={session}'
    header = {"contentType": 'application/json',}
    body = {
        "general": {
            "online": "1",
                "local_identification": "1"  
        },
        "online_client": {
            "extract_template": "0",
            "max_request_attempts": "3"
        }
    }

    try:
        response = requests.post(url=urlApi, headers=header, json=body)
        if response.status_code == 200:
            consoleInfo("ActiveOnLineMode", True)
        else:
            consoleWarn(response.status_code, response.text)
    except Exception as error:
        consoleError("Erro ao ativar Server Device", f'{error} - {response.status_code}')
    finally:
        return (response.status_code == 200)
...
#########################################################################################
# ativa o monitor de eventos dos dispositivos da ControlID
#########################################################################################
def ActiveMonitor(ip, session: str) -> bool:
    urlApi = f'http://{ip}/set_configuration.fcgi?session={session}'
    header = {"contentType": 'application/json',}
    body = {
        "monitor": {
            "request_timeout": "5000",
            "hostname": f"{Params.agentIp}",
            "port": f"{Params.port}"
            #"path": "api/notifications"  # Path padrão
        }
    }

    try:
        response = requests.post(url=urlApi, headers=header, json=body)
        if response.status_code == 200:
            consoleInfo("Monitor", True)
        else:
            consoleWarn(response.status_code, response.text)
    except Exception as error:
        consoleError("Erro ao ativar Monitor", f'{error} - {response.status_code}')
    finally:
        return (response.status_code == 200)
...
#######################################################################################################
# autenticação / ativação do equipamento da controlId pela API
#######################################################################################################
def getAutentication(ip, usr, pwd) -> bool | str: 
    AUTHENTICATED = False
    SESSION = None

    urlApi = f'http://{ip}/login.fcgi'
    header = {"contentType": 'application/json',}
    body = {
        "login": usr,
        "password": pwd,
    }
    try:
        id, terminal = EasyAccess.LerTerminalAcesso(ip)
        consoleInfo('ControlID',f'*** Autenticando [{terminal}] - {ip}')
        response = requests.post(urlApi, headers=header, json=body, timeout=3)
        SESSION = response.json().get("session")
        consoleInfo('Token ', f"{SESSION}")
        AUTHENTICATED = True
    except Exception as E:
        MSG = f'Erro ao autenticar. {response.status_code} - Erro:{str(E)}'
        #send(MSG)
        consoleError('AGENTE', MSG)
    finally:
        #return response.text if response else None
        return AUTHENTICATED, SESSION
...
#######################################################################################################
# obter informações do dispositivo
#######################################################################################################
def  getAccessControlCapabilities(ip, session: str) -> dict | bool:
    msgErr = 'Erro ao pegar informações do Access Control.\n'
    urlApi = f'http://{ip}//system_information.fcgi?session={session}'
    try:
        response = requests.post(urlApi)
        #consoleInfo('*** getAccessControlCapabilities ***\n', response.text)
    except Exception as E:
        #send(f'{msgErr} {response.status_code}\nErro:{str(E)}')
        consoleError(msgErr, f'{response.status_code}\nErro:{str(E)}')
    finally:
        #return response.text if response else None
        return response.json() if response else False
...
#######################################################################################################
# Parâmetros de configuração do Push.
#######################################################################################################
def setPush(ip, session: str) -> bool:
    pushOk = False
    urlApi = f'http://{ip}/set_configuration.fcgi?session={session}'
    # Define o corpo da solicitação
    body = {
        "push_server": {
            "push_request_timeout": "4000",
            "push_request_period": "60",
            "push_remote_address": f"http://{ip}:5000/controlid/event"
        }
    }

    try:
        # Faz a solicitação POST
        response = requests.post(url=urlApi, json=body)
        consoleInfo(f"O endereço IP do servidor é {ip}")

        # Verifica a resposta
        if response.status_code == 200:
            consoleInfo(f"O endereço IP do servidor é {ip}")
            consoleInfo(f"Configuração de push definida com sucesso: {response.json()}")
            pushOk = True
        else:
            consoleInfo(f"Erro ao definir a configuração de push: {response.text}")
    except Exception as error:
        consoleError(f"Erro ao executar a configuração de push: {error}")
    finally:
        return pushOk
...
#######################################################################################################
# habilita a maquina com a aplicação servidora para receber eventos do dispositivo controlId
#######################################################################################################
def CreateDevices(ip, session, name, host: str) -> tuple:
    #server = f'http://{host}/controlid/event'
    server = f'http://{host}'
    urlApi = f'http://{ip}/create_objects.fcgi?session={session}'
    header = {"contentType": 'application/json',}
    body = {
        "object": "devices",
        "values": [
            {
                "name": name,
                "ip": server,
                "public_key": ""
            }
        ]
    }
    #print(f'*** body ***\n{body}')

    ids: tuple = []

    try:
        # Faz a solicitação POST
        response = requests.post(url=urlApi, headers=header, json=body)

        # Verifica a resposta
        if response.status_code == 200:
            ids = response.json().get('ids')
            consoleInfo(f"Server ID criado com sucesso {response.text} || {ids}")
        else:
            consoleInfo(f"Erro ao criar device: {response.text}")
    except Exception as error:
        consoleError(f"Erro ao criar device: {error}: {response.text} = {response.status_code}")
    finally:
        return ids
...
#######################################################################################################
# configura o servidor de dispositivo da controlId, no caso o nosso agente
#######################################################################################################
def SetServerDevice(ip, session: str, ids: tuple) -> bool:
    urlApi = f'http://{ip}/set_configuration.fcgi?session={session}'
    header = {"contentType": 'application/json',}
    body = {
        "online_client": {
            "server_id": f"{ids[0]}"
        }
    }

    #print(f'*** body ***\n{body}')

    try:
        response = requests.post(url=urlApi, headers=header, json=body)
        consoleInfo("SetServerDevice", response.text)
    except Exception as error:
        consoleError("Erro ao configurar Server Device:", f"{error} - {response.status_code}")
    finally:
        return (response.status_code == 200)
...
#######################################################################################################
# validação do token para funcionamento de dispositivo
#######################################################################################################
def SessionIsValid(ip, session: str) -> bool:
    urlApi = f'http://{ip}/session_is_valid.fcgi?session={session}'
    header = {"contentType": 'application/json',}

    try:
        response = requests.post(url=urlApi, headers=header)
        session_is_valid = response.json().get("session_is_valid")
    except Exception as error:
        consoleError("DISPOSITIVO", f"Erro ao validar token: {session}")
        consoleError("AGENTE", f"{error} - status code: {response.status_code}")
        session_is_valid = None
    finally:
        return session_is_valid
...
##############################################################################################################################################
#########################################################################################
# Autorização remota de usuario
#########################################################################################
def RemoteUserAuthorization(ip, session: str, auth: dict): 
    urlApi = f'http://{ip}/remote_user_authorization.fcgi?session={session}'
    headers = {
        'contentType': 'application/json'  # Especificando que o corpo da requisição é JSON
    }
    # Dados a serem enviados no corpo da solicitação
    body = auth
    
    #print(f'*** {urlApi}\n{headers}\n{body}')

    try:
        requests.post(urlApi, headers=headers, data=body)
    except Exception as E:
        MSG = f'Erro ao abrir a porta {E}' 
        MostraMensagens(MSG, 'E')
...
#########################################################################################
# abrir porta remotamente
#########################################################################################
def AbrirPorta(ip, session, door: str): 
    urlApi = f'http://{ip}/execute_actions.fcgi?session={session}'
    headers = {
        'contentType': 'application/json'  # Especificando que o corpo da requisição é JSON
    }
    # Dados a serem enviados no corpo da solicitação
    body = {
        "actions": [
            {
                "action": "door",
                "parameters": f"door=1"
            }
        ]
    }
    
    #print(f'*** {urlApi}\n{headers}\n{body}')
    response = None

    try:
        response = requests.post(urlApi, headers=headers, data=body)
        if response.status_code == 200:
            MSG = f'Porta aberta com Sucesso! {door}'
            MostraMensagens(MSG)
        else:
            MSG = f'A solicitação falhou. Código de status: {response.status_code}'
            MostraMensagens(MSG)
            raise Exception
    except Exception as E:
        MSG = f'Erro ao abrir a porta {door}. {response.status_code} Erro:{str(E)}' 
        MostraMensagens(MSG, 'E')
    finally:
        #return response.text if response else None
        #print(f'response = {response}')
        return True if response else False
...
#########################################################################################
# fechar porta remotamente
#########################################################################################
def FecharPorta(ip, session, door: str): 
    urlApi = f'http://{ip}/execute_actions.fcgi?session={session}'
    headers = {
        'contentType': 'application/json'  # Especificando que o corpo da requisição é JSON
    }
    # Dados a serem enviados no corpo da solicitação
    body = {
        "actions": [
            {
                "action": "door",
                "parameters": f"door=1,timeout=-1"
            }
        ]
    }
    
    response = None

    try:
        response = requests.post(urlApi, headers=headers, data=body)
        if response.status_code == 200:
            MSG = f'Porta fechada com Sucesso! {door}'
            MostraMensagens(MSG)
        else:
            MSG = f'A solicitação falhou. Código de status: {response.status_code}'
            MostraMensagens(MSG)
            raise Exception

    except Exception as E:
        MSG = f'Erro ao fechar a porta {door}. {response.status_code} Erro:{str(E)}' 
        MostraMensagens(MSG, 'E')
    finally:
        #return response.text if response else None
        return True if response.text else False
...

def ShowMessage(ip, session: str):
    urlApi = f'http://{ip}/message_to_screen.fcgi?session={session}'
    headers = {
        'contentType': 'application/json'  # Especificando que o corpo da requisição é JSON
    }
    # Dados a serem enviados no corpo da solicitação
    body = { 
        "message":"*** Acesso Negado ***!", 
        "timeout": 3000 
    }
    requests.post(urlApi, headers=headers, data=body)
...
#########################################################################################
# retorna se dispositivo aceita identificação por face
#########################################################################################
def faceIdentificationEnabled(ip, session: str) -> bool:
    urlApi = f'http://{ip}/get_configuration.fcgi?session={session}'
    header = {"Content-type": 'application/json'}
    body = json.dumps({
        "general": [
            "face_identification_enabled"
        ]
    })
    #print(f'*** body ***\n{body}')
    try:
        response = requests.post(urlApi, headers=header, data=body)
        if response.status_code == 200:
            result = (response['general']['face_identification_enabled'] == 1)
        else:
            result = False
    except Exception as E:
        result = False
    finally:
        #print(f'response {response.text}')
        return result
...
##############################################################
# retorna se dispositivo aceita identificação por cartão
##############################################################
def cardIdentificationEnabled(ip, session: str) -> bool:
    urlApi = f'http://{ip}/get_configuration.fcgi?session={session}'
    header = {"Content-type": 'application/json'}
    body = json.dumps({
        "general": [
            "card_identification_enabled"
        ]
    })
    #print(f'*** body ***\n{body}')
    try:
        response = requests.post(urlApi, headers=header, data=body)
        if response.status_code == 200:
            result = (response['general']['card_identification_enabled'] == 1)
        else:
            result = False
    except Exception as E:
        result = False
    finally:
        #print(f'response {response.text}')
        return result
...
################################################################################################################
# Atualizará os dispositivos da controlId lendo o json com os dados do EA e escrevendo no banco do dispositivo
################################################################################################################
def UpdateDevice(ip, session: str, xmlData):
    #####################################################################
    # manipular usuários no dispositivo, recebendo dados do Easy Access
    #####################################################################
    def CreateUser(device: str, valuesUser: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        header = {"Content-type": 'application/json'}
        body = json.dumps({
            "object": "users",
            "values": [valuesUser]
        })
        #print(f'*** body ***\n{body}')
        try:
            response = requests.post(urlApi, headers=header, data=body)
            if response.status_code == 200:
                MSG = f'Usuário criado com Sucesso! {valuesUser['id']}-{valuesUser['name']} - [{device}]'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de usuário falhou. - {device} | {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar usuário. {device} {E}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyUser(device: str, valuesUser: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'users',
            'values': valuesUser,
            'where': {
                'users': {'id': valuesUser['id']}
            }
        })
        #print(f'*** body ***\n{(body)}')
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Usuário atualizado com Sucesso! - {valuesUser['id']} - {valuesUser['name']} - {device}'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização de usuário falhou - {device}.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar usuário - {device}. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyUser(device: str, valuesUser: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'users',
            'where': {
                'users': {'id': valuesUser['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Usuário excluido com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão de usuário falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir usuário. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    # manipular reconhecimento facial
    #####################################################################
    def CreateImage(device: str, valuesImage: dict):
        urlApi = f'http://{device}/user_set_image.fcgi?user_id={valuesImage['id']}&timestamp={valuesImage['date']}&match={0}&session={session}'
        headers = {'Content-type': 'application/octet-stream'}
        image_data = b64decode(valuesImage['image'])
        try:
            response = requests.post(urlApi, headers=headers, data=image_data)
            if response.status_code == 200:
                if response.json()['success']:
                    MSG = f'Reconhecimento facial criado com Sucesso! {valuesImage['id']} - {device}'
                    MostraMensagens(MSG)
                else:
                    error = response.json()['errors'][0]
                    texto = 'Erro ao criar Reconhecimento facial:'
                    errorcode = error['code']
                    consoleError('DISPOSITIVO', f'{texto} {errorcode} - {error['message']}')
                    if errorcode in [8]:
                        sendMsgClient('DISPOSITIVO', f'{texto} {errorcode} - {DEVICEERROR[errorcode]}')
                    else:
                        sendMsgClient('DISPOSITIVO', f'{texto} - {error['code']} - {error['message']}')
                ...    
            else:
                MSG = f'A criação de Reconhecimento facial falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar Reconhecimento facial. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            #print(f'response = {response.json()}')
            return True if response else False
    ...
    def ModifyImage(device: str, valuesImage: dict):
        urlApi = f'http://{device}/user_set_image.fcgi?user_id={valuesImage['id']}&timestamp={valuesImage['date']}&match={0}&session={session}'
        headers = {'Content-type': 'application/octet-stream'}
        image_data = b64decode(valuesImage['image'])
        try:
            response = requests.post(urlApi, headers=headers, data=image_data)
            if response.status_code == 200:
                if response.json()['success']:
                    MSG = f'Reconhecimento Facial atualizado com Sucesso! {valuesImage['id']} - {device}'
                    MostraMensagens(MSG)
                else:
                    error = response.json()['errors'][0]
                    texto = 'Erro ao atualizar Reconhecimento facial:'
                    consoleError('DISPOSITIVO', f'{texto} {error['code']} - {error['message']}')
                    errorcode = error['code']
                    if errorcode in [8]:
                        sendMsgClient('DISPOSITIVO', f'{texto} {errorcode} - {DEVICEERROR[errorcode]}')
                    else:
                        sendMsgClient('DISPOSITIVO', f'{texto} - {error['code']} - {error['message']}')
                ...    
            else:
                MSG = f'A atualização do Reconhecimento Facial falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG, 'E')
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar Reconhecimento Facial. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            #print(f'response = {response.json()}')
            return True if response else False
    ...
    def DestroyImage(device: str, valuesImage: dict):
        urlApi = f'http://{device}/user_destroy_image.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'user_id': valuesImage['id']
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Reconhecimento Facial excluído com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do Reconhecimento Facial falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Reconhecimento Facial. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    # manipular veiculos na antena IDUHF - object users
    #####################################################################
    def CreateVeic(device: str, valuesVeic: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        header = {"Content-type": 'application/json'}
        body = json.dumps({
            "object": "users",
            "values": [valuesVeic]
        })
        #print(f'*** body ***\n{body}')
        try:
            response = requests.post(urlApi, headers=header, data=body)
            if response.status_code == 200:
                MSG = f'Veículo criado com Sucesso! - {valuesVeic['id']} - {valuesVeic['name']} - {device}'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de veículo falhou. - {device} | {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar veículo. {device} {E}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyVeic(device: str, valuesVeic: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'users',
            'values': valuesVeic,
            'where': {
                'users': {'id': valuesVeic['id']}
            }
        })
        #print(f'*** body ***\n{(body)}')
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Veículo atualizado com Sucesso! - {valuesVeic['id']} - {valuesVeic['name']} - {device}'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização de Veículo falhou - {device}.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar Veículo - {device}. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyVeic(device: str, valuesVeic: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'users',
            'where': {
                'users': {'id': valuesVeic['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Veículo excluido com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão de veículo falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir veículo. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    # manipular dados de biometria digital
    #####################################################################
    def CreateTemplate(device: str, valuesTemplate: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'templates',
            'values': [ valuesTemplate ]
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Template criado com Sucesso!'
                MostraMensagens(MSG)
                print(f'response {response.text}')
            else:
                MSG = f'A criação de template falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                with open('ErroTemplate.json', "w") as arquivo:
                    json.dump(body, arquivo, indent=4)
                    arquivo.close()
                ...
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar template. {response.status_code} Erro:{str(E)}: {response.text}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyTemplate(device: str, valuesTemplate: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        values = {
            'template': valuesTemplate['template'], # String em base 64 representando um template biométrico.
        }
        body = json.dumps({
            'object': 'templates',
            'values': values,
            'where': {
                'templates': {
                    'id': valuesTemplate['id']
                }
            }
        })
        print(f'ModifyTemplate {body}')
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Template atualizado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização de template falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar template. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyTemplate(device: str, valuesTemplate: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'templates',
            'where': {
                'templates': {'id': valuesTemplate['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Biometria excluída com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do Biometria falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Biometria. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    # manipular cartão pessoal
    #####################################################################
    def CreateCardUser(device: str, valuesCardUser: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'cards',
            'values': [ valuesCardUser ]
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Cartão pessoal criado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de cartão pessoal falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar cartão pessoal. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyCardUser(device: str, valuesCardUser: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'cards',
            'values': [ valuesCardUser ],
            'where': {
                'cards': {'id': valuesCardUser['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'cartão pessoal atualizado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização do cartão pessoal falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar cartão pessoal. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyCardUser(device: str, valuesCardUser: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = {
            'object': 'cards',
            'where': {
                'users': {'id': valuesCardUser['id']}
            }
        }
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Cartão Pessoal excluído com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do Cartão Pessoal falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Cartão Pessoal. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    def CreateCard(device: str, valuesCard: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'cards',
            'values': [ valuesCard ]
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Cartão/Tag criado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de cartão/Tag falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao criar cartão/tag. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyCard(device: str, valuesCard: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'cards',
            'values': [ valuesCard ],
            'where': {
                'cards': {'id': valuesCard['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'cartão atualizado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização do cartão falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar cartão. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyCard(device: str, valuesCard: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'cards',
            'where': {
                'cards': {
                    'id': valuesCard['id'],
                    'user_id': valuesCard['user_id']}
            }
        })
        #consoleWarn('DestroyCard', body)
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Cartão/Tag excluído com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do Cartão/Tag falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Cartão/Tag. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    def CreateGroup(device: str, valuesGroup: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'groups',
            'values': [ valuesGroup ]
        })
        #consoleInfo('CreateGroup', body)
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Departamento criado com Sucesso!'
                consoleInfo('DISPOSITIVO', MSG)
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de departamento falhou.  {response.status_code}: {response.text}'
                consoleError('DISPOSITIVO', MSG)
                MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao criar departamento. {response.status_code} Erro:{str(E)}' 
            consoleError('DISPOSITIVO', MSG)
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyGroup(device: str, valuesGroup: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'groups',
            'values': valuesGroup,
            'where': {
                'groups': {'id': valuesGroup['id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Departamento atualizado com Sucesso!'
                consoleInfo('DISPOSITIVO', MSG)
            else:
                MSG = f'Atualização do Departamento falhou.  {response.status_code}: {response.text} | Body: {body}'
                consoleError('DISPOSITIVO', MSG)
                #raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar Departamento. {response.status_code} Erro:{str(E)} Body: {body}' 
            consoleError('DISPOSITIVO', MSG)
        finally:
            return True if response else False
    ...
    def DestroyGroup(device: str, valuesGroup: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = {
            'object': 'groups',
            'where': {
                'groups': {'id': valuesGroup['id']}
            }
        }
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Departamento excluído com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do Departamento falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Departamento. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    #####################################################################
    def CreateUserGroup(device: str, valuesUserGroup: dict):
        urlApi = f'http://{device}/create_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'user_groups',
            'values': [ valuesUserGroup ]
        })
        #consoleWarn('CreateUserGroup', body)
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Usuário vinculado ao grupo com Sucesso! {device}'
                consoleInfo('DISPOSITIVO', MSG)
                #MostraMensagens(MSG)
            else:
                MSG = f'Vincular usuário ao grupo falhou.  {response.status_code}: {response.text}'
                consoleError('DISPOSITIVO', MSG)
                #MostraMensagens(MSG)
                #raise Exception
        except Exception as E:
            response = None
            MSG = f'Erro ao vincular usuário ao grupo. Erro:{str(E)}' 
            consoleInfo('AGENTE', MSG)
            #MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyUserGroup(device: str, valuesUserGroup: dict):
        urlApi = f'http://{device}/modify_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'user_groups',
            'values': valuesUserGroup,
            'where': {
                'user_groups': {'user_id': valuesUserGroup['user_id'], 'group_id': valuesUserGroup['group_id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Departamento/Usuário atualizado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A atualização do Departamento/Usuário falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao atualizar Departamento/Usuário. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyUserGroup(device: str, valuesUserGroup: dict):
        urlApi = f'http://{device}/destroy_objects.fcgi?session={session}'
        headers = {'Content-type': 'application/json'}
        body = json.dumps({
            'object': 'user_groups',
            'where': {
                'user_groups': {'user_id': valuesUserGroup['user_id'], 'group_id': valuesUserGroup['group_id']}
            }
        })
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'UserGroups excluído com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão do UserGroups falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir UserGroups. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...    
    ###########################################################[ implementação ]#########################################################################
    #print(f'*** xmlData ***\n{xmlData}')
    dicionario = xmltodict.parse(xmlData)
    data = dicionario['DATA']
    #print(f'*** json ***\n{data}')
    #return {'status': 'success'}, 200

    # se ipUpdate tiver um numero de ip de dispositivo siginifica que 
    # só um dispositivo será atualizado, como solicitação do Easy Access
    if 'IPUPDATE' in data:
        ipUpdate = data['IPUPDATE']
        if (ipUpdate != None) and (ipUpdate != ''): # 1 dispositivo seleciondo para atualização
            if ipUpdate != ip:
                return None

    # ler pelo grupo de acesso se o ip que veio por parametro consta como um terminal de acesso do grupo de acesso
    # se consta então grava, se não sai da rotina
    grpAcesso = data['ID_GRUPO_ACESSO']
    if not EasyAccess.IpTerminalAcesso(ip, grpAcesso):
        #consoleInfo('DISPOSITIVO', f'{ip} não faz parte do grupo de acesso {grpAcesso}')
        return None

    #TODO: testar validação do token para o dispositivo para reconexão se necessário
    #session = next((Params.devices['session'] for device in Params.devices if device['ip'] == ip), None)

    device = ip

    # se passar pela validação acima, grava os dados no dispositivo liberado
    ##########################################################################
    # objeto groups (departamentos) do dispositivo - grupos de acesso no EA
    ##########################################################################
    if data['OBJECT'] == 'GROUPS':
        valuesGroup = {
            'id': int(data['ID_GRUPO_ACESSO']),          # Identificador único de um grupo de acesso (obrigatório).
            'name':	data['NM_GRUPO_ACESSO'],	         # Nome do grupo de acesso (obrigatório).
        }

        if data['ACTION'] == DESTROY:
            DestroyGroup(device, valuesGroup)
        else:
            GroupInfo = getGroupInfo(device, session, valuesGroup['id'])
            #consoleInfo('AGENTE', f'Resposta getGroupInfo: {GroupInfo}')
            if GroupInfo['groups'] == []: # não tem registro
                #consoleInfo('AGENTE', 'Entrou para criar group')
                CreateGroup(device, valuesGroup)
            else:
                ModifyGroup(device, valuesGroup)
            ...
    ...
    ##########################################################################
    # objeto user_groups do dispositivo - usuários por grupos de acesso
    ##########################################################################
    if data['OBJECT'] == 'USER_GROUPS':
        idAux = 0

        if 'ID_PESSOA' in data:
            idAux = int(data['ID_PESSOA'])

        if 'ID_VEICULO' in data:
            idAux = int(data['ID_VEICULO'])

        valuesUserGroup = {
            'user_id': idAux,                        # Identificador do usuário (obrigatório)
            'group_id': int(data['ID_GRUPO_ACESSO']) # Identificador do grupo de acesso (obrigatório)
        }

        #consoleInfo('AGENTE', f'USER_GROUPS: {valuesUserGroup}')

        if idAux > 0:
            if data['ACTION'] == DESTROY:
                DestroyUserGroup(device, valuesUserGroup)
            else:
                UserGroupInfo = getUserGroupInfo(device, session, valuesUserGroup)
                #consoleInfo('AGENTE', f'Resposta GetUserGroupInfo: {UserGroupInfo}')
                if UserGroupInfo['user_groups'] == []: # não tem registro
                    #consoleInfo('AGENTE', 'Entrou para criar user_group')
                    CreateUserGroup(device, valuesUserGroup)
                else:
                    ModifyUserGroup(device, valuesUserGroup)
                ...
    ...
    ####################################################
    # objeto users do dispositivo
    ####################################################
    if data['OBJECT'] == 'USER':
        #device = AtribuiIpDispositivo(data['IP_DISPOSITIVO'])
        TipoUsuario = None
        if int(data['ID_GRUPO_ACESSO']) == 2:
            TipoUsuario = 1
        ...    
        valuesUser = {
            'id': int(data['ID_PESSOA']),                # Identificador único de um usuário (obrigatório).
            'registration':	data['ID_PESSOA'],	         # Texto representando a matrícula de um usuário (obrigatório).
            'name':	data['NM_PESSOA'],	                 # Texto contendo o nome de um usuário (obrigatório).
            #'password':	data['ID_PESSOA'],	          # String que representa a senha do usuário após o processo de Hash (para definir esse parâmetro não se deve usar o texto simples digitado pelo usuário deve-se gerar seu Hash através do comando user_hash_password. Da mesma forma, a aquisição desse parâmetro através do comando load_objects retorna a senha após o Hash).
            #'salt':	data['ID_PESSOA'],	              # String representando o Salt usado para calcular o Hash da senha do usuário.
            'user_type_id':	TipoUsuario,	             # Inteiro que representa o tipo de usuário cadastrado. Para um usuário do tipo Visitante*, este campo é definido como 1; para o tipo Usuário**, o campo não possui valor definido (nulo).
            'begin_time': int(data['DT_INICIO_ACESSO']), # Inteiro representando a partir de que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a data informada será um usuário válido.
            'end_time':	int(data['DT_FIM_ACESSO']),	     # Inteiro representando até que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a sua expiração ocorrerá a exclusão das credenciais como explicado em Suporte a visitantes.
            #'last_access': int(data['DT_HR_EVENTO'])     # Inteiro representando a data e hora (Unix timestamp) do último accesso feito pelo usuário. Se o valor deste campo for 0 o usuário ainda não fez seu primerio acesso.
        }
        if faceIdentificationEnabled(ip, session):
            valuesUser['image_timestamp'] = int(data['DT_FOTO']),     # Inteiro representando a data e hora (Unix timestamp) em que a imagem do usuário foi cadastrada. Se o valor do campo for 0, o usuário não possui imagens cadastradas.
        ...

        if data['ACTION'] == DESTROY:
            DestroyUser(device, valuesUser)
        else:
            UserInfo = getUserInfo(device, session, int(data['ID_PESSOA']))
            #print(f'*** Get User Info ***\n{UserInfo}')
            if (UserInfo is None):
                consoleWarn('DISPOSITVO', f'Verifique a configuração do dispositivo {device}. Não é possível acessar objeto "users"')
                consoleWarn('DISPOSITIVO', f'UserInfo: {UserInfo}')
            elif ('users' in UserInfo):
                if UserInfo['users'] == []: # não tem registro
                    CreateUser(device, valuesUser)
                else:
                    ModifyUser(device, valuesUser)
                ...
    ...
    ###############################
    # imagem (fotografia) pessoal
    ###############################
    if data['OBJECT'] == 'IMAGE': # imagem facial
        #print(f'data = {data}')
        valuesImage = {
            "id": int(data['ID_PESSOA']), # id do template facial
            "date": int(data['DT_CADASTRO']),
            "image": data['IM_FACIAL']
        }

        ImageInfo = getImageInfo(device, session, valuesImage['id']) # procura informações da imagem pelo id do user
        #print(f'*** ImageInfo ***\n{ImageInfo}')

        if data['ACTION'] == DESTROY:
            DestroyImage(device, valuesImage)
        else:
            if ImageInfo is None: # não tem registro
                CreateImage(device, valuesImage)
            else:
                ModifyImage(device, valuesImage)
            ...
        ...
    ...
    ###############################################
    # Biometria - impressões digitais
    ###############################################
    if data['OBJECT'] == 'TEMPLATE':
        pass # desvio temporario para fazer mais testes com a rotina abaixo - o cliente ainda não tem leitor biometrico da controlid instalado

    #    TEMPLATE = data['DADOS']
    #    #print('TEMPLATE\n', json.dumps(TEMPLATE))
    #    BIOMETRIA = TEMPLATE['BIOMETRIA']
    #    #print('BIOMETRIA = ', json.dumps(BIOMETRIA))
    #    template = BIOMETRIA['IM_DIGITAL']
    #    #print(f'template {template}')
    #    valuesTemplate = {
    #        'id': int(BIOMETRIA['ID_BIOMETRIA']), # Identificador único de uma biometria (obrigatório).
    #        #'finger_position': int(BIOMETRIA['NR_DEDO']),	# Campo reservado.
    #        'finger_type': 0, # Tipo de biometria, dedo comum valor 0, dedo de pânico valor 1 (obrigatório).
    #        'template': template, # String em base 64 representando um template biométrico.
    #        'user_id': int(BIOMETRIA['ID_PESSOA']) # Identificador único do usuário a quem essa biometria pertence (obrigatório).
    #    }
    #    if data['ACTION'] == DESTROY:
    #        DestroyTemplate(device, valuesTemplate)
    #    else:
    #        templateInfo = getTemplateInfo(device, session, int(valuesTemplate['id']))
    #        print(f'templateInfo {templateInfo}')
    #        if templateInfo['templates'] == []:
    #            CreateTemplate(device, valuesTemplate)
    #        else:
    #            ModifyTemplate(device, valuesTemplate)
    #        ...
    #    ...
    ...
    ###################################
    # informações de acesso
    ###################################
    if data['OBJECT'] == 'ACCESS': # apenas atualiza informações no objeto users do dispositivo
        #device = AtribuiIpDispositivo(data['IP_DISPOSITIVO'])
        valuesUser = {
            'id': int(data['ID_PESSOA']),                # Identificador único de um usuário (obrigatório).
            'begin_time': int(data['DT_INICIO_ACESSO']), # Inteiro representando a partir de que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a data informada será um usuário válido.
            'end_time':	int(data['DT_FIM_ACESSO']),	     # Inteiro representando até que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a sua expiração ocorrerá a exclusão das credenciais como explicado em Suporte a visitantes.
            #'last_access': int(data['DT_HR_EVENTO'])     # Inteiro representando a data e hora (Unix timestamp) do último accesso feito pelo usuário. Se o valor deste campo for 0 o usuário ainda não fez seu primerio acesso.
        }
        #UserInfo = getUserInfo(device, session, int(data['ID_PESSOA']))
        ModifyUser(device, valuesUser)
    ...
    ###################################
    # veiculo na antena IDUHF
    ###################################
    if data['OBJECT'] == 'VEICULO':
        #device = AtribuiIpDispositivo(data['IP_DISPOSITIVO'])

        TipoUsuario = None
        if int(data['ID_GRUPO_ACESSO']) == 2:
            TipoUsuario = 1
        ...    
        valuesVeic = {
            'id': int(data['ID_VEICULO']),               # Identificador único de um veículo (obrigatório).
            'registration':	data['ID_VEICULO'],	         # Texto representando a matrícula de um usuário (obrigatório).
            'name':	data['DS_VEICULO'],	                 # Texto contendo a identificação do veiculo - placa + marca + modelo + cor (obrigatório).
            #'password':	data['ID_PESSOA'],	          # String que representa a senha do usuário após o processo de Hash (para definir esse parâmetro não se deve usar o texto simples digitado pelo usuário deve-se gerar seu Hash através do comando user_hash_password. Da mesma forma, a aquisição desse parâmetro através do comando load_objects retorna a senha após o Hash).
            #'salt':	data['ID_PESSOA'],	              # String representando o Salt usado para calcular o Hash da senha do usuário.
            'user_type_id':	TipoUsuario,	             # Inteiro que representa o tipo de usuário cadastrado. Para um usuário do tipo Visitante*, este campo é definido como 1; para o tipo Usuário**, o campo não possui valor definido (nulo).
            'begin_time': int(data['DT_INICIO_ACESSO']), # Inteiro representando a partir de que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a data informada será um usuário válido.
            'end_time':	int(data['DT_FIM_ACESSO']),	     # Inteiro representando até que data e hora (Unix timestamp) o usuário é válido. Se este campo for definido com valor igual a 0 a verificação não é feita. Já para um valor maior que 0, qualquer que seja o tipo de usuário, após a sua expiração ocorrerá a exclusão das credenciais como explicado em Suporte a visitantes.
            #'last_access': int(data['DT_HR_EVENTO'])     # Inteiro representando a data e hora (Unix timestamp) do último accesso feito pelo usuário. Se o valor deste campo for 0 o usuário ainda não fez seu primerio acesso.
        }
        if faceIdentificationEnabled(ip, session):
            valuesVeic['image_timestamp'] = int(data['DT_FOTO']),     # Inteiro representando a data e hora (Unix timestamp) em que a imagem do usuário foi cadastrada. Se o valor do campo for 0, o usuário não possui imagens cadastradas.
        ...

        if data['ACTION'] == DESTROY:
            DestroyVeic(device, valuesVeic)
        else:
            VeicInfo = getVeicInfo(device, session, int(data['ID_VEICULO']))
            #print(f'*** Get Veic Info ***\n{VeicInfo}')
            if VeicInfo['users'] == []: # não tem registro
                CreateVeic(device, valuesVeic)
            else:
                ModifyVeic(device, valuesVeic)
            ...
    ...
    ###################
    # cartão pessoal
    ###################
    if data['OBJECT'] == 'CARDUSER': # cartão
        #device = AtribuiIpDispositivo(data['IP_DISPOSITIVO'])
        '''
        # transformar o número de cartão registrado no EA em wieang para armazenar no dispositivo
        # o numero foi armazenado como hexadecimal - segundo Renan Giacomin
        '''
        HEX = data['NR_CARTAO']
        WG = HexToCardValue(HEX)

        valuesCardUser = {
            'id': int(data['ID_PESSOA_CARTAO']),
            'value': WG,
            #'value': int(data['NR_CARTAO']),
            'user_id': int(data['ID_PESSOA'])
        }

        if data['ACTION'] == DESTROY:
            DestroyCardUser(device, valuesCardUser)
        else:
            cardInfo = getCardInfo(device, session, WG)
            if cardInfo['cards'] == []:
                CreateCardUser(device, valuesCardUser)
            else:
                ModifyCardUser(device, valuesCardUser)
            ...
        ...
    ...
    ###############################################
    # cartão/tag veicular - gravado só nas antenas
    ###############################################
    if data['OBJECT'] == 'CARD': # cartão
        #device = AtribuiIpDispositivo(data['IP_DISPOSITIVO'])
        '''
        # transformar o número de cartão registrado no EA em wieang para armazenar no dispositivo
        # o numero foi armazenado como hexadecimal - segundo Renan Giacomin
        '''
        HEX = data['NR_CARTAO']
        WG = HexToCardValue(HEX)

        valuesCard = {
            'id': int(data['ID_VEICULO_CARTAO']),
            'value': WG,
            #'value': int(data['NR_CARTAO']),
            'user_id': int(data['ID_VEICULO'])
        }

        if data['ACTION'] == DESTROY:
            DestroyCard(device, valuesCard)
        else:
            cardInfo = getCardInfo(device, session, WG)
            if len(cardInfo['cards']) > 0:
                DestroyCard(device, valuesCard)
            ...
            CreateCard(device, valuesCard)
        ...
    ...
...
########################################
# ler registro de departamentos (groups)
########################################
def getGroupInfo(ip, session: str, id: int) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "groups",
        "where": {
            "groups": {
                "id": id
            }
        }
    })
    #print(f'** body ** {body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de departamento.', response.status_code)
    finally:
        return response.json() if response else None
...
#######################################################
# ler registro de usuário por departamentos (groups)
#######################################################
def getUserGroupInfo(ip, session: str, valuesUserGroup: dict) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "user_groups",
        "where": {
            "user_groups": {
                "user_id": valuesUserGroup['user_id'],
                "group_id": valuesUserGroup['group_id']
            }
        }
    })
    #print(f'** body ** {body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de usuário / departamento.', response.status_code)
    finally:
        return response.json() if response else None
...
########################################
# ler registro de usuário
########################################
def getUserInfo(ip, session: str, id: int) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "users",
        "where": {
            "users": {
                "id": id
            }
        }
    })
    #consoleInfo('getUserInfo', f'urlApi: {urlApi}')
    #consoleInfo('getUserInfo', f'Body: {body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de usuário.', response.status_code)
    finally:
        return response.json() if response else None
...
########################################
# ler registro de faciais - face template
########################################
def getImageInfo(ip, session: str, id: int) -> dict:
    urlApi = f'http://{ip}/user_get_image.fcgi?user_id={id}&get_timestamp={1}&session={session}'
    headers = {'Content-Type': 'application/json'}
    try:
        response = requests.get(urlApi, headers=headers)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de reconhecimento facial.', response.status_code)
    finally:
        return response.json() if response else None
...
###################################################################################
# ler registro de veiculos no object users da antena
# separei em funções diferentes para ficar mais claro o que está sendo feito
####################################################################################
def getVeicInfo(ip, session: str, id: int) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "users",
        "where": {
            "users": {
                "id": id
            }
        }
    })
    #print(f'** body ** {body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de veículo.', response.status_code)
    finally:
        return response.json() if response else None
...
########################################
# ler registro de templates
########################################
def getTemplateInfo(ip, session: str, id: int) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "templates",
        "where": {
            "templates": {
                "id": id
            }
        }
    })
    print(f'** body **\n{body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de biometria.', response.status_code)
    finally:
        return response.json() if response else None
...
########################################
# ler registro do cartão do usuário
########################################
def getCardInfo(ip, session: str, wg: int) -> dict:
    urlApi = f'http://{ip}/load_objects.fcgi?session={session}'
    headers = {'Content-Type': 'application/json'}
    body = json.dumps({
        "object": "cards",
        "where": {
            "cards": {
                "value": wg
            }
        }
    })
    #print(f'** body ** {body}')
    try:
        response = requests.post(urlApi, headers=headers, data=body)
        consoleInfo('POST', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de cartão/tag.', response.status_code)
    finally:
        return response.json() if response else None
...

##############################################################################################################################################