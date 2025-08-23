#!/usr/bin/env python3
"""
🚀 Modern AI-Driven WNBA Betting Prediction System
Main execution script for the complete AI system
"""

import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
from typing import Dict, List, Optional, Any

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

# Import our AI components
from ai_predictor import ModernWNBAPredictor
from odds_manager import AdvancedOddsManager
from model_trainer import AutomaticModelTrainer

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/ai_system.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class WNBA_AI_System:
    """Complete AI-driven WNBA prediction system"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Initialize components
        logger.info("🚀 Initializing WNBA AI System...")
        
        # 1. AI Predictor
        self.ai_predictor = ModernWNBAPredictor(self.config)
        
        # 2. Odds Manager
        self.odds_manager = AdvancedOddsManager(self.config)
        
        # 3. Model Trainer
        self.model_trainer = AutomaticModelTrainer(self.config)
        
        # 4. System Status
        self.system_status = {
            "initialized": True,
            "last_run": None,
            "total_predictions": 0,
            "model_accuracy": 0.0
        }
        
        logger.info("✅ WNBA AI System initialized successfully!")
    
    def run_complete_prediction_cycle(self) -> Dict[str, Any]:
        """Run complete prediction cycle"""
        logger.info("🔄 Starting complete prediction cycle...")
        
        try:
            # 1. Fetch comprehensive odds data
            logger.info("📊 Step 1: Fetching odds data...")
            odds_df = self.odds_manager.fetch_odds_comprehensive()
            
            if odds_df.empty:
                logger.error("❌ No odds data available")
                return {"success": False, "error": "No odds data"}
            
            logger.info(f"✅ Retrieved {len(odds_df)} events with odds")
            
            # 2. Load or train AI model
            logger.info("🧠 Step 2: Loading AI model...")
            if not self.model_trainer.load_best_model():
                logger.warning("⚠️  No trained model found, training new model...")
                
                # Create sample training data (in production, you'd load real historical data)
                training_data = self._create_sample_training_data()
                features_df = self.model_trainer.create_advanced_features(training_data)
                
                if not self.model_trainer.train_model(features_df):
                    logger.error("❌ Failed to train model")
                    return {"success": False, "error": "Model training failed"}
                
                # Load the newly trained model
                if not self.model_trainer.load_best_model():
                    logger.error("❌ Failed to load newly trained model")
                    return {"success": False, "error": "Model loading failed"}
            
            # 3. Generate predictions
            logger.info("🎯 Step 3: Generating AI predictions...")
            
            # Create features for current games
            current_features = self._create_current_game_features(odds_df)
            
            # Generate predictions
            predictions_df = self.ai_predictor.generate_predictions(current_features, odds_df)
            
            if predictions_df.empty:
                logger.error("❌ No predictions generated")
                return {"success": False, "error": "Prediction generation failed"}
            
            # 4. Apply Bayesian inference and Kelly criterion
            logger.info("🔮 Step 4: Applying Bayesian inference and Kelly criterion...")
            enhanced_predictions = self._enhance_predictions(predictions_df)
            
            # 5. Save results and generate reports
            logger.info("💾 Step 5: Saving results and generating reports...")
            self._save_results(enhanced_predictions)
            self._generate_reports(enhanced_predictions)
            
            # 6. Update system status
            self.system_status.update({
                "last_run": datetime.now().isoformat(),
                "total_predictions": len(enhanced_predictions),
                "model_accuracy": self.model_trainer.model_metadata.get('cv_accuracy_mean', 0.0)
            })
            
            logger.info("🎉 Complete prediction cycle finished successfully!")
            
            return {
                "success": True,
                "predictions_count": len(enhanced_predictions),
                "data_quality": self.odds_manager.get_data_quality_report(),
                "model_performance": self.model_trainer.get_performance_summary()
            }
            
        except Exception as e:
            logger.error(f"❌ Prediction cycle failed: {e}")
            return {"success": False, "error": str(e)}
    
    def _create_sample_training_data(self) -> pd.DataFrame:
        """Create sample training data (placeholder for real historical data)"""
        logger.info("📚 Creating sample training data...")
        
        # This is a placeholder - in production you'd load real historical WNBA data
        sample_data = []
        
        # Generate sample games
        teams = ["Atlanta Dream", "Chicago Sky", "Connecticut Sun", "Dallas Wings", 
                "Indiana Fever", "Las Vegas Aces", "Los Angeles Sparks", "Minnesota Lynx",
                "New York Liberty", "Phoenix Mercury", "Seattle Storm", "Washington Mystics"]
        
        for i in range(100):  # 100 sample games
            home_team = teams[i % len(teams)]
            away_team = teams[(i + 1) % len(teams)]
            
            # Simulate game outcome
            home_win = 1 if i % 3 != 0 else 0  # 2/3 home win rate
            
            sample_data.append({
                'date': datetime.now() - timedelta(days=i),
                'home_team': home_team,
                'away_team': away_team,
                'home_points': 80 + (i % 20),
                'away_points': 75 + (i % 20),
                'home_win': home_win,
                'away_win': 1 - home_win,
                'home_elo': 1500 + (i % 100),
                'away_elo': 1500 + ((i + 1) % 100)
            })
        
        return pd.DataFrame(sample_data)
    
    def _create_current_game_features(self, odds_df: pd.DataFrame) -> pd.DataFrame:
        """Create features for current games"""
        logger.info("🔧 Creating features for current games...")
        
        # Create basic game structure
        current_games = []
        
        for _, row in odds_df.iterrows():
            current_games.append({
                'date': datetime.now(),
                'home_team': row['home_team'],
                'away_team': row['away_team'],
                'home_points': 0,  # Placeholder
                'away_points': 0,  # Placeholder
                'home_win': 0.5,   # Placeholder
                'away_win': 0.5,   # Placeholder
                'home_elo': 1500,  # Default Elo
                'away_elo': 1500   # Default Elo
            })
        
        games_df = pd.DataFrame(current_games)
        
        # Create advanced features
        features_df = self.model_trainer.create_advanced_features(games_df)
        
        return features_df
    
    def _enhance_predictions(self, predictions_df: pd.DataFrame) -> pd.DataFrame:
        """Enhance predictions with Bayesian inference and Kelly criterion"""
        logger.info("🔮 Enhancing predictions...")
        
        enhanced_predictions = []
        
        for _, row in predictions_df.iterrows():
            # Apply Bayesian inference
            home_prob_refined = self.ai_predictor.predict_with_bayesian_inference(
                row, row['home_probability']
            )
            away_prob_refined = 1 - home_prob_refined
            
            # Calculate Kelly stakes for different risk profiles
            home_kelly_conservative = self.ai_predictor.calculate_dynamic_kelly_stake(
                home_prob_refined, row['home_odds'], 'conservative'
            )
            home_kelly_moderate = self.ai_predictor.calculate_dynamic_kelly_stake(
                home_prob_refined, row['home_odds'], 'moderate'
            )
            home_kelly_aggressive = self.ai_predictor.calculate_dynamic_kelly_stake(
                home_prob_refined, row['home_odds'], 'aggressive'
            )
            
            away_kelly_conservative = self.ai_predictor.calculate_dynamic_kelly_stake(
                away_prob_refined, row['away_odds'], 'conservative'
            )
            away_kelly_moderate = self.ai_predictor.calculate_dynamic_kelly_stake(
                away_prob_refined, row['away_odds'], 'moderate'
            )
            away_kelly_aggressive = self.ai_predictor.calculate_dynamic_kelly_stake(
                away_prob_refined, row['away_odds'], 'aggressive'
            )
            
            enhanced_predictions.append({
                'date': row['date'],
                'home_team': row['home_team'],
                'away_team': row['away_team'],
                'home_probability': home_prob_refined,
                'away_probability': away_prob_refined,
                'home_odds': row['home_odds'],
                'away_odds': row['away_odds'],
                'home_edge': home_prob_refined - (1 / row['home_odds']),
                'away_edge': away_prob_refined - (1 / row['away_odds']),
                'home_kelly_conservative': home_kelly_conservative,
                'home_kelly_moderate': home_kelly_moderate,
                'home_kelly_aggressive': home_kelly_aggressive,
                'away_kelly_conservative': away_kelly_conservative,
                'away_kelly_moderate': away_kelly_moderate,
                'away_kelly_aggressive': away_kelly_aggressive,
                'spread': row.get('spread'),
                'total': row.get('total'),
                'num_bookmakers': row['num_bookmakers'],
                'data_source': row.get('data_source', 'Unknown'),
                'data_quality_score': row.get('data_quality_score', 0.0),
                'ai_model_version': self.model_trainer.model_metadata.get('version', 'unknown'),
                'bayesian_applied': True,
                'prediction_timestamp': datetime.now().isoformat()
            })
        
        enhanced_df = pd.DataFrame(enhanced_predictions)
        
        # Sort by best edge
        enhanced_df['best_edge'] = enhanced_df[['home_edge', 'away_edge']].max(axis=1)
        enhanced_df = enhanced_df.sort_values('best_edge', ascending=False)
        
        return enhanced_df
    
    def _save_results(self, predictions_df: pd.DataFrame):
        """Save prediction results"""
        try:
            # Create output directory
            output_dir = Path("data/processed")
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Save comprehensive predictions
            output_file = output_dir / f"ai_predictions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            predictions_df.to_csv(output_file, index=False)
            
            # Update live recommendations
            live_file = output_dir / "live_recommendations.csv"
            live_predictions = predictions_df[['date', 'home_team', 'away_team', 'best_edge']].copy()
            live_predictions['game'] = live_predictions['away_team'] + ' @ ' + live_predictions['home_team']
            
            # Select best bet for each game
            live_recommendations = []
            for _, row in live_predictions.iterrows():
                game_predictions = predictions_df[
                    (predictions_df['home_team'] == row['home_team']) &
                    (predictions_df['away_team'] == row['away_team'])
                ]
                
                if not game_predictions.empty:
                    best_prediction = game_predictions.iloc[0]
                    
                    if best_prediction['home_edge'] > best_prediction['away_edge']:
                        bet_on = "HOME"
                        prob = best_prediction['home_probability']
                        odds = best_prediction['home_odds']
                        edge = best_prediction['home_edge']
                        kelly_stake = best_prediction['home_kelly_moderate']
                    else:
                        bet_on = "AWAY"
                        prob = best_prediction['away_probability']
                        odds = best_prediction['away_odds']
                        edge = best_prediction['away_edge']
                        kelly_stake = best_prediction['away_kelly_moderate']
                    
                    live_recommendations.append({
                        'commence_time': best_prediction['date'],
                        'game': best_prediction['away_team'] + ' @ ' + best_prediction['home_team'],
                        'bet_on': bet_on,
                        'prob': prob,
                        'odds': odds,
                        'edge': edge,
                        'stake_frac': kelly_stake,
                        'stake_amount': kelly_stake * 1000  # Assuming $1000 bankroll
                    })
            
            live_df = pd.DataFrame(live_recommendations)
            live_df.to_csv(live_file, index=False)
            
            logger.info(f"✅ Results saved: {output_file}")
            logger.info(f"✅ Live recommendations updated: {live_file}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save results: {e}")
    
    def _generate_reports(self, predictions_df: pd.DataFrame):
        """Generate comprehensive reports"""
        try:
            # Create reports directory
            reports_dir = Path("reports")
            reports_dir.mkdir(exist_ok=True)
            
            # Generate AI predictions report
            ai_report_file = reports_dir / f"ai_predictions_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            
            report_content = [
                '# 🤖 AI-Driven WNBA Predictions Report',
                f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
                '',
                '## 🎯 System Overview',
                f'- **AI Model Version**: {self.model_trainer.model_metadata.get("version", "unknown")}',
                f'- **Model CV Accuracy**: {self.model_trainer.model_metadata.get("cv_accuracy_mean", 0):.3f}',
                f'- **Bayesian Inference**: Enabled',
                f'- **Dynamic Kelly Criterion**: Enabled',
                f'- **Total Predictions**: {len(predictions_df)}',
                '',
                '## 📊 Predictions Summary',
                '',
                '| Game | Best Bet | Probability | Odds | Edge | Kelly Stake |',
                '|---|---|---|---|---|---|'
            ]
            
            for _, row in predictions_df.head(10).iterrows():  # Top 10 predictions
                if row['home_edge'] > row['away_edge']:
                    best_bet = f"HOME ({row['home_team']})"
                    prob = row['home_probability']
                    odds = row['home_odds']
                    edge = row['home_edge']
                    kelly = row['home_kelly_moderate']
                else:
                    best_bet = f"AWAY ({row['away_team']})"
                    prob = row['away_probability']
                    odds = row['away_odds']
                    edge = row['away_edge']
                    kelly = row['away_kelly_moderate']
                
                report_content.append(
                    f"| {row['away_team']} @ {row['home_team']} | {best_bet} | {prob:.3f} | {odds:.2f} | {edge:.3f} | {kelly:.3f} |"
                )
            
            # Add system metrics
            report_content.extend([
                '',
                '## 🔧 System Metrics',
                '',
                '### Data Quality:',
                f'- **Completeness**: {self.odds_manager.data_quality_metrics.get("completeness", 0):.3f}',
                f'- **Freshness**: {self.odds_manager.data_quality_metrics.get("freshness", 0):.3f}',
                f'- **Consistency**: {self.odds_manager.data_quality_metrics.get("consistency", 0):.3f}',
                '',
                '### Model Performance:',
                f'- **CV Accuracy**: {self.model_trainer.model_metadata.get("cv_accuracy_mean", 0):.3f}',
                f'- **CV Std**: {self.model_trainer.model_metadata.get("cv_accuracy_std", 0):.3f}',
                f'- **Features Used**: {self.model_trainer.model_metadata.get("n_features", 0)}',
                '',
                '## 🚀 AI Features',
                '',
                '- **Ensemble Models**: XGBoost, LightGBM, Logistic Regression, Random Forest',
                '- **Feature Engineering**: 50+ advanced features including Elo ratings, momentum, H2H',
                '- **Bayesian Inference**: Refines predictions with prior knowledge',
                '- **Dynamic Kelly Criterion**: Adjusts stakes based on risk profile',
                '- **Auto-retraining**: Weekly retraining with performance monitoring',
                '- **Multi-API Support**: The Odds API + ESPN + SportsData.io fallbacks',
                '- **Rate Limiting**: Safe API querying with intelligent fallbacks',
                '- **Data Quality Monitoring**: Real-time quality metrics and alerts'
            ])
            
            with open(ai_report_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(report_content))
            
            # Update live report
            live_report_file = reports_dir / "live_report.md"
            live_predictions = predictions_df[['date', 'home_team', 'away_team', 'best_edge']].copy()
            
            live_report_content = [
                '# Live WNBA Recommendations (AI-Powered)',
                f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
                '',
                '| Time | Game | Bet | Prob | Odds | Edge | Stake |',
                '|---|---|---|---|---|---|---|'
            ]
            
            for _, row in live_predictions.head(5).iterrows():  # Top 5 live recommendations
                game_predictions = predictions_df[
                    (predictions_df['home_team'] == row['home_team']) &
                    (predictions_df['away_team'] == row['away_team'])
                ]
                
                if not game_predictions.empty:
                    best_prediction = game_predictions.iloc[0]
                    
                    if best_prediction['home_edge'] > best_prediction['away_edge']:
                        bet_on = "HOME"
                        prob = best_prediction['home_probability']
                        odds = best_prediction['home_odds']
                        edge = best_prediction['home_edge']
                        stake = best_prediction['home_kelly_moderate'] * 1000
                    else:
                        bet_on = "AWAY"
                        prob = best_prediction['away_probability']
                        odds = best_prediction['away_odds']
                        edge = best_prediction['away_edge']
                        stake = best_prediction['away_kelly_moderate'] * 1000
                    
                    live_report_content.append(
                        f"| {best_prediction['date']} | {best_prediction['away_team']} @ {best_prediction['home_team']} | {bet_on} | {prob:.3f} | {odds:.2f} | {edge:.3f} | ${stake:.2f} |"
                    )
            
            with open(live_report_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(live_report_content))
            
            logger.info(f"✅ AI report generated: {ai_report_file}")
            logger.info(f"✅ Live report updated: {live_report_file}")
            
        except Exception as e:
            logger.error(f"❌ Failed to generate reports: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            "system": self.system_status,
            "ai_model": {
                "version": self.model_trainer.model_metadata.get('version', 'unknown'),
                "cv_accuracy": self.model_trainer.model_metadata.get('cv_accuracy_mean', 0),
                "last_training": self.model_trainer.model_metadata.get('training_date', 'unknown')
            },
            "odds_manager": self.odds_manager.get_data_quality_report(),
            "model_trainer": self.model_trainer.get_performance_summary()
        }

def main():
    """Main execution function"""
    print("🚀 WNBA AI Prediction System")
    print("=" * 50)
    
    # Configuration
    config = {
        "ODDS_API_KEY": "26aba56f074d2364a9bc74a58d403e03",
        "BAYESIAN_ENABLED": True,
        "KELLY_FRACTION": 0.25,
        "MAX_KELLY_STAKE": 0.1,
        "MIN_EDGE": 0.05,
        "ELO_K_FACTOR": 20.0,
        "ELO_HOME_ADVANTAGE": 60.0,
        "ROLLING_WINDOWS": [1, 3, 5, 10, 20],
        "INCLUDE_NEWS_FEATURES": False,
        "CACHE_TTL_HOURS": 1,
        "CACHE_DIR": "data/cache",
        "MODELS_DIR": "models",
        "MIN_TRAINING_SAMPLES": 100,
        "RETRAIN_THRESHOLD": 0.05,
        "RETRAIN_FREQUENCY_DAYS": 7,
        "MAX_FEATURES": 50,
        "CV_FOLDS": 5,
        "RANDOM_STATE": 42
    }
    
    try:
        # Initialize system
        ai_system = WNBA_AI_System(config)
        
        # Show system status
        print("\n📊 System Status:")
        status = ai_system.get_system_status()
        print(f"  AI Model: {status['ai_model']['version']}")
        print(f"  CV Accuracy: {status['ai_model']['cv_accuracy']:.3f}")
        print(f"  Data Quality: {status['odds_manager']['overall_score']:.3f}")
        
        # Run prediction cycle
        print("\n🔄 Running AI prediction cycle...")
        result = ai_system.run_complete_prediction_cycle()
        
        if result['success']:
            print(f"✅ Success! Generated {result['predictions_count']} predictions")
            print(f"📈 Data Quality: {result['data_quality']['overall_score']:.3f}")
            print(f"🧠 Model Performance: {result['model_performance'].get('overall', {}).get('average_accuracy', 0):.3f}")
        else:
            print(f"❌ Failed: {result.get('error', 'Unknown error')}")
        
        # Final system status
        print("\n📊 Final System Status:")
        final_status = ai_system.get_system_status()
        print(f"  Total Predictions: {final_status['system']['total_predictions']}")
        print(f"  Last Run: {final_status['system']['last_run']}")
        print(f"  Model Accuracy: {final_status['system']['model_accuracy']:.3f}")
        
    except Exception as e:
        logger.error(f"System execution failed: {e}")
        print(f"❌ System execution failed: {e}")

if __name__ == "__main__":
    main()
