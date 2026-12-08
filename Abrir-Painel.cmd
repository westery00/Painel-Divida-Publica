@echo off
setlocal
set "STREAMLIT_SERVER_SHOW_EMAIL_PROMPT=false"
title Painel da Divida Publica
pushd "%~dp0" || goto :erro
set "PAINEL_VENV=%LOCALAPPDATA%\PainelDP\env"
if exist "%PAINEL_VENV%\Scripts\python.exe" goto :dependencias
where py >nul 2>&1
if errorlevel 1 goto :python
py -3 -m venv "%PAINEL_VENV%" && goto :dependencias
:python
python -m venv "%PAINEL_VENV%" && goto :dependencias
echo Instale o Python 3.12 para Windows e abra este arquivo novamente.
start "" "https://www.python.org/downloads/windows/"
goto :erro
:dependencias
echo Preparando o painel. Na primeira abertura, aguarde a instalacao dos pacotes.
if not exist "%PAINEL_VENV%\painel-requisitos.txt" goto :instalar
fc /b requirements.txt "%PAINEL_VENV%\painel-requisitos.txt" >nul
if not errorlevel 1 goto :abrir
:instalar
"%PAINEL_VENV%\Scripts\python.exe" -m pip install -r requirements.txt || goto :erro
copy /y requirements.txt "%PAINEL_VENV%\painel-requisitos.txt" >nul || goto :erro
:abrir
echo Mantenha esta janela aberta enquanto usa o painel. Feche-a para encerrar.
"%PAINEL_VENV%\Scripts\python.exe" -m streamlit run src/main.py --server.address=127.0.0.1 --server.headless=false --browser.gatherUsageStats=false
if errorlevel 1 goto :erro
popd
exit /b 0
:erro
echo O painel nao iniciou. Confira a mensagem acima.
pause
exit /b 1
