"""
Storage Manager Module
Handles persistent storage using DuckDB for high-performance columnar storage
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import duckdb
import pandas as pd
from pathlib import Path

logger = logging.getLogger(__name__)

class StorageManager:
    """Manages data storage and retrieval using DuckDB"""
    
    def __init__(self, db_path: str = "trading_data.duckdb"):
        self.db_path = db_path
        self.conn = duckdb.connect(db_path)
        self._initialize_schema()
        logger.info(f"✅ Storage initialized: {db_path}")
    
    def _initialize_schema(self):
        """Create database schema"""
        # Raw ticks table
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS ticks (
                symbol VARCHAR NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                price DOUBLE NOT NULL,
                size DOUBLE NOT NULL,
                trade_id BIGINT,
                is_buyer_maker BOOLEAN,
                PRIMARY KEY (symbol, timestamp, trade_id)
            )
        """)
        
        # Create index for fast queries
        self.conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_ticks_symbol_ts 
            ON ticks(symbol, timestamp DESC)
        """)
        
        # Resampled OHLCV tables for different timeframes
        for timeframe in ['1s', '1m', '5m']:
            self.conn.execute(f"""
                CREATE TABLE IF NOT EXISTS ohlcv_{timeframe} (
                    symbol VARCHAR NOT NULL,
                    timestamp TIMESTAMP NOT NULL,
                    open DOUBLE NOT NULL,
                    high DOUBLE NOT NULL,
                    low DOUBLE NOT NULL,
                    close DOUBLE NOT NULL,
                    volume DOUBLE NOT NULL,
                    vwap DOUBLE NOT NULL,
                    trade_count INTEGER NOT NULL,
                    PRIMARY KEY (symbol, timestamp)
                )
            """)
            
            self.conn.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_ohlcv_{timeframe}_symbol_ts 
                ON ohlcv_{timeframe}(symbol, timestamp DESC)
            """)
    
    def insert_tick(self, tick: Dict):
        """Insert a single tick into the database"""
        try:
            self.conn.execute("""
                INSERT OR REPLACE INTO ticks 
                (symbol, timestamp, price, size, trade_id, is_buyer_maker)
                VALUES (?, ?, ?, ?, ?, ?)
            """, [
                tick['symbol'],
                tick['timestamp'],
                tick['price'],
                tick['size'],
                tick.get('trade_id'),
                tick.get('is_buyer_maker', False)
            ])
        except Exception as e:
            logger.error(f"Error inserting tick: {e}")
    
    def insert_ohlcv(self, timeframe: str, ohlcv: Dict):
        """Insert OHLCV bar into resampled table"""
        try:
            self.conn.execute(f"""
                INSERT OR REPLACE INTO ohlcv_{timeframe}
                (symbol, timestamp, open, high, low, close, volume, vwap, trade_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                ohlcv['symbol'],
                ohlcv['timestamp'],
                ohlcv['open'],
                ohlcv['high'],
                ohlcv['low'],
                ohlcv['close'],
                ohlcv['volume'],
                ohlcv['vwap'],
                ohlcv['trade_count']
            ])
        except Exception as e:
            logger.error(f"Error inserting OHLCV: {e}")
    
    def get_ticks(self, symbol: str, limit: int = 1000, start_time: Optional[str] = None) -> List[Dict]:
        """Retrieve raw ticks for a symbol"""
        try:
            query = """
                SELECT symbol, timestamp, price, size, trade_id, is_buyer_maker
                FROM ticks
                WHERE symbol = ?
            """
            params = [symbol]
            
            if start_time:
                query += " AND timestamp >= ?"
                params.append(start_time)
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            result = self.conn.execute(query, params).fetchdf()
            return result.to_dict('records')
        except Exception as e:
            logger.error(f"Error getting ticks: {e}")
            return []
    
    def get_resampled_data(self, symbol: str, timeframe: str, limit: int = 500) -> List[Dict]:
        """Retrieve resampled OHLCV data"""
        try:
            result = self.conn.execute(f"""
                SELECT *
                FROM ohlcv_{timeframe}
                WHERE symbol = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, [symbol, limit]).fetchdf()
            
            return result.to_dict('records')
        except Exception as e:
            logger.error(f"Error getting resampled data: {e}")
            return []
    
    def get_recent_prices(self, symbol: str, window: int = 100) -> pd.DataFrame:
        """Get recent prices as DataFrame for analytics"""
        try:
            result = self.conn.execute("""
                SELECT timestamp, price, size
                FROM ticks
                WHERE symbol = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, [symbol, window]).fetchdf()
            
            return result.sort_values('timestamp')
        except Exception as e:
            logger.error(f"Error getting recent prices: {e}")
            return pd.DataFrame()
    
    def get_resampled_df(self, symbol: str, timeframe: str, limit: int = 500) -> pd.DataFrame:
        """Get resampled data as DataFrame"""
        try:
            result = self.conn.execute(f"""
                SELECT *
                FROM ohlcv_{timeframe}
                WHERE symbol = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, [symbol, limit]).fetchdf()
            
            return result.sort_values('timestamp')
        except Exception as e:
            logger.error(f"Error getting resampled DataFrame: {e}")
            return pd.DataFrame()
    
    def get_tick_count(self) -> int:
        """Get total number of ticks stored"""
        try:
            result = self.conn.execute("SELECT COUNT(*) FROM ticks").fetchone()
            return result[0] if result else 0
        except Exception as e:
            logger.error(f"Error getting tick count: {e}")
            return 0
    
    def export_ticks_csv(self, symbol: str, limit: int = 10000) -> str:
        """Export ticks to CSV string"""
        try:
            df = self.conn.execute("""
                SELECT symbol, timestamp, price, size
                FROM ticks
                WHERE symbol = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, [symbol, limit]).fetchdf()
            
            return df.to_csv(index=False)
        except Exception as e:
            logger.error(f"Error exporting ticks: {e}")
            return ""
    
    def close(self):
        """Close database connection"""
        self.conn.close()
        logger.info("Storage connection closed")