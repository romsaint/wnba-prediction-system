@echo off
echo 🏀 WNBA UPCOMING MATCH REPORTS GENERATOR
echo ============================================
echo.

echo 📊 Generating complete upcoming match reports...
echo    - H2H analysis
echo    - Last 10 games statistics
echo    - Player statistics (last 10 games)
echo    - Predictions with odds
echo    - Comprehensive summaries
echo.

python generate_upcoming_reports.py

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ✅ SUCCESS: All upcoming match reports generated!
    echo.
    echo 📁 Reports saved to: reports\upcoming\
    echo.
    echo 📋 Each match report contains:
    echo    • h2h_report.md (Head-to-Head analysis)
    echo    • last10_home.md (Home team last 10 games)
    echo    • last10_away.md (Away team last 10 games)
    echo    • players_last10_home.md (Home team players last 10 games)
    echo    • players_last10_away.md (Away team players last 10 games)
    echo    • prediction.md (Comprehensive prediction with odds)
    echo    • all_stat.md (Complete summary with all data)
    echo    • CSV files with detailed player statistics
    echo.
    echo 🎯 Check reports\upcoming\ folder for all generated reports
) else (
    echo.
    echo ❌ ERROR: Failed to generate reports
    pause
    exit /b 1
)

pause
