"""
Utility functions for Agent Execution Service
"""

import os
import re
import json
import hashlib
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import jwt

def generate_execution_id(tenant_id: str, project_id: str) -> str:
    """Generate a unique execution ID"""
    timestamp = datetime.utcnow().isoformat()
    data = f"{tenant_id}:{project_id}:{timestamp}"
    hash_obj = hashlib.sha256(data.encode())
    return hash_obj.hexdigest()[:16]

def validate_execution_id(execution_id: str) -> bool:
    """Validate execution ID format"""
    return bool(re.match(r'^[a-f0-9]{16}$', execution_id))

def parse_resource_string(resource: str) -> float:
    """Parse Kubernetes resource string to numeric value"""
    if resource.endswith('m'):
        return float(resource[:-1]) / 1000
    elif resource.endswith('Mi'):
        return float(resource[:-2])
    elif resource.endswith('Gi'):
        return float(resource[:-2]) * 1024
    elif resource.endswith('Ti'):
        return float(resource[:-2]) * 1024 * 1024
    else:
        try:
            return float(resource)
        except ValueError:
            return 0.0

def format_duration(seconds: float) -> str:
    """Format duration in seconds to human readable string"""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.1f}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"

def calculate_execution_cost(resources: Dict[str, Any], duration: float) -> float:
    """Calculate execution cost based on resources and duration"""
    # Simplified cost calculation
    cpu_cost_per_hour = 0.1  # $0.10 per CPU core per hour
    memory_cost_per_gb_hour = 0.05  # $0.05 per GB per hour

    cpu_cores = parse_resource_string(resources.get('cpu', '500m'))
    memory_gb = parse_resource_string(resources.get('memory', '1Gi')) / 1024

    hours = duration / 3600

    cpu_cost = cpu_cores * hours * cpu_cost_per_hour
    memory_cost = memory_gb * hours * memory_cost_per_gb_hour

    return round(cpu_cost + memory_cost, 4)

def extract_error_from_logs(logs: List[str]) -> Optional[str]:
    """Extract error message from execution logs"""
    if not logs:
        return None

    # Look for error patterns in logs
    error_patterns = [
        r'ERROR[:\s]*(.+)$',
        r'Exception[:\s]*(.+)$',
        r'Failed[:\s]*(.+)$',
        r'Traceback.*$'
    ]

    for line in reversed(logs):
        for pattern in error_patterns:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                return match.group(1).strip()

    return None

def sanitize_prompt(prompt: str) -> str:
    """Sanitize user prompt for safe processing"""
    # Remove potentially dangerous characters
    prompt = re.sub(r'[<>]', '', prompt)

    # Limit length
    if len(prompt) > 10000:
        prompt = prompt[:10000] + "..."

    return prompt.strip()

def create_jwt_token(tenant_id: str, expiration_hours: int = 24) -> str:
    """Create JWT token for tenant authentication"""
    secret = os.getenv('JWT_SECRET', 'devagent-secret')
    expiration = datetime.utcnow() + timedelta(hours=expiration_hours)

    payload = {
        'tenant_id': tenant_id,
        'exp': expiration,
        'iat': datetime.utcnow(),
        'iss': 'devagent'
    }

    return jwt.encode(payload, secret, algorithm='HS256')

def validate_jwt_token(token: str) -> Optional[str]:
    """Validate JWT token and return tenant ID"""
    try:
        secret = os.getenv('JWT_SECRET', 'devagent-secret')
        payload = jwt.decode(token, secret, algorithms=['HS256'])

        if payload.get('iss') != 'devagent':
            return None

        return payload.get('tenant_id')
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None

def get_queue_priority(complexity: str) -> int:
    """Get queue priority based on complexity"""
    priorities = {
        'simple': 1,
        'moderate': 2,
        'advanced': 3,
        'complex': 4
    }
    return priorities.get(complexity, 2)

def estimate_execution_time(complexity: str, agent_type: str) -> str:
    """Estimate execution time based on complexity and agent type"""
    base_times = {
        'simple': 600,    # 10 minutes
        'moderate': 1800, # 30 minutes
        'advanced': 3600, # 1 hour
        'complex': 7200  # 2 hours
    }

    # Agent type multipliers
    multipliers = {
        'autogen': 1.0,
        'crewai': 1.2,
        'langgraph': 1.1,
        'hybrid': 1.5
    }

    base_time = base_times.get(complexity, 1800)
    multiplier = multipliers.get(agent_type, 1.0)

    estimated_seconds = base_time * multiplier

    return format_duration(estimated_seconds)

def retry_policy(attempt: int, max_attempts: int = 3) -> float:
    """Calculate retry delay using exponential backoff"""
    if attempt >= max_attempts:
        return 0

    delay = (2 ** attempt) * 60  # Exponential backoff in seconds
    max_delay = 3600  # Max 1 hour delay

    return min(delay, max_delay)

def log_execution_event(execution_id: str, event_type: str,
                       details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Create execution event log entry"""
    return {
        'execution_id': execution_id,
        'event_type': event_type,
        'timestamp': datetime.utcnow().isoformat(),
        'details': details or {},
        'source': 'system'
    }

def validate_technologies(technologies: List[str]) -> List[str]:
    """Validate and filter supported technologies"""
    supported = [
        'python', 'javascript', 'typescript', 'react', 'vue', 'angular',
        'node', 'django', 'flask', 'fastapi', 'sql', 'mongodb', 'postgres',
        'docker', 'kubernetes', 'aws', 'gcp', 'azure', 'terraform'
    ]

    return [tech for tech in technologies if tech.lower() in supported]

def get_system_health() -> Dict[str, Any]:
    """Get system health status"""
    return {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': os.getenv('VERSION', '1.0.0'),
        'environment': os.getenv('ENVIRONMENT', 'production')
    }

def format_execution_summary(executions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Format execution summary statistics"""
    if not executions:
        return {}

    total = len(executions)
    completed = len([e for e in executions if e.get('status') == 'succeeded'])
    failed = len([e for e in executions if e.get('status') == 'failed'])
    running = len([e for e in executions if e.get('status') == 'running'])

    success_rate = (completed / total * 100) if total > 0 else 0

    durations = [e.get('duration', 0) for e in executions if e.get('duration')]
    avg_duration = sum(durations) / len(durations) if durations else 0

    return {
        'total_executions': total,
        'completed': completed,
        'failed': failed,
        'running': running,
        'success_rate': round(success_rate, 2),
        'average_duration': round(avg_duration, 2)
    }