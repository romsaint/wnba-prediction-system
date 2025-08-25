#!/usr/bin/env python3
"""
FastAPI REST API for NBA Prediction System with Odds
Provides real-time access to NBA predictions and odds data
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
import logging
import uvicorn
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import pandas as pd
import json

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from nba_prediction_with_odds import NBAPredictionWithOdds, NBAPrediction

# Pydantic models for API
class DateRangeRequest(BaseModel):
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")

class PredictionResponse(BaseModel):
    timestamp: str
    date: str
    home_team: str
    away_team: str
    predicted_winner: str
    winner_probability: float
    over_under_161_5: str
    over_probability: float
    under_probability: float
    bookmaker_odds: Dict[str, Any]
    game_id: str
    confidence_level: str

class PredictionSummary(BaseModel):
    total_predictions: int
    home_wins: int
    away_wins: int
    home_win_percentage: float
    over_predictions: int
    under_predictions: int
    over_percentage: float
    average_winner_probability: float
    last_updated: str

class HealthCheck(BaseModel):
    status: str
    timestamp: str
    version: str
    components: Dict[str, str]

# Initialize FastAPI app
app = FastAPI(
    title="NBA Prediction API",
    description="Comprehensive NBA prediction system with real-time odds integration",
    version="1.0.0",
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

# Global variables
prediction_system: Optional[NBAPredictionWithOdds] = None
logger: Optional[logging.Logger] = None

@app.on_event("startup")
async def startup_event():
    """Initialize the prediction system on startup"""
    global prediction_system, logger
    
    try:
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        logger = logging.getLogger(__name__)
        
        # Initialize prediction system
        prediction_system = NBAPredictionWithOdds()
        logger.info("NBA Prediction API started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start NBA Prediction API: {e}")
        raise

@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint with API information"""
    return {
        "message": "NBA Prediction API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint"""
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Check component health
        components = {
            "data_fetcher": "healthy" if prediction_system.data_fetcher else "unhealthy",
            "feature_engineer": "healthy" if prediction_system.feature_engineer else "unhealthy",
            "ml_trainer": "healthy" if prediction_system.ml_trainer else "unhealthy",
            "odds_manager": "healthy" if prediction_system.odds_manager else "unhealthy"
        }
        
        return HealthCheck(
            status="healthy",
            timestamp=datetime.now().isoformat(),
            version="1.0.0",
            components=components
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")

@app.post("/predictions/generate", response_model=Dict[str, Any])
async def generate_predictions(
    date_range: DateRangeRequest,
    background_tasks: BackgroundTasks
):
    """
    Generate NBA predictions for a specific date range
    
    This endpoint accepts start and end dates and generates comprehensive
    predictions including ML model outputs and bookmaker odds.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Parse dates
        try:
            start_date = datetime.strptime(date_range.start_date, "%Y-%m-%d")
            end_date = datetime.strptime(date_range.end_date, "%Y-%m-%d")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
        
        # Validate date range
        if start_date > end_date:
            raise HTTPException(status_code=400, detail="Start date must be before end date")
        
        if (end_date - start_date).days > 30:
            raise HTTPException(status_code=400, detail="Date range cannot exceed 30 days")
        
        logger.info(f"Generating predictions for {start_date.date()} to {end_date.date()}")
        
        # Generate predictions
        predictions = prediction_system.generate_predictions_for_date_range(start_date, end_date)
        
        return {
            "status": "success",
            "message": f"Generated {len(predictions)} predictions",
            "date_range": {
                "start_date": date_range.start_date,
                "end_date": date_range.end_date
            },
            "predictions_count": len(predictions),
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to generate predictions: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/predictions", response_model=List[PredictionResponse])
async def get_predictions(
    start_date: Optional[str] = Query(None, description="Filter by start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Filter by end date (YYYY-MM-DD)"),
    team: Optional[str] = Query(None, description="Filter by team name"),
    limit: int = Query(100, description="Maximum number of predictions to return", ge=1, le=1000)
):
    """
    Retrieve stored NBA predictions with optional filtering
    
    Supports filtering by date range and team name, with configurable result limits.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Load predictions from file
        if not prediction_system.predictions_file.exists():
            return []
        
        with open(prediction_system.predictions_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        predictions = data.get("predictions", [])
        
        # Apply filters
        if start_date:
            try:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
                predictions = [p for p in predictions if p.get('date', '') >= start_date]
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid start_date format")
        
        if end_date:
            try:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d")
                predictions = [p for p in predictions if p.get('date', '') <= end_date]
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid end_date format")
        
        if team:
            team_lower = team.lower()
            predictions = [p for p in predictions 
                         if team_lower in p.get('home_team', '').lower() 
                         or team_lower in p.get('away_team', '').lower()]
        
        # Apply limit
        predictions = predictions[:limit]
        
        logger.info(f"Retrieved {len(predictions)} predictions")
        return predictions
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve predictions: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/predictions/summary", response_model=PredictionSummary)
async def get_predictions_summary():
    """
    Get summary statistics for all stored predictions
    
    Returns comprehensive statistics including win percentages, over/under ratios,
    and average confidence levels.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        summary = prediction_system.get_predictions_summary()
        
        if "error" in summary:
            raise HTTPException(status_code=404, detail=summary["error"])
        
        return PredictionSummary(**summary)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get predictions summary: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/predictions/latest", response_model=List[PredictionResponse])
async def get_latest_predictions(
    count: int = Query(10, description="Number of latest predictions to return", ge=1, le=100)
):
    """
    Get the most recent NBA predictions
    
    Returns the latest predictions based on timestamp, useful for
    real-time monitoring and updates.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Load predictions from file
        if not prediction_system.predictions_file.exists():
            return []
        
        with open(prediction_system.predictions_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        predictions = data.get("predictions", [])
        
        # Sort by timestamp (newest first) and take latest
        predictions.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        latest_predictions = predictions[:count]
        
        logger.info(f"Retrieved {len(latest_predictions)} latest predictions")
        return latest_predictions
        
    except Exception as e:
        logger.error(f"Failed to retrieve latest predictions: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/teams", response_model=List[str])
async def get_teams():
    """
    Get list of all NBA teams
    
    Returns a comprehensive list of all NBA teams available in the system.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Get teams from data fetcher
        teams_df = prediction_system.data_fetcher.get_teams()
        
        if teams_df.empty:
            return []
        
        # Extract team names
        team_names = teams_df['full_name'].tolist()
        team_names.sort()
        
        logger.info(f"Retrieved {len(team_names)} NBA teams")
        return team_names
        
    except Exception as e:
        logger.error(f"Failed to retrieve teams: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/schedule", response_model=Dict[str, Any])
async def get_schedule(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)")
):
    """
    Get NBA schedule for a specific date range
    
    Returns the complete schedule including game times, teams, and venues
    for the specified date range.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Parse dates
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
        
        # Get schedule
        schedule = prediction_system.get_nba_schedule(start_dt, end_dt)
        
        if schedule.empty:
            return {"games": [], "count": 0}
        
        # Convert to list of dictionaries
        games = []
        for _, game in schedule.iterrows():
            game_dict = {
                "id": game.get('id', ''),
                "date": game.get('date', ''),
                "time": game.get('time', ''),
                "home_team": game.get('home_team', {}).get('name', ''),
                "away_team": game.get('visitor_team', {}).get('name', ''),
                "venue": game.get('venue', ''),
                "status": game.get('status', '')
            }
            games.append(game_dict)
        
        logger.info(f"Retrieved schedule with {len(games)} games")
        return {
            "games": games,
            "count": len(games),
            "date_range": {"start_date": start_date, "end_date": end_date}
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve schedule: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/odds/{home_team}/{away_team}")
async def get_odds(
    home_team: str,
    away_team: str,
    game_date: Optional[str] = Query(None, description="Game date (YYYY-MM-DD)")
):
    """
    Get bookmaker odds for a specific matchup
    
    Retrieves real-time odds from The Odds API for the specified teams.
    If no game date is provided, returns the most recent available odds.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Parse game date if provided
        game_dt = None
        if game_date:
            try:
                game_dt = datetime.strptime(game_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid game_date format")
        
        # Get odds
        odds = prediction_system.get_bookmaker_odds(home_team, away_team, game_dt or datetime.now())
        
        logger.info(f"Retrieved odds for {home_team} vs {away_team}")
        return {
            "home_team": home_team,
            "away_team": away_team,
            "game_date": game_date,
            "odds": odds,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve odds: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.delete("/predictions/clear")
async def clear_predictions():
    """
    Clear all stored predictions
    
    WARNING: This will permanently delete all stored prediction data.
    Use with caution.
    """
    try:
        if prediction_system is None:
            raise HTTPException(status_code=503, detail="Prediction system not initialized")
        
        # Clear predictions file
        if prediction_system.predictions_file.exists():
            prediction_system.predictions_file.unlink()
        
        # Reinitialize
        prediction_system._initialize_predictions_file()
        
        logger.info("All predictions cleared successfully")
        return {"status": "success", "message": "All predictions cleared"}
        
    except Exception as e:
        logger.error(f"Failed to clear predictions: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors"""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)}
    )

if __name__ == "__main__":
    # Run the API server
    uvicorn.run(
        "nba_prediction_api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
