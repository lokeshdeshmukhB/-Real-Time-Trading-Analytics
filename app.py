"""
Real-Time Trading Analytics System - Main Backend
FastAPI + WebSocket for live tick ingestion and analytics
"""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import List, Dict, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn

from modules.ingestion import WebSocketIngestion
from modules.storage import StorageManager
from modules.resampling import ResamplingEngine
from modules.analytics import AnalyticsEngine
from modules.alerts import AlertEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global instances
storage_manager = None
resampling_engine = None
analytics_engine = None
alert_engine = None
ws_ingestion = None
active_connections: List[WebSocket] = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    global storage_manager, resampling_engine, analytics_engine, alert_engine, ws_ingestion
    
    logger.info("🚀 Starting Real-Time Trading Analytics System...")
    
    # Initialize components
    storage_manager = StorageManager()
    resampling_engine = ResamplingEngine(storage_manager)
    analytics_engine = AnalyticsEngine(storage_manager, resampling_engine)
    alert_engine = AlertEngine()
    ws_ingestion = WebSocketIngestion(storage_manager, resampling_engine)
    
    # Start background tasks
    asyncio.create_task(broadcast_analytics())
    asyncio.create_task(resampling_engine.run())
    
    logger.info("✅ System initialized successfully")
    
    yield
    
    # Cleanup
    logger.info("🛑 Shutting down...")
    await ws_ingestion.close_all()
    storage_manager.close()

app = FastAPI(title="Trading Analytics API", lifespan=lifespan)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def broadcast_analytics():
    """Broadcast analytics to all connected WebSocket clients every 500ms"""
    while True:
        try:
            await asyncio.sleep(0.5)  # 500ms update interval
            
            if not active_connections:
                continue
            
            # Get latest analytics
            symbols = list(ws_ingestion.active_symbols)
            if len(symbols) >= 2:
                analytics_data = analytics_engine.compute_all(
                    symbols[0], symbols[1], window=20
                )
            else:
                analytics_data = {"status": "waiting_for_data"}
            
            # Broadcast to all clients
            disconnected = []
            for connection in active_connections:
                try:
                    await connection.send_json(analytics_data)
                except Exception as e:
                    logger.error(f"Error broadcasting to client: {e}")
                    disconnected.append(connection)
            
            # Remove disconnected clients
            for conn in disconnected:
                active_connections.remove(conn)
                
        except Exception as e:
            logger.error(f"Error in broadcast_analytics: {e}")

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "system": "Trading Analytics API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "active_symbols": list(ws_ingestion.active_symbols),
        "tick_count": storage_manager.get_tick_count()
    }

@app.post("/api/symbols/start")
async def start_symbols(symbols: List[str]):
    """Start ingesting data for specified symbols"""
    try:
        for symbol in symbols:
            await ws_ingestion.add_symbol(symbol.lower())
        return {
            "status": "started",
            "symbols": symbols,
            "active_symbols": list(ws_ingestion.active_symbols)
        }
    except Exception as e:
        logger.error(f"Error starting symbols: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/symbols/stop")
async def stop_symbols(symbols: List[str]):
    """Stop ingesting data for specified symbols"""
    try:
        for symbol in symbols:
            await ws_ingestion.remove_symbol(symbol.lower())
        return {
            "status": "stopped",
            "symbols": symbols,
            "active_symbols": list(ws_ingestion.active_symbols)
        }
    except Exception as e:
        logger.error(f"Error stopping symbols: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/ticks/{symbol}")
async def get_ticks(symbol: str, limit: int = 1000):
    """Get raw tick data for a symbol"""
    try:
        ticks = storage_manager.get_ticks(symbol.lower(), limit=limit)
        return {
            "symbol": symbol,
            "count": len(ticks),
            "ticks": ticks
        }
    except Exception as e:
        logger.error(f"Error getting ticks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/resampled/{symbol}/{timeframe}")
async def get_resampled(symbol: str, timeframe: str, limit: int = 500):
    """Get resampled OHLCV data"""
    try:
        data = storage_manager.get_resampled_data(
            symbol.lower(), timeframe, limit=limit
        )
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "count": len(data),
            "data": data
        }
    except Exception as e:
        logger.error(f"Error getting resampled data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analytics")
async def get_analytics(
    symbol_a: str,
    symbol_b: str,
    window: int = 20,
    timeframe: str = "1m"
):
    """Get comprehensive analytics for two symbols"""
    try:
        analytics = analytics_engine.compute_all(
            symbol_a.lower(),
            symbol_b.lower(),
            window=window,
            timeframe=timeframe
        )
        return analytics
    except Exception as e:
        logger.error(f"Error computing analytics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/analytics/adf")
async def run_adf_test(symbol_a: str, symbol_b: str, window: int = 50):
    """Run ADF stationarity test on spread"""
    try:
        result = analytics_engine.adf_test(
            symbol_a.lower(),
            symbol_b.lower(),
            window=window
        )
        return result
    except Exception as e:
        logger.error(f"Error running ADF test: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/alerts/add")
async def add_alert(rule: Dict):
    """Add a new alert rule"""
    try:
        alert_id = alert_engine.add_rule(rule)
        return {"status": "added", "alert_id": alert_id, "rule": rule}
    except Exception as e:
        logger.error(f"Error adding alert: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/alerts/{alert_id}")
async def delete_alert(alert_id: str):
    """Delete an alert rule"""
    try:
        alert_engine.remove_rule(alert_id)
        return {"status": "deleted", "alert_id": alert_id}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/alerts")
async def get_alerts():
    """Get all alert rules and recent triggers"""
    return {
        "rules": alert_engine.get_rules(),
        "recent_triggers": alert_engine.get_recent_triggers(limit=50)
    }

@app.get("/api/export/ticks/{symbol}")
async def export_ticks_csv(symbol: str, limit: int = 10000):
    """Export tick data as CSV"""
    try:
        csv_data = storage_manager.export_ticks_csv(symbol.lower(), limit=limit)
        
        def iterfile():
            yield csv_data.encode('utf-8')
        
        return StreamingResponse(
            iterfile(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={symbol}_ticks_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
            }
        )
    except Exception as e:
        logger.error(f"Error exporting ticks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/export/analytics")
async def export_analytics_csv(
    symbol_a: str,
    symbol_b: str,
    timeframe: str = "1m",
    limit: int = 500
):
    """Export analytics data as CSV"""
    try:
        csv_data = analytics_engine.export_analytics_csv(
            symbol_a.lower(),
            symbol_b.lower(),
            timeframe=timeframe,
            limit=limit
        )
        
        def iterfile():
            yield csv_data.encode('utf-8')
        
        return StreamingResponse(
            iterfile(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=analytics_{symbol_a}_{symbol_b}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
            }
        )
    except Exception as e:
        logger.error(f"Error exporting analytics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.websocket("/ws/stream")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time analytics streaming"""
    await websocket.accept()
    active_connections.append(websocket)
    logger.info(f"Client connected. Total connections: {len(active_connections)}")
    
    try:
        # Keep connection alive and handle incoming messages
        while True:
            data = await websocket.receive_text()
            # Handle client messages if needed (e.g., subscribe to specific symbols)
            
    except WebSocketDisconnect:
        active_connections.remove(websocket)
        logger.info(f"Client disconnected. Total connections: {len(active_connections)}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if websocket in active_connections:
            active_connections.remove(websocket)

def main():
    """Run the application"""
    logger.info("Starting FastAPI server on http://localhost:8000")
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )

if __name__ == "__main__":
    main()