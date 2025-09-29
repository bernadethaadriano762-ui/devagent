#!/bin/bash

# DevAgent Services Startup Script

echo "🚀 Starting DevAgent Services..."

# Set environment variables
export OPENROUTER_API_KEY="sk-or-v1-b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8"
export PYTHONPATH="/workspace/project/devagent/backend"

# Function to start a service in the background
start_service() {
    local service_name=$1
    local service_path=$2
    local port=$3
    
    echo "Starting $service_name on port $port..."
    cd "$service_path"
    uvicorn app:app --host 0.0.0.0 --port $port --reload > "/tmp/${service_name}.log" 2>&1 &
    echo $! > "/tmp/${service_name}.pid"
    echo "✅ $service_name started (PID: $(cat /tmp/${service_name}.pid))"
}

# Start backend services
# Start coordinator with simple app
echo "Starting coordinator on port 8000..."
cd "/workspace/project/devagent/backend/coordinator"
uvicorn simple_app:app --host 0.0.0.0 --port 8000 --reload > "/tmp/coordinator.log" 2>&1 &
echo $! > "/tmp/coordinator.pid"
echo "✅ coordinator started (PID: $(cat /tmp/coordinator.pid))"
start_service "files" "/workspace/project/devagent/backend/files" 8003
start_service "gateway" "/workspace/project/devagent/backend/gateway" 8080

# Wait a moment for services to start
sleep 3

echo ""
echo "🎉 DevAgent Services Started!"
echo ""
echo "Services:"
echo "  📊 Coordinator (AI Generation): http://localhost:8000"
echo "  📁 Files Service: http://localhost:8003"
echo "  🌐 API Gateway: http://localhost:8080"
echo ""
echo "Logs:"
echo "  tail -f /tmp/coordinator.log"
echo "  tail -f /tmp/files.log"
echo "  tail -f /tmp/gateway.log"
echo ""
echo "To stop services:"
echo "  ./stop_services.sh"
echo ""

# Check service health
echo "🔍 Checking service health..."
sleep 2

check_service() {
    local service_name=$1
    local port=$2
    
    if curl -s "http://localhost:$port/health" > /dev/null; then
        echo "✅ $service_name is healthy"
    else
        echo "❌ $service_name is not responding"
    fi
}

check_service "Coordinator" 8000
check_service "Files" 8003
check_service "Gateway" 8080

echo ""
echo "🚀 DevAgent is ready! Visit http://localhost:8080 to start building!"