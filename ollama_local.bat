@echo off
setlocal
if not exist "%~dp0.local\ollama\ollama.exe" (
    echo The project-local Ollama runtime is missing. See docs\PROFILES_AND_OLLAMA.md.
    exit /b 1
)
set "OLLAMA_HOST=127.0.0.1:11434"
set "OLLAMA_MODELS=%~dp0.local\ollama-models"
set "OLLAMA_NUM_PARALLEL=1"
set "OLLAMA_MAX_LOADED_MODELS=1"
"%~dp0.local\ollama\ollama.exe" %*
exit /b %errorlevel%
