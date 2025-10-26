#!/bin/bash
# ComfyUI Model Downloader - Startup Script with Mirror (No Proxy)

echo "Setting up environment with hf-mirror.com (no proxy needed)..."

# No proxy needed since hf-mirror.com works directly
# export no_proxy=localhost,127.0.0.1,modelscope.com,aliyuncs.com,tencentyun.com,wisemodel.cn
# export http_proxy=http://172.20.0.113:12798
# export https_proxy=http://172.20.0.113:12798
# export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
# export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

echo "Unsetting proxy environment variables..." 

unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY no_proxy NO_PROXY
unset REQUESTS_CA_BUNDLE SSL_CERT_FILE CURL_CA_BUNDLE

# Enable Hugging Face mirror (use hf-mirror.com)
export HF_MIRROR="https://hf-mirror.com"

echo "Environment variables set:"
echo "  http_proxy: ${http_proxy:-Not set}"
echo "  https_proxy: ${https_proxy:-Not set}"
echo "  no_proxy: ${no_proxy:-Not set}"
echo "  REQUESTS_CA_BUNDLE: ${REQUESTS_CA_BUNDLE:-Not set}"
echo "  SSL_CERT_FILE: ${SSL_CERT_FILE:-Not set}"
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
