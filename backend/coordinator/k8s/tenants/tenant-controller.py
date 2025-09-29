#!/usr/bin/env python3
"""
DevAgent Tenant Controller
Manages tenant lifecycle, resource provisioning, and cleanup
"""

import os
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from kubernetes import client, config, watch
from kubernetes.client.rest import ApiException
import yaml

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TenantController:
    """Kubernetes controller for managing DevAgent tenants"""

    def __init__(self):
        # Load Kubernetes configuration
        try:
            config.load_incluster_config()
        except config.ConfigException:
            config.load_kube_config()

        self.core_api = client.CoreV1Api()
        self.apps_api = client.AppsV1Api()
        self.rbac_api = client.RbacAuthorizationV1Api()
        self.custom_api = client.CustomObjectsApi()
        self.networking_api = client.NetworkingV1Api()

        # Template directory
        self.template_dir = "/app/templates"

    def _load_template(self, template_name: str) -> str:
        """Load a YAML template file"""
        template_path = os.path.join(self.template_dir, template_name)
        with open(template_path, 'r') as f:
            return f.read()

    def _render_template(self, template: str, context: Dict[str, Any]) -> str:
        """Simple template rendering with context variables"""
        for key, value in context.items():
            template = template.replace("{{" + key + "}}", str(value))
        return template

    def _get_plan_defaults(self, plan: str) -> Dict[str, Any]:
        """Get default resource limits for different plans"""
        defaults = {
            "free": {
                "cpu": "2",
                "memory": "4Gi",
                "pods": 10,
                "storage": "10Gi",
                "gpu": 0
            },
            "pro": {
                "cpu": "8",
                "memory": "16Gi",
                "pods": 50,
                "storage": "100Gi",
                "gpu": 1
            },
            "enterprise": {
                "cpu": "32",
                "memory": "64Gi",
                "pods": 200,
                "storage": "1Ti",
                "gpu": 4
            }
        }
        return defaults.get(plan, defaults["free"])

    async def create_tenant_namespace(self, tenant_spec: Dict[str, Any]) -> bool:
        """Create a new tenant namespace with all required resources"""
        tenant_id = tenant_spec["tenantId"]
        plan = tenant_spec["plan"]
        email = tenant_spec.get("email", "")

        try:
            # Get resource defaults for plan
            resources = self._get_plan_defaults(plan)

            # Prepare template context
            context = {
                "tenantId": tenant_id,
                "plan": plan,
                "email": email,
                **resources
            }

            # Create namespace and resources
            templates = [
                "tenant-namespace-template.yaml",
                "tenant-storage.yaml"
            ]

            for template_name in templates:
                template = self._load_template(template_name)
                rendered = self._render_template(template, context)

                # Split multi-document YAML and apply each
                documents = yaml.safe_load_all(rendered)
                for doc in documents:
                    if doc:
                        self._apply_resource(doc)

            logger.info(f"Created tenant namespace for {tenant_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to create tenant namespace for {tenant_id}: {e}")
            return False

    async def delete_tenant_namespace(self, tenant_id: str) -> bool:
        """Delete a tenant namespace and all its resources"""
        try:
            # Delete namespace (this will cascade delete all resources)
            self.core_api.delete_namespace(name=f"tenant-{tenant_id}")

            logger.info(f"Deleted tenant namespace for {tenant_id}")
            return True

        except ApiException as e:
            if e.status != 404:
                logger.error(f"Failed to delete tenant namespace for {tenant_id}: {e}")
                return False
            return True

    async def update_tenant_resources(self, tenant_id: str, new_plan: str) -> bool:
        """Update tenant resource quotas for plan changes"""
        try:
            resources = self._get_plan_defaults(new_plan)

            # Update ResourceQuota
            quota_body = {
                "spec": {
                    "hard": {
                        "requests.cpu": resources["cpu"],
                        "requests.memory": resources["memory"],
                        "limits.cpu": resources["cpu"],
                        "limits.memory": resources["memory"],
                        "pods": str(resources["pods"]),
                        "persistentvolumeclaims": "10",
                        "configmaps": "50",
                        "secrets": "50"
                    }
                }
            }

            self.core_api.patch_namespaced_resource_quota(
                name="tenant-quota",
                namespace=f"tenant-{tenant_id}",
                body=quota_body
            )

            # Update ConfigMap
            config_body = {
                "data": {
                    "tenant-id": tenant_id,
                    "plan": new_plan
                }
            }

            self.core_api.patch_namespaced_config_map(
                name="tenant-config",
                namespace=f"tenant-{tenant_id}",
                body=config_body
            )

            logger.info(f"Updated resources for tenant {tenant_id} to plan {new_plan}")
            return True

        except Exception as e:
            logger.error(f"Failed to update tenant resources for {tenant_id}: {e}")
            return False

    def _apply_resource(self, resource: Dict[str, Any]) -> None:
        """Apply a Kubernetes resource"""
        kind = resource.get("kind", "").lower()
        metadata = resource.get("metadata", {})
        name = metadata.get("name")
        namespace = metadata.get("namespace")

        try:
            if kind == "namespace":
                self.core_api.create_namespace(body=resource)
            elif kind == "resourcequota":
                self.core_api.create_namespaced_resource_quota(namespace, body=resource)
            elif kind == "limitrange":
                self.core_api.create_namespaced_limit_range(namespace, body=resource)
            elif kind == "networkpolicy":
                self.networking_api.create_namespaced_network_policy(namespace, body=resource)
            elif kind == "role":
                self.rbac_api.create_namespaced_role(namespace, body=resource)
            elif kind == "rolebinding":
                self.rbac_api.create_namespaced_role_binding(namespace, body=resource)
            elif kind == "persistentvolumeclaim":
                self.core_api.create_namespaced_persistent_volume_claim(namespace, body=resource)
            elif kind == "configmap":
                self.core_api.create_namespaced_config_map(namespace, body=resource)
            elif kind == "secret":
                self.core_api.create_namespaced_secret(namespace, body=resource)
            else:
                logger.warning(f"Unsupported resource kind: {kind}")

        except ApiException as e:
            if e.status == 409:  # Already exists
                logger.info(f"Resource {kind}/{name} already exists")
            else:
                raise

    async def watch_tenant_crd(self):
        """Watch for tenant CRD changes"""
        w = watch.Watch()

        while True:
            try:
                for event in w.stream(self.custom_api.list_cluster_custom_object,
                                     group="devagent.io",
                                     version="v1",
                                     plural="tenants"):
                    tenant = event["object"]
                    tenant_id = tenant["spec"]["tenantId"]
                    event_type = event["type"]

                    if event_type == "ADDED":
                        await self.create_tenant_namespace(tenant["spec"])
                    elif event_type == "MODIFIED":
                        # Check if plan changed
                        current_plan = tenant["spec"]["plan"]
                        # Compare with existing namespace label
                        await self.update_tenant_resources(tenant_id, current_plan)
                    elif event_type == "DELETED":
                        await self.delete_tenant_namespace(tenant_id)

            except Exception as e:
                logger.error(f"Error watching tenant CRD: {e}")
                await asyncio.sleep(5)

async def main():
    """Main controller loop"""
    controller = TenantController()

    # Start watching tenant CRDs
    await controller.watch_tenant_crd()

if __name__ == "__main__":
    asyncio.run(main())