@echo off
setlocal
set ROOT=%~dp0

:: Detection automatique du virtualenv s'il existe
set PYTHON_CMD=python
if exist "%ROOT%.venv\Scripts\python.exe" (
    set PYTHON_CMD="%ROOT%.venv\Scripts\python.exe"
)

:: Tous les arguments apres la commande sont transmis (%* garderait la commande)
set CMD=%1
set ARGS=
if "%1"=="" goto help
:collecte
shift
if "%~1"=="" goto lancer
set ARGS=%ARGS% %1
goto collecte
:lancer
if "%CMD%"=="go"     ( %PYTHON_CMD% "%ROOT%go.py"              %ARGS% & goto end )
if "%CMD%"=="chat"   ( %PYTHON_CMD% "%ROOT%scripts\chat.py"    %ARGS% & goto end )
if "%CMD%"=="quick"  ( %PYTHON_CMD% "%ROOT%scripts\quick.py"   %ARGS% & goto end )
if "%CMD%"=="config" ( %PYTHON_CMD% "%ROOT%scripts\config.py"  %ARGS% & goto end )
if "%CMD%"=="serve"  ( %PYTHON_CMD% "%ROOT%scripts\serve.py"   %ARGS% & goto end )
if "%CMD%"=="visual" ( %PYTHON_CMD% "%ROOT%scripts\serve.py"   visual %ARGS% & goto end )
if "%CMD%"=="token"  ( %PYTHON_CMD% "%ROOT%scripts\reset_token.py"    %ARGS% & goto end )
if "%CMD%"=="repair" ( %PYTHON_CMD% "%ROOT%src\bot_logger.py"   %ARGS% & goto end )
if "%CMD%"=="logs"   ( %PYTHON_CMD% "%ROOT%scripts\logs.py"     %ARGS% & goto end )
if "%CMD%"=="export" ( %PYTHON_CMD% "%ROOT%scripts\export.py"   %ARGS% & goto end )
if "%CMD%"=="sft"    ( %PYTHON_CMD% "%ROOT%src\sft_train.py"    %ARGS% & goto end )

echo  Commande inconnue : %CMD%
goto help

:help
echo.
echo   WishAI — Raccourcis
echo   -------------------
echo   ./wish go        Lance le menu principal
echo   ./wish chat      Interface de chat
echo   ./wish quick     Entrainement rapide (zero config)
echo   ./wish config    Gestion des modeles et donnees
echo   ./wish export    Exporter un modele (GGUF / ONNX)
echo   ./wish serve     Serveur local (dashboard / library)
echo   ./wish visual    Carte des mots d'une IA
echo   ./wish token     Reinitialise et reentrainer le tokenizer BPE
echo   ./wish repair    Verifie et repare les dependances cassees
echo   ./wish logs      Affiche les derniers logs du bot
echo   ./wish sft       Fine-tuning d'un modele deja entraine (instructions)
echo.

:end
endlocal
