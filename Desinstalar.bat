@echo off
rem ============================================================
rem  NEBELL - Desinstalador completo
rem
rem  Apaga DE VEZ a NEBELL e tudo que ela trouxe para a maquina:
rem    - esta pasta inteira (memoria.db, .venv, vozes, modelos whisper)
rem    - o Ollama e TODOS os modelos de IA baixados (pasta .ollama)
rem    - a regra de firewall da NEBELL (porta 8765, do ESP)
rem    - atalhos de inicializacao, se houver
rem
rem  NAO da para desfazer. Faca backup do que quiser guardar ANTES
rem  (principalmente o memoria.db, que sao as suas conversas).
rem
rem  Precisa de administrador (firewall e desinstalar o Ollama). Ele
rem  pede sozinho.
rem ============================================================

rem --- pede administrador e reabre elevado, se preciso ---
>nul 2>&1 net session
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

chcp 65001 >nul
title NEBELL - Desinstalar
set "PASTA=%~dp0"
if "%PASTA:~-1%"=="\" set "PASTA=%PASTA:~0,-1%"

echo.
echo ============================================================
echo   NEBELL - DESINSTALAR TUDO
echo ============================================================
echo.
echo  Isto vai APAGAR DE VEZ, sem como desfazer:
echo.
echo    - A NEBELL: a pasta  %PASTA%  inteira
echo        (inclui suas conversas em memoria.db, o .venv e as vozes)
echo    - O Ollama e TODOS os modelos de IA (pasta .ollama)
echo    - A regra de firewall da NEBELL (porta 8765)
echo    - Atalhos de inicializacao, se houver
echo.
echo  Faca backup do que quiser guardar ANTES (ex.: memoria.db).
echo.
set "RESP="
set /p "RESP=Para confirmar, digite  APAGAR  e aperte Enter: "
if /I not "%RESP%"=="APAGAR" (
  echo.
  echo  Cancelado. Nada foi apagado.
  echo.
  pause
  exit /b
)

echo.
echo  [1/6] Fechando a NEBELL e o Ollama...
taskkill /F /IM pythonw.exe      >nul 2>&1
taskkill /F /IM python.exe       >nul 2>&1
taskkill /F /IM "ollama app.exe" >nul 2>&1
taskkill /F /IM ollama.exe       >nul 2>&1

echo  [2/6] Apagando os modelos de IA do Ollama (.ollama)...
rmdir /S /Q "%USERPROFILE%\.ollama" 2>nul

echo  [3/6] Desinstalando o Ollama...
if exist "%LOCALAPPDATA%\Programs\Ollama\uninstall.exe" (
  "%LOCALAPPDATA%\Programs\Ollama\uninstall.exe" /S
)
if exist "%PROGRAMFILES%\Ollama\uninstall.exe" (
  "%PROGRAMFILES%\Ollama\uninstall.exe" /S
)
winget uninstall --silent --accept-source-agreements Ollama.Ollama >nul 2>&1
rmdir /S /Q "%LOCALAPPDATA%\Programs\Ollama" 2>nul
rmdir /S /Q "%PROGRAMFILES%\Ollama" 2>nul

echo  [4/6] Removendo a regra de firewall da NEBELL...
netsh advfirewall firewall delete rule name="NEBELL ESP 8765" >nul 2>&1

echo  [5/6] Removendo atalhos de inicializacao, se houver...
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\NEBELL.lnk" >nul 2>&1
del "%USERPROFILE%\Desktop\NEBELL.lnk" >nul 2>&1

echo  [6/6] Apagando a pasta da NEBELL...
echo.
echo  ============================================================
echo   Pronto. A NEBELL e o Ollama foram removidos.
echo  ============================================================
echo.
echo  Observacao: o Tesseract (OCR), se estava instalado, foi
echo  deixado - e um programa de uso geral. Para tirar tambem:
echo      winget uninstall UB-Mannheim.TesseractOCR
echo.
echo  Ao fechar esta janela, a pasta  %PASTA%  sera apagada.
echo.
pause

rem --- apaga a propria pasta por ultimo, ja de fora dela ---
cd /d "%PASTA%\.."
start "" /min cmd /c "timeout /t 2 /nobreak >nul & rd /s /q "%PASTA%""
exit
