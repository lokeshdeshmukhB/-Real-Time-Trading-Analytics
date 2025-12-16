"""
Resampling Engine Module
Aggregates tick data into OHLCV bars for different timeframes
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List
from collections import defaultdict
import pandas as pd

logger = logging.getLogger(__name__)

class ResamplingEngine:
    """Handles time-series resampling of tick data into OHLCV bars"""
    
    def __init__(self, storage_manager):
        self.storage_manager = storage_manager
        self.timeframes = {
            '1s': 1,
            '1m': 60,
            '5m': 300
        }
        # Buffer for incomplete bars
        self.buffers: Dict[str, Dict] = defaultdict(lambda: defaultdict(list))
        self.last_bar_time: Dict[str, Dict] = defaultdict(dict)
        
    def on_tick(self, tick: Dict):
        """Process incoming tick for resampling"""
        symbol = tick['symbol']
        timestamp = pd.to_datetime(tick['timestamp'])
        
        for tf_name, tf_seconds in self.timeframes.items():
            # Calculate bar timestamp (floor to timeframe boundary)
            bar_time = self._floor_timestamp(timestamp, tf_seconds)
            
            # Add tick to buffer
            key = f"{symbol}_{tf_name}"
            self.buffers[key][bar_time].append(tick)
    
    def _floor_timestamp(self, ts: pd.Timestamp, seconds: int) -> pd.Timestamp:
        """Floor timestamp to timeframe boundary"""
        epoch = pd.Timestamp('1970-01-01', tz='UTC')
        delta = (ts - epoch).total_seconds()
        floored = int(delta // seconds) * seconds
        return epoch + pd.Timedelta(seconds=floored)
    
    async def run(self):
        """Background task to generate OHLCV bars"""
        while True:
            try:
                await asyncio.sleep(1)  # Check every second
                await self._process_buffers()
            except Exception as e:
                logger.error(f"Error in resampling engine: {e}")
    
    async def _process_buffers(self):
        """Process buffered ticks and create OHLCV bars"""
        current_time = pd.Timestamp.utcnow()
        
        for key, time_buffers in list(self.buffers.items()):
            symbol, tf_name = key.split('_')
            tf_seconds = self.timeframes[tf_name]
            
            for bar_time, ticks in list(time_buffers.items()):
                # Check if bar is complete (current time has moved past bar end)
                bar_end = bar_time + pd.Timedelta(seconds=tf_seconds)
                
                if current_time >= bar_end and len(ticks) > 0:
                    # Generate OHLCV bar
                    ohlcv = self._create_ohlcv(symbol, bar_time, ticks)
                    
                    # Store in database
                    self.storage_manager.insert_ohlcv(tf_name, ohlcv)
                    
                    # Clear buffer
                    del time_buffers[bar_time]
                    
                    logger.debug(f"Generated {tf_name} bar for {symbol} at {bar_time}")
    
    def _create_ohlcv(self, symbol: str, bar_time: pd.Timestamp, ticks: List[Dict]) -> Dict:
        """Create OHLCV bar from ticks"""
        prices = [t['price'] for t in ticks]
        sizes = [t['size'] for t in ticks]
        
        # Calculate VWAP
        total_value = sum(p * s for p, s in zip(prices, sizes))
        total_volume = sum(sizes)
        vwap = total_value / total_volume if total_volume > 0 else prices[0]
        
        return {
            'symbol': symbol,
            'timestamp': bar_time.isoformat(),
            'open': prices[0],
            'high': max(prices),
            'low': min(prices),
            'close': prices[-1],
            'volume': total_volume,
            'vwap': vwap,
            'trade_count': len(ticks)
        }
    
    def get_latest_ohlcv(self, symbol: str, timeframe: str) -> Dict:
        """Get the most recent OHLCV bar"""
        data = self.storage_manager.get_resampled_data(symbol, timeframe, limit=1)
        return data[0] if data else None