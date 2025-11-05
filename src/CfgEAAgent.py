'''
aplicativo de suporte para configuração dos parametros do EAAgent
manutenção do arquivo EAAgent.json com informações dos dispositivos
{
    "devices": [
        {
            "marca": "",
            "enabled": false,
            "ip": "",
            "port": "",
            "usr": "",
            "pwd": "",
            "door": 0,
            "session": "",
            "serverId": [],
            "device_id": ""
        },
    ],
    "agent": {
        "host": "0.0.0.0",
        "port": "",
        "ip": "",
        "name": "",
        "ids": ""
    },
    "database": {
        "type": "SQLSERVER",
        "host": "DESKTOP-PC",
        "path": "",
        "name": "",
        "user": "",
        "pass": "",
        "odbcdriver": "{ODBC Driver 13 for SQL Server}"
    }
}

Lê o arquivo json para manipular via GUI em tkinter
'''
from tkinter import *

class Application:
    def __init__(self, master=None):
        self.widget1 = Frame(master)
        self.widget1.pack()
        self.msg = Label(self.widget1, text="Primeiro widget")
        self.msg["font"] = ("Calibri", "9", "italic")
        self.msg.pack ()
        self.sair = Button(self.widget1)
        self.sair["text"] = "Clique aqui"
        self.sair["font"] = ("Calibri", "9")
        self.sair["width"] = 10
        #self.sair['tip'] = 'Pressione aqui'
        self.sair.bind("<Button-1>", self.mudarTexto)
        self.sair.pack ()
    ...
    def mudarTexto(self, event):
        if self.msg["text"] == "Primeiro widget":
            self.msg["text"] = "O botão recebeu um clique"
        else:
            self.msg["text"] = "Primeiro widget"
        ...
    ...
...
Form = Tk('cfgAgent')
Form.title('Configurações para o Agent do Easy Access')
Form.geometry('600x400')
Application(Form)
Form.mainloop()


