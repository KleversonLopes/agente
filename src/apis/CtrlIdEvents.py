'''
@autor: Kleverson C. Lopes
@data: 
'''
import json

from flask import jsonify
from libs.notificacao import consoleInfo, consoleWarn, consoleError, send, sendMsgClient
from libs import EAlogging as Log
from apis import ControlId
from data import EasyAccess
from libs.consts import CONTROLID, SAIDA, ENTRADA, BLOQUEADO, ACESSONAOCONCLUIDO, ACESSOCONCLUIDOSAIDA, ACESSOCONCLUIDOBILATERAL, ACESSOCONCLUIDOENTRADA, SENTIDOGIROBILATERAL, EVENT_GIVE_UP, CATRA

import data.parametros as Params
from PIL import Image

'''
Tabela de eventos
'''
EVENTOS = {
    3: 'Face não identificada - acesso negado', # Não há nenhuma pessoa na imagem ou a pessoa não está bem definida
    8: 'Reconhecimento facial', # facial, cartão e tag (chaveiro), qr-code geram o mesmo tipo de evento
    9: 'Reconhecimento de QR Code', # customização do desenvolvedor - não consta nos manuais da controlId
    88: 'Tag veicular reconhecida', # customização do desenvolvedor - não consta nos manuais da controlId
}

def getAccessControllerEvent(DICIONARIO: dict):
    try:
        AccessControllerEvent = DICIONARIO['AccessControllerEvent']
    except KeyError:
        print("A chave 'subEventType' não existe no dicionário.")
    finally:
        return AccessControllerEvent if AccessControllerEvent else None
...
######################################################################################
# recebe um DICIONARIO com o evento do dispositivo de controle de acesso
######################################################################################
def TrataEvento(AccessControllerEvent: dict):
    STATUS = 0
    RESPOSTA = {}

    if ('event' in AccessControllerEvent):
        EventType = int(AccessControllerEvent['event'][0]) # tipo do evento gerado pelo dispositivo

    ip = AccessControllerEvent['ip_addr']
    devices = Params.devices
    #consoleInfo('Teste de antena: ', devices)

    # consulta se dispositivo é uma antena
    antena = next((device['antena'] for device in devices if device['ip'] == ip), False)

    if antena:
        EventType = 88 # se o evento é gerado por uma antena uhf

    #print(f'===> EventType: {EventType}')
    ID_TERMINAL_ACESSO, NM_TERMINAL_ACESSO = EasyAccess.LerTerminalAcesso(ip) # pega a id do terminal no EA para inserção de EVENTO
    AccessControllerEvent['portal_id'][0] = ID_TERMINAL_ACESSO
    AccessControllerEvent['NM_TERMINAL_ACESSO'] = NM_TERMINAL_ACESSO
    DeviceId = AccessControllerEvent['device_id'][0] # ID do dispositivo que gerou o evento
    
    #devices = Params.devices
    #print(f'*** AccessControllerEvent\n{AccessControllerEvent}')
    #ip = next((device['ip'] for device in devices if device['device_id'] == DeviceId), None)
    #ip = None
    #for device in devices:
    #    if 'marca' in device and device['marca'] == CONTROLID:
    #        if 'device_id' in device and device['device_id'] == DeviceId:
    #            ip = device['ip']
    #            break

    Aviso = ['DISPOSITIVO', f'Evento [{EventType}]: Não registrado - Terminal {NM_TERMINAL_ACESSO} - [{ip}]']

    if EventType in EVENTOS:
        if EventType == 8: # leitura facial reconhecida
            RESPOSTA, STATUS = Event_8(AccessControllerEvent)
        elif EventType == 88: # tag veicular IDUHF
            RESPOSTA, STATUS = Event_88(AccessControllerEvent)
        elif not EventType in [22, 27, 28, 117, 1025]:
            Aviso = ['DISPOSTIVO', f'Evento [{EventType}]: {EVENTOS[EventType]} - Terminal {NM_TERMINAL_ACESSO} - {ip}']
            consoleInfo(Aviso[0], Aviso[1])
            sendMsgClient(Aviso[0], Aviso[1])
            send(f'{Aviso[0]}: {Aviso[1]}')
    else:
        consoleError(Aviso[0], Aviso[1])
        consoleError('AccessControllerEvent', AccessControllerEvent)
    
    return RESPOSTA, STATUS
...
################################################################################################################################
# IDFace
# o comportamento do dispositivo é igual tanto para facial, como para chaveiro e cartão - gera o mesmo tipo de evento
################################################################################################################################
GuardaPESSOA: dict
GuardaACESSO: dict
GuardaTIPOEVENTO: int

def Event_8(AccessControllerEvent: dict):
    STATUS = 200
    RESPOSTA = {}
    formaAcesso = 'F' # biometira facial
    
    if ('card_value' in AccessControllerEvent):
        if int(AccessControllerEvent['card_value'][0]) > 0: # se = 0 é leitura facial no dispositivo
            formaAcesso = 'C' # acesso por cartão/chaveiro/tag

    if ('qrcode_value' in AccessControllerEvent):
        if (AccessControllerEvent['qrcode_value'][0] > ''): # se = '' é leitura facial no dispositivo
            formaAcesso = 'Q' # acesso por QRCode

    #consoleInfo('TrataEvento Event_8 - AccessControllerEvent: ', AccessControllerEvent)

    ID_TERMINAL_ACESSO = AccessControllerEvent['portal_id'][0]
    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']
    deviceId = AccessControllerEvent['device_id'][0]

    componentId = None # para IDBlock Next
    if ('component_id' in AccessControllerEvent):
        componentId = int(AccessControllerEvent['component_id'][0]) # para IDBlock Next

    PESSOA: dict = {
        'id': AccessControllerEvent['user_id'][0],
        'nome': AccessControllerEvent['user_name'][0],
        'tipo': 'normal', # normal, visitor, blacklist
        'nrcartao':  AccessControllerEvent['card_value'][0] if formaAcesso == 'C' else None,
        'qrcode_value': AccessControllerEvent['qrcode_value'][0] if formaAcesso == 'Q' else None,
    }

    devices = Params.devices
    POSICAO = next((device['posicao'] for device in devices if device['device_id'] == deviceId), 'E')
    PESSOA['POSICAO'] = POSICAO # segundo o dispositivo, a pessoa está entrando ou saindo
    MODOACESSO = next((device['modo_acesso'] for device in devices if device['device_id'] == deviceId), 'sec_box')
    SENTIDOENTRADA = next((device['sentido_entrada'] for device in devices if device['device_id'] == deviceId), '')
    SENTIDOSAIDA = next((device['sentido_saida'] for device in devices if device['device_id'] == deviceId), '')

    AccessControllerEvent['modo_acesso']     = MODOACESSO # catra, door, sec_box
    AccessControllerEvent['sentido_entrada'] = SENTIDOENTRADA
    AccessControllerEvent['sentido_saida']   = SENTIDOSAIDA

    if formaAcesso == 'F':
        TITULO = EVENTOS[8]
    elif formaAcesso == 'Q':
        TITULO = EVENTOS[9]
    else:
        TITULO = 'Cartão/Chaveiro/Tag reconhecido'

    MSG = f'{TITULO} - {PESSOA["id"]}: {PESSOA["nome"]} [{NM_TERMINAL_ACESSO}] device: {deviceId} | component: {componentId}'
    consoleInfo('DISPOSITIVO', MSG)
    #sendMsgClient('DISPOSITIVO', MSG)
    #send(MSG)

    try:
        ResultSet = EasyAccess.LerPessoa(PESSOA['id'])
    except:
        consoleError('AGENTE', f'linha 144: Erro de exceção ao ler PESSOA')
        ResultSet = None

    if ResultSet == None:
        #EasyAccess.CadastrarPessoa(PESSOA) # se a pessoa não está registrada no BD, cadastra-la
        #ID_GRUPO_ACESSO = 1
        #FL_TIPO_ACESSO = 'P' # posição do campo no resultset
        TITULO = 'EASY ACCESS'
        MSG =  f'Pessoa não cadastrada no sistema - {PESSOA["id"]}: {PESSOA["nome"]}'
        consoleWarn(TITULO, MSG)
        sendMsgClient(TITULO, MSG)
        AccessControllerEvent['evento'] = BLOQUEADO
        RESPOSTA = MontaResposta(False, AccessControllerEvent)
        return RESPOSTA, STATUS
    else:
        consoleInfo('EASY ACCESS',f'Cadastro no sistema - {ResultSet[0]}: {ResultSet[3]}')
        ID_GRUPO_ACESSO = ResultSet[2]
        FL_TIPO_ACESSO = ResultSet[17] # posição do campo no resultset

    PESSOA['ID_GRUPO_ACESSO'] = ID_GRUPO_ACESSO
    PESSOA['FL_TIPO_ACESSO'] = FL_TIPO_ACESSO

    ACESSO: dict = {
        'terminal': ID_TERMINAL_ACESSO,
        'forma': formaAcesso
    }

    ####################################################################################################################
    # verificar qual foi o último evento, entrada ou saída, da pessoa ( ler tabela de eventos pela pessoa )
    #   se for entrada, valida acesso de entrada no banco de dados e grava evento de entrada
    #   se for saída, valida permissão de saída no banco de dados e gera evento de saída permitida
    ####################################################################################################################
    #consoleInfo('EASY ACCESS', 'Lendo evento')
    evento = EasyAccess.LerEvento(PESSOA=PESSOA)
    TIPOEVENTO = evento
    PERMITIDO = True
    PESSOA['evento'] = evento
    PESSOA['modo_acesso'] = MODOACESSO
    PESSOA['component_id'] = componentId

    #ip = next((device['ip'] for device in devices if device['device_id'] == deviceId), None)
    #session = next((device['session'] for device in devices if device['device_id'] == deviceId), None)

    ####################################################################################################################

    #if AccessControllerEvent['modo_acesso'] != CATRA:
    if componentId is None:
        if (evento == BLOQUEADO): # tentativa de entrada ou saída dupla gera bloqueio
            PERMITIDO = False
            TIPOEVENTO = evento
        elif (evento == SAIDA): # gerou um evento de saída para registrar na tabela EVENTO
            PERMITIDO = True
            TIPOEVENTO = evento
        elif (evento == ENTRADA):
            PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA=PESSOA)
            #print(f'PERMITIDO {PERMITIDO} TIPOEVENTO {TIPOEVENTO}\n {ResultSet}')
    
    ####################################################################################################################

    #if AccessControllerEvent['modo_acesso'] == CATRA:
    if not componentId is None:
        if componentId == 810373889: # leitor primário - entrada
            PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA=PESSOA)
        elif componentId == 810373890: # leitor secundário - saída
            PERMITIDO = True
            TIPOEVENTO = SAIDA

    ####################################################################################################################
    #consoleInfo('AGENTE', f'componentId : {componentId}')
    #consoleInfo('AGENTE', f'AccessControllerEvent : {AccessControllerEvent}')
    #PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA=PESSOA)

    AccessControllerEvent['evento'] = TIPOEVENTO # evento

    RESPOSTA = MontaResposta(PERMITIDO, AccessControllerEvent)
    #ControlId.RemoteUserAuthorization(ip, session, RESPOSTA)
    
    global GuardaPESSOA 
    global GuardaACESSO
    global GuardaTIPOEVENTO
    
    if not componentId is None: # só guarda os dados se for evento de catraca
        GuardaPESSOA     = PESSOA
        GuardaACESSO     = ACESSO
        GuardaTIPOEVENTO = TIPOEVENTO
    
    try:
        EasyAccess.InsereEvento(PESSOA, ACESSO, TIPOEVENTO)
    finally:
        return RESPOSTA, STATUS
...
def Event_9(AccessControllerEvent: dict):
    STATUS = 200
    RESPOSTA = {}
    formaAcesso = 'Q' # acesso por qr-code no leitor facial
    
    pass
...
########################################################################################################################################
# IDBlock [Next]
# trata o retorno da catraca IDBlock - se houve giro ou não
########################################################################################################################################
def Event_catra(request: dict):
    '''
        A catraca iDBlock e envia eventos de confirmação do giro. Os eventos possíveis são:

        EVENT_TURN_LEFT: Confirmação de giro à esquerda, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
        EVENT_TURN_RIGHT: Confirmação de giro à direita, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
        EVENT_GIVE_UP: Ocorre quando um usuário se identifica na catraca e tem seu acesso autorizado, porém não passa por ela, desistindo assim da realização do acesso/giro.
    '''
    # exemplo de request de evento
    '''
        {
        'event':{'type': 9, 
                 'name': 'GIVE UP', 
                 'time': 1738346056, 
                 'uuid': '621166d2'
                 },
        'device_id': 4408801109345216,
        'time': 1738346056
        }
    '''
    global GuardaPESSOA 
    global GuardaACESSO
    global GuardaTIPOEVENTO
    
    evento = request['event']
    try:
        #consoleInfo('AGENTE', f'Request Event_catra: {evento}')
        if not 'device_id' in request:
            consoleError('AGENTE', 'Request Event_catra - device_id não encontrado')
            return None, 400

        #TIPOEVENTO = GuardaTIPOEVENTO

        deviceId = request['device_id']
        devices = Params.devices
        POSICAO = next((device['posicao'] for device in devices if device['device_id'] == deviceId), 'A')
        #consoleInfo('AGENTE', f'DeviceId: {deviceId} - Posição: {POSICAO}')

        MSG = 'Sem mensagem.'

        if evento['name'] == EVENT_GIVE_UP:
            TIPOEVENTO = ACESSONAOCONCLUIDO # 6
            MSG = 'Usuário não passou pela catraca - timeout.'
        else:
            #if POSICAO == 'E':
            if int(GuardaPESSOA['component_id']) == 810373889: # leitor primario
                TIPOEVENTO = ACESSOCONCLUIDOENTRADA
                MSG = 'Entrada do usuário concluída.'
            #elif POSICAO == 'S':
            elif int(GuardaPESSOA['component_id']) == 810373890: # leitor secudário
                TIPOEVENTO = ACESSOCONCLUIDOSAIDA
                MSG = 'Saída do usuário concluída.'
            elif POSICAO == 'A':
                if GuardaTIPOEVENTO == ENTRADA: # 1
                    TIPOEVENTO = ACESSOCONCLUIDOENTRADA # 4
                    MSG = 'Entrada do usuário concluída.'
                elif GuardaTIPOEVENTO == SAIDA: # 2
                    TIPOEVENTO = ACESSOCONCLUIDOSAIDA # 5
                    MSG = 'Saída do usuário concluída.'
                else:    
                    TIPOEVENTO = ACESSOCONCLUIDOBILATERAL
                    MSG = 'Acesso bilateral do usuário concluído.'

        PESSOA = GuardaPESSOA
        ACESSO = GuardaACESSO

        consoleInfo('DISPOSITIVO', f'{evento['name']} - {MSG}')
        #consoleInfo('DISPOSITIVO', f'{evento['name']} - {MSG} - Component: {int(GuardaPESSOA['component_id'])} - TIPOEVENTO: {TIPOEVENTO}')
        #consoleInfo('AGENTE', f'GuardaPessoa [{GuardaPESSOA}]')
        #consoleInfo('AGENTE', f'GuardaAcesso [{GuardaACESSO}]')
        #consoleInfo('AGENTE', f'GuardaTIPOEVENTO: {GuardaTIPOEVENTO} - TIPOEVENTO: {TIPOEVENTO}')

        EasyAccess.InsereEvento(PESSOA, ACESSO, TIPOEVENTO)
    except Exception as E:
        consoleError('AGENTE', f'Event_catra Exception = {E}')
...
########################################################################################################################################
# IDUHF
# o dispositivo não gera numero de evento, o dicionario não retorna uma chave 'event', nem 'user_id', será usado a 'card_value'
########################################################################################################################################
def Event_88(AccessControllerEvent: dict):
    STATUS = 200
    RESPOSTA = {}
    formaAcesso = 'T' # tag veicular

    consoleInfo('TrataEvento Event_88 - AccessControllerEvent: ', AccessControllerEvent)

    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']
    door     = AccessControllerEvent['portal_id'][0] if AccessControllerEvent['portal_id'][0] > 0 else 1
    deviceId = AccessControllerEvent['device_id'][0]
    nrcartao = AccessControllerEvent['card_value'][0]

    EVENTO = 'Tag veicular reconhecida'

    nrAux1 = int(int(nrcartao) / 4294967296)
    nrAux2 = int(nrcartao) % 4294967296
    
    #print(f'*** nrAux1 {nrAux1} | nrAux2 {nrAux2}')
    WG  = f'{nrAux1},{nrAux2}'
    DEC = nrAux1 * 65536 + nrAux2
    HEX = hex(DEC).upper()
    #consoleInfo('Leitura de Tag', f'WG:{WG} - HEX:{HEX} - HEX[:2]:{HEX[2:]}')

    # para ler o easy access tenho que usar o valor hexadecimal a diretira do x, 
    # pegando por exemplo HEX:0x1469b9 pego 1469b9 para ler no banco de dados do EA
    # melhor usar uppercase para ler a chave no banco

    ResultSet = EasyAccess.LerVeiculoTag(HEX[2:])
    TamanhoNrCartao = len(ResultSet[1]) if ResultSet else 0
    TamanhoHex2 = len(HEX[2:])
    #print(f'Resultset veiculo: {ResultSet}')
    #print(f'TamanhoNrCartao: {TamanhoNrCartao}  TamanhoHex2:{TamanhoHex2}')
    if (ResultSet is None) or ((TamanhoNrCartao - 1) > TamanhoHex2):
        #EasyAccess.CadastrarPessoa(PESSOA) # se a pessoa não está registrada no BD, cadastra-la
        PERMITIDO = False
        consoleWarn('Tag Veicular não registrada no Sistema', f'WG: {WG} | DEC: {DEC} | HEX:{HEX[2:]}')
        #print(f'*** AccessControllerEvent ***\n{AccessControllerEvent}')
        RESPOSTA = MontaResposta(PERMITIDO, AccessControllerEvent)
        return RESPOSTA, STATUS
    
    VEICULO: dict = {
        'id': int(ResultSet[0]),
        'nrcartao': ResultSet[1],
        'placa': ResultSet[2],
        'marca': ResultSet[3],
        'cor': ResultSet[4],
        'modelo': ResultSet[5],
    }
    #print(f'Veiculo *** {VEICULO}')
    DSVEICULO = VEICULO['placa'] + ' - ' + VEICULO['marca'] + ' - ' + VEICULO['modelo'] + ' - ' + VEICULO['cor']

    PESSOA = {
        'id': int(ResultSet[6]),
        #'id': int(ResultSet[0]),
        'nome': ResultSet[7],
        #'nome': DSVEICULO, # ResultSet[2],
        'ID_GRUPO_ACESSO': int(ResultSet[8]),
        'FL_TIPO_ACESSO': ResultSet[9]
    }
    #print(f'Pessoa *** {PESSOA}')
    
    AccessControllerEvent['user_id'] = [VEICULO['id']]
    AccessControllerEvent['user_name'] = [DSVEICULO]

    #print(f'AccessControllerEvent *** {AccessControllerEvent}')
    ACESSO: dict = {
        'terminal': door,
        'forma': formaAcesso
    }

    MSG = f'{EVENTO} - {HEX[2:]} - {DSVEICULO} | Terminal: {NM_TERMINAL_ACESSO}'
    #Log.logging.info(MSG)
    consoleInfo('Evento', MSG)
    sendMsgClient('Evento', MSG)
    send(MSG)

    POSICAO = 'E' # posicao do dispositivo - se entrada [E] ou saida [S]

    devices = Params.devices
    # consulta posição do dispositivo - informada em EAAgent.json
    POSICAO = next((device['posicao'] for device in devices if device['device_id'] == deviceId), 'E')

    MODOACESSO = next((device['modo_acesso'] for device in devices if device['device_id'] == deviceId), 'door')
    SENTIDOENTRADA = next((device['sentido_entrada'] for device in devices if device['device_id'] == deviceId), '')
    SENTIDOSAIDA = next((device['sentido_saida'] for device in devices if device['device_id'] == deviceId), '')
    AccessControllerEvent['modo_acesso']     = MODOACESSO # catra, door, sec_box
    AccessControllerEvent['sentido_entrada'] = SENTIDOENTRADA
    AccessControllerEvent['sentido_saida']   = SENTIDOSAIDA

    VEICULO['POSICAO'] = POSICAO # segundo o dispositivo, o veículo está entrando ou saindo
    VEICULO['modo_acesso'] = MODOACESSO

    ####################################################################################################################
    # verificar qual foi o último evento, entrada ou saída, do veiculo ( ler tabela de eventos pelo veiculo )
    #   se for entrada, valida acesso de entrada no banco de dados e grava evento de entrada
    #   se for saída, valida permissão de saída no banco de dados e gera evento de saída permitida
    ####################################################################################################################
    #print(f'===> Ler evento')
    evento = EasyAccess.LerEvento(VEICULO=VEICULO)
    #print(f'===> evento: {evento}')

    #ip = next((device['ip'] for device in devices if device['device_id'] == deviceId), None)
    #session = next((device['session'] for device in devices if device['device_id'] == deviceId), None)

    if evento == SAIDA: # gerou um evento de saída para registrar na tabela EVENTO
        PERMITIDO = True
        TIPOEVENTO = evento
    else: # não é uma baixa de uma entrada
        #print(f'===> Ler acesso')
        PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA, VEICULO)

    #print(f'===> Insere evento: {evento}')
    EasyAccess.InsereEvento(PESSOA, ACESSO, TIPOEVENTO, VEICULO)

    AccessControllerEvent['isVeic'] = True # flag para indicar a forma de abertura door ou secbox, para IDUHF é door
    AccessControllerEvent['evento'] = evento

    RESPOSTA = MontaResposta(PERMITIDO, AccessControllerEvent)
    #ControlId.RemoteUserAuthorization(ip, session, RESPOSTA)

    return RESPOSTA, STATUS
...
#################################################################
# monta reposta para retornar para o dispositivo
#################################################################
def MontaResposta(PERMITIDO: int, AccessControllerEvent: dict):
    '''
        event = 6 - acesso negado
        event = 7 - acesso permitido
    '''
    event           = 7 if PERMITIDO else 6
    userName        = AccessControllerEvent['user_name'][0] if 'user_name' in AccessControllerEvent else ''
    userId          = int(AccessControllerEvent['user_id'][0]) if 'user_id' in AccessControllerEvent else 0
    portalId        = int(AccessControllerEvent['portal_id'][0])

    componentId     = None
    if 'component_id' in AccessControllerEvent:
        componentId = int(AccessControllerEvent['component_id'][0])

    userImage       = True if ('user_has_image' in AccessControllerEvent and AccessControllerEvent['user_has_image'][0] == '1') else False
    #duress          = AccessControllerEvent['duress'][0]
    message         = "Acesso permitido" if PERMITIDO else "Acesso negado"

    evento          = AccessControllerEvent['evento']
    if componentId == 810373889: # leitor primário - entrada
        evento = ENTRADA
    elif componentId == 810373890: # leitor secundário - saída
        evento = SAIDA
    
    modo_acesso     = AccessControllerEvent['modo_acesso']
    sentido_entrada = AccessControllerEvent['sentido_entrada']
    sentido_saida   = AccessControllerEvent['sentido_saida']

    #if modo_acesso == CATRA:
    #    consoleInfo('AGENTE', f'AccessControllerEvent: {AccessControllerEvent}')

    if 'isVeic' in AccessControllerEvent:
        actions = [{"action": "door", "parameters": "door=1"}] if PERMITIDO else []
    else:
        if evento == BLOQUEADO:
            actions = []
        elif modo_acesso == CATRA:
            #consoleInfo('AGENTE', f'evento: {evento} - componentId: {componentId}')
            allow = SENTIDOGIROBILATERAL
            if componentId == 810373889: # leitor primário - entrada
                allow = sentido_entrada
            elif componentId == 810373890: # leitor secundário - saída
                allow = sentido_saida
            actions = [{"action": "catra", "parameters": f"allow={allow}, reason=3"}] if PERMITIDO else []
        elif modo_acesso == 'sec_box':
            actions = [{"action": "sec_box", "parameters": "id=65793, reason=1"}] if PERMITIDO else []
        else:
            actions = [{"action": "door", "parameters": "door=1"}] if PERMITIDO else []

    RESPOSTA = {
        "result": {
            "event": event,
            "user_id": userId,
            "user_name": userName,
            "user_image": userImage,
            "portal_id": portalId,
            #"duress": duress,
            "message": message,
            "actions": actions,
        }
    }
    #if modo_acesso == CATRA:
    #    consoleInfo('AGENTE', f'Monta Resposta: {RESPOSTA}')
        
    return RESPOSTA
...

def ImagemUsuario(DICIONARIO: dict) -> dict: 
    idPessoa = DICIONARIO['user_id']
    ResultSet = EasyAccess.LerFotografia(idPessoa)
    if ResultSet is None:
        return
    
    CaminhoFoto = ResultSet[0]
    imagem = Image.open(CaminhoFoto)
    pass
...