# Enhanced WNBA Data Pipeline

## Overview

The Enhanced WNBA Data Pipeline is a comprehensive, hardened system for fetching fresh, accurate player-level and team-level statistics for WNBA games. It addresses critical issues with stale cache data, incorrect player names, and unreliable data sources.

## Key Features

### ✅ **Fresh Data Fetching**
- **No stale cache for upcoming games** - Always fetches fresh data for future matches
- **Smart caching for historical games** - 24-hour cache validation for completed games
- **Automatic fallback** - Sportradar API primary, ESPN API fallback

### ✅ **Player Name Validation**
- **Current roster verification** - All player names validated against live ESPN rosters
- **Automatic name correction** - Fuzzy matching for similar player names
- **Retired player filtering** - Skips players no longer on active rosters

### ✅ **Enhanced Data Quality**
- **Comprehensive error handling** - Graceful degradation when APIs fail
- **Data source transparency** - Clear logging of data sources and freshness
- **Quality validation** - Built-in checks for missing or invalid statistics

## Architecture

### Core Components

```
src/providers/
├── boxscore_client.py      # Unified boxscore fetching (Sportradar + ESPN)
└── roster_client.py        # Current roster validation (ESPN)

src/features/
├── last10_enhanced.py      # Enhanced last 10 games team stats
├── players_last10_enhanced.py  # Enhanced last 10 games player stats
└── players_h2h_enhanced.py     # Enhanced head-to-head player stats

tools/
├── validate_boxscores.py   # Data quality validation
├── create_enhanced_reports.py  # Enhanced report generation
└── run_enhanced_pipeline.py    # Main pipeline runner
```

### Data Flow

```mermaid
graph TD
    A[Upcoming Matches] --> B[BoxscoreClient]
    B --> C{Sportradar API}
    C -->|Success| D[Normalize Data]
    C -->|404 Error| E[ESPN API Fallback]
    E --> D
    D --> F[RosterClient Validation]
    F --> G[Enhanced Features]
    G --> H[Generate Reports]
    
    I[Historical Games] --> J{Cache Valid?}
    J -->|Yes| K[Use Cache]
    J -->|No| B
    K --> G
```

## Usage

### Basic Usage

```bash
# Run full enhanced pipeline
python tools/run_enhanced_pipeline.py --force-fresh

# Generate reports for next 14 days
python tools/run_enhanced_pipeline.py --days 14

# Validate data quality only
python tools/run_enhanced_pipeline.py --validate-only

# Clear all caches
python tools/run_enhanced_pipeline.py --clear-cache
```

### Advanced Usage

```python
from tools.run_enhanced_pipeline import EnhancedPipelineRunner

# Initialize pipeline
pipeline = EnhancedPipelineRunner()

# Refresh specific team data
team_data = pipeline.refresh_team_data("New York Liberty", force_fresh=True)

# Refresh H2H data
h2h_data = pipeline.refresh_h2h_data("New York Liberty", "Washington Mystics", force_fresh=True)

# Generate enhanced reports
pipeline.generate_enhanced_reports_for_upcoming(days_ahead=7, force_fresh=True)
```

## Data Sources

### Primary: Sportradar API
- **Endpoint**: `https://api.sportradar.us/wnba/trial/v7/en/games/{game_id}/boxscore.json`
- **Rate Limit**: 100ms between requests
- **Caching**: 24 hours for historical games
- **Fallback**: ESPN API on 404 errors

### Fallback: ESPN API
- **Endpoint**: `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/summary`
- **Rate Limit**: 200ms between requests
- **Data Normalization**: Converts ESPN format to unified schema

### Roster Validation: ESPN Rosters
- **Endpoint**: `https://site.api.espn.com/apis/site/v2/sports/basketball/wnba/teams/{team_id}/roster`
- **Cache Duration**: 6 hours
- **Validation**: Player name matching and status checking

## Enhanced Features

### 1. Last 10 Games (Team Stats)
- **Fresh Data**: Always fetches latest boxscore data
- **Advanced Metrics**: ORTG, DRTG, Pace calculations
- **Game Details**: Individual game results and statistics
- **Validation**: Team name verification against current rosters

### 2. Players Last 10 Games
- **Player Validation**: All names checked against current rosters
- **Advanced Stats**: Efficiency rating, true shooting %, usage rate
- **Per-Game Data**: Individual game statistics for each player
- **Team Aggregates**: Team-level totals and averages

### 3. Head-to-Head Player Stats
- **H2H Games Only**: Statistics from games between specific teams
- **Player Comparison**: Side-by-side player performance
- **Team Totals**: Team averages in H2H matchups
- **Historical Context**: Multiple seasons of H2H data

## Report Generation

### Enhanced Reports Include:
- **roster_check.md** - Current team rosters with injury status
- **last10_home.md** - Home team last 10 games statistics
- **last10_away.md** - Away team last 10 games statistics
- **players_home.md** - Home team player statistics
- **players_away.md** - Away team player statistics
- **h2h_report.md** - Head-to-head player statistics
- **all_stat.md** - Comprehensive team comparison

### Report Features:
- **Data Source Transparency** - Clear indication of data sources
- **Freshness Indicators** - Timestamps and cache status
- **Quality Metrics** - Success rates and validation status
- **Error Handling** - Graceful degradation when data unavailable

## Data Quality Validation

### Validation Checks:
- **Boxscore Availability** - All games have valid boxscore data
- **Player Name Accuracy** - All players exist in current rosters
- **Stat Completeness** - Required statistics present for all players
- **Data Freshness** - Cache validation and refresh triggers
- **API Reliability** - Fallback mechanism testing

### Validation Command:
```bash
python tools/validate_boxscores.py --days 30 --verbose
```

## Configuration

### Environment Variables:
```bash
# Required
SPORTRADAR_API_KEY=your_sportradar_key

# Optional
ESPN_API_KEY=your_espn_key
```

### Cache Directories:
```
data/cache/
├── boxscores/          # Boxscore data cache
├── rosters/            # Team roster cache
├── last10/             # Last 10 games cache
├── players_last10/     # Players last 10 cache
└── players_h2h/        # H2H players cache
```

## Error Handling

### Graceful Degradation:
- **API Failures** - Automatic fallback to alternative sources
- **Missing Data** - Clear indication of unavailable statistics
- **Invalid Players** - Filtering out non-roster players
- **Cache Issues** - Fresh data fetch when cache invalid

### Logging:
- **Comprehensive Logging** - All operations logged with timestamps
- **Error Tracking** - Failed fetches logged to `logs/boxscore_failed.log`
- **Performance Metrics** - Success rates and timing information
- **Debug Information** - Detailed logs for troubleshooting

## Performance

### Optimization Features:
- **Rate Limiting** - Prevents API rate limit violations
- **Smart Caching** - Reduces redundant API calls
- **Parallel Processing** - Efficient handling of multiple teams
- **Memory Management** - Optimized data structures and cleanup

### Expected Performance:
- **Team Data Refresh**: ~2-3 seconds per team
- **H2H Data Refresh**: ~1-2 seconds per team pair
- **Full Pipeline**: ~30-60 seconds for 7 days of upcoming matches
- **Cache Hit Rate**: ~80% for historical games

## Troubleshooting

### Common Issues:

1. **404 Errors from Sportradar**
   - **Cause**: Game ID mismatch or future season data
   - **Solution**: Automatic fallback to ESPN API

2. **Player Name Mismatches**
   - **Cause**: Roster changes or data inconsistencies
   - **Solution**: Automatic name validation and correction

3. **Stale Cache Data**
   - **Cause**: Old cache files not refreshed
   - **Solution**: Use `--force-fresh` flag or clear caches

4. **API Rate Limits**
   - **Cause**: Too many requests in short time
   - **Solution**: Built-in rate limiting and retry logic

### Debug Commands:
```bash
# Verbose logging
python tools/run_enhanced_pipeline.py --verbose

# Validate specific time period
python tools/validate_boxscores.py --days 7 --verbose

# Clear caches and run fresh
python tools/run_enhanced_pipeline.py --clear-cache --force-fresh
```

## Future Enhancements

### Planned Features:
- **Real-time Updates** - Live data during games
- **Advanced Analytics** - Machine learning predictions
- **Custom Reports** - User-defined report templates
- **API Monitoring** - Health checks and alerting
- **Data Export** - CSV/JSON export capabilities

### Integration Opportunities:
- **Database Storage** - PostgreSQL/MongoDB integration
- **Cloud Deployment** - AWS/Azure deployment options
- **API Endpoints** - REST API for external access
- **Web Dashboard** - Real-time statistics dashboard

## Contributing

### Development Setup:
1. Clone repository
2. Install dependencies: `pip install -r requirements.txt`
3. Set environment variables
4. Run tests: `python -m pytest tests/`
5. Run validation: `python tools/validate_boxscores.py`

### Code Standards:
- **Type Hints** - All functions include type annotations
- **Error Handling** - Comprehensive exception handling
- **Logging** - Detailed logging for all operations
- **Documentation** - Inline documentation and docstrings
- **Testing** - Unit tests for all major functions

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues, questions, or contributions:
- **Issues**: Create GitHub issue with detailed description
- **Documentation**: Check this README and inline code documentation
- **Logs**: Review log files in `logs/` directory for debugging
- **Validation**: Use validation tools to diagnose data quality issues


