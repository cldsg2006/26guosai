@echo off
chcp 65001 >nul
REM CMGNN Real Model Server Launcher
REM Must be run from: D:\Survey02\CMGNN\CMGNN
REM Usage: start_cmgnn_server.bat [port]

set PORT=8802
if not "%1"=="" set PORT=%1

echo ========================================
echo  CMGNN Real Model Inference Server
echo ========================================
echo  Port: %PORT%
echo.

REM Activate cmgnn conda environment
echo [Step 1/3] Activating cmgnn conda environment...
call conda activate cmgnn
if errorlevel 1 (
    echo [ERROR] Failed to activate cmgnn environment
    echo Please create it first: conda create -n cmgnn python=3.10
    echo Then: conda activate cmgnn
    echo Then: pip install torch torch_geometric fastapi uvicorn shapely pandas numpy
    pause
    exit /b 1
)

REM Check dependencies
echo [Step 2/3] Checking Python dependencies...
python -c "import torch; import torch_geometric; import fastapi; import uvicorn; print('  torch=%s, pyg=%s' %% (torch.__version__, torch_geometric.__version__))" 2>nul
if errorlevel 1 (
    echo [WARNING] Some dependencies missing. Running: pip install fastapi uvicorn shapely
    pip install fastapi uvicorn shapely -q
)

REM Start server
echo.
echo [Step 3/3] Starting CMGNN server on http://localhost:%PORT%
echo ========================================
python model_server.py %PORT%

pause
