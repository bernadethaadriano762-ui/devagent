# DevAgent Multi-Tenant Kubernetes Infrastructure

This directory contains the complete Kubernetes infrastructure for running DevAgent as a multi-tenant AI development platform.

## Architecture Overview

The infrastructure provides:

- **Multi-tenant isolation**: Each tenant gets their own Kubernetes namespace with resource quotas
- **Agent execution**: Isolated pods for running AI agents (AutoGen, CrewAI, LangGraph)
- **Security**: Network policies, RBAC, and service mesh isolation
- **Monitoring**: Prometheus/Grafana with tenant-level metrics
- **Storage**: Persistent volumes for tenant workspaces
- **Networking**: Istio service mesh for traffic management

## Directory Structure

```
k8s/
├── base/                    # Core infrastructure
│   ├── namespace.yaml      # System namespaces
│   ├── tenant-crd.yaml     # Tenant custom resource definition
│   └── agent-crd.yaml      # Agent execution CRD
├── tenants/                # Tenant management
│   ├── tenant-namespace-template.yaml    # Namespace template
│   ├── agent-execution-job.yaml          # Agent job template
│   ├── tenant-controller.py              # Python controller
│   └── tenant-controller-deployment.yaml # Controller deployment
├── storage/                # Storage configuration
│   └── tenant-storage.yaml # PVCs and storage classes
├── networking/             # Network policies and service mesh
│   └── istio-gateway.yaml  # Istio configuration
├── monitoring/             # Observability
│   └── monitoring.yaml     # Prometheus/Grafana
└── README.md              # This file
```

## Prerequisites

- Kubernetes cluster (v1.24+)
- Istio service mesh installed
- cert-manager for TLS certificates
- Storage provisioner (AWS EBS, GCP PD, etc.)
- kubectl configured with cluster admin access

## Quick Start

### 1. Install Istio

```bash
istioctl install --set profile=demo
kubectl label namespace default istio-injection=enabled
```

### 2. Apply base infrastructure

```bash
kubectl apply -f base/
```

### 3. Deploy monitoring stack

```bash
kubectl apply -f monitoring/
```

### 4. Deploy tenant controller

```bash
kubectl apply -f tenants/tenant-controller-deployment.yaml
```

### 5. Apply networking configuration

```bash
kubectl apply -f networking/
```

## Creating Tenants

Create a tenant using the custom resource:

```yaml
apiVersion: devagent.io/v1
kind: Tenant
metadata:
  name: user-123
spec:
  tenantId: "user-123"
  displayName: "John Doe"
  email: "john@example.com"
  plan: "pro"
  resourceQuota:
    cpu: "8"
    memory: "16Gi"
    pods: 50
    storage: "100Gi"
  features:
  - autogen
  - crewai
  - langgraph
  status: active
```

```bash
kubectl apply -f tenant.yaml
```

The tenant controller will automatically:
- Create `tenant-user-123` namespace
- Set up resource quotas and limits
- Create network policies
- Provision storage
- Set up RBAC permissions

## Running Agent Executions

Create an agent execution job:

```yaml
apiVersion: devagent.io/v1
kind: AgentExecution
metadata:
  name: my-project-execution
  namespace: tenant-user-123
spec:
  tenantId: "user-123"
  projectId: "project-456"
  agentType: "hybrid"
  prompt: "Create a React dashboard with real-time data"
  technologies: ["react", "typescript", "websocket"]
  complexity: "advanced"
  resourceRequirements:
    cpu: "2"
    memory: "4Gi"
  timeout: 3600
```

```bash
kubectl apply -f agent-execution.yaml
```

## Monitoring

### Accessing Grafana

```bash
kubectl port-forward -n devagent-monitoring svc/grafana 3000:3000
# Open http://localhost:3000 (admin/admin)
```

### Key Metrics

- **Tenant Resource Usage**: CPU, memory, storage per tenant
- **Agent Execution Metrics**: Success rates, execution times
- **System Health**: Pod status, API response times

## Security Features

### Network Isolation
- Network policies prevent cross-tenant communication
- Istio authorization policies enforce access control
- TLS encryption for all inter-service communication

### Resource Protection
- Resource quotas prevent resource exhaustion
- Limit ranges set default pod limits
- Security contexts prevent privilege escalation

### RBAC
- Tenants can only access their own resources
- Service accounts with minimal required permissions
- Cluster-admin access restricted to system components

## Scaling Considerations

### Horizontal Pod Autoscaling

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: agent-executor-hpa
  namespace: tenant-{{tenantId}}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: agent-executor
  minReplicas: 1
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### Cluster Autoscaling

Configure cluster autoscaler for node-level scaling based on resource demands.

## Backup and Recovery

### Tenant Data Backup

```bash
# Backup tenant PVCs
kubectl get pvc -n tenant-user-123
velero backup create tenant-user-123-backup --include-namespaces tenant-user-123
```

### Disaster Recovery

1. Recreate tenant namespace
2. Restore PVC data
3. Reapply tenant configuration
4. Restart agent executions

## Troubleshooting

### Common Issues

1. **Tenant creation fails**
   - Check tenant controller logs: `kubectl logs -n devagent-system deployment/tenant-controller`
   - Verify RBAC permissions

2. **Agent execution stuck**
   - Check pod status: `kubectl get pods -n tenant-{tenantId}`
   - Check pod logs for errors

3. **Resource quota exceeded**
   - Check current usage: `kubectl describe resourcequota -n tenant-{tenantId}`
   - Consider upgrading tenant plan

### Debug Commands

```bash
# Check tenant status
kubectl get tenants.devagent.io

# Check agent executions
kubectl get agentexecutions.devagent.io -A

# Check tenant resources
kubectl get all -n tenant-{tenantId}

# Check network policies
kubectl get networkpolicies -n tenant-{tenantId}
```

## Development

### Building Controller Image

```bash
cd backend/coordinator/k8s/tenants
docker build -t devagent/tenant-controller:latest .
docker push devagent/tenant-controller:latest
```

### Testing

```bash
# Run unit tests
python -m pytest test_tenant_controller.py

# Integration tests
kubectl apply -f test/tenant-test.yaml
```

## Contributing

1. Follow Kubernetes best practices
2. Use declarative configurations
3. Include RBAC for all service accounts
4. Add monitoring and logging
5. Test in isolated namespaces