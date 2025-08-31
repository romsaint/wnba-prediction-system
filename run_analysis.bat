@echo off
echo 🏀 WNBA Analysis Runner
echo ============================================================

REM Check if API key is provided
if "%1"=="" (
    echo Usage: run_analysis.bat [API_KEY]
    echo Example: run_analysis.bat WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam
    echo.
    echo Running without API key (basic analysis only)...
    python tools/run_complete_analysis.py
) else (
    echo Running with API key: %1
    python tools/run_complete_analysis.py --api-key %1
)

echo.
echo ✅ Analysis complete!
echo 📁 Check results in: reports/upcoming/
echo 📊 Summary: reports/analysis_summary.json
pause
