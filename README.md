# ComfyUI Model Information Extractor

This script extracts model information from ComfyUI workflow JSON files and outputs it to a YAML file.

## Features

- **Model Information Extraction**: Extracts model names, download URLs, local storage directories, file hashes, and model relationships
- **Batch Processing**: Can process single files or entire directories
- **YAML Output**: Generates structured YAML output with comprehensive model information
- **Model Relationships**: Tracks which models are used together in workflows
- **Download Summary**: Provides summary of unique download URLs

## Usage

### Basic Usage

```bash
# Process current directory
python extract_model_info.py

# Process specific folder
python extract_model_info.py /path/to/workflows/

# Process single JSON file
python extract_model_info.py workflow.json

# Custom output file
python extract_model_info.py /path/to/workflows/ models.yaml
```

### Examples

```bash
# Extract from official templates
python extract_model_info.py official_templates/ official_models.yaml

# Process single workflow
python extract_model_info.py default.json default_models.yaml

# Process current directory with custom output
python extract_model_info.py . my_models.yaml
```

## Output Structure

The generated YAML file contains:

### Metadata
- Total workflows processed
- Total models found
- Extraction timestamp
- Directories found

### Workflows
- Workflow metadata (node counts, IDs, versions)

### Models by Directory
- Models organized by storage directory
- Each model entry includes:
  - Workflow name
  - Node type and ID
  - Model name
  - Download URL
  - Storage directory
  - File hash and hash type
  - File size
  - Description

### Model Relationships
- Tracks which models are used together in workflows

### Download Summary
- Unique download URLs
- Complete list of download URLs

## Sample Output

```yaml
metadata:
  total_workflows: 177
  total_models: 397
  extraction_timestamp: /path/to/ComfyUI
  directories_found:
    - checkpoints
    - vae
    - text_encoders
    - controlnet
    - loras

models_by_directory:
  checkpoints:
    count: 45
    models:
    - workflow: default
      node_type: CheckpointLoaderSimple
      node_id: 4
      model_name: v1-5-pruned-emaonly-fp16.safetensors
      download_url: https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/resolve/main/v1-5-pruned-emaonly-fp16.safetensors?download=true
      directory: checkpoints
      hash: ''
      hash_type: ''
      file_size: ''
      description: ''

download_summary:
  unique_download_urls: 154
  urls:
    - https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/resolve/main/v1-5-pruned-emaonly-fp16.safetensors?download=true
    - https://huggingface.co/Comfy-Org/flux1-dev/resolve/main/flux1-dev-fp8.safetensors?download=true
    # ... more URLs
```

## Requirements

- Python 3.6+
- PyYAML library

Install requirements:
```bash
pip install PyYAML
```

## Error Handling

The script handles various error conditions:
- Invalid JSON files (skips with error message)
- Missing files or directories
- Network issues (continues processing other files)

## Use Cases

1. **Model Discovery**: Find all models used in ComfyUI workflows
2. **Download Management**: Get direct download URLs for all required models
3. **Dependency Analysis**: Understand model relationships and requirements
4. **Inventory Management**: Track model usage across workflows
5. **Automation**: Integrate with model download and setup scripts

## Model Download Scripts

After extracting model information, use the download scripts to download models:

### Web-Based Downloader (Recommended)

```bash
# Start web server with hf-mirror.com (no proxy needed)
./start_web_downloader_mirror.sh

# Start web server with proxy support for China
./start_web_downloader.sh

# Start web server without mirror (original URLs)
./start_web_downloader_no_mirror.sh

# Or start manually with environment
export HF_MIRROR="https://hf-mirror.com"  # Use hf-mirror.com
python web_downloader.py

# Use specific YAML file and models directory
python web_downloader.py official_templates_models.yaml /path/to/models/ 8080

# Access web interface at http://localhost:5000
```

### Command Line Downloader

```bash
# Interactive model downloader
python download_models.py

# Use specific YAML file and models directory
python download_models.py official_templates_models.yaml /path/to/models/

# Download with custom worker count
python download_models.py --workers 5
```

### Shell Wrapper

```bash
# Simple shell interface
./download_models.sh

# Use specific files
./download_models.sh models.yaml /path/to/models/
```

### Web Interface Features

The web-based downloader provides:
- **🌐 Modern Web Interface** - Accessible from any device on the network
- **🌳 Expandable Tree View** - Models organized by directory with expand/collapse
- **📊 Model Size Display** - Shows individual model sizes and total download size
- **✅ Status Indicators** - Visual status (Downloaded, Missing, Downloading, Failed)
- **🎯 Interactive Selection** - Click to select/deselect models with bulk operations
- **📈 Real-time Progress** - Server-Sent Events (SSE) for real-time progress tracking
- **📁 Directory Structure** - Models saved to correct ComfyUI directory structure
- **📱 Responsive Design** - Works on desktop, tablet, and mobile
- **🔄 Background Processing** - Size fetching and downloads in background threads
- **🌏 Proxy Support** - Built-in support for Chinese proxies and mirrors (hf-mirror.com)
- **📝 File Logging** - All operations logged to `logs/web_downloader.log` with timestamps

### Command Line Features

- **Interactive Selection**: Choose which model categories to download
- **Progress Tracking**: Real-time download progress with progress bars
- **Tree Display**: Organized display of model directory structure
- **Status Checking**: Shows which models are already downloaded
- **Concurrent Downloads**: Multiple downloads with configurable workers
- **Error Handling**: Robust error handling and retry logic
- **Summary Reports**: Detailed download results and statistics

### Download Interface

The downloaders provide:
1. **Model Tree Display** - Shows all models organized by directory
2. **Status Icons** - ✅ Downloaded, ❌ Missing, ⬇️ Downloading, 💥 Failed
3. **Interactive Selection** - Choose directories or individual models
4. **Progress Bars** - Real-time download progress
5. **Download Summary** - Final statistics and results
6. **Size Information** - Model sizes and total download size (Web interface only)

## Troubleshooting

### Network Issues (China/Great Firewall)

If you're experiencing connection timeouts or "Unknown" model sizes:

1. **Use the startup script with proxy support:**
   ```bash
   ./start_web_downloader.sh
   ```

2. **Manual proxy setup:**
   ```bash
   export http_proxy=http://172.20.0.113:12798
   export https_proxy=http://172.20.0.113:12798
   export no_proxy=localhost,127.0.0.1,modelscope.com,aliyuncs.com,tencentyun.com,wisemodel.cn
   export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
   export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
   
   # Optional: Enable Hugging Face mirror (hf-mirror.com)
   export HF_MIRROR="https://hf-mirror.com"
   
   python web_downloader.py
   ```

3. **The web downloader automatically:**
   - Uses `hf-mirror.com` for Hugging Face URLs (when `HF_MIRROR` is set)
   - Respects proxy environment variables
   - Handles SSL certificate verification

### Mirror Configuration

The web downloader supports optional URL mirroring for better access in certain regions:

- **Hugging Face Mirror**: Set `HF_MIRROR="https://hf-mirror.com"` to use `hf-mirror.com` instead of `huggingface.co`
- **Default Behavior**: URLs are used as-is unless mirror is explicitly enabled
- **Environment Variable**: `HF_MIRROR` can be set to any mirror URL (e.g., `"https://hf-mirror.com"`) to enable mirroring

### Common Issues

- **"Unknown" model sizes**: Check proxy settings and network connectivity
- **Download timeouts**: Verify proxy configuration and try enabling mirror with `HF_MIRROR="https://hf-mirror.com"`
- **SSL errors**: Ensure SSL certificates are properly configured
- **Port already in use**: Use a different port: `python web_downloader.py yaml_file models_dir 5001`

### Logging

All operations are logged to `logs/web_downloader.log` with timestamps:

```bash
# View logs in real-time
tail -f logs/web_downloader.log

# View recent logs
tail -n 100 logs/web_downloader.log

# Search for specific errors
grep "ERROR" logs/web_downloader.log
```

## HFD-Enhanced Model Downloader

An advanced version of the web downloader that uses the [hfd tool](https://gist.github.com/padeoe/697678ab8e528b85a2a7bddafea1fa4f) for robust downloads with resume capability.

### Features

- **Resume Downloads**: Downloads can be resumed from where they left off
- **Multi-threaded Downloads**: Uses aria2c for fast, concurrent downloads
- **Better Error Handling**: Robust error handling and retry mechanisms
- **Progress Tracking**: Real-time progress tracking for multiple concurrent downloads
- **Mirror Support**: Full support for Hugging Face mirrors
- **Authentication**: Support for gated models with Hugging Face tokens

### Prerequisites

The HFD version requires additional tools:

```bash
# Install required dependencies
sudo apt-get install aria2 jq

# Download hfd tool (already included in the scripts)
curl -O https://gist.githubusercontent.com/padeoe/697678ab8e528b85a2a7bddafea1fa4f/raw/hfd.sh
chmod +x hfd.sh
```

### Usage

#### Start the HFD Downloader

```bash
# With mirror (recommended for China)
./start_web_downloader_hfd_mirror.sh

# Without mirror
./start_web_downloader_hfd_no_mirror.sh

# Custom port and paths
./start_web_downloader_hfd_mirror.sh official_templates_models.yaml ../models 8080
```

#### Access the Interface

1. Open your browser and go to `http://localhost:5000`
2. Click "Fetch Model Sizes" to get model sizes
3. Select models you want to download
4. Click "Download Selected" to start downloads
5. Monitor progress in real-time with detailed download information

### HFD Features

#### Resume Capability

- Downloads automatically resume from where they left off
- No need to restart failed downloads
- Handles network interruptions gracefully

#### Multi-threaded Downloads

- Uses aria2c for fast, concurrent downloads
- Configurable thread count and concurrent downloads
- Better utilization of network bandwidth

#### Progress Tracking

- Real-time progress for each download
- Speed and ETA information
- Detailed status for each model

#### Authentication Support

For gated models, set your Hugging Face credentials:

```bash
export HF_USERNAME="your_username"
export HF_TOKEN="your_token"
```

### Configuration

#### HFD Settings

The HFD downloader uses these default settings:

- **Threads**: 4 download threads per model
- **Concurrent**: 5 concurrent downloads
- **Max Concurrent Models**: 3 models downloading simultaneously
- **Tool**: aria2c (faster than wget)

#### Environment Variables

- `HF_MIRROR`: Set to `https://hf-mirror.com` for mirror support
- `HF_USERNAME`: Your Hugging Face username (for gated models)
- `HF_TOKEN`: Your Hugging Face token (for gated models)
- `http_proxy` / `https_proxy`: Set proxy URLs if needed

### Troubleshooting

#### HFD-Specific Issues

1. **aria2c not found**: Install with `sudo apt-get install aria2`
2. **jq not found**: Install with `sudo apt-get install jq`
3. **Permission denied**: Ensure hfd.sh is executable with `chmod +x hfd.sh`

#### Download Issues

1. **Resume not working**: Check that the output directory is writable
2. **Slow downloads**: Increase thread count in the HFD wrapper
3. **Authentication errors**: Verify your HF_USERNAME and HF_TOKEN

#### Log Files

HFD-specific logs are available:

```bash
# View HFD logs
tail -f logs/web_downloader_hfd.log

# Check for HFD errors
grep "HFD" logs/web_downloader_hfd.log
```

## Notes

- The script processes all `.json` files in the specified directory
- Non-workflow JSON files (like index files) are skipped with error messages
- Model information is extracted from the `properties.models` field in workflow nodes
- Output is saved in YAML format for easy parsing and integration
- Download script supports concurrent downloads with progress tracking
- Models are organized in the same directory structure as ComfyUI expects
- Built-in support for Chinese proxies and mirrors to bypass Great Firewall restrictions
- HFD version provides resume capability and better download stability
