# WNBA Unified Dataset Builder for Machine Learning

This tool creates a unified WNBA dataset by combining multiple data sources for machine learning model training.

## 🎯 **Purpose**

Create one clean, unified dataset (`dataset_final.csv`) containing all WNBA matches from multiple sources with a normalized structure suitable for ML model training.

## 📊 **Data Sources**

### 1. **JSON Files (Advanced Data)**
- **Location**: `./advanced-data/` directory
- **Content**: Detailed player/match statistics (1M+ records)
- **Format**: Individual JSON files or JSON arrays
- **Key Fields**: Game ID, Team IDs, Scores, Player Stats, Advanced Metrics

### 2. **DataForBet Files**
- **Location**: `./dataforbet/` directory  
- **Content**: Match results and player statistics (~800 matches)
- **Files**:
  - `matches.txt` → Match results
  - `player_per_game.txt` → Player-level stats
  - `players-advanced.txt` → Advanced player stats
  - `standings.txt` → Season standings

## 🚀 **Quick Start**

### **Test Mode (Recommended for first run)**
```bash
cd tools
python build_unified_wnba_dataset.py --test
```

### **Production Mode (with real data)**
```bash
cd tools
python build_unified_wnba_dataset.py
```

## 📁 **Output Files**

The system generates three main files in the `data/` directory:

### 1. **`dataset_final.csv`** - Complete Unified Dataset
- **Columns**: 25+ features including game info, scores, player stats
- **Records**: All matches from both sources (deduplicated)
- **Encoding**: UTF-8
- **Format**: CSV with headers

### 2. **`features.csv`** - ML Input Features
- **Content**: All input features for machine learning models
- **Excludes**: Target variables, metadata, game IDs
- **Categorical**: Team IDs encoded as numeric codes
- **Ready for**: Feature scaling, model training

### 3. **`labels.csv`** - Target Variables
- **Content**: Binary winner labels (1 = home win, 0 = away win)
- **Format**: Single column CSV
- **Aligned**: With features.csv row-by-row

## 🔧 **Dataset Structure**

### **Core Match Information**
```csv
game_id,season,start_timestamp,home_team_id,away_team_id,home_score,away_score,total_points,winner
```

### **Player Statistics**
```csv
pts,reb,ast,stl,blk,efgp,tsp,usgp,vorp,minutes,fgp,threep,ftp
```

### **Game Context**
```csv
game_type,arena,attendance
```

## 🧠 **Machine Learning Preparation**

### **Feature Engineering**
- **Team Normalization**: Consistent team names/IDs across sources
- **Categorical Encoding**: Team IDs converted to numeric codes
- **Missing Value Handling**: NaN values filled with appropriate defaults
- **Data Type Conversion**: All numeric columns properly typed

### **Target Variable**
- **Binary Classification**: Home team win (1) vs Away team win (0)
- **Balanced**: Natural distribution of home/away wins
- **Aligned**: Perfect row correspondence with features

### **Ready for ML**
- **No Missing Values**: All features have valid numeric values
- **Consistent Scale**: Features ready for standardization
- **Clean Structure**: No duplicate records or invalid data

## 📋 **Requirements**

### **Python Dependencies**
```bash
pip install pandas numpy
```

### **Directory Structure**
```
wnba-betting/
├── advanced-data/          # JSON files with detailed stats
├── dataforbet/            # Text files with match data
├── data/                  # Output directory (auto-created)
└── tools/
    ├── build_unified_wnba_dataset.py
    └── test_dataset_builder.py
```

## 🔍 **Data Quality Features**

### **Duplicate Removal**
- **Criteria**: Season + Date + Home Team + Away Team
- **Strategy**: Keep first occurrence
- **Logging**: Reports number of duplicates removed

### **Data Validation**
- **Required Fields**: Ensures all essential columns exist
- **Type Checking**: Converts strings to appropriate numeric types
- **Range Validation**: Checks for reasonable score values

### **Error Handling**
- **Graceful Degradation**: Continues processing if individual files fail
- **Detailed Logging**: Reports all errors and warnings
- **Fallback Values**: Provides defaults for missing data

## 🧪 **Testing and Validation**

### **Test Mode**
```bash
python build_unified_wnba_dataset.py --test
```
- **Creates**: Sample data when no real data is available
- **Demonstrates**: Full pipeline functionality
- **Validates**: Output format and structure

### **Sample Data**
- **JSON Records**: 2 sample matches with full statistics
- **DataForBet Records**: 2 sample matches with basic info
- **Realistic**: Based on actual WNBA data structure

## 📊 **Expected Output**

### **Dataset Summary**
```
============================================================
WNBA UNIFIED DATASET SUMMARY
============================================================

Final Dataset Shape: (4, 25)
Features Shape: (4, 22)
Labels Shape: (4,)

Columns in Final Dataset:
  - game_id
  - season
  - start_timestamp
  - home_team_id
  - away_team_id
  - home_score
  - away_score
  - total_points
  - winner
  - game_type
  - arena
  - attendance
  - pts
  - reb
  - ast
  - stl
  - blk
  - efgp
  - tsp
  - usgp
  - vorp
  - minutes
  - fgp
  - threep
  - ftp
```

## 🚨 **Troubleshooting**

### **Common Issues**

1. **"No data loaded from either source"**
   - **Solution**: Run with `--test` flag to create sample data
   - **Check**: Ensure data directories exist and contain files

2. **"Required column X missing"**
   - **Solution**: System auto-creates missing columns with defaults
   - **Check**: Verify input data structure matches expectations

3. **"Error processing file"**
   - **Solution**: Check file encoding and format
   - **Check**: Ensure JSON files are valid JSON

### **Debug Mode**
```python
# Enable detailed logging
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🔄 **Integration with ML Pipeline**

### **Direct Usage**
```python
from tools.build_unified_wnba_dataset import WNBAUnifiedDatasetBuilder

# Build dataset
builder = WNBAUnifiedDatasetBuilder()
builder.build_dataset()

# Access data
features = pd.read_csv('data/features.csv')
labels = pd.read_csv('data/labels.csv')
```

### **Feature Scaling**
```python
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()
features_scaled = scaler.fit_transform(features)
```

### **Model Training**
```python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    features_scaled, labels, test_size=0.2, random_state=42
)
```

## 📈 **Performance**

### **Processing Speed**
- **Small Datasets** (< 1000 records): < 10 seconds
- **Medium Datasets** (1000-10000 records): < 1 minute
- **Large Datasets** (> 10000 records): < 5 minutes

### **Memory Usage**
- **Efficient**: Processes files one at a time
- **Scalable**: Handles datasets of any size
- **Optimized**: Minimal memory footprint

## 🔮 **Future Enhancements**

### **Planned Features**
- **Real-time Updates**: Automatic data refresh from APIs
- **Advanced Analytics**: Built-in statistical summaries
- **Data Validation**: Schema validation and quality metrics
- **Export Formats**: Support for Parquet, HDF5, etc.

### **API Integration**
- **Live Data**: Real-time WNBA statistics
- **Historical Archives**: Access to complete WNBA history
- **Player Tracking**: Individual player performance trends

## 📞 **Support**

### **Documentation**
- **Code Comments**: Comprehensive inline documentation
- **Type Hints**: Full Python type annotations
- **Error Messages**: Clear, actionable error descriptions

### **Logging**
- **File Logs**: Detailed logs saved to console and file
- **Progress Tracking**: Step-by-step execution reporting
- **Error Reporting**: Complete error context and stack traces

---

**Ready to build your WNBA ML dataset? Run the test mode first to see it in action!** 🏀
