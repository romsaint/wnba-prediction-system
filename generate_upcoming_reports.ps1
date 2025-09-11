# WNBA Upcoming Match Reports Generator
# PowerShell script to generate all upcoming match statistics

Write-Host "🏀 WNBA UPCOMING MATCH REPORTS GENERATOR" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor Green
Write-Host ""

Write-Host "📊 Generating complete upcoming match reports..." -ForegroundColor Yellow
Write-Host "   - H2H analysis" -ForegroundColor Cyan
Write-Host "   - Last 10 games statistics" -ForegroundColor Cyan
Write-Host "   - Player statistics (last 10 games)" -ForegroundColor Cyan
Write-Host "   - Predictions with odds" -ForegroundColor Cyan
Write-Host "   - Comprehensive summaries" -ForegroundColor Cyan
Write-Host ""

try {
    # Run the Python script
    python generate_upcoming_reports.py
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "✅ SUCCESS: All upcoming match reports generated!" -ForegroundColor Green
        Write-Host ""
        Write-Host "📁 Reports saved to: reports\upcoming\" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "📋 Each match report contains:" -ForegroundColor Cyan
        Write-Host "   • h2h_report.md (Head-to-Head analysis)" -ForegroundColor White
        Write-Host "   • last10_home.md (Home team last 10 games)" -ForegroundColor White
        Write-Host "   • last10_away.md (Away team last 10 games)" -ForegroundColor White
        Write-Host "   • players_last10_home.md (Home team players last 10 games)" -ForegroundColor White
        Write-Host "   • players_last10_away.md (Away team players last 10 games)" -ForegroundColor White
        Write-Host "   • prediction.md (Comprehensive prediction with odds)" -ForegroundColor White
        Write-Host "   • all_stat.md (Complete summary with all data)" -ForegroundColor White
        Write-Host "   • CSV files with detailed player statistics" -ForegroundColor White
        
        # Show created reports
        $upcomingDir = "reports\upcoming"
        if (Test-Path $upcomingDir) {
            $reports = Get-ChildItem -Path $upcomingDir -Directory
            if ($reports) {
                Write-Host ""
                Write-Host "🎯 Created $($reports.Count) match reports:" -ForegroundColor Green
                foreach ($report in $reports | Sort-Object Name) {
                    Write-Host "   • $($report.Name)" -ForegroundColor White
                }
            }
        }
    } else {
        Write-Host ""
        Write-Host "❌ ERROR: Failed to generate reports" -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
