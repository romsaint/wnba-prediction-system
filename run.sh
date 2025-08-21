#!/bin/bash

# WNBA Betting Prediction System - Run Script

echo "🏀 WNBA Betting Prediction System"
echo "=================================="

# Проверяем наличие Python
if ! command -v python &> /dev/null; then
    echo "❌ Python not found. Please install Python 3.10+"
    exit 1
fi

# Проверяем версию Python
python_version=$(python -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
required_version="3.10"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Python $required_version+ required, found $python_version"
    exit 1
fi

echo "✅ Python $python_version found"

# Создаем виртуальное окружение если не существует
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python -m venv venv
fi

# Активируем виртуальное окружение
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Устанавливаем зависимости
echo "📚 Installing dependencies..."
pip install -r requirements.txt

# Проверяем наличие .env файла
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found. Please copy env.example to .env and configure your API key"
    echo "   cp env.example .env"
    echo "   # Edit .env and add your THEODDS_API_KEY"
    exit 1
fi

echo "✅ Configuration found"

# Показываем меню
echo ""
echo "Choose an action:"
echo "1. Fetch data (2020-today)"
echo "2. Create features"
echo "3. Train models"
echo "4. Make predictions"
echo "5. Run backtest"
echo "6. Run all tests"
echo "7. Exit"

read -p "Enter your choice (1-7): " choice

case $choice in
    1)
        echo "📥 Fetching WNBA data..."
        python src/fetch_data.py --from 2020-01-01 --to today --fetch-odds
        ;;
    2)
        echo "🔧 Creating features..."
        if [ -f "data/processed/wnba_games.csv" ]; then
            python src/features.py --input data/processed/wnba_games.csv
        else
            echo "❌ No games data found. Please run fetch data first."
        fi
        ;;
    3)
        echo "🤖 Training models..."
        if [ -f "data/processed/wnba_features.csv" ]; then
            python src/train.py --start 2020-01-01 --end 2024-12-31
        else
            echo "❌ No features data found. Please run create features first."
        fi
        ;;
    4)
        echo "🔮 Making predictions..."
        python src/predict.py --today
        ;;
    5)
        echo "📊 Running backtest..."
        python src/backtest.py --start 2020-01-01 --end 2024-12-31
        ;;
    6)
        echo "🧪 Running tests..."
        python -m pytest tests/ -v
        ;;
    7)
        echo "👋 Goodbye!"
        exit 0
        ;;
    *)
        echo "❌ Invalid choice. Please enter 1-7."
        exit 1
        ;;
esac

echo ""
echo "✅ Action completed!"
echo "Check the logs and output files for results."
