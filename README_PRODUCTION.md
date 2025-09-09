# WNBA Production Prediction System

A comprehensive, production-ready WNBA prediction and betting analysis system that uses only real data sources.

## 🚀 Features

- **Real Data Sources**: Sportradar API, TheOddsAPI, OddsPortal.com scraping
- **Ensemble Models**: LightGBM, Statistical, and Elo rating systems
- **Advanced Betting Analysis**: Kelly Criterion, Expected Value, Edge calculations
- **Risk Management**: Conservative, Moderate, and Aggressive risk profiles
- **Comprehensive Reports**: Detailed predictions with betting recommendations
- **Production Ready**: Robust error handling, caching, rate limiting

## 📋 Requirements

```bash
pip install -r requirements_production.txt
```

### Key Dependencies
- pandas, numpy, scikit-learn
- lightgbm (machine learning)
- selenium, beautifulsoup4 (web scraping)
- requests (API clients)
- pyarrow (data storage)

## 🔧 Configuration

### Environment Variables

Create a `.env` file with your API keys:

```bash
# Required API Keys
SPORTRADAR_API_KEY=your_sportradar_key_here
THEODDS_API_KEY=your_theoddsapi_key_here

# Optional Configuration
BANKROLL=1000
RISK_PROFILE=moderate
LOG_LEVEL=INFO
```

### Risk Profiles

- **Conservative**: 5% max Kelly, 2% max stake, 10% min edge
- **Moderate**: 10% max Kelly, 5% max stake, 5% min edge  
- **Aggressive**: 20% max Kelly, 10% max stake, 2% min edge

## 🚀 Quick Start

### 1. Basic Usage

```python
from src.production_wnba_system import ProductionWNBASystem

# Initialize system
system = ProductionWNBASystem({
    'bankroll': 1000,
    'risk_profile': 'moderate'
})

# Run full pipeline
system.run_full_pipeline(
    years=[2023, 2024],
    predict_upcoming=True
)
```

### 2. Command Line Interface

```bash
# Train models and predict upcoming games
python src/production_wnba_system.py --years 2023 2024 --predict

# Conservative betting with custom bankroll
python src/production_wnba_system.py --bankroll 5000 --risk-profile conservative --predict

# Training only (no predictions)
python src/production_wnba_system.py --years 2023 2024
```

### 3. Individual Components

```python
# Sportradar data fetching
from src.production_sportradar_client import ProductionSportradarClient
client = ProductionSportradarClient()
schedule = client.get_season_schedule(2024)

# Odds fetching
from src.production_odds_client import ProductionOddsClient
odds_client = ProductionOddsClient()
odds = odds_client.get_wnba_odds()

# Historical odds scraping
from src.production_oddsportal_scraper import ProductionOddsPortalScraper
with ProductionOddsPortalScraper() as scraper:
    historical_odds = scraper.scrape_year(2024)

# Prediction models
from src.production_prediction_models import EnsemblePredictor
predictor = EnsemblePredictor()
predictor.fit(matches_df)

# Betting analysis
from src.production_betting_analysis import BettingAnalyzer, RiskProfile
analyzer = BettingAnalyzer(bankroll=1000, risk_profile=RiskProfile.MODERATE)
```

## 📊 Data Sources

### 1. Sportradar API
- **Purpose**: Real player statistics, game results, team data
- **Rate Limit**: 2 requests/second
- **Caching**: 24 hours
- **Data**: Player stats, game summaries, team rosters

### 2. TheOddsAPI
- **Purpose**: Real-time betting odds
- **Rate Limit**: 1 request/second
- **Caching**: 30 minutes
- **Data**: Current WNBA odds, bookmaker data

### 3. OddsPortal.com
- **Purpose**: Historical betting odds
- **Method**: Web scraping with Selenium
- **Data**: Historical odds for backtesting and analysis

## 🤖 Prediction Models

### Ensemble Approach
The system combines three prediction methods:

1. **LightGBM Model**
   - Gradient boosting with team performance features
   - Rolling averages, win rates, opponent strength
   - Handles non-linear relationships

2. **Statistical Model**
   - Based on team win percentages and performance metrics
   - Home/away splits, strength of schedule
   - Simple but interpretable

3. **Elo Rating System**
   - Dynamic team ratings updated after each game
   - Home advantage factor
   - Proven in sports prediction

### Model Weights (Default)
- LightGBM: 50%
- Statistical: 30%
- Elo: 20%

## 💰 Betting Analysis

### Kelly Criterion
- Calculates optimal bet size based on edge and bankroll
- Prevents over-betting and bankroll destruction
- Risk-adjusted position sizing

### Expected Value (EV)
- Measures long-term profitability of bets
- Positive EV = profitable in the long run
- Considers both probability and payout

### Edge Calculation
- Model probability vs. market probability
- Higher edge = better value opportunity
- Minimum edge thresholds by risk profile

## 📈 Output Reports

### Prediction Report Format
```markdown
# WNBA Prediction Report
Generated: 2024-01-15 14:30:00

## Summary
Total Games Analyzed: 5
Betting Opportunities: 2
No Bet Recommendations: 3

## Game Predictions

### Seattle Storm @ Las Vegas Aces - 2024-01-15

- **Model Prediction**: 45.2% home, 54.8% away
- **Confidence**: Medium
- **Model Used**: ensemble

### Betting Recommendation: **AWAY**
- **Odds**: 2.10
- **Edge**: 8.5%
- **Expected Value**: 0.125
- **Recommended Stake**: $25.00
- **Risk Level**: Medium
- **Reasoning**: Model predicts away team has 54.8% win probability. Market implies 47.6% probability. Edge: 8.5% (model advantage over market). Expected value: 0.125 per $1 bet. Kelly fraction: 2.5% of bankroll. Moderate edge suggests reasonable value.
```

## 🔧 Advanced Configuration

### Custom Model Weights
```python
predictor = EnsemblePredictor(weights={
    'lightgbm': 0.6,
    'statistical': 0.2,
    'elo': 0.2
})
```

### Custom Risk Settings
```python
analyzer = BettingAnalyzer(
    bankroll=5000,
    risk_profile=RiskProfile.AGGRESSIVE
)
analyzer.risk_settings[RiskProfile.AGGRESSIVE]['max_kelly_fraction'] = 0.25
```

### Data Caching
- Sportradar: 24 hours
- TheOddsAPI: 30 minutes
- OddsPortal: No caching (always fresh)

## 🚨 Error Handling

The system includes comprehensive error handling:

- **API Failures**: Automatic retry with exponential backoff
- **Rate Limiting**: Built-in delays and request queuing
- **Data Validation**: Checks for missing or invalid data
- **Model Failures**: Graceful fallbacks to simpler models
- **Network Issues**: Robust retry mechanisms

## 📁 File Structure

```
src/
├── production_wnba_system.py      # Main system interface
├── production_sportradar_client.py # Sportradar API client
├── production_odds_client.py      # TheOddsAPI client
├── production_oddsportal_scraper.py # OddsPortal scraper
├── production_prediction_models.py # ML models
└── production_betting_analysis.py  # Betting analysis

data/
├── cache/                         # API response cache
├── models/                        # Trained models
├── historical_odds/               # Historical odds data
└── reports/                       # Generated reports
```

## 🔍 Monitoring and Logging

- **Structured Logging**: JSON format with timestamps
- **Performance Metrics**: API response times, model accuracy
- **Error Tracking**: Detailed error logs with context
- **Data Quality**: Validation and completeness checks

## ⚠️ Important Notes

1. **API Keys Required**: Sportradar and TheOddsAPI keys are mandatory
2. **Rate Limits**: Respect API rate limits to avoid blocks
3. **Data Freshness**: Odds change frequently, predictions should be updated regularly
4. **Risk Management**: Always use appropriate risk profiles for your bankroll
5. **No Guarantees**: This is a prediction system, not a guarantee of profits

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## 📄 License

This project is for educational and research purposes. Use at your own risk.

## 🆘 Support

For issues and questions:
1. Check the logs in `logs/wnba_system.log`
2. Verify API keys are correct
3. Ensure all dependencies are installed
4. Check network connectivity

---

**Disclaimer**: This system is for educational purposes only. Sports betting involves risk, and past performance does not guarantee future results. Always bet responsibly and within your means.


