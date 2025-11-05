pyinstaller --clean --hidden-import plyer.platforms.win.notification --hidden-import pystray --hidden-import pythonping --hidden-import pyodbc --hidden-import xmltodict -F .\EAAgent.py
cp -v .\dist\EAAgent.exe C:\EAAgent\
