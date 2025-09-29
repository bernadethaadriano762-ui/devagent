#!/bin/bash

# DevAgent Services Stop Script

echo "🛑 Stopping DevAgent Services..."

# Function to stop a service
stop_service() {
    local service_name=$1
    
    if [ -f "/tmp/${service_name}.pid" ]; then
        local pid=$(cat "/tmp/${service_name}.pid")
        if kill -0 $pid 2>/dev/null; then
            kill $pid
            echo "✅ Stopped $service_name (PID: $pid)"
        else
            echo "⚠️  $service_name was not running"
        fi
        rm -f "/tmp/${service_name}.pid"
    else
        echo "⚠️  No PID file found for $service_name"
    fi
}

# Stop all services
stop_service "coordinator"
stop_service "files"
stop_service "gateway"

# Clean up log files
rm -f /tmp/coordinator.log
rm -f /tmp/files.log
rm -f /tmp/gateway.log

echo ""
echo "🎉 All DevAgent services stopped!"