# 🎯 Training ML Models for WNBA Prediction System

This guide explains how to train the Machine Learning models for the enhanced WNBA betting prediction system.

## 📋 Prerequisites

Before training models, ensure you have:

1. **Python 3.8+** installed
2. **Required packages** installed (see `requirements.txt`)
3. **Training data** available in `data/processed/wnba_features.csv`
4. **Sufficient disk space** for model storage

## 🚀 Quick Start

### Option 1: Quick Training (Recommended for first-time users)

```bash
python quick_train.py
```

This script will:
- Load and prepare your training data
- Train the main AI prediction model
- Train the total points prediction models
- Provide a summary of results

### Option 2: Full Training with Detailed Logging

```bash
python train_ml_models.py
```

This script provides:
- Comprehensive logging
- Detailed error reporting
- Model testing after training
- Performance metrics

## 📊 Training Data Requirements

Your training data (`data/processed/wnba_features.csv`) should contain:

### Required Columns:
- `date`: Match date
- `home_team`: Home team name
- `away_team`: Away team name
- `home_points`: Home team points scored
- `away_points`: Away team points scored
- `home_win`: Target variable (1 if home team won, 0 if lost)

### Feature Columns:
The system automatically detects and uses all columns except the required ones above. Common features include:
- Elo ratings (`elo_home_rating`, `elo_away_rating`)
- Rolling statistics (`rolling_*_pts_scored`, `rolling_*_win_rate`)
- Head-to-head records (`h2h_*`)
- Team momentum and form indicators
- Venue and rest day factors

## 🏗️ Model Architecture

### 1. Main AI Prediction Model
- **Type**: Ensemble Classifier
- **Components**: 
  - XGBoost (30% weight)
  - LightGBM (30% weight)
  - Logistic Regression (20% weight)
  - Random Forest (20% weight)
- **Output**: Win probability for each team
- **Target**: Binary classification (home team win/loss)

### 2. Total Points Prediction Models
- **Type**: Random Forest Regressors
- **Models**:
  - Total match points
  - Home team points
  - Away team points
- **Output**: Predicted points and under/over probabilities
- **Target**: Continuous regression (point totals)

## ⚙️ Training Configuration

### Default Settings:
```python
training_config = {
    "min_samples": 100,           # Minimum training samples required
    "retrain_threshold": 0.05,    # 5% accuracy drop triggers retraining
    "retrain_frequency_days": 7,  # Retrain every 7 days
    "max_features": 50,           # Maximum features to use
    "cv_folds": 5,                # Cross-validation folds
    "random_state": 42            # Random seed for reproducibility
}
```

### Customizing Configuration:
Create a custom config dictionary and pass it to `AutomaticModelTrainer`:

```python
custom_config = {
    "MIN_TRAINING_SAMPLES": 200,
    "RETRAIN_THRESHOLD": 0.03,
    "MAX_FEATURES": 100
}

trainer = AutomaticModelTrainer(custom_config)
```

## 🔄 Training Process

### 1. Data Preparation
- Load training data from CSV
- Clean missing values
- Convert categorical variables to numeric
- Validate data integrity

### 2. Feature Engineering
- Create interaction features
- Generate rolling statistics
- Calculate team momentum indicators
- Build head-to-head records

### 3. Feature Selection
- Use `SelectKBest` for initial feature selection
- Apply `RFE` (Recursive Feature Elimination) for final selection
- Optimize feature set for model performance

### 4. Model Training
- Split data using time series cross-validation
- Train ensemble model with selected features
- Evaluate performance using cross-validation
- Save model and metadata

### 5. Model Validation
- Calculate cross-validation accuracy
- Generate feature importance rankings
- Store performance metrics
- Update model registry

## 📁 Output Files

After successful training, the following files will be created:

### Model Files:
```
models/
├── v1.0.0/                    # Model version directory
│   ├── ensemble_model.pkl     # Trained ensemble model
│   ├── feature_scaler.pkl     # Feature scaling parameters
│   ├── feature_selector.pkl   # Feature selection parameters
│   └── metadata.json          # Model metadata and performance
├── totals/                    # Total points models
│   ├── total_points_model.pkl
│   ├── home_team_points_model.pkl
│   ├── away_team_points_model.pkl
│   ├── scaler.pkl
│   └── model_metadata.json
└── model_registry.json        # Model registry and history
```

### Metadata Contents:
```json
{
  "model_version": "v1.0.0",
  "training_date": "2025-08-23T18:00:00",
  "cv_accuracy_mean": 0.723,
  "cv_accuracy_std": 0.045,
  "n_features": 47,
  "n_samples": 752,
  "feature_importance": {...},
  "selected_features": [...]
}
```

## 🧪 Testing Trained Models

### Test Individual Components:
```bash
python test_enhanced_system.py
```

### Test Full System:
```bash
python run_enhanced_ai_system.py
```

### Manual Testing:
```python
from src.ai_predictor import ModernWNBAPredictor
from src.totals_predictor import TotalPointsPredictor

# Test AI predictor
ai_predictor = ModernWNBAPredictor()
if ai_predictor.load_model():
    prediction = ai_predictor.generate_prediction({
        'home_team': 'New York Liberty',
        'away_team': 'Atlanta Dream'
    })
    print(f"Prediction: {prediction}")

# Test totals predictor
totals_predictor = TotalPointsPredictor()
if totals_predictor.total_points_model:
    # Test with sample data
    print("Totals model loaded successfully")
```

## 📈 Performance Monitoring

### Model Performance Metrics:
- **Accuracy**: Overall prediction accuracy
- **Cross-Validation Score**: Model generalization ability
- **Feature Importance**: Which features contribute most
- **Training Time**: How long training takes

### Automatic Retraining:
The system automatically monitors performance and retrains when:
- Accuracy drops below threshold
- Sufficient time has passed since last training
- New data becomes available

### Performance History:
```python
from src.model_trainer import AutomaticModelTrainer

trainer = AutomaticModelTrainer()
summary = trainer.get_performance_summary()
print(summary)
```

## 🚨 Troubleshooting

### Common Issues:

#### 1. "Insufficient samples" Error
- **Cause**: Less than 100 training samples
- **Solution**: Collect more historical data or reduce `MIN_TRAINING_SAMPLES`

#### 2. "Feature selection failed" Error
- **Cause**: Too many missing values or invalid features
- **Solution**: Clean data and remove problematic columns

#### 3. "Model training failed" Error
- **Cause**: Memory issues or invalid data types
- **Solution**: Check data types and reduce feature count

#### 4. "Failed to save model" Error
- **Cause**: Insufficient disk space or permissions
- **Solution**: Check disk space and file permissions

### Debug Mode:
Enable detailed logging for troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🔮 Advanced Features

### Custom Model Architectures:
```python
from src.model_trainer import AutomaticModelTrainer

# Custom ensemble weights
trainer = AutomaticModelTrainer()
trainer.ensemble_model = trainer.create_ensemble_model(
    weights=[0.4, 0.3, 0.2, 0.1]  # Custom weights
)
```

### Hyperparameter Tuning:
```python
# Grid search for optimal parameters
from sklearn.model_selection import GridSearchCV

param_grid = {
    'n_estimators': [50, 100, 200],
    'max_depth': [5, 10, 15]
}

grid_search = GridSearchCV(
    trainer.ensemble_model, 
    param_grid, 
    cv=5
)
```

### Feature Engineering:
```python
# Add custom features
def add_custom_features(df):
    df['custom_feature'] = df['feature1'] * df['feature2']
    return df

features_df = add_custom_features(features_df)
```

## 📚 Next Steps

After successful training:

1. **Test the models** with sample predictions
2. **Run the full system** to generate predictions
3. **Monitor performance** and retrain as needed
4. **Deploy to production** when satisfied with results

## 🤝 Support

If you encounter issues:

1. Check the logs for error messages
2. Verify your training data format
3. Ensure all dependencies are installed
4. Check disk space and permissions
5. Review the troubleshooting section above

## 📖 Additional Resources

- [README_ENHANCED_SYSTEM.md](README_ENHANCED_SYSTEM.md) - System overview
- [src/model_trainer.py](src/model_trainer.py) - Training implementation
- [src/totals_predictor.py](src/totals_predictor.py) - Totals prediction
- [src/ai_predictor.py](src/ai_predictor.py) - Main AI prediction

---

**Happy Training! 🎯🚀**
