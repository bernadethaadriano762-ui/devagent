#!/bin/bash
# DevAgent Deployment Script
# Handles deployment to different environments with proper configuration

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" >&2
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1" >&2
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1" >&2
}

# Validate environment
validate_environment() {
    local env="$1"

    case "$env" in
        dev|staging|prod|integration)
            return 0
            ;;
        *)
            log_error "Invalid environment: $env"
            log_info "Valid environments: dev, staging, prod, integration"
            exit 1
            ;;
    esac
}

# Setup environment variables
setup_environment() {
    local env="$1"

    log_info "Setting up environment: $env"

    # Load environment-specific configuration
    if [[ -f "${SCRIPT_DIR}/environments/${env}.env" ]]; then
        set -a
        source "${SCRIPT_DIR}/environments/${env}.env"
        set +a
        log_info "Loaded environment configuration: ${env}.env"
    else
        log_warn "Environment configuration file not found: ${env}.env"
    fi

    # Export common variables
    export ENVIRONMENT="$env"
    export IMAGE_TAG="${IMAGE_TAG:-latest}"
    export DEPLOYMENT_TIME="$(date -u +%Y%m%d-%H%M%S)"

    # Set environment-specific variables
    case "$env" in
        dev)
            export NAMESPACE="devagent-dev"
            export DOMAIN="dev.devagent.io"
            export REPLICAS="1"
            ;;
        staging)
            export NAMESPACE="devagent-staging"
            export DOMAIN="staging.devagent.io"
            export REPLICAS="2"
            ;;
        prod)
            export NAMESPACE="devagent-prod"
            export DOMAIN="devagent.io"
            export REPLICAS="3"
            ;;
        integration)
            export NAMESPACE="devagent-integration"
            export DOMAIN="integration.devagent.io"
            export REPLICAS="1"
            ;;
    esac
}

# Validate prerequisites
validate_prerequisites() {
    log_info "Validating prerequisites..."

    # Check required tools
    local tools=("kubectl" "helm" "docker" "argocd" "terraform")
    for tool in "${tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            log_error "Required tool not found: $tool"
            exit 1
        fi
    done

    # Check if connected to correct cluster
    if [[ -n "${EXPECTED_CLUSTER:-}" ]]; then
        local current_cluster
        current_cluster=$(kubectl config current-context)
        if [[ "$current_cluster" != "$EXPECTED_CLUSTER" ]]; then
            log_error "Connected to wrong cluster. Expected: $EXPECTED_CLUSTER, Current: $current_cluster"
            exit 1
        fi
    fi

    log_success "Prerequisites validated"
}

# Build and push Docker images
build_and_push_images() {
    local env="$1"

    log_info "Building and pushing Docker images..."

    # Build images in parallel using docker buildx
    local services=("coordinator" "agent-execution" "frontend-gateway" "auth" "database" "files" "terminal")

    for service in "${services[@]}"; do
        log_info "Building $service..."

        # Determine build context
        local context
        case "$service" in
            coordinator)
                context="backend/coordinator"
                ;;
            agent-execution)
                context="backend/coordinator/services/agent-execution"
                ;;
            frontend-gateway)
                context="backend/gateway/frontend-integration"
                ;;
            auth)
                context="backend/auth"
                ;;
            database)
                context="backend/database"
                ;;
            files)
                context="backend/files"
                ;;
            terminal)
                context="backend/terminal"
                ;;
        esac

        # Build and push
        docker buildx build \
            --platform linux/amd64,linux/arm64 \
            --tag "ghcr.io/your-org/devagent/${service}:${IMAGE_TAG}" \
            --push \
            "$context"

        log_success "Built and pushed $service"
    done
}

# Deploy infrastructure
deploy_infrastructure() {
    local env="$1"

    log_info "Deploying infrastructure..."

    cd "${SCRIPT_DIR}/infrastructure/terraform"

    # Initialize Terraform
    terraform init

    # Plan deployment
    terraform plan -var-file="${SCRIPT_DIR}/environments/${env}.tfvars" -out=tfplan

    # Apply infrastructure
    terraform apply tfplan

    cd - > /dev/null

    log_success "Infrastructure deployed"
}

# Deploy with ArgoCD
deploy_with_argocd() {
    local env="$1"

    log_info "Deploying with ArgoCD..."

    # Update ArgoCD applications
    argocd app sync "devagent-${env}"

    # Wait for sync to complete
    argocd app wait "devagent-${env}"

    log_success "ArgoCD deployment completed"
}

# Deploy with Helm
deploy_with_helm() {
    local env="$1"

    log_info "Deploying with Helm..."

    # Create namespace if it doesn't exist
    kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

    # Deploy system services
    helm upgrade --install devagent-system \
        "${SCRIPT_DIR}/helm/devagent-system" \
        --namespace "$NAMESPACE" \
        --values "${SCRIPT_DIR}/environments/${env}-values.yaml" \
        --set image.tag="$IMAGE_TAG" \
        --wait

    # Deploy monitoring if not already deployed
    if [[ "$env" != "integration" ]]; then
        helm upgrade --install monitoring \
            "${SCRIPT_DIR}/helm/monitoring" \
            --namespace monitoring \
            --create-namespace \
            --values "${SCRIPT_DIR}/environments/${env}-monitoring.yaml" \
            --wait
    fi

    log_success "Helm deployment completed"
}

# Run health checks
run_health_checks() {
    local env="$1"

    log_info "Running health checks..."

    # Wait for deployments to be ready
    kubectl wait --for=condition=available --timeout=300s \
        deployment --all -n "$NAMESPACE"

    # Run smoke tests
    if [[ -f "${SCRIPT_DIR}/smoke-tests.sh" ]]; then
        bash "${SCRIPT_DIR}/smoke-tests.sh" "$env"
    fi

    log_success "Health checks passed"
}

# Update DNS if needed
update_dns() {
    local env="$1"

    if [[ -n "${DOMAIN:-}" ]]; then
        log_info "Updating DNS for domain: $DOMAIN"

        # This would integrate with your DNS provider
        # For now, just log the requirement
        log_info "Please ensure DNS A record for $DOMAIN points to load balancer IP"
    fi
}

# Send deployment notifications
send_notifications() {
    local env="$1"

    log_info "Sending deployment notifications..."

    # Slack notification
    if [[ -n "${SLACK_WEBHOOK:-}" ]]; then
        curl -X POST -H 'Content-type: application/json' \
            --data "{
                \"text\": \"DevAgent deployment to $env completed successfully\",
                \"attachments\": [
                    {
                        \"fields\": [
                            {\"title\": \"Environment\", \"value\": \"$env\", \"short\": true},
                            {\"title\": \"Version\", \"value\": \"$IMAGE_TAG\", \"short\": true},
                            {\"title\": \"Deployed At\", \"value\": \"$DEPLOYMENT_TIME\", \"short\": true}
                        ]
                    }
                ]
            }" \
            "$SLACK_WEBHOOK"
    fi

    # Other notification methods can be added here
}

# Main deployment function
deploy() {
    local env="$1"
    local method="${2:-helm}"  # Default to helm, can also be 'argocd'

    log_info "Starting deployment to $env environment using $method"

    # Validate and setup
    validate_environment "$env"
    setup_environment "$env"
    validate_prerequisites

    # Build and push images
    build_and_push_images "$env"

    # Deploy based on method
    case "$method" in
        argocd)
            deploy_with_argocd "$env"
            ;;
        helm)
            deploy_with_helm "$env"
            ;;
        terraform)
            deploy_infrastructure "$env"
            ;;
        *)
            log_error "Invalid deployment method: $method"
            log_info "Valid methods: argocd, helm, terraform"
            exit 1
            ;;
    esac

    # Run health checks
    run_health_checks "$env"

    # Update DNS if needed
    update_dns "$env"

    # Send notifications
    send_notifications "$env"

    log_success "Deployment to $env completed successfully!"
    log_info "Application will be available at: https://$DOMAIN"
}

# Rollback function
rollback() {
    local env="$1"

    log_error "Deployment failed, initiating rollback..."

    # This would implement rollback logic
    # For now, just log the action needed
    log_info "Manual rollback may be required. Check previous deployment."

    exit 1
}

# Main script logic
main() {
    local command="${1:-deploy}"
    local env="${2:-dev}"
    local method="${3:-helm}"

    case "$command" in
        deploy)
            deploy "$env" "$method"
            ;;
        rollback)
            rollback "$env"
            ;;
        *)
            log_error "Invalid command: $command"
            log_info "Usage: $0 [deploy|rollback] [environment] [method]"
            log_info "Example: $0 deploy staging argocd"
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"