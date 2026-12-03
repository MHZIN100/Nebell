@echo off
rem ============================================================
rem  NEBELL - Desinstalador completo
rem
rem  Remove DE VEZ a NEBELL e tudo que ela trouxe para a maquina:
rem    - esta pasta inteira (.venv, vozes, modelos whisper, config)
rem    - o Ollama e TODOS os modelos de IA baixados (pasta .ollama)
rem    - o Tesseract (OCR)
rem    - a regra de firewall da NEBELL (porta 8765, do ESP)
rem    - atalhos de inicializacao, se houver
rem
rem  Menu:
rem    [1] apaga TUDO, inclusive a memoria (memoria.db = suas conversas)
rem    [2] apaga tudo, MENOS a memoria (salva o memoria.db ao lado da
rem        pasta; a reinstalacao no mesmo lugar o traz de volta sozinha)
rem
rem  NAO da para desfazer. Precisa de administrador (ele pede sozinho).
rem  Escrito SEM blocos de parenteses de proposito: parenteses dentro de
rem  if()/else() fecham o bloco cedo no batch e matam o script.
rem ============================================================

rem --- pede administrador e reabre elevado, se preciso ---
>nul 2>&1 net session
if %errorlevel% equ 0 goto :JA_ADMIN
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b
:JA_ADMIN

chcp 65001 >nul
title NEBELL - Desinstalar
set "PASTA=%~dp0"
if "%PASTA:~-1%"=="\" set "PASTA=%PASTA:~0,-1%"
rem Guarda a memoria AO LADO da pasta da NEBELL (na pasta-mae).
for %%I in ("%PASTA%\..") do set "BKP=%%~fI\NEBELL-memoria-backup"

:MENU
cls
echo ============================================================
echo   NEBELL - DESINSTALAR
echo ============================================================
echo.
echo  Em qualquer opcao saem: a NEBELL, o Ollama e TODOS os modelos
echo  de IA, o Tesseract, a regra de firewall e os atalhos.
echo.
echo  Escolha:
echo.
echo    [1]  Apagar TUDO, INCLUSIVE a memoria - suas conversas
echo    [2]  Apagar tudo, MENOS a memoria - salva o memoria.db antes
echo    [0]  Cancelar
echo.
set "OP="
set /p "OP=Digite 1, 2 ou 0 e aperte Enter: "

if "%OP%"=="0" goto :CANCELAR
if "%OP%"=="1" set "GUARDAR=0"
if "%OP%"=="1" goto :CONFIRMAR
if "%OP%"=="2" set "GUARDAR=1"
if "%OP%"=="2" goto :CONFIRMAR
echo  Opcao invalida.
timeout /t 2 >nul
goto :MENU

:CONFIRMAR
echo.
if "%GUARDAR%"=="1" echo  Opcao 2: vou SALVAR a memoria em  %BKP%  e apagar o resto.
if "%GUARDAR%"=="0" echo  Opcao 1: vou apagar TUDO, inclusive suas conversas.
echo.
echo  Isso NAO da para desfazer.
echo.
set "RESP="
set /p "RESP=Para confirmar, digite  APAGAR  e aperte Enter: "
if /I not "%RESP%"=="APAGAR" goto :CANCELAR

echo.
echo  [1/7] Fechando a NEBELL e o Ollama...
taskkill /F /IM pythonw.exe      >nul 2>&1
taskkill /F /IM python.exe       >nul 2>&1
taskkill /F /IM "ollama app.exe" >nul 2>&1
taskkill /F /IM ollama.exe       >nul 2>&1

if "%GUARDAR%"=="1" goto :SALVAR_MEMORIA
echo  [2/7] A memoria NAO sera salva (opcao 1 escolhida).
goto :FIM_MEMORIA
:SALVAR_MEMORIA
echo  [2/7] Salvando a sua memoria em  %BKP% ...
mkdir "%BKP%" 2>nul
copy /Y "%PASTA%\memoria.db"     "%BKP%\" >nul 2>&1
copy /Y "%PASTA%\memoria.db-wal" "%BKP%\" >nul 2>&1
copy /Y "%PASTA%\memoria.db-shm" "%BKP%\" >nul 2>&1
:FIM_MEMORIA

echo  [3/7] Apagando os modelos de IA do Ollama...
rmdir /S /Q "%USERPROFILE%\.ollama" 2>nul

echo  [4/7] Desinstalando o Ollama...
if exist "%LOCALAPPDATA%\Programs\Ollama\uninstall.exe" "%LOCALAPPDATA%\Programs\Ollama\uninstall.exe" /S
if exist "%PROGRAMFILES%\Ollama\uninstall.exe" "%PROGRAMFILES%\Ollama\uninstall.exe" /S
winget uninstall --silent --accept-source-agreements Ollama.Ollama >nul 2>&1
rmdir /S /Q "%LOCALAPPDATA%\Programs\Ollama" 2>nul
rmdir /S /Q "%PROGRAMFILES%\Ollama" 2>nul

echo  [5/7] Desinstalando o Tesseract...
if exist "%PROGRAMFILES%\Tesseract-OCR\uninstall.exe" "%PROGRAMFILES%\Tesseract-OCR\uninstall.exe" /S
if exist "%ProgramFiles(x86)%\Tesseract-OCR\uninstall.exe" "%ProgramFiles(x86)%\Tesseract-OCR\uninstall.exe" /S
winget uninstall --silent --accept-source-agreements UB-Mannheim.TesseractOCR >nul 2>&1
rmdir /S /Q "%PROGRAMFILES%\Tesseract-OCR" 2>nul
rmdir /S /Q "%ProgramFiles(x86)%\Tesseract-OCR" 2>nul

echo  [6/7] Removendo a regra de firewall e os atalhos...
netsh advfirewall firewall delete rule name="NEBELL ESP 8765" >nul 2>&1
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\NEBELL.lnk" >nul 2>&1
del "%USERPROFILE%\Desktop\NEBELL.lnk" >nul 2>&1

echo  [7/7] Apagando a pasta da NEBELL...
echo.
echo ============================================================
echo   Pronto. NEBELL, Ollama, modelos e Tesseract removidos.
if "%GUARDAR%"=="1" echo   Sua memoria foi salva em: %BKP%
echo ============================================================
echo.
echo  Ao fechar esta janela, a pasta  %PASTA%  sera apagada.
echo.
pause

rem --- apaga a propria pasta por ultimo, ja de fora dela ---
cd /d "%PASTA%\.."
start "" /min cmd /c "timeout /t 2 /nobreak >nul & rd /s /q "%PASTA%""
exit

:CANCELAR
echo.
echo  Cancelado. Nada foi apagado.
echo.
pause
exit /b
