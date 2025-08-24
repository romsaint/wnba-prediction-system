# Enhanced WNBA AI Prediction System

## 🚀 Overview

This enhanced WNBA prediction system integrates **Sportradar API** for 7-day match schedules and **advanced total points prediction** with our existing AI-driven betting prediction system. The system provides comprehensive predictions including:

- **7-day advance match schedules** via Sportradar API
- **AI-powered winner predictions** with confidence levels
- **Total points predictions** (Under/Over 161.5) for each team
- **Probability calculations** for various betting markets
- **Real-time odds integration** from multiple bookmakers

## ✨ Key Features

### 🗓️ 7-Day Schedule Integration
- **Sportradar API Integration**: Fetches official WNBA schedules for the next 7 days
- **Real-time Updates**: Automatically refreshes match data with caching
- **Comprehensive Match Info**: Includes venue, time, team details, and status

### 🎯 Total Points Prediction System
- **Under/Over Analysis**: Predicts total points with specific focus on 161.5 line
- **Team-Specific Predictions**: Individual point predictions for home and away teams
- **Probability Calculations**: Confidence levels for various point ranges
- **Advanced Features**: Rolling statistics, head-to-head analysis, venue factors

### 🤖 AI-Powered Predictions
- **Ensemble Machine Learning**: Combines XGBoost, LightGBM, and Logistic Regression
- **Advanced Feature Engineering**: Elo ratings, momentum, form, venue advantages
- **Bayesian Inference**: Refines probabilities with prior knowledge
- **Dynamic Kelly Criterion**: Risk-adjusted betting recommendations

### 📊 Multi-Source Odds Integration
- **Primary API**: The Odds API for real-time bookmaker odds
- **Fallback APIs**: ESPN and SportsData.io for redundancy
- **Rate Limiting**: Safe API querying with intelligent fallbacks
- **Data Quality Monitoring**: Completeness, freshness, and consistency metrics

## 🏗️ Architecture

```
Enhanced WNBA Prediction System
├── Sportradar Manager (7-day schedules)
├── Total Points Predictor (Under/Over analysis)
├── AI Predictor (Winner predictions)
├── Odds Manager (Multi-source odds)
├── Model Trainer (ML pipeline)
└── Enhanced Main System (Orchestration)
```

## 📁 File Structure

```
src/
├── sportradar_manager.py      # Sportradar API integration
├── totals_predictor.py        # Total points prediction system
├── ai_predictor.py           # AI prediction engine
├── odds_manager.py           # Multi-source odds management
├── model_trainer.py          # ML model training pipeline
└── ...

run_enhanced_ai_system.py     # Main execution script
test_enhanced_system.py       # Component testing
README_ENHANCED_SYSTEM.md     # This documentation
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements_ai.txt
```

### 2. Test System Components

```bash
python test_enhanced_system.py
```

### 3. Run Enhanced Predictions

```bash
python run_enhanced_ai_system.py
```

## 🔧 Configuration

### Sportradar API
```python
# API Key (already configured)
SPORTRADAR_API_KEY = "WNucDgN45d7YokJoCZvPEUXgTukUXLwszsylTIam"

# Base URL
BASE_URL = "https://api.sportradar.com/wnba/v8/en"
```

### The Odds API
```python
# API Key (configure in .env or config)
ODDS_API_KEY = "your_api_key_here"

# Rate limiting
RATE_LIMIT = 1.0  # requests per second
```

## 📊 Output Formats

### 1. Enhanced Predictions CSV
```csv
date,time,home_team,away_team,venue,ai_winner,ai_probability,ai_confidence,
predicted_total,home_points,away_points,under_161_5_prob,over_161_5_prob,timestamp
```

### 2. Live Recommendations
```csv
commence_time,game,ai_winner,ai_prob,predicted_total,under_161_5_prob,over_161_5_prob,confidence
```

### 3. Comprehensive Reports
- **Markdown Reports**: Detailed analysis for each match
- **CSV Exports**: Structured data for analysis
- **Live Updates**: Real-time recommendation updates

## 🎯 Total Points Analysis

### Under/Over 161.5 Focus
The system specifically analyzes the 161.5 total line as requested:

- **Under 161.5**: Probability of total points being below 161.5
- **Over 161.5**: Probability of total points being above 161.5
- **Team Breakdown**: Individual team point predictions
- **Confidence Levels**: High/Medium/Low based on data quality

### Probability Ranges
```python
# Total Points Probabilities
'under_150': 0.XXX,    # Under 150 points
'under_155': 0.XXX,    # Under 155 points
'under_160': 0.XXX,    # Under 160 points
'under_161_5': 0.XXX,  # Under 161.5 points (FOCUS)
'under_165': 0.XXX,    # Under 165 points
'under_170': 0.XXX,    # Under 170 points

# Team-Specific Probabilities
'under_70': 0.XXX,     # Team under 70 points
'under_75': 0.XXX,     # Team under 75 points
'under_80': 0.XXX,     # Team under 80 points
'under_85': 0.XXX,     # Team under 85 points
'under_90': 0.XXX,     # Team under 90 points
```

## 🔍 API Endpoints

### Sportradar API
- **Daily Schedule**: `GET /games/{year}/{month}/{day}/schedule.json`
- **Season Schedule**: `GET /games/{year}/schedule.json`
- **Team Profile**: `GET /teams/{team_id}/profile.json`
- **League Teams**: `GET /league/teams.json`

### The Odds API
- **Sports Odds**: `GET /sports/basketball_wnba/odds`
- **Events**: `GET /sports/basketball_wnba/events`
- **Sports List**: `GET /sports`

## 📈 Model Performance

### Total Points Prediction
- **R² Score**: Model accuracy for total points
- **Feature Importance**: Key factors in predictions
- **Confidence Levels**: Prediction reliability indicators

### AI Winner Prediction
- **Accuracy**: Overall prediction accuracy
- **Log Loss**: Probability calibration quality
- **ROC AUC**: Model discrimination ability

## 🛠️ Advanced Features

### Feature Engineering
- **Rolling Statistics**: Last 3, 5, 10, 20 games
- **Head-to-Head Analysis**: Historical matchup data
- **Venue Factors**: Home court advantage, rest days
- **Momentum Indicators**: Recent form, win streaks
- **Advanced Metrics**: Pace, efficiency, defensive ratings

### Machine Learning
- **Ensemble Models**: XGBoost + LightGBM + Logistic Regression
- **Feature Selection**: Statistical and recursive elimination
- **Cross-Validation**: Time series aware validation
- **Auto-Retraining**: Weekly model updates

## 🔄 Data Flow

```
1. Sportradar API → 7-day schedule
2. Schedule → AI Predictor → Winner predictions
3. Schedule → Total Points Predictor → Under/Over analysis
4. The Odds API → Real-time odds
5. Combined Data → Enhanced predictions
6. Output → CSV + Reports + Live recommendations
```

## 📊 Monitoring & Quality

### Data Quality Metrics
- **Completeness**: Percentage of data fields populated
- **Freshness**: How recent the data is
- **Consistency**: Data reliability across sources

### Rate Limiting
- **API Quotas**: Respects API rate limits
- **Intelligent Fallbacks**: Switches to backup APIs
- **Request Tracking**: Monitors API usage

## 🚨 Error Handling

### API Failures
- **Graceful Degradation**: Continues with available data
- **Fallback Mechanisms**: Multiple data sources
- **Retry Logic**: Intelligent retry strategies

### Data Issues
- **Validation**: Input data verification
- **Default Values**: Sensible fallbacks
- **Logging**: Comprehensive error tracking

## 🔮 Future Enhancements

### Planned Features
- **Player Statistics**: Individual player performance data
- **Injury Reports**: Real-time injury impact analysis
- **Weather Integration**: Environmental factors
- **Social Media Sentiment**: Public opinion analysis
- **Advanced Analytics**: Deep learning models

### API Expansions
- **More Sports**: Expand beyond WNBA
- **Additional Markets**: More betting options
- **Real-time Updates**: Live data streaming

## 📚 Usage Examples

### Basic 7-Day Prediction
```python
from run_enhanced_ai_system import EnhancedWNBAPredictionSystem

# Initialize system
system = EnhancedWNBAPredictionSystem()

# Run predictions
system.run_7_day_predictions()
```

### Custom Schedule Analysis
```python
# Get specific date range
schedule = system.sportradar_manager.get_7_day_schedule(
    start_date=datetime.now() + timedelta(days=1)
)

# Generate predictions for specific matches
predictions = system.generate_predictions_for_schedule(schedule)
```

### Total Points Focus
```python
# Get total points predictions
totals_pred = system.totals_predictor.predict_match_totals(
    match_data, team_stats
)

# Focus on 161.5 line
under_prob = totals_pred['total_probabilities']['under_161_5']
over_prob = totals_pred['total_probabilities']['over_161_5']
```

## 🤝 Contributing

### Development Setup
1. Clone the repository
2. Install dependencies: `pip install -r requirements_ai.txt`
3. Run tests: `python test_enhanced_system.py`
4. Make changes and test thoroughly

### Code Standards
- **Type Hints**: Use Python type annotations
- **Documentation**: Comprehensive docstrings
- **Error Handling**: Graceful failure modes
- **Testing**: Unit tests for new features

## 📞 Support

### Common Issues
- **API Key Errors**: Verify API keys in configuration
- **Rate Limiting**: Check API quotas and limits
- **Data Quality**: Monitor data quality metrics
- **Model Performance**: Review prediction accuracy

### Debugging
- **Logs**: Check logging output for errors
- **API Status**: Verify API endpoints are accessible
- **Data Validation**: Ensure input data format is correct

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- **Sportradar**: Official WNBA data provider
- **The Odds API**: Real-time odds data
- **Open Source Community**: Machine learning libraries and tools

---

**🎯 Ready to revolutionize your WNBA betting predictions with AI-powered insights and 7-day advance scheduling!**
