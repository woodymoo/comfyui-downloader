# Quick Start Guide - HFD Enhanced Model Downloader

This guide shows you how to quickly set up and use the HFD-enhanced model downloader for ComfyUI.

## Prerequisites

Make sure you have the required tools installed:

```bash
# Install dependencies
sudo apt-get install aria2 jq

# Verify installation
aria2c --version
jq --version
```

## Quick Setup

1. **Navigate to the scripts directory:**
   ```bash
   cd /root/autodl-tmp/ComfyUI/custom_scripts
   ```

2. **Start the HFD downloader with mirror (recommended for China):**
   ```bash
   ./start_web_downloader_hfd_mirror.sh
   ```

3. **Or start without mirror:**
   ```bash
   ./start_web_downloader_hfd_no_mirror.sh
   ```

4. **Open your browser and go to:**
   ```
   http://localhost:5000
   ```

## Using the Interface

### Step 1: Fetch Model Sizes
- Click the "Fetch Model Sizes" button
- Wait for the system to fetch sizes for all models
- This may take a few minutes depending on your connection

### Step 2: Select Models
- Browse the model tree organized by directory
- Check the boxes for models you want to download
- Use "Select All" or "Deselect All" for quick selection
- The interface shows total size and selected count

### Step 3: Start Downloads
- Click "Download Selected" to start downloads
- Monitor progress in real-time
- Downloads will automatically resume if interrupted
- Multiple models can download simultaneously

## Features

### Resume Capability
- Downloads automatically resume from where they left off
- No need to restart failed downloads
- Handles network interruptions gracefully

### Multi-threaded Downloads
- Uses aria2c for fast, concurrent downloads
- Better utilization of network bandwidth
- Configurable thread count

### Progress Tracking
- Real-time progress for each download
- Speed and ETA information
- Detailed status for each model

## Configuration

### Environment Variables

Set these environment variables before starting the downloader:

```bash
# For mirror support (recommended for China)
export HF_MIRROR="https://hf-mirror.com"

# For gated models (optional)
export HF_USERNAME="your_username"
export HF_TOKEN="your_token"

# For proxy support (if needed)
export http_proxy="http://your-proxy:port"
export https_proxy="http://your-proxy:port"
```

### Custom Port

If port 5000 is in use, specify a different port:

```bash
./start_web_downloader_hfd_mirror.sh official_templates_models.yaml ../models 8080
```

## Troubleshooting

### Common Issues

1. **"aria2c not found"**
   ```bash
   sudo apt-get install aria2
   ```

2. **"jq not found"**
   ```bash
   sudo apt-get install jq
   ```

3. **"Permission denied" for hfd.sh**
   ```bash
   chmod +x hfd.sh
   ```

4. **Port already in use**
   ```bash
   # Use a different port
   ./start_web_downloader_hfd_mirror.sh official_templates_models.yaml ../models 8080
   ```

### Log Files

Check the log files for detailed information:

```bash
# View recent logs
tail -f logs/web_downloader_hfd.log

# Check for errors
grep ERROR logs/web_downloader_hfd.log

# Check HFD-specific logs
grep "HFD" logs/web_downloader_hfd.log
```

### Network Issues

If you're experiencing connection timeouts:

1. **Use the mirror version** (already enabled in the mirror script)
2. **Check your proxy settings** if using a proxy
3. **Verify your internet connection**

## Advanced Usage

### Custom Configuration

You can modify the HFD settings in `hfd_wrapper.py`:

```python
# Change concurrent download limit
self.hfd_manager = HFDManager(max_concurrent=5)  # Default is 3

# Change thread count in the download method
threads=8,  # Default is 4
concurrent=10  # Default is 5
```

### Authentication for Gated Models

If you need to download gated models:

1. Get your Hugging Face token from https://huggingface.co/settings/tokens
2. Set the environment variables:
   ```bash
   export HF_USERNAME="your_username"
   export HF_TOKEN="your_token"
   ```
3. Restart the downloader

## File Structure

The downloader creates this structure:

```
ComfyUI/
├── models/
│   ├── checkpoints/
│   ├── vae/
│   ├── controlnet/
│   ├── loras/
│   └── ... (other directories)
└── custom_scripts/
    ├── web_downloader_hfd.py
    ├── hfd_wrapper.py
    ├── hfd.sh
    ├── start_web_downloader_hfd_mirror.sh
    └── start_web_downloader_hfd_no_mirror.sh
```

## Support

If you encounter issues:

1. Check the log files for error messages
2. Verify all dependencies are installed
3. Test your internet connection
4. Try the mirror version if you're in China
5. Check the README.md for detailed troubleshooting

## Performance Tips

- Use the mirror version for better connectivity in China
- Increase concurrent downloads for faster overall speed
- Use SSD storage for better performance
- Ensure stable internet connection for large downloads
