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
from datetime import datetime, timedelta
from libs.consts import DESTROY, CREATE, MODIFY, HIKVISION
from data import parametros as Params
from data import EasyAccess
from base64 import  b64encode, b64decode

port: int = 80
ACCESSCONTROL_CAPABILITIES: dict = {}
INTELLIGENT_CAPABILITIES: dict = {}

def MostraMensagens(MSG:str, tipo = 'I' ) -> None :
    sendMsgClient('', MSG)
    #send(MSG)
    if tipo == "I":
        consoleInfo('HIKVISION', MSG)
        #Log.logging.info(MSG)
    else:
        consoleError('HIKVISION', MSG)
        #Log.logging.error(MSG)
...
##############################################################################
# registra o ip do dispositivo na lista de dispositivos de acesso do sistema 
# que é recebido por @app.route('/hikivision/event', methods=['POST'])
##############################################################################
def RegistraDispositivo(ip: str, door: int = 1):
    try:
        dispositivo = {
            "marca": HIKVISION,
            "enabled": True,
            "ip": f"{ip}",
            "door": door,
            "antena": False,
            "posicao": "E",
            "acesso": "",
            "giro": "",
            "session": "",
            "device_id": ""
        }
        Params.config['devices'].append(dispositivo)
        Params.UpdateParams(Params.config)
    except Exception as E:
        print(f'Exception {E}')
...

def ConectaDispositivo(ip, usr, pwd):
    resposta = getAuthentication(ip, usr, pwd)
    #Log.logging.info(f"Autenticação: {js['DeviceInfo']['model']} - {js['DeviceInfo']['serialNumber']}")
    if not resposta: 
        id, terminal = EasyAccess.LerTerminalAcesso(ip)
        consoleError('Hikvision',f'Não autenticou dispositivo [{terminal} - {ip}]')
        return False

    #resposta = ManterPortasFechadas(ip, usr, pwd)
    #if not resposta: return False
    
    # armazena as capacidades do dispositivo para consultas de suporte
    global ACCESSCONTROL_CAPABILITIES
    ACCESSCONTROL_CAPABILITIES = getAccessControlCapabilities(ip, usr, pwd)
    #print(f'global ACCESSCONTROL_CAPABILITIES {ACCESSCONTROL_CAPABILITIES}')

    resposta = isSupportUserInfo(ACCESSCONTROL_CAPABILITIES)
    if not resposta: return False

    resposta = isSupportFingerPrintCfg(ACCESSCONTROL_CAPABILITIES)
    if not resposta: return False

    resposta = isSupportDeployInfo(ACCESSCONTROL_CAPABILITIES)
    if not resposta: return False
    
    # armazena as capacidades do sistema do dispositivo para consultas de suporte
    SYSTEM_CAPABILITIES = getSystemCapabilities(ip, usr, pwd)

    resposta = isSupportSubscribeEvent(SYSTEM_CAPABILITIES)
    if not resposta: return False
    
    resposta = isSupportUserCheck(SYSTEM_CAPABILITIES)
    if not resposta: return False
    
    global INTELLIGENT_CAPABILITIES
    INTELLIGENT_CAPABILITIES = getIntelligentCapabilities(ip, usr, pwd)

    return resposta
...

'''
# autenticação / ativação do equipamento da hikvision pelo ISAPI
# TODO: tratar resposta da API se está atutenticado: True ou False
'''
def getAuthentication(ip, usr, pwd): 
    urlApi = f'http://{ip}/ISAPI/System/deviceInfo'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    response = None
    try:
        id, terminal = EasyAccess.LerTerminalAcesso(ip)
        consoleInfo('Hikvision',f'Autenticando [{terminal}]')
        response = requests.get(urlApi, auth=auth, timeout=3)
        js = xmltodict.parse(response.text)
        consoleInfo('Autenticação', f"{js['DeviceInfo']['model']} - {js['DeviceInfo']['serialNumber']}")
        #Log.logging.info(f"Atenticação {js['DeviceInfo']['model']} - {js['DeviceInfo']['serialNumber']}")
    except Exception as E:
        #send(f'Erro ao autenticar. {response.status_code}\nErro:{str(E)}')
        consoleError('Erro ao autenticar.', f'{response.status_code}\nErro:{str(E)}')
        response = None
    finally:
        #return response.text if response else None
        return True if response else False
...

'''
# Obtenha todos os recursos do sistema do dispositivo: GET /ISAPI/System/capabilities.
'''
def getSystemCapabilities(ip, usr, pwd):
    urlApi = f'http://{ip}/ISAPI/System/capabilities'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    try:
        response = requests.get(urlApi, auth=auth)
        #consoleInfo('*** Capabilities : ', response.text)
    except Exception as E:
        #send(f'Status: {response.status_code}\nErro:{str(E)}')
        consoleError('Erro na requisição.', f'{response.status_code}\nNão foi possível ler capacidades do equipamento.')
        response = None
    finally:
        return xmltodict.parse(response.text) if response else None

'''
# Verifique se a assinatura do evento é suportada
'''
def isSupportSubscribeEvent(SYSTEM_CAPABILITIES: dict):
    try:
        events = SYSTEM_CAPABILITIES['DeviceCap']['SysCap']['isSupportSubscribeEvent']
        consoleInfo('isSupportSubscribeEvent', events)
        #Log.logging.info(f'Device Supports Subscribe Event: {events}')
    except Exception as E:
        #send(f'Erro: {str(E)}')
        print(f'capabilities: {SYSTEM_CAPABILITIES}')
    finally:
        return True if events else False
...

'''
# Verifique se suporta gerenciamento de pessoas - resposta através da função getSystemCapabilities([ip])
'''
def isSupportUserCheck(SYSTEM_CAPABILITIES: dict):
    events = False
    msgErr = '\nDispositivo não suporta gerenciamento de pessoas\n'
    try:
        events = SYSTEM_CAPABILITIES['DeviceCap']['SecurityCap']['isSupportUserCheck'] # ['isSupportUserInfo']
        #Log.logging.info(f'Device Supports User Check: {events}')
        consoleInfo('*** isSupportUserCheck', events)
    except Exception as E:
        consoleError(f'Erro na requisição.{msgErr}', E)
    finally:
        return True if events else False
...

'''
# Obtenha a capacidade de armar com assinatura
'''
def subscribeEventCap(ip):
    msgErr = '\nNão foi possível obter capacidade de armar com assinatura.\n'
    apiUrl = f'http://{ip}/ISAPI/Event/notification/subscribeEventCap'
    try:
        response = requests.get(apiUrl)
        consoleInfo('subscribeEventCap : ', response.json())
    except:
        consoleError(f'Erro na requisição.{msgErr}', response.status_code)
    finally:
        return response.json() if response else None

'''
# Estabelece uma conexão de armar com assinatura
'''
def subscribeEvent(ip):
    msgErr = '\nNão foi possível estabelecer conexão com equipamento com assinatura.\n'
    apiUrl = f'http://{ip}/ISAPI/Event/notification/subscribeEvent'
    header = {'Connection': 'keep-alive'}
    try:
        response = requests.post(apiUrl, headers=header)
        #consoleInfo('subscribeEvent : ', response.json())
    except Exception as E:
        consoleError(f'Erro na requisição. {msgErr}', response.status_code)
    finally:
        return response.json() if response else None

'''
# armar equipamento sem assinatura
'''
def ArmingWithoutSubscription(ip):
    msgErr = '\nNão foi possível armar o equipamento sem assinatura.\n'
    urlApi = f'http://{ip}/ISAPI/Event/notification/alertStream'
    print(urlApi)
    header = {'Connection': 'keep-alive'}
    try:
        response = requests.get(urlApi, headers=header)
        consoleInfo('Activation : ', response.json())
    except Exception as E:
        consoleError(f'Erro na requisição.{msgErr}', response.status_code)
    finally:
        return response.json() if response else None

'''
# armar equipamento com assinatura
'''
def ArmingWithSubscription(ip):
    msgErr = '\nNão foi possível armar o equipamento com assinatura.\n'
    urlApi = f'http://{ip}/ISAPI/Event/notification/subscribeEvent'
    print(urlApi)
    header = {'Connection': 'keep-alive'}
    try:
        response = requests.post(urlApi, headers=header)
        consoleInfo('Activation : ', response.json())
    except Exception as E:
        consoleError(f'Erro na requisição.{msgErr}', response.status_code)
    finally:
        return response.json() if response else None
...
############################################# ACCESSCONTROL_CAPABILITIES #############################################
###########################################################################
# obter informações das capacidades do dispositivo de controle de acesso
###########################################################################
def  getAccessControlCapabilities(ip, usr, pwd):
    urlApi = f'http://{ip}/ISAPI/AccessControl/capabilities'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    msgErr = 'Ao ler capacidades do dispositivo de controle de acesso.\n'
    try:
        response = requests.get(urlApi, auth=auth)
        #consoleInfo('*** getAccessControlCapabilities:', response)
        #Log.logging.info(f'Lendo capacidades do dispositivo de controle de acesso - {urlApi}')
    except Exception as E:
        #send(f'{msgErr} {response.status_code}\nErro:{str(E)}')
        consoleError(msgErr, f'{response.status_code}\nErro:{str(E)}')
    finally:
        #return response.text if response else None
        return xmltodict.parse(response.text) if response else None
...
#########################################################################
# obter informações das capacidades de gerenciamento de imagens faciais
#########################################################################
def getIntelligentCapabilities(ip, usr, pwd):
    urlApi = f'http://{ip}/ISAPI/Intelligent/FDLib/capabilities?format=json'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    msgErr = 'Ao ler capacidades de controle facial.\n'
    try:
        #Log.logging.info(f'Lendo capacidades do dispositivo de controle facial - {urlApi}')
        response = requests.get(urlApi, auth=auth)
        #consoleInfo('*** getAccessControlCapabilities:', response)
    except Exception as E:
        response = None
        #send(f'{msgErr} {response.status_code}\nErro:{str(E)}')
        consoleError(msgErr, f'{response.status_code}\nErro:{str(E)}')
    finally:
        #return response.text if response else None
        #print(f'response = {response.text}')
        return response.json()
...

'''
Verifica se o controle de acesso suporta gerenciamento de pessoas 
search, apply, add e edit
- resposta através da função getAccessControlCapabilities)
'''
def isSupportUserInfo(ACCESSCONTROL_CAPABILITIES: dict):
    events = False
    msgErr = '\nDispositivo não suporta gerenciamento de pessoas\n'
    suporta = ''
    try:
        events = ACCESSCONTROL_CAPABILITIES['AccessControl']['isSupportUserInfo']
        if not events: suporta = 'NÃO '
        consoleInfo('isSupportUserInfo', f'- dispositivo {suporta}suporta gerenciamento de pessoas: {events}')
    except Exception as E:
        consoleError('Erro na requisição.', f'isSupportUserInfo: {E}')
    finally:
        return True if events else False
...
#######################################################
# verifica se a suporta gerenciamento facial
#######################################################
def isSupportFaceManager(INTELLIGENT_CAPABILITIES: dict, ACTION: str):
    try:
        suporta = ''
        supportFDFunction = INTELLIGENT_CAPABILITIES["supportFDFunction"]
        supportedFunctions = supportFDFunction.split(',')
        events = (ACTION in supportedFunctions)
        #if not events: suporta = 'NÃO '
        #consoleInfo('isSupportFaceManager', f'Dispositivo {suporta}suporta gerenciamento facial com {ACTION}')
    except Exception as E:
        events = False
        consoleError(f'Erro na requisição.', f'isSupportFaceManager: {ACTION}-', E)
    finally:
        return events
'''
se o dispositivo suportar armar
'''
def isSupportDeployInfo(ACCESSCONTROL_CAPABILITIES: dict):
    events = False
    msgErr = '\nDispositivo não suporta gerenciamento de capacidade do Access Control\n'
    try:
        #print(f'{AccessControlCapabilities}')
        events = ACCESSCONTROL_CAPABILITIES['AccessControl']['isSupportDeployInfo']
        consoleInfo('*** isSupportDeployInfo', events)
        #Log.logging.info(f'isSupportDeployInfo: {events}')
    except Exception as E:
        consoleError(f'Erro na requisição.{msgErr}', E)
    finally:
        return True if events else False
...

'''
# Verifique se o controle de acesso suporta leitura de digitais
'''
def isSupportFingerPrintCfg(ACCESSCONTROL_CAPABILITIES: dict):
    msgErr = '\nDispositivo não suporta leitura de digitais\n'
    try:
        supported = ACCESSCONTROL_CAPABILITIES['AccessControl']['isSupportFingerPrintCfg']
        consoleInfo('*** isSupportFingerPrintCfg', supported)
        #Log.logging.info(f'isSupportFingerPrintCfg: {supported}')
    except Exception as E:
        supported = False
        consoleError(f'Erro na requisição.{msgErr}', E)
    finally:
        return supported
...
'''
# Verifique se o controle de acesso suporta acesso remoto de portas
'''
def isSupportRemoteControlDoor(ACCESSCONTROL_CAPABILITIES: dict):
    msgErr = 'Dispositivo não suporta acesso remoto de portas'
    try:
        #print(f'***\n{ACCESSCONTROL_CAPABILITIES}\n***')
        supported = ACCESSCONTROL_CAPABILITIES['AccessControl']['isSupportRemoteControlDoor']
        consoleInfo('Acesso remoto de portas', supported)
        #Log.logging.info(f'Acesso remoto de portas: {supported}')
    except Exception as E:
        supported = False
        consoleError(f'Erro na requisição. {msgErr}', E)
    finally:
        return supported
...

'''
# Verifique se o controle de acesso suporta captura de digitais
'''
def isSupportCaptureFingerPrint(ACCESSCONTROL_CAPABILITIES: dict):
    events = False
    msgErr = '\nDispositivo não suporta captura de digitais\n'
    try:
        events = ACCESSCONTROL_CAPABILITIES['AccessControl']['isSupportCaptureFingerPrint']
        consoleInfo('*** isSupportCaptureFingerPrint', events)
        #Log.logging.info(f'isSupportCaptureFingerPrint: {events}')
    except Exception as E:
        consoleError(f'Erro na requisição.{msgErr}', E)
    finally:
        return True if events else False
...
'''
# Habilitar checagem remota via API
'''
def EnableRemoteCheck(ip, usr, pwd):
    apiUrl = f'http://{ip}/ISAPI/AccessControl/AcsCfg?format=json'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    body = {
        "AcsCfg": {
            "remoteCheckDoorEnabled": True,
            "checkChannelType": "ISAPIListen"
        }
    }
    try:
        response = requests.put(apiUrl, auth=auth, data=body)
        consoleInfo(f'Checagem remota',  'habilitada.')
    except  Exception as E:
        response = None
        consoleError(f'Erro ao habilitar checagem remota.', E)
    finally:
        return True if response else False
...
#####################################################################################################################################
'''
# Obter informações da capacidade de gerenciar pessoas (usuários), resposta em JSON
'''
def getCapPersManag(ip, usr, pwd):
    apiUrl = f'http://{ip}/ISAPI/AccessControl/UserInfo/capabilities?format=json'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    try:
        response = requests.get(apiUrl, auth=auth)
    finally:
        return response.json() if response else False
...    
'''
# testa se equipamento suporta ações (post, put, delete, get) para pessoa
'''
def getPersonSupported(ip, usr, pwd, action):
    try:
        response = getCapPersManag(ip, usr, pwd)
        #print(response['UserInfo']['supportFunction']['@opt'])
        supported = response['UserInfo']['supportFunction']['@opt'].find(action) > -1
        print(f'supported {action} : {supported}')
    finally:
        if (not supported):
            consoleError(f'{action.upper()} Person','O equipamento não suporta a funcionalidade')
        else:
            consoleInfo(f'{action.upper()} Person','O equipamento suporta a funcionalidade')

        return supported
'''
# testa se o dispositivo suporta GET para pessoas
'''
def isGetPersonSupported(ip, usr, pwd):
    return getPersonSupported(ip, usr, pwd, 'get')
'''
# testa se o dispositivo suporta POST de adição para pessoa
'''
def isPostPersonSupported(ip, usr, pwd):
    return getPersonSupported(ip, usr, pwd, 'post')
'''
# testa se o dispositivo suporta PUT de edição de registro
'''
def isPutPersonSupported(ip, usr, pwd):
    return getPersonSupported(ip, usr, pwd, 'put')
'''
# testa se o dispositivo suporta APPLY (setUp) de edição de registro
'''
def isApplyPersonSupported(ip, usr, pwd):
    return getPersonSupported(ip, usr, pwd, 'setUp')
'''
# testa se o dispositivo suporta DELETE de registro
'''
def isDeletePersonSupported(ip, usr, pwd):
    return getPersonSupported(ip, usr, pwd, 'delete')
...    
######################################################################################################################
'''
# adicionar pessoa na base de dados do equipamento
'''
def addPerson(ip, usr, pwd: str, person: dict):
    urlApi = f'http://{ip}/ISAPI/AccessControl/UserInfo/Record?format=json'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    #header = {"contentType": 'application/json'}
    body = {
        "UserInfo": {
            "employeeNo": person.ID,
            "name": person.NOME,
            "userType": person.TIPO,
            "Valid": {
                "enable": True,
                "beginTime": person.BEGINTIME,
                "endTime": person.ENDTIME,
                "timeType": "local"
            },
            "password": person.PASSWORD,
            "doorRight": "1", # dispositivo só possui uma porta - numa controladora há mais portas
            "RightPlan": [ # impressindível na integração para possibilitar abrir a porta - usuario sem RightPlan não tem acesso nenhum */
                {
                    "doorNo": 1,
                    "planTemplateNo": "1" # acesso 7 dias, 24 horas */
                }
            ]
            #"maxOpenDoorTime": 0, /* usado para quantas vezes um visitant pode entrar usertype='visitor' */
        }
    }
    try:
        #response = requests.get(urlApi, auth=auth, headers=header, body=body)
        response = requests.get(urlApi, auth=auth, body=body)
        #consoleInfo('*** Adição de pessoa', f"{response['statusString']} {person.NOME}")
        #Log.logging.info(f"Adição de pessoa {response['statusString']} {person.NOME}")
        if response.status_code == 200:
            MSG = f'Usuário criado com Sucesso! {person.ID}-{person.NAME} - [{ip}]'
            MostraMensagens(MSG)
        else:
            MSG = f'A criação de usuário falhou. {ip} - {response.status_code}: {response.text}'
            MostraMensagens(MSG, 'E')
            raise Exception
    except Exception as E:
        MSG = f'Erro ao criar usuário. {ip} - {str(E)}' 
        MostraMensagens(MSG, 'E')
    finally:
        #return response.text if response else None
        return True if response.text else False
...
################################################################################################################
# Atualizará os dispositivos da hokvision lendo o json com os dados do EA e escrevendo no banco do dispositivo
################################################################################################################
def UpdateDevice(ip, usr, pwd: str, xmlData):
    ###############################################################
    # cria usuário no dispositivo, recebendo dados do Easy Access
    ###############################################################
    def CreateUser(device: str, valuesUser: dict):
        urlApi = f'http://{device}/ISAPI/AccessControl/UserInfo/Record?format=json'
        auth = requests.auth.HTTPDigestAuth(usr, pwd)
        header = {"contentType": 'application/json'}
        body = json.dumps(valuesUser)
        #print(f'*** auth ***\n{auth}')
        #print(f'*** body ***\n{body}')
        try:
            response = requests.post(urlApi, auth=auth, headers=header, data=body)
            if response.status_code == 200:
                MSG = f"Usuário criado com Sucesso! {valuesUser['UserInfo']['employeeNo']}-{valuesUser['UserInfo']['name']} - [{device}]"
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de usuário falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar usuário. {str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyUser(device: str, valuesUser: dict):
        urlApi = f'http://{device}/ISAPI/AccessControl/UserInfo/Modify?format=json'
        auth = requests.auth.HTTPDigestAuth(usr, pwd)
        header = {'contentType': 'application/json'}
        body = json.dumps(valuesUser)
        #print(f'*** body ***\n{(body)}')
        try:
            response = requests.put(urlApi, auth=auth, headers=header, data=body)
            if response.status_code == 200:
                MSG = f"Usuário atualizado com Sucesso! {valuesUser['UserInfo']['employeeNo']}-{valuesUser['UserInfo']['name']} - [{device}]"
                MostraMensagens(MSG)
            else:
                MSG = f'A modificação de usuário falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao modificar usuário. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def DestroyUser(device: str, id: str):
        urlApi = f'http://{device}/destroy'
        headers = {'contentType': 'application/json'}
        body = {
            'object': 'users',
            'where': {
                'users': {'id': data['ID_PESSOA']}
            }
        }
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
    ######################################################################################
    # manipulação de reconhecimento facial no dispositivo, recebendo dados do Easy Access
    ######################################################################################
    def CreateImage(device: str, valuesImage: dict):
        urlApi = f'http://{device}/ISAPI/Intelligent/FDLib/FaceDataRecord?format=json'
        auth = requests.auth.HTTPDigestAuth(usr, pwd)
        header = {"contentType": 'application/json'}
        
        body = json.dumps({
            "faceLibType": "blackFD",
            "FDID": "1",
            "FPID": f"{valuesImage['id']}"
        })
        data = { 'FaceDataRecord': body }
        image = b64decode(valuesImage['image'])
        file = { 'file': (f'{valuesImage["id"]}.jpg', image, 'image/jpeg')}
        #print(f'data - {data}')
        try:
            response = requests.post(urlApi, auth=auth, headers=header, data=data, files=file)
            if response.status_code == 200:
                MSG = f"Reconhecimento facial criado com Sucesso! {valuesImage['id']} - [{device}]"
                MostraMensagens(MSG)
            elif response.status_code == 400:
                status = response.json()
                if (status['statusCode'] == 6):
                    if (status['errorCode'] == 1610612759):
                        MSG = f"Tamanho da imagem maior do que o esperado pelo dispositivo [{device}]"
                    elif (status['errorCode'] == 1610637371):
                        MSG = f"Distância da pupila muito pequena [{device}]"
                    else:
                        MSG = f'{status['subStatusCode']} - [{device}]'
                else:
                    MSG = f'A criação de Reconhecimento facial falhou [{device}]. {response.status_code}: {response.text}'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de Reconhecimento facial falhou [{device}]. {response.status_code}: {response.text}'
                MostraMensagens(MSG)
        except Exception as E:
            MSG = f'Erro ao criar Reconhecimento facial [{device}]. {str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyImage(device: str, valuesImage: dict):
        pass
    ...
    def DestroyImage(device: str, valuesImage: dict):
        urlApi = f'http://{device}/ISAPI/Intelligent/FDLib/FDSearch/Delete?format=json&FDID=1&faceLibType=blackFD'
        auth = requests.auth.HTTPDigestAuth(usr, pwd)
        header = {"contentType": 'application/json'}
        body = json.dumps({
            "FPID": [
                {
                    "value": f"{valuesImage['id']}"
                }
            ]
        })
        try:
            response = requests.put(urlApi, auth=auth, headers=header, data=body)
            if response.status_code == 200:
                MSG = f"Reconhecimento facial excluido com Sucesso! {valuesImage['id']} - [{device}]"
                MostraMensagens(MSG)
            else:
                MSG = f'A exclusão de Reconhecimento facial falhou. {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao excluir Reconhecimento facial. {str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
        pass
    ...
    ############################################################################
    # manipulação de templates de biometria
    ############################################################################
    def CreateTemplate(valuesTemplate: dict):
        urlApi = f'http://{ip}/create'
        headers = {'contentType': 'application/json'}
        body = {
            'object': 'templates',
            'values': [ valuesTemplate ]
        }
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Template criado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de template falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar template. {response.status_code} Erro:{str(E)}' 
            MostraMensagens(MSG, 'E')
        finally:
            return True if response else False
    ...
    def ModifyTemplate(valuesTemplate: dict):
        urlApi = f'http://{ip}/create'
        headers = {
            'contentType': 'application/json'  # Especificando que o corpo da requisição é JSON
        }
        body = {
            'object': 'templates',
            'values': [ valuesTemplate ],
            'where': {
                'templates': {'id': data['ID_BIOMETRIA']}
            }
        }
        try:
            response = requests.post(urlApi, headers=headers, data=body)
            if response.status_code == 200:
                MSG = f'Template criado com Sucesso!'
                MostraMensagens(MSG)
            else:
                MSG = f'A criação de template falhou.  {response.status_code}: {response.text}'
                MostraMensagens(MSG)
                raise Exception
        except Exception as E:
            MSG = f'Erro ao criar template. {response.status_code} Erro:{str(E)}' 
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

    # ler pelo grupo de acesso se o ip que veio por parametro consta como um terminal de acesso do grupo de acesso
    # se consta então grava, se não sai da rotina
    grpAcesso = data['ID_GRUPO_ACESSO']
    if not EasyAccess.IpTerminalAcesso(ip, grpAcesso):
        consoleInfo('DISPOSITIVO', f'{ip} não faz parte do grupo de acesso {grpAcesso}')
        return None

    device = ip

    # se passar pela validação acima, grava os dados no dispositivo liberado
    ####################################################
    # objeto users do dispositivo
    ####################################################
    if data['OBJECT'] == 'USER':
        if data['ACTION'] == DESTROY:
            DestroyUser(data['ID_PESSOA'])
            return
        
        now = datetime.now()
        TipoUsuario = 'normal'
        if int(data['ID_GRUPO_ACESSO']) == 2:
            TipoUsuario = 'visitor'
            beginTime = datetime.strftime(now, '%Y-%m-%dT%H:%M:%S')
            endTime   = datetime.strftime(now + timedelta(days=1), '%Y-%m-%dT%H:%M:%S')
        else:
            beginTime = datetime.strftime(now, '%Y-%m-%dT%H:%M:%S')
            auxNow    = now + timedelta(days=365 * 10)
            endTime   = datetime.strftime(auxNow, '%Y-%m-%dT%H:%M:%S') # soma dez anos a data inicial
        ...    
        valuesUser = {
            "UserInfo": {
                "employeeNo": data['ID_PESSOA'],
                "name": data['NM_PESSOA'],
                "userType": TipoUsuario,
                "Valid": {
                    "enable": True,
                    "beginTime": beginTime, # data['DT_INICIO_ACESSO'],
                    "endTime": endTime, # data['DT_FIM_ACESSO'],
                    "timeType": "local"
                },
                #"password": person.PASSWORD,
                "doorRight": "1", # dispositivo só possui uma porta - numa controladora há mais portas
                "RightPlan": [ # impressindível na integração para possibilitar abrir a porta - usuario sem RightPlan não tem acesso nenhum */
                    {
                        "doorNo": 1,
                        "planTemplateNo": "1" # acesso 7 dias, 24 horas */
                    }
                ]
                #"maxOpenDoorTime": 0, /* usado para quantas vezes um visitant pode entrar usertype='visitor' */
            }
        }
        #print(f'*** valuesUser ***\n{valuesUser}')

        UserInfo = getUserInfo(device, usr, pwd, data['ID_PESSOA'])
        #print(f'*** Get User Info ***\n{UserInfo}')
        if UserInfo['UserInfoSearch']['totalMatches'] > 0:
            ModifyUser(device, valuesUser)
        else:
            CreateUser(device, valuesUser)
    ...
    ###############################
    # imagem (fotografia) pessoal
    ###############################
    if data['OBJECT'] == 'IMAGE':
        ###################################################################
        # se o dispositivo suporta gerenciamento de reconhecimento facial #
        ###################################################################
        if isSupportFaceManager(INTELLIGENT_CAPABILITIES, ACTION='post'):
            valuesImage = {
                "id": int(data['ID_PESSOA']), # id do template facial
                "date": int(data['DT_CADASTRO']),
                "image": data['IM_FACIAL']
            }
            #print(f'valuesImage = {valuesImage}')

            suportaGet, ImageInfo = getImageInfo(device, usr, pwd, data['ID_PESSOA']) # procura informações da imagem pelo id do user
            #print(f'*** ImageInfo ***\n{ImageInfo}')
            #consoleInfo('ImageInfo', ImageInfo)

            if suportaGet:
                if data['ACTION'] == DESTROY:
                    DestroyImage(device, valuesImage)
                else:
                    if ImageInfo['numOfMatches'] == 0: # não tem registro
                        CreateImage(device, valuesImage)
                    else:
                        DestroyImage(device, valuesImage)
                        CreateImage(device, valuesImage)
                        #ModifyImage(device, valuesImage)
                    ...
                ...
            ...
        else:
            consoleInfo('isSupportFaceManager', f'Dispositivo não suporta gerenciamento facial com POST - {device}')
        ...
    ...
    if data['OBJECT'] == 'ACCESS': # tabela de controle de acesso = ACESSO
        # por algum motivo as datas de inicio e fim de acesso estão chegando trocadas do EA em Delphi, 
        # já olhei mas não achei o problema parece normal, então troquei as ordens aqui
        auxDateTime = datetime.fromtimestamp(int(data['DT_INICIO_ACESSO']))
        beginTime   = datetime.strftime(auxDateTime, '%Y-%m-%dT%H:%M:%S')
        auxDateTime = datetime.fromtimestamp(int(data['DT_FIM_ACESSO']))
        endTime     = datetime.strftime(auxDateTime, '%Y-%m-%dT%H:%M:%S')
        print(f'data : {data}')
        print(f'beginTime: {beginTime}\nendTime: {endTime}')
        valuesUser = {
            "UserInfo": {
                "employeeNo": data['ID_PESSOA'],
                "Valid": {
                    "beginTime": beginTime,
                    "endTime": endTime
                }
            }
        }
        #print(f'*** ACCESS ***\n{valuesUser}')
        ModifyUser(valuesUser)
    ...
    ###############################
    # biometria das digitais
    ###############################
    if data['OBJECT'] == 'TEMPLATE': 
        valuesTemplate = {
            'id': int(data['ID_BIOMETRIA']),           # Identificador único de uma biometria (obrigatório).
            #'finger_position': int(data['NR_DEDO']),	# Campo reservado.
            'finger_type': 0,                          # Tipo de biometria, dedo comum valor 0, dedo de pânico valor 1 (obrigatório).
            'template': b64encode(data['IM_DIGITAL'].encode('utf-8')), # String em base 64 representando um template biométrico.
            'user_id': int(data['ID_PESSOA'])          # Identificador único do usuário a quem essa biometria pretence (obrigatório).
        }
        if data['ACTION'] == CREATE:
            CreateTemplate(valuesTemplate)
        ...
        if data['ACTION'] == MODIFY:
            ModifyTemplate(valuesTemplate)
        ...
    ...
...

###############################################################
# ler registro de usuário
###############################################################
def getUserInfo(ip, usr, pwd, employeeNo: str) -> dict:
    urlApi = f'http://{ip}/ISAPI/AccessControl/UserInfo/Search?format=json'
    headers = {'contentType': 'application/json'}
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    body = json.dumps({
        "UserInfoSearchCond": {
            "searchID": f"search_{employeeNo}",
            "searchResultPosition": 0,
            "maxResults": 1,
            "EmployeeNoList": [
                {
                    "employeeNo": employeeNo
                }
            ]
        }
    })
    try:
        response = requests.post(urlApi, auth=auth, headers=headers, data=body)
        #consoleInfo('GET', response.json())
    except:
        response = None
        consoleError('Erro ao ler informações de usuário.', response.status_code)
    finally:
        return response.json() if response else None
...
###############################################################
# ler registro de reconhecimento facial
###############################################################
def getImageInfo(ip, usr, pwd, employeeNo: str):
    #if not isSupportFaceManager(INTELLIGENT_CAPABILITIES, ACTION='post'):
    #    return False, None

    urlApi = f'http://{ip}/ISAPI/Intelligent/FDLib/FDSearch?format=json'
    headers = {'contentType': 'application/json'}
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    body = json.dumps({
        "searchResultPosition": 0,
        "maxResults": 1,
        "faceLibType": "blackFD",
        "FDID": "1",
        "FPID": f"{employeeNo}",
        "gender": "any",
        "certificateType": "ID"
    })
    #consoleInfo('body', body)

    try:
        response = requests.post(urlApi, auth=auth, headers=headers, data=body)
        suportaGet = True
        #consoleInfo('GET', response.json())
    except:
        response = None
        suportaGet = False
        consoleError('Erro ao ler informações da face.', response.status_code)
    finally:
        return suportaGet, response.json()
...
###############################################################
# 
###############################################################
def postRecord(apiUrl):
    # le o novo registro armazenado no equipamento e atualiza a base de dados do Easy Access
    todo = {"userId": 1, "title": "Buy milk", "completed": False}
    try:
        response = requests.post(apiUrl, json=todo)
    except:
        consoleError('Erro ao incluir o Registro', response.status_code)
    finally:
        consoleInfo('POST', response.json())
        #{'userId': 1, 'title': 'Buy milk', 'completed': False, 'id': 201}
...
def putRecord(apiUrl):
    # se atualizou um registro armazenado no equipamento, atualiza a base de dados do Easy Access
    try:
        response = requests.get(apiUrl)
        consoleInfo('GET', response.json())
        try:
            todo = {"userId": 1, "title": "Wash car", "completed": True}
            response = requests.put(apiUrl, json=todo)
            consoleInfo('PUT', response.json())
        except:
            consoleError('Erro ao atualizar o Registro', response.status_code)
    except:
        consoleError('Erro ao ler o Registro', response.status_code)

    pass

def patchRecord(apiUrl):
    # atualiza uma chave de registro de forma direta sem precisar fazer get no mesmo como em um PUT
    todo = {"title": "Mow lawn"}
    try:
        response = requests.patch(apiUrl, json=todo)
        consoleInfo('PATCH', response.json())
        #{'userId': 1, 'id': 10, 'title': 'Mow lawn', 'completed': True}
    except:
        consoleError('Erro ao ler o Registro', response.status_code)

    pass

def deleteRecord(apiUrl):
    # se atualizou um registro armazenado no equipamento, atualiza a base de dados do Easy Access
    try:
        response = requests.delete(apiUrl)
        consoleInfo('DELETE', response.json())
    except:
        consoleError('Erro ao ler o Registro', response.status_code)

    pass
...

######################################## GERENCIAMENTO REMOTO DE PORTAS ######################################
def ManterPortasFechadas(ip, usr, pwd: str):
    urlApi = f'http://{ip}/ISAPI/AccessControl/RemoteControl/door/65535' # 65535 - refere-se a todas as portas
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    headers = {'contentType': 'application/xml'}
    body = '''
        <RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
            <cmd>alwaysClose</cmd>
        </RemoteControlDoor>
    '''.strip()

    try:
        response = requests.put(urlApi, auth=auth, headers=headers, data=body)
        MSG = 'Portas Fechadas'
        consoleInfo('*** Incialização', MSG)
        #Log.logging.info(f"Incialização - {MSG}")
    except Exception as E:
        response = None
        MSG = f'Erro de inicialização ao mater portas fechadas. {response.status_code} Erro:{str(E)}' 
        MostraMensagens(MSG, E)
    finally:
        #return response.text if response else None
        return True if response else False
...

# fechar porta 
def FecharPorta(ip, usr, pwd, door: str):
    #if not isSupportRemoteControlDoor(ACCESSCONTROL_CAPABILITIES):
    #    return False

    response = None
    door = 1 
    urlApi = f'http://{ip}/ISAPI/AccessControl/RemoteControl/door/{door}'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    headers = {'Content-type': 'application/xml'}
    body = '''
        <RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
            <cmd>close</cmd>
        </RemoteControlDoor>
    '''.strip()

    try:
        #print('Executando fecha porta')
        response = xmltodict.parse(requests.put(urlApi, auth=auth, headers=headers, data=body).text)
        #response = xmltodict.parse(response.text)
        statusCode = response['ResponseStatus']['statusCode']
        if (statusCode in ['0','1']):
            #Log.logging.info('Porta fechada com sucesso!')
            consoleInfo('Acesso', 'Fechado')
        else:
            print(f'statusCode {statusCode}')

        #consoleInfo(response['statusCode'], response)
        #Log.logging.info(f"Porta fechada - {door}")
    except Exception as E:
        print(f'E *** {E}')
        response = None
        MSG = f'Erro ao fechar a porta {door}. {response} Erro:{str(E)}' 
        MostraMensagens(MSG, E)
    finally:
        #print('o que está havendo?')
        return True if response else False

...
# abrir porta 
def AbrirPorta(ip, usr, pwd, door: str):
    if not isSupportRemoteControlDoor(ACCESSCONTROL_CAPABILITIES):
        return False

    door = 1
    urlApi = f'http://{ip}/ISAPI/AccessControl/RemoteControl/door/{door}'
    auth = requests.auth.HTTPDigestAuth(usr, pwd)
    headers = {'contentType': 'application/xml'}
    body = '''
        <RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
            <cmd>open</cmd>
        </RemoteControlDoor>
    '''.strip()

    try:
        response = xmltodict.parse(requests.put(urlApi, auth=auth, headers=headers, data=body))
        print(f'response.statusCode: {response['statusCode']}')
        if (response['statusCode'] in ['0','1']):
            MSG = f'Porta aberta com Sucesso! {door}'
            MostraMensagens(MSG)
        else:
            print(f'response.text: {response.text}')
            raise Exception

    except Exception as E:
        response = None
        MSG = f'Erro ao abrir a porta {door}. Exception: {E} | {response.status_code}: {response.json()}' 
        MostraMensagens(MSG, E)
    finally:
        #return response.text if response else None
        return True if response else False
...
##############################################################################################################
'''
/****** Script do comando SelectTopNRows de SSMS  ******/
SELECT TOP 1 DT_INICIO_ACESSO, DT_FIM_ACESSO
  FROM ACESSO
  where ID_PESSOA = 2 
  AND DT_EXCLUSAO IS NULL
  ORDER BY DT_ALTERACAO DESC
'''