@echo off
cls

set DESTINO=C:\EAAgent\
set EXE=.\build\exe.win-amd64-3.12\EAAgent.exe

::cxfreeze --script EAAgent.py --icon ecos.ico --base service
cxfreeze --script EAAgent.py --base=service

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

echo ***********
echo *** Fim ***
echo ***********