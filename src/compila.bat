@echo off
cls

set DESTINO=C:\EAAgent\
set EXE=.\dist\EAAgent.exe
:: parametros para o pyinstaller
:: --onefile - gerar um arquivo unico
:: --windowed - sem janela de console
:: --clean - limpa o cache para recompilar

pyinstaller --onefile --clean --hidden-import plyer.platforms.win.notification --hidden-import pystray --hidden-import pythonping --hidden-import pyodbc --hidden-import xmltodict -F .\EAAgent.py
::pyinstaller --onefile --clean --windowed --hidden-import plyer.platforms.win.notification --hidden-import pystray --hidden-import pythonping --hidden-import pyodbc --hidden-import xmltodict -F .\EAAgent.py
::pyinstaller --onefile --clean --hidden-import pyodbc --hidden-import xmltodict EAAgent.py

if exist %EXE% (
    echo *
    echo **
    echo *** Copiando %EXE% para %DESTINO%
    echo **
    copy %EXE% %DESTINO%
) else (
    echo *
    echo **
    echo *** Arquivo não encontrado: %EXE%
    echo **
)

::copy .\EAAgent.json C:\EAAgent\
::copy .\templates\index.html c:\EAAgent\templates
::copy EAAgent.json  C:\EAAgent\

echo ***********
echo *** Fim ***
echo ***********