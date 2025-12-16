"""
WebSocket Ingestion Module
Handles real-time data collection from Binance futures WebSocket streams
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Set, Dict, Optional
import websockets

logger = logging.getLogger(__name__)

class WebSocketIngestion:
    """Manages WebSocket connections for multiple symbols"""
    
    def __init__(self, storage_manager, resampling_engine):
        self.storage_manager = storage_manager
        self.resampling_engine = resampling_engine
        self.active_symbols: Set[str] = set()
        self.ws_tasks: Dict[str, asyncio.Task] = {}
        self.connections: Dict[str, websockets.WebSocketClientProtocol] = {}
        
    async def add_symbol(self, symbol: str):
        """Start ingesting data for a symbol"""
        symbol = symbol.lower().strip()
        
        if symbol in self.active_symbols:
            logger.warning(f"Symbol {symbol} already active")
            return
        
        self.active_symbols.add(symbol)
        task = asyncio.create_task(self._ingest_symbol(symbol))
        self.ws_tasks[symbol] = task
        logger.info(f"✅ Started ingesting {symbol}")
    
    async def remove_symbol(self, symbol: str):
        """Stop ingesting data for a symbol"""
        symbol = symbol.lower().strip()
        
        if symbol not in self.active_symbols:
            logger.warning(f"Symbol {symbol} not active")
            return
        
        # Cancel the task
        if symbol in self.ws_tasks:
            self.ws_tasks[symbol].cancel()
            del self.ws_tasks[symbol]
        
        # Close the connection
        if symbol in self.connections:
            await self.connections[symbol].close()
            del self.connections[symbol]
        
        self.active_symbols.remove(symbol)
        logger.info(f"🛑 Stopped ingesting {symbol}")
    
    async def _ingest_symbol(self, symbol: str):
        """Ingest data for a single symbol with auto-reconnection"""
        url = f"wss://fstream.binance.com/ws/{symbol}@trade"
        reconnect_delay = 1
        max_reconnect_delay = 60
        
        while symbol in self.active_symbols:
            try:
                async with websockets.connect(url) as ws:
                    self.connections[symbol] = ws
                    logger.info(f"🔗 Connected to {symbol}")
                    reconnect_delay = 1  # Reset delay on successful connection
                    
                    async for message in ws:
                        if symbol not in self.active_symbols:
                            break
                        
                        await self._process_message(symbol, message)
                        
            except websockets.exceptions.ConnectionClosed:
                logger.warning(f"Connection closed for {symbol}, reconnecting in {reconnect_delay}s...")
                await asyncio.sleep(reconnect_delay)
                reconnect_delay = min(reconnect_delay * 2, max_reconnect_delay)
                
            except Exception as e:
                logger.error(f"Error ingesting {symbol}: {e}")
                await asyncio.sleep(reconnect_delay)
                reconnect_delay = min(reconnect_delay * 2, max_reconnect_delay)
    
    async def _process_message(self, symbol: str, message: str):
        """Process a WebSocket message"""
        try:
            data = json.loads(message)
            
            # Binance futures trade event structure
            if data.get('e') == 'trade':
                tick = {
                    'symbol': symbol,
                    'timestamp': datetime.fromtimestamp(data['T'] / 1000, tz=timezone.utc).isoformat(),
                    'price': float(data['p']),
                    'size': float(data['q']),
                    'trade_id': data['t'],
                    'is_buyer_maker': data['m']
                }
                
                # Store tick
                self.storage_manager.insert_tick(tick)
                
                # Notify resampling engine
                self.resampling_engine.on_tick(tick)
                
        except Exception as e:
            logger.error(f"Error processing message for {symbol}: {e}")
    
    async def close_all(self):
        """Close all WebSocket connections"""
        symbols_to_remove = list(self.active_symbols)
        for symbol in symbols_to_remove:
            await self.remove_symbol(symbol)
        logger.info("All WebSocket connections closed")