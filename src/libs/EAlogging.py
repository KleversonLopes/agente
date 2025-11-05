###################################################################
# Rotina para gravação do arquivo de logs do Agente Easy Access
# Autor: Kleverson C. Lopes
###################################################################
import logging
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime
import data.parametros as Params
import requests
#from libs.notificacao import consoleInfo, consoleError, consoleWarn


#logging.basicConfig(
#    filename = f'./EAAgent.{datetime.now().date()}.log',
#    level = logging.INFO,
#    format = '%(asctime)s [%(levelname)s]: %(message)s',
#)

class CustomTimedRotatingFileHandler(TimedRotatingFileHandler):
    def doRollover(self):
        super().doRollover()
        self.emit(logging.makeLogRecord({'msg': 'LOG: Reinicio programado. Aguardando Eventos.', 'levelname': 'INFO', 'levelno': logging.INFO}))
        #self.emit(logging.makeLogRecord({'msg': f'AGENTE LOG: {urlApi}', 'levelname': 'WARN', 'levelno': logging.WARN}))
        #response = Reconecta()
        #self.emit(logging.makeLogRecord({'msg': f'AGENTE LOG: {response}', 'levelname': 'WARN', 'levelno': logging.WARN}))


# Configuração do logger
logger = logging.getLogger('EAAgent')
logger.setLevel(logging.INFO)

# Configuração do handler para rotação diária
handler = CustomTimedRotatingFileHandler(
    filename = './EAAgent.log',
    when='midnight',
    interval=1,
    backupCount=30,  # Quantidade de backups que você deseja manter
)
handler.suffix = '%Y-%m-%d'  # Sufixo para o nome do arquivo de log
handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s]: %(message)s'))

# Adicionando o handler ao logger
logger.addHandler(handler)

urlApi = f'http://{Params.agentIp}:{Params.port}/reconecte'
header = {"contentType": 'application/json',}

#def Reconecta():
#    try:
#        logger.info(f'AGENTE LOG: Execução de Reconecta()')
#        response = requests.post(url=urlApi)#, headers=header)
#    except Exception as e:
#        logger.error(f'AGENTE LOG: {e}')
#        response = str(e)
#    finally:
#        logger.warning(f'AGENTE LOG: {response}')
#        return response
