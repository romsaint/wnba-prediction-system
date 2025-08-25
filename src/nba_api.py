#!/usr/bin/env python3
"""
NBA Prediction REST API
FastAPI-based API for real-time NBA predictions with date validation
"""

from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import logging
import uvicorn
from pathlib import Path
import sys

# Add src to path for imports
sys.path.append(str(Path(__file__).parent))

from nba_data_fetcher import EnhancedNBADataFetcher
from nba_feature_engineering import NBAFeatureEngineer
from nba_ml_trainer import NBAMLTrainer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="NBA Prediction API",
    description="Advanced NBA betting prediction system with balldontlie integration",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for API requests/responses
class PredictionRequest(BaseModel):
    home_team: str = Field(..., description="Home team name")
    away_team: str = Field(..., description="Away team name")
    game_date: str = Field(..., description="Game date in YYYY-MM-DD format")
    season: Optional[int] = Field(None, description="NBA season year (optional)")

class PredictionResponse(BaseModel):
    home_team: str
    away_team: str
    game_date: str
    predicted_winner: str
    home_win_probability: float
    away_win_probability: float
    confidence: float
    over_161_5_probability: float
    under_161_5_probability: float
    predicted_total_direction: str
    prediction_timestamp: str
    model_performance: Dict[str, Any]

class ScheduleRequest(BaseModel):
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")
    season: Optional[int] = Field(None, description="NBA season year (optional)")

class ScheduleResponse(BaseModel):
    start_date: str
    end_date: str
    games: List[Dict[str, Any]]
    total_games: int

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    api_version: str
    models_loaded: bool
    data_fetcher_status: str
    feature_engineer_status: str
    ml_trainer_status: str

# Global components
data_fetcher: Optional[EnhancedNBADataFetcher] = None
feature_engineer: Optional[NBAFeatureEngineer] = None
ml_trainer: Optional[NBAMLTrainer] = None

def get_components():
    """Dependency to get initialized components"""
    if data_fetcher is None or feature_engineer is None or ml_trainer is None:
        raise HTTPException(status_code=503, detail="System components not initialized")
    return data_fetcher, feature_engineer, ml_trainer

def validate_date_format(date_str: str) -> datetime:
    """Validate and parse date string"""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid date format: {date_str}. Use YYYY-MM-DD format."
        )

def validate_date_range(start_date: datetime, end_date: datetime):
    """Validate date range"""
    if start_date >= end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date must be before end date"
        )
    
    # Limit to reasonable range (e.g., not more than 1 year in the future)
    max_future_date = datetime.now() + timedelta(days=365)
    if end_date > max_future_date:
        raise HTTPException(
            status_code=400,
            detail=f"End date cannot be more than 1 year in the future. Max allowed: {max_future_date.date()}"
        )

@app.on_event("startup")
async def startup_event():
    """Initialize system components on startup"""
    global data_fetcher, feature_engineer, ml_trainer
    
    try:
        logger.info("Initializing NBA Prediction API components...")
        
        # Initialize data fetcher
        data_fetcher = EnhancedNBADataFetcher()
        logger.info("Data fetcher initialized")
        
        # Initialize feature engineer
        feature_engineer = NBAFeatureEngineer(data_fetcher)
        logger.info("Feature engineer initialized")
        
        # Initialize ML trainer
        ml_trainer = NBAMLTrainer(data_fetcher, feature_engineer)
        logger.info("ML trainer initialized")
        
        # Try to load existing models
        if ml_trainer.load_models():
            logger.info("Existing models loaded successfully")
        else:
            logger.warning("No existing models found. Models will need to be trained.")
        
        logger.info("NBA Prediction API startup completed")
        
    except Exception as e:
        logger.error(f"Failed to initialize API components: {e}")
        raise

@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint"""
    return {
        "message": "NBA Prediction API v2.0",
        "docs": "/docs",
        "health": "/health",
        "predict": "/predict"
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        models_loaded = (
            ml_trainer is not None and 
            ml_trainer.winner_classifier is not None and
            ml_trainer.feature_scaler is not None
        )
        
        return HealthResponse(
            status="healthy" if models_loaded else "degraded",
            timestamp=datetime.now().isoformat(),
            api_version="2.0.0",
            models_loaded=models_loaded,
            data_fetcher_status="active" if data_fetcher else "inactive",
            feature_engineer_status="active" if feature_engineer else "inactive",
            ml_trainer_status="active" if ml_trainer else "inactive"
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            timestamp=datetime.now().isoformat(),
            api_version="2.0.0",
            models_loaded=False,
            data_fetcher_status="error",
            feature_engineer_status="error",
            ml_trainer_status="error"
        )

@app.post("/predict", response_model=PredictionResponse)
async def predict_match(
    request: PredictionRequest,
    components: tuple = Depends(get_components)
):
    """
    Predict match outcome and totals for a specific game
    
    Args:
        request: Prediction request with team names and game date
        components: System components (injected dependency)
    
    Returns:
        Prediction response with winner, probabilities, and totals
    """
    try:
        data_fetcher, feature_engineer, ml_trainer = components
        
        # Validate date format
        game_date = validate_date_format(request.game_date)
        
        # Validate date is not too far in the past
        min_date = datetime.now() - timedelta(days=365)
        if game_date < min_date:
            raise HTTPException(
                status_code=400,
                detail=f"Game date cannot be more than 1 year in the past. Min allowed: {min_date.date()}"
            )
        
        # Validate date is not too far in the future
        max_date = datetime.now() + timedelta(days=30)
        if game_date > max_date:
            raise HTTPException(
                status_code=400,
                detail=f"Game date cannot be more than 30 days in the future. Max allowed: {max_date.date()}"
            )
        
        logger.info(f"Making prediction for {request.away_team} @ {request.home_team} on {request.game_date}")
        
        # Create features for the match
        features = feature_engineer.create_match_features(
            request.home_team,
            request.away_team,
            game_date,
            request.season
        )
        
        if not features:
            raise HTTPException(
                status_code=500,
                detail="Failed to create features for the match"
            )
        
        # Make prediction
        prediction = ml_trainer.predict_match(features)
        
        if not prediction:
            raise HTTPException(
                status_code=500,
                detail="Failed to generate prediction"
            )
        
        # Get model performance
        model_performance = ml_trainer.get_model_performance()
        
        # Create response
        response = PredictionResponse(
            home_team=request.home_team,
            away_team=request.away_team,
            game_date=request.game_date,
            predicted_winner=prediction['predicted_winner'],
            home_win_probability=prediction['home_win_probability'],
            away_win_probability=prediction['away_win_probability'],
            confidence=prediction['confidence'],
            over_161_5_probability=prediction['over_161_5_probability'],
            under_161_5_probability=prediction['under_161_5_probability'],
            predicted_total_direction=prediction['predicted_total_direction'],
            prediction_timestamp=datetime.now().isoformat(),
            model_performance=model_performance
        )
        
        logger.info(f"Prediction completed for {request.away_team} @ {request.home_team}")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/predict_batch", response_model=List[PredictionResponse])
async def predict_batch_matches(
    requests: List[PredictionRequest],
    components: tuple = Depends(get_components)
):
    """
    Predict outcomes for multiple matches in batch
    
    Args:
        requests: List of prediction requests
        components: System components (injected dependency)
    
    Returns:
        List of prediction responses
    """
    try:
        if len(requests) > 50:  # Limit batch size
            raise HTTPException(
                status_code=400,
                detail="Batch size cannot exceed 50 matches"
            )
        
        responses = []
        for request in requests:
            try:
                # Reuse single prediction logic
                single_response = await predict_match(request, components)
                responses.append(single_response)
            except Exception as e:
                logger.warning(f"Failed to predict match {request.home_team} vs {request.away_team}: {e}")
                # Continue with other predictions
                continue
        
        if not responses:
            raise HTTPException(
                status_code=500,
                detail="No predictions could be generated"
            )
        
        logger.info(f"Batch prediction completed: {len(responses)}/{len(requests)} successful")
        return responses
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch prediction failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/schedule", response_model=ScheduleResponse)
async def get_schedule(
    request: ScheduleRequest,
    components: tuple = Depends(get_components)
):
    """
    Get NBA schedule for a specific date range
    
    Args:
        request: Schedule request with date range
        components: System components (injected dependency)
    
    Returns:
        Schedule response with games in the date range
    """
    try:
        data_fetcher, _, _ = components
        
        # Validate dates
        start_date = validate_date_format(request.start_date)
        end_date = validate_date_format(request.end_date)
        validate_date_range(start_date, end_date)
        
        logger.info(f"Fetching schedule from {start_date.date()} to {end_date.date()}")
        
        # Get schedule
        schedule = data_fetcher.get_schedule_for_date_range(start_date, end_date)
        
        if schedule.empty:
            return ScheduleResponse(
                start_date=request.start_date,
                end_date=request.end_date,
                games=[],
                total_games=0
            )
        
        # Convert to list of dictionaries
        games = []
        for _, game in schedule.iterrows():
            game_dict = {
                'id': str(game.get('id', '')),
                'date': game['date'].strftime('%Y-%m-%d') if hasattr(game['date'], 'strftime') else str(game['date']),
                'home_team': game['home_team'],
                'away_team': game['visitor_team'],
                'venue': game.get('venue', 'Unknown'),
                'status': game.get('status', 'scheduled'),
                'home_score': int(game.get('home_score', 0)),
                'away_score': int(game.get('visitor_score', 0)),
                'total_points': int(game.get('total_points', 0))
            }
            games.append(game_dict)
        
        logger.info(f"Schedule retrieved: {len(games)} games")
        
        return ScheduleResponse(
            start_date=request.start_date,
            end_date=request.end_date,
            games=games,
            total_games=len(games)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Schedule retrieval failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/teams")
async def get_teams(components: tuple = Depends(get_components)):
    """Get list of all NBA teams"""
    try:
        data_fetcher, _, _ = components
        teams = data_fetcher.get_teams()
        
        if teams.empty:
            return {"teams": [], "total": 0}
        
        # Convert to list format
        teams_list = []
        for _, team in teams.iterrows():
            team_dict = {
                'id': int(team['team_id']),
                'name': team['full_name'],
                'abbreviation': team['abbreviation'],
                'conference': team['conference'],
                'division': team['division']
            }
            teams_list.append(team_dict)
        
        return {"teams": teams_list, "total": len(teams_list)}
        
    except Exception as e:
        logger.error(f"Failed to get teams: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/model/performance")
async def get_model_performance(components: tuple = Depends(get_components)):
    """Get current model performance metrics"""
    try:
        _, _, ml_trainer = components
        
        if ml_trainer is None:
            raise HTTPException(
                status_code=503,
                detail="ML trainer not available"
            )
        
        performance = ml_trainer.get_model_performance()
        feature_importance = ml_trainer.get_feature_importance()
        
        return {
            "model_performance": performance,
            "feature_importance": feature_importance,
            "models_loaded": ml_trainer.winner_classifier is not None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get model performance: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/model/retrain")
async def retrain_models(
    start_date: str = Query(..., description="Training data start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="Training data end date (YYYY-MM-DD)"),
    optimize: bool = Query(True, description="Use Optuna for hyperparameter optimization"),
    components: tuple = Depends(get_components)
):
    """Retrain the ML models with new data"""
    try:
        _, _, ml_trainer = components
        
        # Validate dates
        train_start = validate_date_format(start_date)
        train_end = validate_date_format(end_date)
        validate_date_range(train_start, train_end)
        
        logger.info(f"Retraining models with data from {start_date} to {end_date}")
        
        # Prepare training data
        features_df, targets_df = ml_trainer.prepare_training_data(
            train_start, train_end
        )
        
        if features_df.empty or targets_df.empty:
            raise HTTPException(
                status_code=400,
                detail="No training data available for the specified date range"
            )
        
        # Train models
        winner_success = ml_trainer.train_winner_classifier(
            features_df, targets_df, optimize=optimize
        )
        
        if not winner_success:
            raise HTTPException(
                status_code=500,
                detail="Failed to train winner classifier"
            )
        
        totals_success = ml_trainer.train_totals_classifier(
            features_df, targets_df, optimize=optimize
        )
        
        if not totals_success:
            raise HTTPException(
                status_code=500,
                detail="Failed to train totals classifier"
            )
        
        # Get updated performance
        performance = ml_trainer.get_model_performance()
        
        logger.info("Model retraining completed successfully")
        
        return {
            "status": "success",
            "message": "Models retrained successfully",
            "training_data_samples": len(features_df),
            "training_data_features": len(features_df.columns),
            "model_performance": performance,
            "retraining_timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Model retraining failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

if __name__ == "__main__":
    # Run the API server
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
