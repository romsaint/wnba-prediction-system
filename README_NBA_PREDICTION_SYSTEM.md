# 🏀 NBA Prediction System with Odds Integration

## 📋 Overview

The NBA Prediction System with Odds Integration is a comprehensive, production-ready system that combines machine learning predictions with real-time bookmaker odds to provide accurate NBA betting insights. The system generates predictions for match winners and over/under totals (161.5 points) while integrating live odds data from The Odds API.

## ✨ Key Features

- **ML-Powered Predictions**: Advanced machine learning models for winner and totals predictions
- **Real-Time Odds**: Integration with The Odds API for live bookmaker odds
- **Comprehensive Logging**: Detailed logging of all API calls, errors, and processing steps
- **JSON Storage**: Persistent storage with timestamps and append-only functionality
- **REST API**: FastAPI-based REST API for real-time access
- **Date Range Support**: Generate predictions for user-specified date ranges
- **Confidence Levels**: Automatic confidence assessment based on prediction probabilities
- **Error Handling**: Robust error handling with fallback mechanisms

## 🏗️ System Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   NBA Data     │    │   Feature        │    │   ML Models     │
│   Fetcher      │───▶│   Engineering    │───▶│   (XGBoost/     │
│   (balldontlie)│    │                  │    │    LightGBM)    │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Odds Manager  │    │   Prediction     │    │   JSON Storage  │
│   (The Odds    │    │   Orchestrator   │    │   & Logging     │
│    API)        │    │                  │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

## 📦 Installation

### Prerequisites

- Python 3.8+
- pip package manager

### Dependencies

```bash
# Install required packages
pip install -r requirements_nba.txt
```

### Environment Variables

Create a `.env` file with your API keys:

```bash
# The Odds API (required for odds data)
ODDS_API_KEY=your_odds_api_key_here

# balldontlie API (optional, has free tier)
BALLDONTLIE_API_KEY=your_balldontlie_api_key_here
```

## 🚀 Quick Start

### 1. Command Line Usage

Generate predictions for a specific date range:

```bash
python nba_prediction_with_odds.py --start-date 2025-08-25 --end-date 2025-08-31
```

View predictions summary:

```bash
python nba_prediction_with_odds.py --start-date 2025-08-25 --end-date 2025-08-31 --summary
```

### 2. Python API Usage

```python
from nba_prediction_with_odds import NBAPredictionWithOdds
from datetime import datetime

# Initialize system
system = NBAPredictionWithOdds()

# Generate predictions
start_date = datetime(2025, 8, 25)
end_date = datetime(2025, 8, 31)
predictions = system.generate_predictions_for_date_range(start_date, end_date)

# Get summary
summary = system.get_predictions_summary()
print(f"Generated {len(predictions)} predictions")
```

### 3. REST API Usage

Start the FastAPI server:

```bash
python nba_prediction_api.py
```

Access the API:

- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Generate Predictions**: POST http://localhost:8000/predictions/generate
- **Get Predictions**: GET http://localhost:8000/predictions
- **Get Summary**: GET http://localhost:8000/predictions/summary

## 📊 Data Structure

### Prediction Object

Each prediction includes:

```json
{
  "timestamp": "2025-08-24T12:00:00Z",
  "date": "2025-08-25",
  "home_team": "Lakers",
  "away_team": "Warriors",
  "predicted_winner": "Lakers",
  "winner_probability": 0.648,
  "over_under_161_5": "Under",
  "over_probability": 0.475,
  "under_probability": 0.525,
  "bookmaker_odds": {
    "home_moneyline": 1.80,
    "away_moneyline": 2.10,
    "over_161_5": 1.95,
    "under_161_5": 1.85,
    "odds_source": "The Odds API",
    "last_updated": "2025-08-24T12:00:00Z"
  },
  "game_id": "12345",
  "confidence_level": "Medium"
}
```

### JSON Storage Format

```json
{
  "metadata": {
    "created_at": "2025-08-24T12:00:00Z",
    "version": "1.0.0",
    "description": "NBA Predictions with Bookmaker Odds",
    "last_updated": "2025-08-24T12:00:00Z",
    "total_predictions": 15
  },
  "predictions": [
    // Array of prediction objects
  ]
}
```

## 🔧 Configuration

### System Configuration

```python
config = {
    "ODDS_API_KEY": "your_api_key",
    "CACHE_DIR": "data/cache",
    "CACHE_TTL_HOURS": 1,
    "LOG_LEVEL": "INFO"
}

system = NBAPredictionWithOdds(config)
```

### Logging Configuration

Logs are automatically created in the `logs/` directory with timestamps:

```
logs/
├── nba_predictions_20250824_120000.log
├── nba_predictions_20250824_130000.log
└── ...
```

## 📈 API Endpoints

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API information and version |
| `/health` | GET | System health check |
| `/predictions/generate` | POST | Generate predictions for date range |
| `/predictions` | GET | Retrieve stored predictions |
| `/predictions/summary` | GET | Get prediction statistics |
| `/predictions/latest` | GET | Get most recent predictions |
| `/teams` | GET | List all NBA teams |
| `/schedule` | GET | Get NBA schedule for date range |
| `/odds/{home_team}/{away_team}` | GET | Get odds for specific matchup |
| `/predictions/clear` | DELETE | Clear all stored predictions |

### Example API Calls

#### Generate Predictions

```bash
curl -X POST "http://localhost:8000/predictions/generate" \
     -H "Content-Type: application/json" \
     -d '{
       "start_date": "2025-08-25",
       "end_date": "2025-08-31"
     }'
```

#### Get Predictions

```bash
curl "http://localhost:8000/predictions?start_date=2025-08-25&end_date=2025-08-31&limit=10"
```

#### Get Odds

```bash
curl "http://localhost:8000/odds/Lakers/Warriors?game_date=2025-08-25"
```

## 🧪 Testing

### Run Tests

```bash
# Run all tests
pytest test_nba_prediction_system.py -v

# Run specific test class
pytest test_nba_prediction_system.py::TestNBAPredictionWithOdds -v

# Run with coverage
pytest test_nba_prediction_system.py --cov=nba_prediction_with_odds --cov-report=html
```

### Test Coverage

The test suite covers:

- **Unit Tests**: Individual component testing
- **Integration Tests**: End-to-end system testing
- **Error Handling**: API failures and edge cases
- **Data Validation**: Input/output validation
- **Mock Testing**: External API mocking

## 📁 Project Structure

```
├── nba_prediction_with_odds.py      # Main prediction system
├── nba_prediction_api.py            # FastAPI REST API
├── test_nba_prediction_system.py    # Comprehensive test suite
├── requirements_nba.txt              # Python dependencies
├── README_NBA_PREDICTION_SYSTEM.md  # This documentation
├── src/                             # Source code modules
│   ├── nba_data_fetcher.py         # NBA data fetching
│   ├── nba_feature_engineering.py  # Feature engineering
│   ├── nba_ml_trainer.py          # ML model training
│   └── odds_manager.py             # Odds API integration
├── data/                            # Data storage
│   ├── nba_predictions_with_odds.json  # Predictions storage
│   ├── processed/                   # Processed data
│   └── cache/                       # API response cache
├── models/                          # Trained ML models
│   └── nba/                        # NBA-specific models
├── logs/                            # System logs
└── reports/                         # Generated reports
```

## 🔍 Feature Engineering

The system creates comprehensive features including:

- **Team Performance**: Historical win rates, scoring averages
- **Recent Form**: Last N games performance
- **Head-to-Head**: Historical matchup statistics
- **Venue Factors**: Home/away performance
- **Player Statistics**: Key player availability and performance
- **Advanced Metrics**: Pace, efficiency ratings, etc.
- **Temporal Features**: Season timing, rest days, etc.

## 🤖 Machine Learning Models

### Model Types

- **Winner Prediction**: XGBoost/LightGBM for game outcomes
- **Totals Prediction**: Regression models for over/under
- **Ensemble Methods**: Voting classifiers for improved accuracy

### Training Pipeline

1. **Data Collection**: Historical NBA data from balldontlie API
2. **Feature Engineering**: Comprehensive feature creation
3. **Model Training**: Automated hyperparameter optimization with Optuna
4. **Validation**: Cross-validation and performance metrics
5. **Model Persistence**: Trained models saved for inference

## 📊 Performance Metrics

The system tracks:

- **Accuracy**: Prediction correctness
- **Precision/Recall**: Model performance metrics
- **Confidence Levels**: Prediction reliability
- **API Response Times**: External service performance
- **Error Rates**: System reliability metrics

## 🚨 Error Handling

### Fallback Mechanisms

- **Odds API Unavailable**: Stores "NA" values with timestamps
- **ML Model Failures**: Returns default probabilities
- **Data Fetching Errors**: Graceful degradation with logging
- **Rate Limiting**: Automatic API call throttling

### Logging

All errors are logged with:

- Timestamp and severity level
- Error context and stack traces
- API response details
- User action information

## 🔒 Security Considerations

- **API Key Management**: Environment variable storage
- **Rate Limiting**: Prevents API abuse
- **Input Validation**: Sanitizes all user inputs
- **Error Sanitization**: Prevents information leakage

## 📈 Monitoring & Maintenance

### Health Checks

- **Component Status**: All system components monitored
- **API Connectivity**: External service availability
- **Model Performance**: Prediction accuracy tracking
- **Storage Health**: File system and data integrity

### Performance Optimization

- **Caching**: API response caching with TTL
- **Batch Processing**: Efficient bulk prediction generation
- **Memory Management**: Optimized data structures
- **Async Operations**: Non-blocking API calls

## 🚀 Deployment

### Production Deployment

```bash
# Install production dependencies
pip install -r requirements_nba.txt

# Set environment variables
export ODDS_API_KEY="your_production_key"
export LOG_LEVEL="WARNING"

# Run API server
python nba_prediction_api.py --host 0.0.0.0 --port 8000
```

### Docker Deployment

```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements_nba.txt .
RUN pip install -r requirements_nba.txt

COPY . .
EXPOSE 8000

CMD ["python", "nba_prediction_api.py"]
```

## 🤝 Contributing

### Development Setup

1. Fork the repository
2. Create a feature branch
3. Install development dependencies
4. Run tests before committing
5. Submit a pull request

### Code Standards

- **PEP 8**: Python style guide compliance
- **Type Hints**: Full type annotation
- **Documentation**: Comprehensive docstrings
- **Testing**: Minimum 90% test coverage

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

### Common Issues

1. **API Key Errors**: Verify environment variables
2. **Model Loading Failures**: Check models directory
3. **Rate Limiting**: Reduce API call frequency
4. **Memory Issues**: Optimize batch sizes

### Getting Help

- **Documentation**: Check this README first
- **Issues**: GitHub issue tracker
- **Logs**: Check logs directory for errors
- **API Status**: Verify external service availability

## 🔮 Future Enhancements

- **Real-time Updates**: WebSocket support for live predictions
- **Advanced Analytics**: Betting edge calculations
- **Mobile App**: React Native mobile application
- **Machine Learning**: Deep learning model integration
- **Multi-sport Support**: Expand beyond NBA
- **Social Features**: User prediction sharing

---

**Built with ❤️ for NBA betting enthusiasts**

*Last updated: August 24, 2025*
