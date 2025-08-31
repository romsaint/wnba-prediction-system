# PowerShell script to install wehoop R package
# Run this script as Administrator

Write-Host "🏀 Installing wehoop R package..." -ForegroundColor Green

# Check if R is installed
try {
    $rVersion = R --version 2>&1
    Write-Host "✅ R is installed: $rVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ R is not installed. Please install R first from https://cran.r-project.org/" -ForegroundColor Red
    exit 1
}

# Create a user library directory if it doesn't exist
$userLib = "$env:USERPROFILE\Documents\R\win-library\4.5"
if (!(Test-Path $userLib)) {
    New-Item -ItemType Directory -Path $userLib -Force
    Write-Host "✅ Created user library directory: $userLib" -ForegroundColor Green
}

# Install wehoop to user library
Write-Host "📦 Installing wehoop package..." -ForegroundColor Yellow
Rscript -e "install.packages('wehoop', lib='$userLib', repos='https://cran.rstudio.com/')"

# Test installation
Write-Host "🧪 Testing wehoop installation..." -ForegroundColor Yellow
Rscript -e "library(wehoop); cat('✅ wehoop installed successfully!\n')"

Write-Host "🎉 wehoop installation complete!" -ForegroundColor Green
Write-Host "You can now use wehoop functions in your WNBA analysis." -ForegroundColor Cyan
