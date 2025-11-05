'''
Constantes de serviço
KCL
10/04/2024
'''
HIKVISION = 'hikvision'
CONTROLID = 'controlid'
MARCAS = [HIKVISION, CONTROLID]

SQLITE = 'SQLITE'  # SQLite é a base de dados padrão do Python e possui suporte nativo no Tkinter
SQLSERVER =  'SQLSERVER'  # SQL Server é usado quando o projeto for migrar para outra plataforma (Windows)

# para manipular ações de CRUD no dispositivo de controle de acesso
CREATE = 'CREATE'
MODIFY = 'MODIFY'
DESTROY = 'DESTROY'

ENTRADA = 1
SAIDA = 2
ACESSOCONCLUIDOBILATERAL = 3
ACESSOCONCLUIDOENTRADA = 4
ACESSOCONCLUIDOSAIDA = 5
ACESSONAOCONCLUIDO = 6
BLOQUEADO = 55

SENTIDOGIROHORARIO = 'clockwise'
SENTIDOGIROANTIHORARIO = 'anticlockwise'
SENTIDOGIROBILATERAL = 'both'

'''
    Eventos para catraca IDBlock
    EVENT_TURN_LEFT: Confirmação de giro à esquerda, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
    EVENT_TURN_RIGHT: Confirmação de giro à direita, que poderá ser entrada ou saída dependendo do valor do parâmetro gateway.
    EVENT_GIVE_UP: Ocorre quando um usuário se identifica na catraca e tem seu acesso autorizado, porém não passa por ela, desistindo assim da realização do acesso/giro.
'''
EVENT_TURN_LEFT  = 'TURN LEFT'
EVENT_TURN_RIGHT = 'TURN RIGHT'
EVENT_GIVE_UP    = 'GIVE UP'

CATRA = 'catra'