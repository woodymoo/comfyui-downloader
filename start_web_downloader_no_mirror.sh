#!/bin/bash
# ComfyUI Model Downloader - Startup Script with Proxy Support (No Mirror)

echo "Setting up proxy and SSL environment (without mirror)..."

# Set proxy environment variables
export no_proxy=localhost,127.0.0.1,modelscope.com,aliyuncs.com,tencentyun.com,wisemodel.cn
export http_proxy=http://172.20.0.113:12798
export https_proxy=http://172.20.0.113:12798
export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

# Disable Hugging Face mirror (use original URLs)
#export USE_HF_MIRROR=false
unset HF_MIRROR

echo "Environment variables set:"
echo "  http_proxy: $http_proxy"
echo "  https_proxy: $https_proxy"
echo "  no_proxy: $no_proxy"
echo "  REQUESTS_CA_BUNDLE: $REQUESTS_CA_BUNDLE"
echo "  SSL_CERT_FILE: $SSL_CERT_FILE"
echo "  HF_MIRROR: $HF_MIRROR"
echo ""

# Change to the script directory
cd /root/autodl-tmp/ComfyUI/custom_scripts

echo "Starting ComfyUI Model Downloader Web Interface..."
echo "Access the web interface at: http://localhost:5000"
echo "Press Ctrl+C to stop"
echo ""

# Start the web downloader
python web_downloader.py "$@"
