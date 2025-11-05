##################################################################################################################
# este script é responsável para reiniciar o servidor flask já em execução, dispara pela rota /restart no API
# acionada pelo browser em uso 
# KCL - 14/06/2024
##################################################################################################################
import os
import signal
import subprocess
import time
import sys

def restart_flask_app(PID: str):
    if PID:
        os.kill(int(PID), signal.SIGINT)  # Enviar sinal de término ao processo Flask
        time.sleep(3)  # Aguardar o servidor Flask encerrar

    # Reiniciar o servidor Flask
    subprocess.Popen(["python", "-m", "EAAgent"])

if __name__ == '__main__':
    restart_flask_app(sys.argv[1])
