import asyncio
import websockets
import json
import threading
from typing import Callable, Dict, Any
import logging

logger = logging.getLogger(__name__)

class WebSocketHandler:
    """WebSocket handler for real-time updates"""
    
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.websocket = None
        self.running = False
        self.callbacks = {}
        self.reconnect_interval = 5
        
    def on(self, event: str, callback: Callable):
        """Register event callback"""
        if event not in self.callbacks:
            self.callbacks[event] = []
        self.callbacks[event].append(callback)
        
    def emit(self, event: str, data: Dict[str, Any]):
        """Emit event to server"""
        if self.websocket:
            asyncio.create_task(
                self.websocket.send(json.dumps({
                    'event': event,
                    'data': data
                }))
            )
    
    async def connect(self):
        """Connect to WebSocket server"""
        while self.running:
            try:
                self.websocket = await websockets.connect(self.ws_url)
                logger.info(f"Connected to WebSocket: {self.ws_url}")
                
                # Listen for messages
                async for message in self.websocket:
                    try:
                        data = json.loads(message)
                        event = data.get('event')
                        payload = data.get('data')
                        
                        # Call registered callbacks
                        if event in self.callbacks:
                            for callback in self.callbacks[event]:
                                callback(payload)
                                
                    except Exception as e:
                        logger.error(f"Error processing message: {e}")
                        
            except Exception as e:
                logger.error(f"WebSocket connection error: {e}")
                if self.running:
                    await asyncio.sleep(self.reconnect_interval)
                    
    def start(self):
        """Start WebSocket connection"""
        self.running = True
        
        def run_async():
            asyncio.new_event_loop().run_until_complete(self.connect())
            
        threading.Thread(target=run_async, daemon=True).start()
        
    def stop(self):
        """Stop WebSocket connection"""
        self.running = False
        if self.websocket:
            asyncio.create_task(self.websocket.close())