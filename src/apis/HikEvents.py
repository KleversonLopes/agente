'''
@autor: Kleverson C. Lopes
@data: 
'''
import json
from libs.notificacao import consoleInfo, consoleWarn, consoleError, send, sendMsgClient
from libs import EAlogging as Log
from apis import Hikvision
from data import EasyAccess

import data.parametros as Params

'''
Tabela de eventos encontrada na documentação do protocolo:
subEventType
https://tpp.hikvision.com/Wiki/ISAPI/Access%20Control%20on%20Person/GUID-079BE986-6D55-4F18-A4F2-A73DBD7442F9.html
104, 1031, 123, 126?
'''
EVENTOS = {
      21: 'Porta destrancada',
      22: 'Autenticações Múltiplas: Super Senha Autenticação Concluída',
      26: 'Impressão digital Correspondente',
      27: 'Impressão digital incompatível', # autenticação de biometria?
      28: 'Autenticação de Cartão e Impressão Digital Concluída',
      29: 'Autenticação de Cartão e Impressão Digital falhou',
      31: 'Permanecer fechado iniciado',
      32: 'Permanecer fechado parado',
      38: 'Biometria reconhecida',  # Biometria (impressão digital)
      39: 'Autenticação por Biometria falhou',
      75: 'Leitura facial reconhecida',
      76: 'Não é possível identificar pessoa - acesso negado',
      80: 'Falha no reconhecimento facial',
     112: 'Login remoto', # gerenciamento remoto de portas
     117: 'Falha na autenticação. Porta permanece no mesmo estado.', # verificar com suporte da HikVision o que significa
     155: 'Tipo de autenticação incompatível', #Leitura Biometria - Auteniticação Falhou mas achou o usuário
    1024: 'Conexão estabelecida',
    1025: 'Power off',
    1027: 'Zona restaurada',
    1028: 'Alarme de violação de zona',
    1031: 'desconhecido',
    1036: 'Alarme de Autenticação de Cartão com Falha Máxima',
}
...

def getAccessControllerEvent(DICIONARIO: dict):
    try:
        AccessControllerEvent = DICIONARIO['AccessControllerEvent']
    except KeyError as E:
        print("A chave 'subEventType' não existe no dicionário.", E)
    finally:
        return AccessControllerEvent if AccessControllerEvent else None
...


def TrataEvento(AccessControllerEvent: dict):
    RESPOSTA =  {}
    STATUS = 200

    subEventType = AccessControllerEvent['subEventType']
    ip = AccessControllerEvent['ip']
    ID_TERMINAL_ACESSO, NM_TERMINAL_ACESSO = EasyAccess.LerTerminalAcesso(ip) # pega a id e nome do terminal no EA para inserção de EVENTO
    AccessControllerEvent['door'] = ID_TERMINAL_ACESSO
    AccessControllerEvent['NM_TERMINAL_ACESSO'] = NM_TERMINAL_ACESSO

    Aviso = [f'Evento [{subEventType}]', f'Não registrado - Terminal: {ID_TERMINAL_ACESSO} = {ip}']

    if subEventType in EVENTOS:
        #if subEventType == 21:
        #    Evento_21(AccessControllerEvent)
        if subEventType == 38:  # Biometria de digital reconhecida
            RESPOSTA, STATUS = Evento_38(AccessControllerEvent)
        elif subEventType == 39:
            RESPOSTA, STATUS = Evento_39(AccessControllerEvent)
        elif subEventType == 75:
            RESPOSTA, STATUS = Evento_75(AccessControllerEvent)
        elif subEventType == 80:
            RESPOSTA, STATUS = Evento_80(AccessControllerEvent)
        elif subEventType == 155:
            RESPOSTA, STATUS = Evento_155(AccessControllerEvent)
        elif not subEventType in [117, 1025]: # 22, 27, 28, 
            Aviso = [f'Evento [{subEventType}]', f'{EVENTOS[subEventType]} - Terminal: {NM_TERMINAL_ACESSO} = {ip}']
            #Log.logging.warning(f'{Aviso[0]} - {Aviso[1]}')
            consoleInfo(Aviso[0], Aviso[1])
    else:
        #Log.logging.error(f'{Aviso[0]} - {Aviso[1]}')
        consoleError(Aviso[0], Aviso[1])
        print(f'=== AccessControllerEvent ===\n{AccessControllerEvent}\n')
        #print('\n', AccessControllerEvent)
    
    return RESPOSTA, STATUS
...


def Evento_21(AccessControllerEvent: dict): # abertura remota de porta
    ACESSO: dict = {
        "doorNo": AccessControllerEvent['doorNo'], # numero da porta acionada
        "door":  AccessControllerEvent['door']
    }

    EasyAccess.InsereTerminalAcesso(ACESSO)
...


def Evento_38(AccessControllerEvent: dict): # Biometria de digital reconhecida
    STATUS = 200
    RESPOSTA = {}
    SUBEVENTTYPE = int(AccessControllerEvent['subEventType'])

    ip  = AccessControllerEvent['ip']
    usr = AccessControllerEvent['usr']
    pwd = AccessControllerEvent['pwd']
    door = AccessControllerEvent['door']
    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']

    PESSOA: dict = {
        'id': AccessControllerEvent['employeeNoString'],
        'nome': AccessControllerEvent['name'],
        'tipo': AccessControllerEvent['userType'], # normal, visitor, blacklist
    }

    MSG = f'{EVENTOS[SUBEVENTTYPE]} - {PESSOA["id"]}: {PESSOA["nome"]} | Terminal: {NM_TERMINAL_ACESSO}'
    consoleInfo('Evento', MSG)
    sendMsgClient('Evento', MSG)
    #send(MSG)
    
    ResultSet = EasyAccess.LerPessoa(PESSOA['id'])
    if not ResultSet:
        EasyAccess.CadastrarPessoa(PESSOA) # se a pessoa não está registrada  no BD, cadastra-la
        ID_GRUPO_ACESSO = 1
    else:
        ID_GRUPO_ACESSO = ResultSet[2] # posição do campo no resultset
        FL_TIPO_ACESSO = ResultSet[17] # posição do campo no resultset

    PESSOA['ID_GRUPO_ACESSO'] = ID_GRUPO_ACESSO
    PESSOA['FL_TIPO_ACESSO'] = FL_TIPO_ACESSO

    ACESSO: dict = {
        'terminal': door,
        'forma': 'B' # leitura biometrica de digital
    }

    if SUBEVENTTYPE == 75: 
        ACESSO['forma'] = 'F' # leitura biometrica facial

    # verificar se é um evento de entrada ou saída da pessoa ( ler tabela de eventos pela pessoa )
    #   se for entrada valida acesso de entrada no banco de dados e grava evento de entrada
    #   se for saída valida permissão de saída no banco de dados e gera evento de saída permitida
    #evento = EasyAccess.LerEvento(PESSOA)
    #if evento == 2: # gerou um evento de saída para registrar na tabela EVENTO
    #    PERMITIDO = True
    #    TIPOEVENTO = evento
    #    #Hikvision.AbrirPorta(ip, usr, pwd, ACESSO['terminal'])
    #else: # não é uma baixa de uma entrada
    #    PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA)
    #    PERMITIDO = False
    #    #print(f'PERMITIDO {PERMITIDO} TIPOEVENTO {TIPOEVENTO}\n {ResultSet}')

    PERMITIDO, TIPOEVENTO = EasyAccess.LerAcesso(PESSOA)

    if not PERMITIDO:
        #print(f'vai fechar a porta')
        Hikvision.FecharPorta(ip, usr, pwd, ACESSO['terminal'])
    else:
        #print(f'vai abrir a porta')
        Hikvision.AbrirPorta(ip, usr, pwd, ACESSO['terminal'])

    RESPOSTA = MontaResposta(PERMITIDO, AccessControllerEvent)

    try:
        EasyAccess.InsereEvento(PESSOA, ACESSO, TIPOEVENTO)
    finally:
        return RESPOSTA, STATUS
...

def MontaResposta(PERMITIDO: int, AccessControllerEvent: dict):
    if PERMITIDO:
        RESPOSTA = {
            'RemoteControlDoor': {
                'cmd': 'open'
            } # Indica que o acesso foi concedido
        }
    else:
        RESPOSTA = {
            'RemoteControlDoor': {
                'cmd': 'alwaysClose'
            } # Indica que o acesso não foi concedido
        }
        
    return RESPOSTA
...

def Evento_39(AccessControllerEvent: dict): # Biometria não reconhecida
    ip  = AccessControllerEvent['ip']
    usr = AccessControllerEvent['usr']
    pwd = AccessControllerEvent['pwd']
    door = AccessControllerEvent['door']
    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']
    MSG = [f'EVENTO [39]:', f'{EVENTOS[39]}. Terminal: {NM_TERMINAL_ACESSO} | {ip}']
    #Log.logging.warning(f'{MSG[0]} - {MSG[1]}')
    consoleWarn(MSG[0], MSG[1])
    sendMsgClient(MSG[0], MSG[1])
    #send(f'{MSG[0]} - {MSG[1]}')
    Hikvision.FecharPorta(ip, usr, pwd, door)
    return {}, 200
...

def Evento_75(AccessControllerEvent: dict): # leitura biom=etrica facial reconhecida
    '''
    Sendo que a leitura facial foi reconhecida deve-se acessar o banco de dados, averiguar se a pessoa está cadastrada
    se não -> inserir no banco de dados as informações da pessoa extraídas por ISAPI, se for blacklist gravar informação de bloqueio
    se sim -> testar se entrada está permitida
    '''
    RESPOSTA, STATUS = Evento_38(AccessControllerEvent) # chama o tratamento do evento 38 que trata todos os eventos de biometria
    return RESPOSTA, STATUS
...

def Evento_80(AccessControllerEvent: dict): # Falha no reconhecimento facial
    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']
    MSG = [f"EVENTO [80]:", f"{EVENTOS[80]}. Terminal: {NM_TERMINAL_ACESSO}"]
    #Log.logging.warning(MSG)
    consoleWarn(MSG[0], MSG[1])
    sendMsgClient(MSG[0], MSG[1])
    #send(MSG)
    return {}, 200
...

def Evento_155(AccessControllerEvent: dict): # Tipo de autenticação incompatível
    NM_TERMINAL_ACESSO = AccessControllerEvent['NM_TERMINAL_ACESSO']
    VERIYFYNO = AccessControllerEvent['verifyNo']
    SERIALNO  = AccessControllerEvent['serialNo']
    ID        = AccessControllerEvent['employeeNoString']
    NOME      = AccessControllerEvent['name']
    TIPO      = AccessControllerEvent['userType']

    MSG = [f"EVENTO [155]", f"{EVENTOS[155]} para - {ID}: {NOME}. Terminal: {NM_TERMINAL_ACESSO}"]
    #Log.logging.warning(MSG)
    consoleWarn(MSG[0], MSG[1])
    sendMsgClient(MSG[0], MSG[1])
    #send(MSG)
    return {}, 200
...
