"""
Pod Manager for Agent Executions
Handles Kubernetes pod lifecycle for AI agent executions
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

from kubernetes import client, config, watch
from kubernetes.client.rest import ApiException
import yaml

logger = logging.getLogger(__name__)

class PodManager:
    """Manages Kubernetes pods for agent executions"""

    def __init__(self):
        # Load Kubernetes configuration
        try:
            config.load_incluster_config()
        except config.ConfigException:
            config.load_kube_config()

        self.core_api = client.CoreV1Api()
        self.batch_api = client.BatchV1Api()
        self.apps_api = client.AppsV1Api()

        # Template directory
        self.template_dir = "/app/templates"

        # Active executions tracking
        self.active_executions: Dict[str, Dict[str, Any]] = {}

    async def create_execution_job(self, tenant_id: str, execution_id: str,
                                 agent_type: str, resource_requirements: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Kubernetes job for agent execution"""

        try:
            # Prepare job specification
            job_spec = self._prepare_job_spec(
                tenant_id=tenant_id,
                execution_id=execution_id,
                agent_type=agent_type,
                resources=resource_requirements
            )

            # Create job in tenant namespace
            namespace = f"tenant-{tenant_id}"
            job = self.batch_api.create_namespaced_job(
                namespace=namespace,
                body=job_spec
            )

            # Track execution
            execution_info = {
                'execution_id': execution_id,
                'tenant_id': tenant_id,
                'job_name': job.metadata.name,
                'namespace': namespace,
                'status': 'pending',
                'created_at': datetime.utcnow().isoformat(),
                'pod_name': None,
                'start_time': None,
                'completion_time': None,
                'logs': [],
                'result': None,
                'error': None
            }

            self.active_executions[execution_id] = execution_info

            logger.info(f"Created job {job.metadata.name} for execution {execution_id}")

            return {
                'execution_id': execution_id,
                'job_name': job.metadata.name,
                'status': 'created'
            }

        except ApiException as e:
            logger.error(f"Failed to create job for execution {execution_id}: {e}")
            raise

    async def get_execution_status(self, tenant_id: str, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get the current status of an execution"""

        if execution_id not in self.active_executions:
            return None

        execution_info = self.active_executions[execution_id]

        try:
            # Get job status
            job = self.batch_api.read_namespaced_job(
                name=execution_info['job_name'],
                namespace=execution_info['namespace']
            )

            # Update execution info
            execution_info['status'] = self._map_job_status(job.status)

            if job.status.start_time:
                execution_info['start_time'] = job.status.start_time.isoformat()

            if job.status.completion_time:
                execution_info['completion_time'] = job.status.completion_time.isoformat()

            # Get pod information
            if not execution_info['pod_name']:
                execution_info['pod_name'] = self._find_execution_pod(
                    execution_info['job_name'],
                    execution_info['namespace']
                )

            # Get logs if completed
            if execution_info['status'] in ['succeeded', 'failed'] and execution_info['pod_name']:
                logs = self._get_pod_logs(
                    execution_info['pod_name'],
                    execution_info['namespace']
                )
                execution_info['logs'] = logs

                # Extract result from logs
                execution_info['result'] = self._extract_result_from_logs(logs)

            return execution_info

        except ApiException as e:
            logger.error(f"Failed to get status for execution {execution_id}: {e}")
            return execution_info

    async def cancel_execution(self, tenant_id: str, execution_id: str) -> bool:
        """Cancel a running execution"""

        if execution_id not in self.active_executions:
            return False

        execution_info = self.active_executions[execution_id]

        try:
            # Delete the job
            self.batch_api.delete_namespaced_job(
                name=execution_info['job_name'],
                namespace=execution_info['namespace'],
                body=client.V1DeleteOptions(propagation_policy='Foreground')
            )

            execution_info['status'] = 'cancelled'
            execution_info['completion_time'] = datetime.utcnow().isoformat()

            logger.info(f"Cancelled execution {execution_id}")
            return True

        except ApiException as e:
            logger.error(f"Failed to cancel execution {execution_id}: {e}")
            return False

    async def cleanup_completed_executions(self, max_age_hours: int = 24) -> int:
        """Clean up completed executions older than specified hours"""

        cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
        cleaned_count = 0

        executions_to_remove = []

        for execution_id, execution_info in self.active_executions.items():
            if execution_info['status'] in ['succeeded', 'failed', 'cancelled']:
                completion_time = execution_info.get('completion_time')
                if completion_time:
                    completion_datetime = datetime.fromisoformat(completion_time)
                    if completion_datetime < cutoff_time:
                        # Clean up job and pod
                        try:
                            self.batch_api.delete_namespaced_job(
                                name=execution_info['job_name'],
                                namespace=execution_info['namespace'],
                                body=client.V1DeleteOptions(propagation_policy='Background')
                            )

                            # Clean up pod if it exists
                            if execution_info['pod_name']:
                                try:
                                    self.core_api.delete_namespaced_pod(
                                        name=execution_info['pod_name'],
                                        namespace=execution_info['namespace']
                                    )
                                except ApiException:
                                    pass  # Pod might already be cleaned up

                            executions_to_remove.append(execution_id)
                            cleaned_count += 1

                        except ApiException as e:
                            logger.warning(f"Failed to cleanup execution {execution_id}: {e}")

        # Remove from tracking
        for execution_id in executions_to_remove:
            del self.active_executions[execution_id]

        logger.info(f"Cleaned up {cleaned_count} completed executions")
        return cleaned_count

    def _prepare_job_spec(self, tenant_id: str, execution_id: str,
                         agent_type: str, resources: Dict[str, Any]) -> client.V1Job:
        """Prepare Kubernetes job specification"""

        # Load job template
        template_path = os.path.join(self.template_dir, "agent-execution-job.yaml")
        with open(template_path, 'r') as f:
            template = f.read()

        # Prepare template variables
        context = {
            'tenantId': tenant_id,
            'executionId': execution_id,
            'agentType': agent_type,
            'cpu': resources.get('cpu', '500m'),
            'memory': resources.get('memory', '1Gi'),
            'projectId': execution_id,  # Use execution_id as project_id for now
            'version': os.getenv('AGENT_IMAGE_VERSION', 'latest'),
            'prompt': '',  # Will be set via environment
            'technologies': '[]',
            'complexity': 'moderate'
        }

        # Render template
        rendered = template
        for key, value in context.items():
            rendered = rendered.replace("{{" + key + "}}", str(value))

        # Parse YAML
        job_spec = yaml.safe_load(rendered)
        return job_spec

    def _map_job_status(self, job_status) -> str:
        """Map Kubernetes job status to execution status"""

        if job_status.active:
            return 'running'
        elif job_status.succeeded:
            return 'succeeded'
        elif job_status.failed:
            return 'failed'
        else:
            return 'pending'

    def _find_execution_pod(self, job_name: str, namespace: str) -> Optional[str]:
        """Find the pod created by a job"""

        try:
            # List pods with job-name label
            pods = self.core_api.list_namespaced_pod(
                namespace=namespace,
                label_selector=f"job-name={job_name}"
            )

            if pods.items:
                return pods.items[0].metadata.name

        except ApiException as e:
            logger.warning(f"Failed to find pod for job {job_name}: {e}")

        return None

    def _get_pod_logs(self, pod_name: str, namespace: str) -> List[str]:
        """Get logs from a pod"""

        try:
            logs = self.core_api.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                container='agent-executor'
            )

            return logs.split('\n') if logs else []

        except ApiException as e:
            logger.warning(f"Failed to get logs for pod {pod_name}: {e}")
            return []

    def _extract_result_from_logs(self, logs: List[str]) -> Optional[Dict[str, Any]]:
        """Extract execution result from pod logs"""

        try:
            # Look for JSON result in logs
            for line in reversed(logs):
                if line.strip().startswith('{') and line.strip().endswith('}'):
                    return json.loads(line.strip())
                elif 'RESULT:' in line:
                    # Extract JSON after RESULT: marker
                    result_part = line.split('RESULT:', 1)[1].strip()
                    if result_part.startswith('{'):
                        return json.loads(result_part)

        except (json.JSONDecodeError, IndexError) as e:
            logger.warning(f"Failed to extract result from logs: {e}")

        return None

    async def get_tenant_resource_usage(self, tenant_id: str) -> Dict[str, Any]:
        """Get resource usage for a tenant"""

        namespace = f"tenant-{tenant_id}"

        try:
            # Get pods in tenant namespace
            pods = self.core_api.list_namespaced_pod(namespace=namespace)

            usage = {
                'pods': {
                    'total': len(pods.items),
                    'running': 0,
                    'pending': 0,
                    'failed': 0,
                    'succeeded': 0
                },
                'cpu_usage': 0,
                'memory_usage': 0,
                'executions': {
                    'active': 0,
                    'completed_today': 0,
                    'failed_today': 0
                }
            }

            today = datetime.utcnow().date()

            for pod in pods.items:
                # Count pod phases
                phase = pod.status.phase.lower()
                if phase in usage['pods']:
                    usage['pods'][phase] += 1

                # Count executions
                if pod.metadata.labels.get('component') == 'agent-execution':
                    if phase == 'running':
                        usage['executions']['active'] += 1

                    # Check if completed today
                    if pod.status.start_time:
                        start_date = pod.status.start_time.date()
                        if start_date == today:
                            if phase == 'succeeded':
                                usage['executions']['completed_today'] += 1
                            elif phase == 'failed':
                                usage['executions']['failed_today'] += 1

            return usage

        except ApiException as e:
            logger.error(f"Failed to get resource usage for tenant {tenant_id}: {e}")
            return {}

    async def scale_worker_pool(self, target_replicas: int) -> bool:
        """Scale the agent worker pool"""

        try:
            # Update deployment replicas
            deployment = self.apps_api.read_namespaced_deployment(
                name='celery-worker',
                namespace='devagent-system'
            )

            deployment.spec.replicas = target_replicas

            self.apps_api.patch_namespaced_deployment(
                name='celery-worker',
                namespace='devagent-system',
                body=deployment
            )

            logger.info(f"Scaled worker pool to {target_replicas} replicas")
            return True

        except ApiException as e:
            logger.error(f"Failed to scale worker pool: {e}")
            return False

    async def watch_pod_events(self):
        """Watch for pod events and update execution status"""

        w = watch.Watch()

        while True:
            try:
                for event in w.stream(self.core_api.list_pod_for_all_namespaces,
                                     label_selector='component=agent-execution'):

                    pod = event['object']
                    execution_id = pod.metadata.labels.get('execution')

                    if execution_id and execution_id in self.active_executions:
                        execution_info = self.active_executions[execution_id]

                        # Update pod name if not set
                        if not execution_info['pod_name']:
                            execution_info['pod_name'] = pod.metadata.name

                        # Update status based on pod phase
                        pod_phase = pod.status.phase.lower()
                        if pod_phase in ['running', 'succeeded', 'failed']:
                            execution_info['status'] = pod_phase

                            if pod_phase in ['succeeded', 'failed']:
                                execution_info['completion_time'] = datetime.utcnow().isoformat()

                                # Get final logs
                                logs = self._get_pod_logs(pod.metadata.name, pod.metadata.namespace)
                                execution_info['logs'] = logs
                                execution_info['result'] = self._extract_result_from_logs(logs)

            except Exception as e:
                logger.error(f"Error watching pod events: {e}")
                await asyncio.sleep(5)

# Global pod manager instance
pod_manager = PodManager()