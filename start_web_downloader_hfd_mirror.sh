#!/bin/bash

# ComfyUI Web Model Downloader with HFD - Mirror Version
# This script starts the web downloader with hf-mirror.com enabled

echo "=========================================="
echo "ComfyUI Web Model Downloader (HFD + Mirror)"
echo "=========================================="

# Clear inherited environment variables that might cause issues
unset http_proxy
unset https_proxy
unset HTTP_PROXY
unset HTTPS_PROXY
unset no_proxy
unset NO_PROXY
unset REQUESTS_CA_BUNDLE
unset SSL_CERT_FILE
unset CURL_CA_BUNDLE

# Set HF mirror
export HF_MIRROR="https://hf-mirror.com"

echo "Configuration:"
echo "  - HF_MIRROR: $HF_MIRROR"
echo "  - Proxy: Disabled"
echo "  - SSL: Default verification"
echo ""

# Check if hfd.sh exists
if [ ! -f "./hfd.sh" ]; then
    echo "Error: hfd.sh not found. Please run this script from the custom_scripts directory."
    exit 1
fi

# Check if required tools are installed
if ! command -v aria2c &> /dev/null; then
    echo "Error: aria2c not found. Please install it with: sudo apt-get install aria2"
    exit 1
fi

if ! command -v jq &> /dev/null; then
    echo "Error: jq not found. Please install it with: sudo apt-get install jq"
    exit 1
fi

echo "Starting web downloader with HFD integration..."
echo "Access at: http://localhost:5000"
echo ""

# Start the web downloader
python3 web_downloader_hfd.py official_templates_models.yaml /root/autodl-tmp/ComfyUI/models
