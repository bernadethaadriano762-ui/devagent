"""
WebSocket Manager for Real-time Communication
Manages WebSocket connections and real-time updates for frontend clients
"""

import os
import json
import logging
import asyncio
from typing import Dict, Set, List, Any, Optional
from datetime import datetime
import redis

logger = logging.getLogger(__name__)

class WebSocketManager:
    """Manages WebSocket connections and real-time communication"""

    def __init__(self):
        self.active_connections: Dict[str, Set] = {}  # tenant_id -> set of websockets
        self.execution_subscriptions: Dict[str, Set] = {}  # execution_id -> set of websockets
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )
        self.pubsub = self.redis_client.pubsub()

    async def initialize(self):
        """Initialize the WebSocket manager"""
        # Subscribe to Redis channels for real-time updates
        await self._subscribe_to_channels()

    async def _subscribe_to_channels(self):
        """Subscribe to Redis channels for real-time updates"""
        channels = [
            'execution:status',
            'execution:complete',
            'system:events',
            'tenant:notifications'
        ]

        def handle_message(message):
            """Handle incoming Redis messages"""
            if message['type'] == 'message':
                asyncio.create_task(self._process_redis_message(message))

        self.pubsub.subscribe(**{channel: handle_message for channel in channels})

        # Start listening in background
        asyncio.create_task(self._listen_redis())

    async def _listen_redis(self):
        """Listen for Redis messages"""
        try:
            for message in self.pubsub.listen():
                if message['type'] == 'message':
                    await self._process_redis_message(message)
        except Exception as e:
            logger.error(f"Redis pubsub error: {e}")

    async def _process_redis_message(self, message):
        """Process incoming Redis messages"""
        try:
            data = json.loads(message['data'])
            channel = message['channel']

            if channel == 'execution:status':
                await self._broadcast_execution_update(data)
            elif channel == 'execution:complete':
                await self._broadcast_execution_complete(data)
            elif channel == 'system:events':
                await self._broadcast_system_event(data)
            elif channel == 'tenant:notifications':
                await self._broadcast_tenant_notification(data)

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in Redis message: {e}")
        except Exception as e:
            logger.error(f"Error processing Redis message: {e}")

    async def connect(self, websocket, tenant_id: str):
        """Register a new WebSocket connection"""
        if tenant_id not in self.active_connections:
            self.active_connections[tenant_id] = set()

        self.active_connections[tenant_id].add(websocket)
        logger.info(f"WebSocket connected for tenant {tenant_id}")

        # Send welcome message
        await self._send_to_websocket(websocket, {
            'type': 'connected',
            'tenant_id': tenant_id,
            'timestamp': datetime.utcnow().isoformat(),
            'message': 'Successfully connected to DevAgent'
        })

    async def disconnect(self, websocket, tenant_id: str):
        """Remove a WebSocket connection"""
        if tenant_id in self.active_connections:
            self.active_connections[tenant_id].discard(websocket)

            # Clean up empty sets
            if not self.active_connections[tenant_id]:
                del self.active_connections[tenant_id]

        # Remove from execution subscriptions
        for execution_id, subscribers in self.execution_subscriptions.items():
            subscribers.discard(websocket)
            if not subscribers:
                del self.execution_subscriptions[execution_id]

        logger.info(f"WebSocket disconnected for tenant {tenant_id}")

    async def subscribe_to_execution(self, tenant_id: str, execution_id: str, websocket):
        """Subscribe a WebSocket to execution updates"""
        if execution_id not in self.execution_subscriptions:
            self.execution_subscriptions[execution_id] = set()

        self.execution_subscriptions[execution_id].add(websocket)
        logger.info(f"WebSocket subscribed to execution {execution_id}")

        # Send subscription confirmation
        await self._send_to_websocket(websocket, {
            'type': 'subscribed',
            'execution_id': execution_id,
            'timestamp': datetime.utcnow().isoformat()
        })

    async def broadcast_execution_update(self, tenant_id: str, execution_data: Dict[str, Any]):
        """Broadcast execution status update to subscribed clients"""
        execution_id = execution_data.get('execution_id')

        # Publish to Redis for cross-instance communication
        self.redis_client.publish('execution:status', json.dumps({
            'tenant_id': tenant_id,
            'execution_id': execution_id,
            **execution_data
        }))

    async def _broadcast_execution_update(self, data: Dict[str, Any]):
        """Internal method to broadcast execution updates"""
        tenant_id = data.get('tenant_id')
        execution_id = data.get('execution_id')

        message = {
            'type': 'execution_update',
            'execution_id': execution_id,
            'data': data,
            'timestamp': datetime.utcnow().isoformat()
        }

        # Send to tenant subscribers
        if tenant_id in self.active_connections:
            await self._broadcast_to_connections(
                self.active_connections[tenant_id],
                message
            )

        # Send to execution subscribers
        if execution_id in self.execution_subscriptions:
            await self._broadcast_to_connections(
                self.execution_subscriptions[execution_id],
                message
            )

    async def broadcast_execution_complete(self, tenant_id: str, execution_id: str, result: Dict[str, Any]):
        """Broadcast execution completion"""
        self.redis_client.publish('execution:complete', json.dumps({
            'tenant_id': tenant_id,
            'execution_id': execution_id,
            'result': result
        }))

    async def _broadcast_execution_complete(self, data: Dict[str, Any]):
        """Internal method to broadcast execution completion"""
        tenant_id = data.get('tenant_id')
        execution_id = data.get('execution_id')

        message = {
            'type': 'execution_complete',
            'execution_id': execution_id,
            'result': data.get('result'),
            'timestamp': datetime.utcnow().isoformat()
        }

        # Send to tenant subscribers
        if tenant_id in self.active_connections:
            await self._broadcast_to_connections(
                self.active_connections[tenant_id],
                message
            )

        # Send to execution subscribers
        if execution_id in self.execution_subscriptions:
            await self._broadcast_to_connections(
                self.execution_subscriptions[execution_id],
                message
            )

    async def broadcast_system_event(self, event_type: str, event_data: Dict[str, Any]):
        """Broadcast system-wide events"""
        self.redis_client.publish('system:events', json.dumps({
            'event_type': event_type,
            'data': event_data
        }))

    async def _broadcast_system_event(self, data: Dict[str, Any]):
        """Internal method to broadcast system events"""
        event_type = data.get('event_type')

        message = {
            'type': 'system_event',
            'event_type': event_type,
            'data': data.get('data'),
            'timestamp': datetime.utcnow().isoformat()
        }

        # Broadcast to all connected clients
        for tenant_connections in self.active_connections.values():
            await self._broadcast_to_connections(tenant_connections, message)

    async def broadcast_tenant_notification(self, tenant_id: str, notification: Dict[str, Any]):
        """Broadcast notification to specific tenant"""
        self.redis_client.publish('tenant:notifications', json.dumps({
            'tenant_id': tenant_id,
            'notification': notification
        }))

    async def _broadcast_tenant_notification(self, data: Dict[str, Any]):
        """Internal method to broadcast tenant notifications"""
        tenant_id = data.get('tenant_id')

        message = {
            'type': 'notification',
            'notification': data.get('notification'),
            'timestamp': datetime.utcnow().isoformat()
        }

        # Send to tenant subscribers
        if tenant_id in self.active_connections:
            await self._broadcast_to_connections(
                self.active_connections[tenant_id],
                message
            )

    async def broadcast_health_status(self, health_status: Dict[str, Any]):
        """Broadcast system health status"""
        message = {
            'type': 'health_status',
            'services': health_status,
            'timestamp': datetime.utcnow().isoformat()
        }

        # Send to all connected clients
        for tenant_connections in self.active_connections.values():
            await self._broadcast_to_connections(tenant_connections, message)

    async def send_to_tenant(self, tenant_id: str, message: Dict[str, Any]):
        """Send a message to all connections for a specific tenant"""
        if tenant_id in self.active_connections:
            await self._broadcast_to_connections(
                self.active_connections[tenant_id],
                message
            )

    async def send_to_execution_subscribers(self, execution_id: str, message: Dict[str, Any]):
        """Send a message to all subscribers of a specific execution"""
        if execution_id in self.execution_subscriptions:
            await self._broadcast_to_connections(
                self.execution_subscriptions[execution_id],
                message
            )

    async def _broadcast_to_connections(self, connections: Set, message: Dict[str, Any]):
        """Broadcast message to a set of WebSocket connections"""
        disconnected = set()

        for websocket in connections:
            try:
                await self._send_to_websocket(websocket, message)
            except Exception as e:
                logger.warning(f"Failed to send to websocket: {e}")
                disconnected.add(websocket)

        # Remove disconnected websockets
        for websocket in disconnected:
            connections.discard(websocket)

    async def _send_to_websocket(self, websocket, message: Dict[str, Any]):
        """Send a message to a single WebSocket"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending WebSocket message: {e}")
            raise

    async def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics"""
        total_connections = sum(len(connections) for connections in self.active_connections.values())
        total_subscriptions = sum(len(subscribers) for subscribers in self.execution_subscriptions.values())

        return {
            'total_connections': total_connections,
            'active_tenants': len(self.active_connections),
            'execution_subscriptions': len(self.execution_subscriptions),
            'total_subscriptions': total_subscriptions,
            'timestamp': datetime.utcnow().isoformat()
        }

    async def shutdown(self):
        """Shutdown the WebSocket manager"""
        logger.info("Shutting down WebSocket manager...")

        # Close all connections
        for tenant_connections in self.active_connections.values():
            for websocket in tenant_connections:
                try:
                    await websocket.close()
                except Exception:
                    pass

        self.active_connections.clear()
        self.execution_subscriptions.clear()

        # Close Redis pubsub
        self.pubsub.close()

        logger.info("WebSocket manager shut down")

# Global WebSocket manager instance
ws_manager = WebSocketManager()