#!/bin/bash
# ComfyUI Model Downloader - Shell Wrapper
# This script provides a simple shell interface to the Python downloader

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
YAML_FILE="official_templates_models.yaml"
MODELS_DIR="../models"
PYTHON_SCRIPT="download_models.py"

# Function to display usage
show_usage() {
    echo -e "${BLUE}ComfyUI Model Downloader${NC}"
    echo "=================================="
    echo ""
    echo "Usage: $0 [yaml_file] [models_directory]"
    echo ""
    echo "Arguments:"
    echo "  yaml_file        YAML file with model information (default: $YAML_FILE)"
    echo "  models_directory Directory to download models to (default: $MODELS_DIR)"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Use defaults"
    echo "  $0 models.yaml                       # Use specific YAML file"
    echo "  $0 models.yaml /path/to/models/     # Custom YAML and models directory"
    echo ""
}

# Function to check dependencies
check_dependencies() {
    echo -e "${BLUE}Checking dependencies...${NC}"
    
    # Check if Python is available
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}❌ Python 3 is not installed or not in PATH${NC}"
        exit 1
    fi
    
    # Check if required Python packages are available
    if ! python3 -c "import yaml, requests" 2>/dev/null; then
        echo -e "${YELLOW}⚠️  Required Python packages not found${NC}"
        echo "Installing required packages..."
        pip3 install PyYAML requests
    fi
    
    # Check if YAML file exists
    if [ ! -f "$YAML_FILE" ]; then
        echo -e "${RED}❌ YAML file '$YAML_FILE' not found${NC}"
        echo "Please run the extract_model_info.py script first to generate the YAML file."
        exit 1
    fi
    
    # Check if Python script exists
    if [ ! -f "$PYTHON_SCRIPT" ]; then
        echo -e "${RED}❌ Python script '$PYTHON_SCRIPT' not found${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✅ All dependencies satisfied${NC}"
}

# Function to create models directory
create_models_directory() {
    if [ ! -d "$MODELS_DIR" ]; then
        echo -e "${BLUE}Creating models directory: $MODELS_DIR${NC}"
        mkdir -p "$MODELS_DIR"
    fi
}

# Function to show directory structure
show_directory_structure() {
    echo -e "${BLUE}Models Directory Structure:${NC}"
    echo "================================"
    
    if [ -d "$MODELS_DIR" ]; then
        # Use tree if available, otherwise use ls
        if command -v tree &> /dev/null; then
            tree "$MODELS_DIR" -L 2
        else
            find "$MODELS_DIR" -type d -maxdepth 2 | sort
        fi
    else
        echo "Models directory does not exist yet."
    fi
    echo ""
}

# Function to run the Python downloader
run_downloader() {
    echo -e "${BLUE}Starting Model Downloader...${NC}"
    echo "=================================="
    
    # Run the Python script with all arguments
    python3 "$PYTHON_SCRIPT" "$YAML_FILE" "$MODELS_DIR" "$@"
}

# Main execution
main() {
    # Parse command line arguments
    if [ $# -ge 1 ]; then
        YAML_FILE="$1"
    fi
    
    if [ $# -ge 2 ]; then
        MODELS_DIR="$2"
    fi
    
    # Show usage if help requested
    if [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
        show_usage
        exit 0
    fi
    
    echo -e "${GREEN}ComfyUI Model Downloader${NC}"
    echo "=============================="
    echo "YAML file: $YAML_FILE"
    echo "Models directory: $MODELS_DIR"
    echo ""
    
    # Check dependencies
    check_dependencies
    
    # Create models directory
    create_models_directory
    
    # Show directory structure
    show_directory_structure
    
    # Run the downloader
    run_downloader
}

# Run main function with all arguments
main "$@"
