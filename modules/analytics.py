"""
Analytics Engine Module
Computes quantitative analytics: hedge ratios, spreads, z-scores, correlations, etc.
"""

import logging
from typing import Dict, Optional, Tuple
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.stattools import adfuller
from sklearn.linear_model import LinearRegression

logger = logging.getLogger(__name__)

class AnalyticsEngine:
    """Computes statistical and quantitative analytics"""
    
    def __init__(self, storage_manager, resampling_engine):
        self.storage_manager = storage_manager
        self.resampling_engine = resampling_engine
    
    def compute_all(
        self,
        symbol_a: str,
        symbol_b: str,
        window: int = 20,
        timeframe: str = "1m"
    ) -> Dict:
        """Compute all analytics for two symbols"""
        try:
            # Get price data
            df_a = self.storage_manager.get_resampled_df(symbol_a, timeframe, limit=window * 2)
            df_b = self.storage_manager.get_resampled_df(symbol_b, timeframe, limit=window * 2)
            
            if df_a.empty or df_b.empty or len(df_a) < window or len(df_b) < window:
                return {
                    "status": "insufficient_data",
                    "symbol_a": symbol_a,
                    "symbol_b": symbol_b,
                    "required": window,
                    "available_a": len(df_a),
                    "available_b": len(df_b)
                }
            
            # Merge on timestamp
            df = pd.merge(df_a, df_b, on='timestamp', suffixes=('_a', '_b'))
            
            if len(df) < window:
                return {"status": "insufficient_aligned_data", "available": len(df)}
            
            # Use most recent window
            df = df.tail(window)
            
            # Extract prices
            prices_a = df['close_a'].values
            prices_b = df['close_b'].values
            
            # 1. Price statistics
            stats_a = self._price_statistics(prices_a, df['volume_a'].values)
            stats_b = self._price_statistics(prices_b, df['volume_b'].values)
            
            # 2. Hedge ratio (OLS)
            hedge_ratio, r_squared = self._compute_hedge_ratio(prices_a, prices_b)
            
            # 3. Spread
            spread = prices_a - hedge_ratio * prices_b
            
            # 4. Z-score
            z_score = self._compute_zscore(spread)
            
            # 5. Rolling correlation
            correlation = np.corrcoef(prices_a, prices_b)[0, 1]
            
            # 6. Volume analysis
            volume_ratio = df['volume_a'].sum() / df['volume_b'].sum() if df['volume_b'].sum() > 0 else 1.0
            
            # 7. Custom metric: Price momentum ratio
            momentum_a = (prices_a[-1] - prices_a[0]) / prices_a[0] if prices_a[0] != 0 else 0
            momentum_b = (prices_b[-1] - prices_b[0]) / prices_b[0] if prices_b[0] != 0 else 0
            momentum_divergence = momentum_a - momentum_b
            
            return {
                "status": "success",
                "timestamp": df['timestamp'].iloc[-1],
                "symbol_a": symbol_a,
                "symbol_b": symbol_b,
                "window": window,
                "price_stats_a": stats_a,
                "price_stats_b": stats_b,
                "hedge_ratio": float(hedge_ratio),
                "r_squared": float(r_squared),
                "spread": {
                    "current": float(spread[-1]),
                    "mean": float(np.mean(spread)),
                    "std": float(np.std(spread)),
                    "min": float(np.min(spread)),
                    "max": float(np.max(spread))
                },
                "z_score": float(z_score),
                "correlation": float(correlation),
                "volume_ratio": float(volume_ratio),
                "momentum_divergence": float(momentum_divergence),
                "spread_series": spread.tolist(),
                "prices_a": prices_a.tolist(),
                "prices_b": prices_b.tolist(),
                "timestamps": df['timestamp'].astype(str).tolist()
            }
            
        except Exception as e:
            logger.error(f"Error computing analytics: {e}")
            return {"status": "error", "message": str(e)}
    
    def _price_statistics(self, prices: np.ndarray, volumes: np.ndarray) -> Dict:
        """Calculate price statistics"""
        vwap = np.sum(prices * volumes) / np.sum(volumes) if np.sum(volumes) > 0 else np.mean(prices)
        
        return {
            "last": float(prices[-1]),
            "mean": float(np.mean(prices)),
            "std": float(np.std(prices)),
            "min": float(np.min(prices)),
            "max": float(np.max(prices)),
            "vwap": float(vwap),
            "returns": float((prices[-1] - prices[0]) / prices[0]) if prices[0] != 0 else 0
        }
    
    def _compute_hedge_ratio(self, prices_a: np.ndarray, prices_b: np.ndarray) -> Tuple[float, float]:
        """Compute hedge ratio using OLS regression"""
        X = prices_b.reshape(-1, 1)
        y = prices_a
        
        model = LinearRegression()
        model.fit(X, y)
        
        hedge_ratio = model.coef_[0]
        r_squared = model.score(X, y)
        
        return hedge_ratio, r_squared
    
    def _compute_zscore(self, spread: np.ndarray) -> float:
        """Compute z-score of current spread"""
        mean = np.mean(spread)
        std = np.std(spread)
        
        if std == 0:
            return 0.0
        
        z_score = (spread[-1] - mean) / std
        return z_score
    
    def adf_test(self, symbol_a: str, symbol_b: str, window: int = 50) -> Dict:
        """Perform Augmented Dickey-Fuller test on spread"""
        try:
            # Get data
            df_a = self.storage_manager.get_resampled_df(symbol_a, "1m", limit=window)
            df_b = self.storage_manager.get_resampled_df(symbol_b, "1m", limit=window)
            
            if df_a.empty or df_b.empty or len(df_a) < window or len(df_b) < window:
                return {"status": "insufficient_data"}
            
            # Merge and compute spread
            df = pd.merge(df_a, df_b, on='timestamp', suffixes=('_a', '_b'))
            prices_a = df['close_a'].values
            prices_b = df['close_b'].values
            
            hedge_ratio, _ = self._compute_hedge_ratio(prices_a, prices_b)
            spread = prices_a - hedge_ratio * prices_b
            
            # Run ADF test
            result = adfuller(spread, maxlag=1, regression='c', autolag=None)
            
            adf_stat, p_value, used_lag, nobs, critical_values, icbest = result
            
            # Interpret results
            is_stationary = p_value < 0.05
            
            return {
                "status": "success",
                "adf_statistic": float(adf_stat),
                "p_value": float(p_value),
                "used_lag": int(used_lag),
                "n_observations": int(nobs),
                "critical_values": {
                    "1%": float(critical_values['1%']),
                    "5%": float(critical_values['5%']),
                    "10%": float(critical_values['10%'])
                },
                "is_stationary": is_stationary,
                "interpretation": "Spread is stationary (cointegrated)" if is_stationary else "Spread is not stationary"
            }
            
        except Exception as e:
            logger.error(f"Error running ADF test: {e}")
            return {"status": "error", "message": str(e)}
    
    def rolling_correlation(
        self,
        symbol_a: str,
        symbol_b: str,
        window: int = 20,
        timeframe: str = "1m"
    ) -> Dict:
        """Compute rolling correlation between two symbols"""
        try:
            df_a = self.storage_manager.get_resampled_df(symbol_a, timeframe, limit=window * 3)
            df_b = self.storage_manager.get_resampled_df(symbol_b, timeframe, limit=window * 3)
            
            if df_a.empty or df_b.empty:
                return {"status": "insufficient_data"}
            
            df = pd.merge(df_a, df_b, on='timestamp', suffixes=('_a', '_b'))
            
            if len(df) < window:
                return {"status": "insufficient_data"}
            
            # Calculate rolling correlation
            corr = df['close_a'].rolling(window=window).corr(df['close_b'])
            
            return {
                "status": "success",
                "current_correlation": float(corr.iloc[-1]) if not pd.isna(corr.iloc[-1]) else None,
                "mean_correlation": float(corr.mean()),
                "correlation_series": corr.dropna().tolist(),
                "timestamps": df['timestamp'].iloc[window-1:].astype(str).tolist()
            }
            
        except Exception as e:
            logger.error(f"Error computing rolling correlation: {e}")
            return {"status": "error", "message": str(e)}
    
    def export_analytics_csv(
        self,
        symbol_a: str,
        symbol_b: str,
        timeframe: str = "1m",
        limit: int = 500
    ) -> str:
        """Export analytics data as CSV"""
        try:
            df_a = self.storage_manager.get_resampled_df(symbol_a, timeframe, limit=limit)
            df_b = self.storage_manager.get_resampled_df(symbol_b, timeframe, limit=limit)
            
            df = pd.merge(df_a, df_b, on='timestamp', suffixes=('_a', '_b'))
            
            # Compute analytics
            prices_a = df['close_a'].values
            prices_b = df['close_b'].values
            
            hedge_ratio, r_squared = self._compute_hedge_ratio(prices_a, prices_b)
            spread = prices_a - hedge_ratio * prices_b
            
            # Add computed columns
            df['hedge_ratio'] = hedge_ratio
            df['spread'] = spread
            df['spread_mean'] = spread.mean()
            df['spread_std'] = spread.std()
            df['z_score'] = (spread - spread.mean()) / spread.std() if spread.std() != 0 else 0
            
            # Select columns for export
            export_cols = [
                'timestamp',
                f'close_a', f'close_b',
                'hedge_ratio', 'spread', 'z_score',
                f'volume_a', f'volume_b'
            ]
            
            return df[export_cols].to_csv(index=False)
            
        except Exception as e:
            logger.error(f"Error exporting analytics: {e}")
            return ""