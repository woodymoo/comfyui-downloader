# ComfyUI Model Management - Quick Start Guide

This guide shows you how to extract model information from ComfyUI workflows and download the required models.

## 🚀 Quick Start

### Step 1: Extract Model Information

```bash
# Extract from official templates
python extract_model_info.py official_templates/ official_models.yaml

# Extract from custom workflows
python extract_model_info.py /path/to/workflows/ my_models.yaml

# Extract from single workflow
python extract_model_info.py workflow.json single_workflow.yaml
```

### Step 2: Download Models

#### Web-Based Downloader (Recommended)
```bash
# Start web server with hf-mirror.com (recommended - no proxy needed)
./start_web_downloader_mirror.sh

# Start web server with proxy support for China
./start_web_downloader.sh

# Start web server without mirror (original URLs)
./start_web_downloader_no_mirror.sh

# Or start manually with environment
export USE_HF_MIRROR=true  # Use hf-mirror.com
python web_downloader.py

# Access at http://localhost:5000

# Custom paths
python web_downloader.py official_models.yaml /path/to/models/ 8080
```

#### Command Line Downloader
```bash
# Interactive download
python download_models.py

# Shell wrapper
./download_models.sh

# Custom paths
python download_models.py official_models.yaml /path/to/models/
```

## 📁 File Structure

```
custom_scripts/
├── extract_model_info.py          # Extract model info from workflows
├── download_models.py              # Command line model downloader
├── web_downloader.py              # Web-based model downloader (recommended)
├── start_web_downloader_mirror.sh # Startup script with hf-mirror.com (recommended)
├── start_web_downloader.sh        # Startup script with proxy support
├── start_web_downloader_no_mirror.sh # Startup script without mirror
├── download_models.sh              # Shell wrapper for CLI
├── templates/
│   └── downloader.html            # Web interface template
├── static/
│   ├── style.css                  # Web interface styling
│   └── app.js                     # Web interface JavaScript
├── official_templates_models.yaml  # Generated model data
├── README.md                       # Full documentation
└── QUICK_START.md                  # This file
```

## 🎯 What You Get

### Model Information Extraction
- ✅ **Model names** and filenames
- ✅ **Download URLs** (Hugging Face, CivitAI, etc.)
- ✅ **Storage directories** (checkpoints, vae, loras, etc.)
- ✅ **File hashes** for verification
- ✅ **Model relationships** (which models work together)
- ✅ **Workflow metadata** (node counts, versions)

### Web Interface Features
- 🌐 **Modern web interface** accessible from any device
- 🌳 **Expandable tree view** with directory structure
- 📊 **Model size display** with total download size calculation
- ✅ **Visual status indicators** (Downloaded, Missing, Downloading, Failed)
- 🎯 **Interactive selection** with click-to-select models
- 📈 **Real-time progress bars** and download statistics via WebSocket
- 📁 **Automatic directory creation** in ComfyUI structure
- 📱 **Responsive design** for desktop, tablet, and mobile
- 🔄 **Background processing** for size fetching and downloads

### Command Line Download Interface
- 🌳 **Tree display** of model directory structure
- 📊 **Status indicators** (✅ Downloaded, ❌ Missing, ⬇️ Downloading)
- 🎯 **Category selection** (download by directory or individual models)
- 📈 **Progress tracking** with real-time progress bars
- 🔄 **Concurrent downloads** with configurable workers
- 📋 **Download summary** with success/failure statistics

## 📊 Example Output

### Web Interface
```
┌─ ComfyUI Model Downloader ─────────────────────────────────────┐
│ 🌐 Web Interface: http://localhost:5000                         │
│                                                                 │
│ 📊 Model Statistics:                                            │
│ Total Models: 397 | Selected: 0 | Total Size: 45.2 GB          │
├─────────────────────────────────────────────────────────────────┤
│ 📁 checkpoints/ (45 models)                                     │
│   ✅ v1-5-pruned-emaonly-fp16.safetensors   1.2 GB  Downloaded │
│   ❌ flux1-dev-fp8.safetensors              2.0 GB  Missing    │
│ 📁 vae/ (12 models)                                            │
│   ✅ vae-ft-mse-840000-ema-pruned.safetensors 335 MB Downloaded│
│   ❌ ae.safetensors                           1.5 GB  Missing    │
├─────────────────────────────────────────────────────────────────┤
│ [Fetch Sizes] [Select All] [Download Selected] [Stop]          │
│ Progress: ████████████████████████████████████████ 100%         │
│ Status: Downloaded: 154 | Failed: 0 | Skipped: 243               │
└─────────────────────────────────────────────────────────────────┘
```

### Command Line Interface
```
📁 checkpoints/ (45 models)
   ✅ 1. v1-5-pruned-emaonly-fp16.safetensors
   ❌ 2. flux1-dev-fp8.safetensors
   ✅ 3. sd_xl_base_1.0.safetensors

📁 vae/ (12 models)
   ✅ 1. vae-ft-mse-840000-ema-pruned.safetensors
   ❌ 2. ae.safetensors
```

### Download Progress
```
⬇️  flux1-dev-fp8.safetensors    |████████████████████████████████████████| 100.0% ( 2048.0MB/ 2048.0MB)
✅ Downloaded: flux1-dev-fp8.safetensors
```

### Download Summary
```
📊 Total models: 397
✅ Downloaded: 154
💥 Failed: 0
⏭️  Skipped: 243
📈 Success rate: 100.0%
```

## 🛠️ Advanced Usage

### Custom Model Directories
```bash
# Use custom models directory
python download_models.py models.yaml /custom/path/to/models/

# Use different YAML file
python download_models.py my_workflows.yaml
```

### Concurrent Downloads
```bash
# Use more workers for faster downloads
python download_models.py --workers 5
```

### Shell Script Options
```bash
# Show help
./download_models.sh --help

# Use custom paths
./download_models.sh my_models.yaml /path/to/models/
```

## 🔧 Requirements

- Python 3.6+
- PyYAML (`pip install PyYAML`)
- requests (`pip install requests`)
- tree (optional, for better directory display)

## 🎉 Benefits

1. **Automated Discovery** - Automatically find all models used in workflows
2. **Organized Downloads** - Models are saved in the correct ComfyUI directory structure
3. **Progress Tracking** - See exactly what's downloading and progress
4. **Selective Downloads** - Choose only the models you need
5. **Error Handling** - Robust error handling with retry logic
6. **Status Checking** - Skip already downloaded models
7. **Batch Processing** - Download multiple models concurrently

## 🚨 Troubleshooting

### Common Issues
- **Missing dependencies**: Install PyYAML and requests
- **Permission errors**: Ensure write access to models directory
- **Network issues**: Check internet connection and firewall settings
- **Disk space**: Ensure sufficient space for large model files

### Getting Help
```bash
# Show help for extraction script
python extract_model_info.py --help

# Show help for download script
python download_models.py --help

# Show help for shell script
./download_models.sh --help
```

## 📝 Next Steps

1. **Extract model info** from your workflows
2. **Review the YAML file** to see what models are needed
3. **Run the downloader** to get the models
4. **Verify downloads** in your ComfyUI models directory
5. **Start using** your workflows with all required models!

---

**Happy modeling! 🎨**
