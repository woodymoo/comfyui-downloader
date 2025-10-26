#!/usr/bin/env python3
"""
ComfyUI Model Downloader - Web Interface with HFD Integration

A web-based model downloader for ComfyUI using hfd tool for robust downloads with resume capability.
Uses Flask with Server-Sent Events for real-time progress updates.

Usage:
    python web_downloader_hfd.py [yaml_file] [models_directory] [port]

Examples:
    python web_downloader_hfd.py                                    # Use defaults
    python web_downloader_hfd.py models.yaml                       # Use specific YAML
    python web_downloader_hfd.py models.yaml /path/to/models/      # Custom paths
    python web_downloader_hfd.py models.yaml /path/to/models/ 8080 # Custom port
"""

import os
import sys
import yaml
import json
import time
import threading
import requests
import queue
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from flask import Flask, render_template, jsonify, request, Response
from urllib.parse import urlparse
import argparse
from datetime import datetime

# Import our hfd wrapper
from hfd_wrapper import HFDManager, extract_repo_id_from_url


def setup_logging():
    """Setup simple file logging."""
    log_file = f"web_downloader_hfd_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    # Create logs directory if it doesn't exist
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    log_path = logs_dir / log_file
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_path),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    return log_path


def log_message(message):
    """Simple logging function that writes to both console and log file."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_entry = f"[{timestamp}] {message}"
    print(log_entry)
    
    # Write to log file
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / "web_downloader_hfd.log"
    
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_entry + "\n")
    except Exception:
        pass  # Ignore log file errors


class ModelSizeFetcher:
    """Fetches model sizes from URLs without downloading the full file."""
    
    def __init__(self):
        # Setup proxy and SSL settings
        self.proxies = self._setup_proxies()
        self.verify_ssl = self._setup_ssl()
    
    def _setup_proxies(self):
        """Setup proxy configuration from environment variables."""
        # Try both lowercase and uppercase environment variables
        http_proxy = os.getenv('http_proxy') or os.getenv('HTTP_PROXY')
        https_proxy = os.getenv('https_proxy') or os.getenv('HTTPS_PROXY')
        
        if http_proxy or https_proxy:
            # For HTTPS requests through HTTP proxy, use the http_proxy URL
            # This is the correct way according to requests documentation
            proxy_url = http_proxy or https_proxy
            
            proxies = {
                'http': http_proxy or proxy_url,
                'https': http_proxy or https_proxy  # Use http_proxy for HTTPS if available
            }
            
            log_message(f"[PROXY] Configured proxies: {proxies}")
            return proxies
        else:
            log_message("[PROXY] No proxy configuration found")
            return None
    
    def _setup_ssl(self):
        """Setup SSL certificate verification from environment variables."""
        # Check for custom SSL certificate bundle
        ssl_cert = os.getenv('REQUESTS_CA_BUNDLE') or os.getenv('SSL_CERT_FILE') or os.getenv('CURL_CA_BUNDLE')
        
        if ssl_cert:
            log_message(f"[SSL] Using custom SSL certificate: {ssl_cert}")
            return ssl_cert
        else:
            log_message("[SSL] Using default SSL certificate verification")
            return True
    
    def _transform_url(self, url):
        """Transform URL to use mirror if HF_MIRROR is set."""
        hf_mirror = os.getenv('HF_MIRROR')
        if hf_mirror and 'huggingface.co' in url:
            # Extract domain from HF_MIRROR URL
            from urllib.parse import urlparse
            mirror_domain = urlparse(hf_mirror).netloc
            transformed_url = url.replace('huggingface.co', mirror_domain)
            log_message(f"[MIRROR] Transformed URL: {url} -> {transformed_url}")
            return transformed_url
        return url
    
    def get_file_size(self, url):
        """Get file size using HEAD request."""
        try:
            transformed_url = self._transform_url(url)
            log_message(f"[SIZE] Fetching size for: {transformed_url}")
            
            response = requests.head(
                transformed_url, 
                timeout=10,
                proxies=self.proxies,
                verify=self.verify_ssl,
                allow_redirects=True
            )
            
            log_message(f"[SIZE] Response status: {response.status_code}")
            
            if response.status_code == 200:
                content_length = response.headers.get('content-length')
                if content_length:
                    size_bytes = int(content_length)
                    log_message(f"[SIZE] File size: {size_bytes} bytes")
                    return size_bytes
                else:
                    log_message(f"[SIZE] No content-length header found")
                    return None
            else:
                log_message(f"[SIZE] HTTP error: {response.status_code}")
                return None
                
        except requests.exceptions.ConnectTimeout as e:
            log_message(f"[SIZE] Connection timeout: {e}")
            return None
        except requests.exceptions.ProxyError as e:
            log_message(f"[SIZE] Proxy error: {e}")
            return None
        except requests.exceptions.SSLError as e:
            log_message(f"[SIZE] SSL error: {e}")
            return None
        except requests.exceptions.ConnectionError as e:
            log_message(f"[SIZE] Connection error: {e}")
            return None
        except Exception as e:
            log_message(f"[SIZE] Unexpected error: {e}")
            return None


class WebDownloader:
    """Main web downloader application with HFD integration."""
    
    def __init__(self, yaml_file: str, models_dir: str, port: int = 5000):
        self.yaml_file = yaml_file
        self.models_dir = Path(models_dir)
        self.port = port
        
        # Get HF access token from environment
        self.hf_token = os.getenv('HF_ACCESS_TOKEN') or os.getenv('HF_TOKEN')
        if self.hf_token:
            log_message(f"[CONFIG] HF Access Token: Found (ending with ...{self.hf_token[-4:]})")
        else:
            log_message("[CONFIG] No HF Access Token found - some gated models may not be accessible")
        
        # Initialize Flask app
        self.app = Flask(__name__, 
                        template_folder='templates',
                        static_folder='static')
        
        # Initialize components
        self.size_fetcher = ModelSizeFetcher()
        self.hfd_manager = HFDManager(max_concurrent=3)  # Limit concurrent downloads
        
        # Data storage
        self.models_data = {}
        self.download_stats = {
            'downloaded': 0,
            'failed': 0,
            'skipped': 0
        }
        
        # SSE queue for real-time updates
        self.sse_queue = queue.Queue()
        
        # Setup routes
        self._setup_routes()
        
        # Setup HFD progress callback
        self.hfd_manager.set_progress_callback(self._on_hfd_progress)
    
    def _setup_routes(self):
        """Setup Flask routes."""
        
        @self.app.route('/')
        def index():
            return render_template('downloader.html')
        
        @self.app.route('/api/models')
        def get_models():
            return jsonify(self.models_data)
        
        @self.app.route('/api/fetch-sizes', methods=['POST'])
        def fetch_sizes():
            threading.Thread(target=self._fetch_sizes_background, daemon=True).start()
            return jsonify({'status': 'started'})
        
        @self.app.route('/api/download', methods=['POST'])
        def download_models():
            data = request.get_json()
            selected_models = data.get('models', [])
            threading.Thread(target=self._download_models_background, 
                           args=(selected_models,), daemon=True).start()
            return jsonify({'status': 'started'})
        
        @self.app.route('/api/download/stop', methods=['POST'])
        def stop_download():
            data = request.get_json()
            model_name = data.get('model')
            if model_name:
                success = self.hfd_manager.stop_download(model_name)
                return jsonify({'status': 'stopped' if success else 'not_found'})
            else:
                self.hfd_manager.stop_all_downloads()
                return jsonify({'status': 'all_stopped'})
        
        @self.app.route('/api/refresh-models', methods=['POST'])
        def refresh_models():
            """Refresh the model list by rescanning files"""
            try:
                self.load_models()
                return jsonify({'success': True, 'message': 'Models refreshed successfully'})
            except Exception as e:
                return jsonify({'success': False, 'error': str(e)}), 500
        
        @self.app.route('/api/progress')
        def progress():
            def generate():
                while True:
                    try:
                        # Get HFD progress
                        hfd_progress = self.hfd_manager.get_all_progress()
                        
                        # Send HFD progress
                        yield f"data: {json.dumps({'type': 'hfd_progress', 'data': hfd_progress})}\n\n"
                        
                        # Check for SSE queue messages
                        try:
                            message = self.sse_queue.get(timeout=0.5)
                            yield f"data: {json.dumps(message)}\n\n"
                        except queue.Empty:
                            pass
                            
                        time.sleep(0.5)  # Update every 500ms
                    except Exception as e:
                        log_message(f"[SSE] Error: {e}")
                        break
            
            return Response(generate(), mimetype='text/plain')
    
    def _on_hfd_progress(self, tracker):
        """Handle progress updates from HFD manager."""
        progress_info = tracker.get_progress_info()
        
        # Send progress update via SSE
        self.sse_queue.put({
            'type': 'hfd_progress_update',
            'data': {
                'model': progress_info['model_name'],
                'status': progress_info['status'],
                'progress': progress_info['progress'],
                'downloaded_bytes': progress_info['downloaded_bytes'],
                'total_bytes': progress_info['total_bytes'],
                'speed': progress_info['speed'],
                'error_message': progress_info['error_message']
            }
        })
        
        # Log progress
        if progress_info['status'] == 'completed':
            log_message(f"[HFD] Completed: {progress_info['model_name']}")
            # Refresh model list after completion to update status
            self.load_models()
            log_message(f"[HFD] Model list refreshed after completion of {progress_info['model_name']}")
        elif progress_info['status'] == 'error':
            log_message(f"[HFD] Error: {progress_info['model_name']} - {progress_info['error_message']}")
    
    def load_models(self):
        """Load models from YAML file with deduplication and file scanning."""
        try:
            with open(self.yaml_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            # GLOBAL deduplication across all directories
            global_unique_models = {}
            models_by_dir = {}
            
            # Handle the actual YAML structure - models are already organized by directory
            if 'models_by_directory' in data:
                log_message(f"[DEBUG] Found models_by_directory with {len(data['models_by_directory'])} directories")
                
                # First pass: collect all models and deduplicate globally
                total_models_before_dedup = 0
                for directory, directory_data in data['models_by_directory'].items():
                    models = directory_data.get('models', [])
                    total_models_before_dedup += len(models)
                    log_message(f"[DEBUG] Directory {directory} has {len(models)} models")
                    
                    for model in models:
                        # Use model name as primary key for global deduplication
                        model_key = model['model_name']
                        
                        if model_key not in global_unique_models:
                            global_unique_models[model_key] = model
                            log_message(f"[DEDUP] Added unique model: {model['model_name']}")
                        else:
                            log_message(f"[DEDUP] Removing global duplicate: {model['model_name']} (keeping first occurrence)")
                
                log_message(f"[DEDUP] Global deduplication: {total_models_before_dedup} -> {len(global_unique_models)} unique models")
                
                # Second pass: organize deduplicated models by directory
                for model in global_unique_models.values():
                    directory = model['directory']
                    if directory not in models_by_dir:
                        models_by_dir[directory] = []
                    
                    # Add status and size information
                    model_info = {
                        'name': model['model_name'],
                        'url': model['download_url'],
                        'directory': model['directory'],
                        'hash': model.get('hash', ''),
                        'size': None,  # Will be fetched
                        'status': 'unknown',  # Will be determined
                        'repo_id': extract_repo_id_from_url(model['download_url']),
                        'workflow': model.get('workflow', ''),
                        'node_type': model.get('node_type', ''),
                        'node_id': model.get('node_id', '')
                    }
                    
                    # Check if file exists with better scanning
                    model_path = self.models_dir / model['directory'] / model['model_name']
                    if model_path.exists():
                        model_info['status'] = 'downloaded'
                        model_info['size'] = model_path.stat().st_size
                        log_message(f"[SCAN] Found existing model: {model['model_name']} ({self._format_size(model_info['size'])})")
                    else:
                        model_info['status'] = 'missing'
                    
                    models_by_dir[directory].append(model_info)
                
                log_message(f"[DEDUP] Organized {len(global_unique_models)} models into {len(models_by_dir)} directories")
            
            self.models_data = {
                'metadata': data.get('metadata', {}),
                'models_by_directory': models_by_dir,
                'total_models': sum(len(models) for models in models_by_dir.values()),
                'downloaded_models': sum(
                    sum(1 for model in models if model['status'] == 'downloaded')
                    for models in models_by_dir.values()
                )
            }
            
            log_message(f"[LOAD] Loaded {self.models_data['total_models']} unique models from {self.yaml_file}")
            log_message(f"[LOAD] Found {self.models_data['downloaded_models']} already downloaded models")
            
        except Exception as e:
            log_message(f"[ERROR] Failed to load models: {e}")
            self.models_data = {'error': str(e)}
    
    def _format_size(self, size_bytes):
        """Format size in bytes to human readable format."""
        if size_bytes is None:
            return "Unknown"
        
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
    
    def _fetch_sizes_background(self):
        """Fetch model sizes in background."""
        log_message("[SIZE] Starting background size fetching...")
        
        all_models = []
        # models_by_directory now contains lists of model info, not the original YAML structure
        for models in self.models_data.get('models_by_directory', {}).values():
            all_models.extend(models)
        
        # Filter models that need size fetching
        models_to_fetch = [m for m in all_models if m['status'] == 'missing' and m['size'] is None]
        
        total_models = len(models_to_fetch)
        log_message(f"[SIZE] Fetching sizes for {total_models} models in parallel...")
        
        # Send initial progress
        self.sse_queue.put({
            'type': 'size_fetch_start',
            'data': {
                'total': total_models,
                'completed': 0
            }
        })
        
        completed_count = 0
        
        def fetch_single_size(model):
            try:
                size = self.size_fetcher.get_file_size(model['url'])
                if size:
                    model['size'] = size
                    log_message(f"[SIZE] {model['name']}: {self._format_size(size)}")
                else:
                    log_message(f"[SIZE] Failed to get size for {model['name']}")
                return model, size is not None
            except Exception as e:
                log_message(f"[SIZE] Error fetching size for {model['name']}: {e}")
                return model, False
        
        # Use ThreadPoolExecutor for concurrent size fetching (increased to 10 workers)
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(fetch_single_size, model) for model in models_to_fetch]
            
            for future in as_completed(futures):
                try:
                    model, success = future.result()
                    completed_count += 1
                    
                    # Send real-time update via SSE
                    self.sse_queue.put({
                        'type': 'size_progress',
                        'data': {
                            'model': model['name'],
                            'directory': model['directory'],
                            'size': model['size'],
                            'completed': completed_count,
                            'total': total_models,
                            'percentage': round((completed_count / total_models) * 100, 1) if total_models > 0 else 0
                        }
                    })
                    
                    # Log progress every 10 models
                    if completed_count % 10 == 0 or completed_count == total_models:
                        log_message(f"[SIZE] Progress: {completed_count}/{total_models} ({round((completed_count/total_models)*100, 1)}%)")
                        
                except Exception as e:
                    log_message(f"[SIZE] Future error: {e}")
                    completed_count += 1
        
        # Send completion message
        self.sse_queue.put({
            'type': 'sizes_complete',
            'data': {
                'total': total_models,
                'completed': completed_count
            }
        })
        
        log_message("[SIZE] Size fetching completed")
    
    def _download_models_background(self, selected_models):
        """Download selected models using HFD."""
        log_message(f"[DOWNLOAD] Starting download for {len(selected_models)} models...")
        
        # Get HF mirror setting
        hf_mirror = os.getenv('HF_MIRROR')
        if hf_mirror:
            log_message(f"[DOWNLOAD] Using HF mirror: {hf_mirror}")
        
        # Get authentication if available
        hf_username = os.getenv('HF_USERNAME')
        hf_token = self.hf_token  # Use token from instance
        
        for model_info in selected_models:
            model_name = model_info['name']
            model_url = model_info['url']
            model_dir = model_info['directory']
            
            # Extract repo ID from URL
            repo_id = extract_repo_id_from_url(model_url)
            if not repo_id:
                log_message(f"[DOWNLOAD] Could not extract repo ID from {model_url}")
                continue
            
            # Create output directory
            output_dir = self.models_dir / model_dir
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Add to HFD manager
            success = self.hfd_manager.add_download(
                model_name=model_name,
                repo_id=repo_id,
                output_dir=str(output_dir),
                hf_mirror=hf_mirror,
                hf_username=hf_username,
                hf_token=hf_token
            )
            
            if success:
                log_message(f"[DOWNLOAD] Added {model_name} to download queue")
            else:
                log_message(f"[DOWNLOAD] Failed to add {model_name} to download queue")
    
    def run(self):
        """Run the web server."""
        log_message(f"[SERVER] Starting web server on port {self.port}")
        log_message(f"[SERVER] Access at: http://localhost:{self.port}")
        
        # Log environment configuration
        log_message(f"[CONFIG] HF_MIRROR: {os.getenv('HF_MIRROR', 'Not set')}")
        log_message(f"[CONFIG] http_proxy: {os.getenv('http_proxy', 'Not set')}")
        log_message(f"[CONFIG] https_proxy: {os.getenv('https_proxy', 'Not set')}")
        log_message(f"[CONFIG] SSL verify: {self.size_fetcher.verify_ssl}")
        
        self.app.run(host='0.0.0.0', port=self.port, debug=False)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='ComfyUI Model Downloader with HFD')
    parser.add_argument('yaml_file', nargs='?', default='official_templates_models.yaml',
                       help='YAML file with model information')
    parser.add_argument('models_dir', nargs='?', default='../models',
                       help='Directory to store downloaded models')
    parser.add_argument('port', type=int, nargs='?', default=5000,
                       help='Port to run the web server on')
    
    args = parser.parse_args()
    
    # Setup logging
    log_path = setup_logging()
    log_message(f"[STARTUP] Logging to: {log_path}")
    
    # Create downloader
    downloader = WebDownloader(args.yaml_file, args.models_dir, args.port)
    
    # Load models
    downloader.load_models()
    
    # Run server
    downloader.run()


if __name__ == '__main__':
    main()
