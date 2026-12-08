@echo off
setlocal
set "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT=false"
title Painel da Divida Publica
pushd "%~dp0" || goto :erro
if exist ".venv\Scripts\python.exe" goto :dependencias
where py >nul 2>&1
if errorlevel 1 goto :python
py -3 -m venv ".venv" && goto :dependencias
:python
python -m venv ".venv" && goto :dependencias
echo Instale o Python 3.12 para Windows e abra este arquivo novamente.
start "" "https://www.python.org/downloads/windows/"
goto :erro
:dependencias
echo Preparando o painel. Na primeira abertura, aguarde a instalacao dos pacotes.
if not exist ".venv\painel-requisitos.txt" goto :instalar
fc /b requirements.txt ".venv\painel-requisitos.txt" >nul
if not errorlevel 1 goto :abrir
:instalar
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :erro
copy /y requirements.txt ".venv\painel-requisitos.txt" >nul || goto :erro
:abrir
echo Mantenha esta janela aberta enquanto usa o painel. Feche-a para encerrar.
".venv\Scripts\python.exe" -m streamlit run src/main.py --server.address=127.0.0.1 --server.headless=false --browser.gatherUsageStats=false
if errorlevel 1 goto :erro
popd
exit /b 0
:erro
echo O painel nao iniciou. Confira a mensagem acima.
pause
exit /b 1
