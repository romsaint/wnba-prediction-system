# NBA Prediction System v2.0

## 🏀 Advanced NBA Betting Prediction System with balldontlie Integration

A comprehensive, production-ready NBA prediction system that fixes critical date handling issues and provides maximum prediction accuracy through advanced AI-driven analytics.

## 🚀 Key Features

### ✅ **Critical Fix: Date Handling**
- **User-specified date ranges** instead of always using current date
- **Proper date validation** ensuring predictions match requested ranges exactly
- **No more incorrect date forecasts** - system respects your input dates

### 🎯 **Advanced Prediction Models**
- **Match Winner Classification** with XGBoost + LightGBM ensemble
- **Over/Under 161.5 Totals** binary classification
- **Automated hyperparameter optimization** using Optuna
- **Feature importance analysis** for model interpretability

### 📊 **Comprehensive Data Integration**
- **balldontlie API** integration for NBA teams, players, and stats
- **Advanced feature engineering** (100+ statistical features)
- **Local caching system** with configurable TTL
- **Rate limiting** to respect API constraints

### 🔧 **Production-Ready Architecture**
- **FastAPI REST API** with real-time predictions
- **Modular design** for easy maintenance and scaling
- **Comprehensive error handling** and logging
- **Health check endpoints** for monitoring

## 🏗️ System Architecture

```
NBA Prediction System
├── EnhancedNBADataFetcher     # balldontlie API integration
├── NBAFeatureEngineer        # Advanced feature creation
├── NBAMLTrainer             # ML pipeline with optimization
├── FastAPI REST API         # Real-time prediction endpoints
└── Main Orchestrator        # Date-validated prediction system
```

## 📦 Installation

### 1. Clone the Repository
```bash
git clone <repository-url>
cd wnba-betting
```

### 2. Install Dependencies
```bash
pip install -r requirements_nba.txt
```

### 3. Set Environment Variables
```bash
export BALLDONTLIE_API_KEY="1a6398fa-c06e-4475-895e-7df2b75ac680"
```

## 🚀 Quick Start

### Command Line Interface

#### Generate Predictions for Next 7 Days
```bash
python nba_prediction_system.py --start-date 2025-01-20 --end-date 2025-01-27
```

#### Train Models and Generate Predictions
```bash
python nba_prediction_system.py --start-date 2024-01-01 --end-date 2024-12-31 --train --optimize
```

#### Generate Predictions Without Saving Files
```bash
python nba_prediction_system.py --start-date 2025-01-20 --end-date 2025-01-27 --no-save
```

### FastAPI REST API

#### Start the API Server
```bash
python src/nba_api.py
```

The API will be available at:
- **Main API**: http://localhost:8000
- **Interactive Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

#### Example API Usage

**Single Prediction**
```bash
curl -X POST "http://localhost:8000/predict" \
  -H "Content-Type: application/json" \
  -d '{
    "home_team": "Lakers",
    "away_team": "Celtics",
    "game_date": "2025-01-20"
  }'
```

**Get Schedule**
```bash
curl -X POST "http://localhost:8000/schedule" \
  -H "Content-Type: application/json" \
  -d '{
    "start_date": "2025-01-20",
    "end_date": "2025-01-27"
  }'
```

**Batch Predictions**
```bash
curl -X POST "http://localhost:8000/predict_batch" \
  -H "Content-Type: application/json" \
  -d '[
    {
      "home_team": "Lakers",
      "away_team": "Celtics",
      "game_date": "2025-01-20"
    },
    {
      "home_team": "Warriors",
      "away_team": "Heat",
      "game_date": "2025-01-21"
    }
  ]'
```

## 🔧 Configuration

### API Configuration
The system uses the balldontlie API with the following configuration:
- **Base URL**: https://api.balldontlie.io/v1
- **Rate Limit**: 2 requests per second
- **Cache TTL**: 1 hour (configurable)

### Model Configuration
- **Feature Selection**: Top 50 features using SelectKBest
- **Cross-validation**: 5-fold stratified
- **Optimization Trials**: 100 Optuna trials (configurable)
- **Ensemble**: XGBoost + LightGBM voting classifier

## 📊 Feature Engineering

The system creates **100+ advanced features** including:

### Team Performance Features
- Win rates (overall, home, away)
- Scoring efficiency and defense
- Recent form (last 5, 10 games)
- Momentum indicators

### Player-Level Features
- Roster composition and availability
- Position distribution
- Individual player statistics
- Team depth analysis

### Matchup-Specific Features
- Head-to-head records
- Venue advantages
- Rest days and travel factors
- Season progress indicators

### Advanced Statistical Features
- Shooting percentages and efficiency
- Pace metrics
- Turnover and foul rates
- Advanced analytics (PER, VORP, etc.)

## 🎯 Model Training

### Training Data Preparation
```python
from nba_ml_trainer import NBAMLTrainer

trainer = NBAMLTrainer(data_fetcher, feature_engineer)

# Prepare training data for last season
features_df, targets_df = trainer.prepare_training_data(
    start_date=datetime(2023, 10, 1),
    end_date=datetime(2024, 6, 30)
)
```

### Model Training
```python
# Train winner classifier
winner_success = trainer.train_winner_classifier(
    features_df, targets_df, optimize=True
)

# Train totals classifier
totals_success = trainer.train_totals_classifier(
    features_df, targets_df, optimize=True
)
```

### Hyperparameter Optimization
The system automatically optimizes:
- Learning rates
- Tree depths
- Regularization parameters
- Ensemble weights

## 📈 Prediction Output

### Match Winner Prediction
```json
{
  "predicted_winner": "home",
  "home_win_probability": 0.723,
  "away_win_probability": 0.277,
  "confidence": 0.446
}
```

### Totals Prediction
```json
{
  "over_161_5_probability": 0.634,
  "under_161_5_probability": 0.366,
  "predicted_total_direction": "over"
}
```

## 🔍 Monitoring and Debugging

### Health Check
```bash
curl http://localhost:8000/health
```

### Model Performance
```bash
curl http://localhost:8000/model/performance
```

### Feature Importance
The system provides detailed feature importance rankings for model interpretability.

## 🚨 Troubleshooting

### Common Issues

#### 1. API Key Issues
```bash
# Verify API key is set
echo $BALLDONTLIE_API_KEY

# Test API connection
python -c "
from src.nba_data_fetcher import EnhancedNBADataFetcher
fetcher = EnhancedNBADataFetcher()
teams = fetcher.get_teams()
print(f'Found {len(teams)} teams')
"
```

#### 2. Model Loading Issues
```bash
# Check if models exist
ls -la models/nba/

# Retrain models if needed
python nba_prediction_system.py --start-date 2023-10-01 --end-date 2024-06-30 --train
```

#### 3. Date Validation Errors
The system now **strictly validates dates**:
- Start date must be before end date
- Cannot predict more than 30 days in the future
- Cannot use data more than 1 year in the past

## 📁 File Structure

```
├── nba_prediction_system.py          # Main orchestrator
├── src/
│   ├── nba_data_fetcher.py          # balldontlie API integration
│   ├── nba_feature_engineering.py   # Advanced feature creation
│   ├── nba_ml_trainer.py           # ML pipeline
│   └── nba_api.py                  # FastAPI REST API
├── models/nba/                      # Trained models
├── data/
│   ├── cache/                       # API response cache
│   └── processed/                   # Prediction outputs
├── reports/                         # Generated reports
└── requirements_nba.txt             # Dependencies
```

## 🔄 Workflow

### 1. Data Collection
- Fetch NBA data from balldontlie API
- Cache responses locally
- Respect rate limits

### 2. Feature Engineering
- Create 100+ statistical features
- Handle missing data
- Normalize and scale features

### 3. Model Training
- Automated feature selection
- Hyperparameter optimization
- Cross-validation
- Model persistence

### 4. Prediction Generation
- Load trained models
- Create features for new matches
- Generate predictions with confidence scores
- Validate date ranges

### 5. Output Generation
- CSV and JSON exports
- Markdown reports
- Real-time API responses

## 🎯 Use Cases

### Sports Betting
- Match winner predictions
- Over/under totals
- Confidence-based betting strategies

### Fantasy Sports
- Player performance analysis
- Team strength evaluation
- Matchup analysis

### Analytics
- Team performance trends
- Feature importance analysis
- Model performance monitoring

## 🔮 Future Enhancements

- **Real-time odds integration**
- **Player injury tracking**
- **Weather impact analysis**
- **Advanced ensemble methods**
- **Mobile app interface**

## 📞 Support

For issues or questions:
1. Check the troubleshooting section
2. Review API documentation at `/docs`
3. Check system logs for detailed error messages
4. Verify date formats and ranges

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

---

**🎉 The NBA Prediction System v2.0 fixes the critical date handling issue and provides production-ready NBA predictions with maximum accuracy!**
