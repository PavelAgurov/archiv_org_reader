@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%"

if not exist ".venv\Scripts\activate.bat" (
  echo [ERROR] Virtual environment not found: .venv\Scripts\activate.bat
  echo Create it first, for example: py -3 -m venv .venv
  popd
  exit /b 1
)

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
  echo [ERROR] Python not found in venv: %PYTHON_EXE%
  popd
  exit /b 1
)

set "CONFIG_FILE=config.yaml"
if not "%~1"=="" (
  if exist "%~1" (
    set "CONFIG_FILE=%~1"
    shift
  )
)

call "%PYTHON_EXE%" "rss_arxivorg.py" "%CONFIG_FILE%"
set "EXIT_CODE=%ERRORLEVEL%"

popd
exit /b %EXIT_CODE%
@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%"

if not exist ".venv\Scripts\activate.bat" (
  echo [ERROR] Virtual environment not found: .venv\Scripts\activate.bat
  echo Create it first, for example: py -3 -m venv .venv
  popd
  exit /b 1
)

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
  echo [ERROR] Python not found in venv: %PYTHON_EXE%
  popd
  exit /b 1
)

set "CONFIG_FILE=config.yaml"
if not "%~1"=="" (
  if exist "%~1" (
    set "CONFIG_FILE=%~1"
    shift
  )
)

set "EXTRA_ARGS="
:collect_args
if "%~1"=="" goto run_script
set "EXTRA_ARGS=%EXTRA_ARGS% %1"
shift
goto collect_args

:run_script
call "%PYTHON_EXE%" "rss_arxivorg.py" --config "%CONFIG_FILE%" %EXTRA_ARGS%
set "EXIT_CODE=%ERRORLEVEL%"

popd
exit /b %EXIT_CODE%
