#!/usr/bin/env python3
import logging
import os
from pathlib import Path
from datetime import datetime

class SportradarLogger:
    """Comprehensive logging system for Sportradar API operations"""
    
    def __init__(self, log_file: str = "logs/sportradar_api.log"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Configure logging
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.log_file, encoding='utf-8'),
                logging.StreamHandler()  # Also log to console
            ]
        )
        
        self.logger = logging.getLogger('sportradar_api')
        self.logger.info("Sportradar API Logger initialized")
    
    def info(self, message: str):
        """Log successful operations"""
        self.logger.info(message)
    
    def debug(self, message: str):
        """Log cache hits and debug info"""
        self.logger.debug(message)
    
    def warning(self, message: str):
        """Log warnings and non-critical issues"""
        self.logger.warning(message)
    
    def error(self, message: str):
        """Log errors and critical issues"""
        self.logger.error(message)
    
    def api_request(self, endpoint: str, status_code: int, response_time: float = None):
        """Log API request details"""
        if status_code == 200:
            self.info(f"API Request SUCCESS: {endpoint} (Status: {status_code})")
        elif status_code == 429:
            self.warning(f"API Rate Limit: {endpoint} (Status: {status_code})")
        else:
            self.error(f"API Request FAILED: {endpoint} (Status: {status_code})")
    
    def cache_hit(self, file_path: str):
        """Log when using cached data"""
        self.debug(f"Cache HIT: Using cached data from {file_path}")
    
    def cache_miss(self, file_path: str):
        """Log when cache miss occurs"""
        self.debug(f"Cache MISS: No cached data found at {file_path}")
    
    def player_stats_collected(self, team: str, game_count: int, player_count: int):
        """Log successful player stats collection"""
        self.info(f"Player stats collected for {team}: {game_count} games, {player_count} player records")
    
    def game_skipped(self, game_id: str, reason: str):
        """Log when a game is skipped"""
        self.warning(f"Game SKIPPED: {game_id} - {reason}")
    
    def season_processed(self, team: str, season: int, game_count: int):
        """Log season processing completion"""
        self.info(f"Season {season} processed for {team}: {game_count} games found")
    
    def rate_limit_wait(self, seconds: int):
        """Log rate limiting delays"""
        self.debug(f"Rate limiting: waiting {seconds} seconds")


