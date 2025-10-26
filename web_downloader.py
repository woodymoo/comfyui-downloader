#!/usr/bin/env python3
"""
ComfyUI Model Downloader - Web Interface

A simple, stable web-based model downloader for ComfyUI with real-time progress updates.
Uses Flask with Server-Sent Events for minimal dependencies and clean architecture.

Usage:
    python web_downloader.py [yaml_file] [models_directory] [port]

Examples:
    python web_downloader.py                                    # Use defaults
    python web_downloader.py models.yaml                       # Use specific YAML
    python web_downloader.py models.yaml /path/to/models/      # Custom paths
    python web_downloader.py models.yaml /path/to/models/ 8080 # Custom port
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


def setup_logging():
    """Setup simple file logging."""
    log_file = f"web_downloader_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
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
    log_file = log_dir / "web_downloader.log"
    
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
        
        log_message("[PROXY] No proxy configured")
        return None
    
    def _setup_ssl(self):
        """Setup SSL certificate verification."""
        ssl_cert = os.getenv('REQUESTS_CA_BUNDLE') or os.getenv('SSL_CERT_FILE')
        return ssl_cert if ssl_cert else True
    
    def _transform_url(self, url):
        """Transform URLs to use Chinese mirrors when enabled."""
        # Check if HF_MIRROR environment variable is set
        hf_mirror = os.getenv('HF_MIRROR')
        
        if hf_mirror and 'huggingface.co' in url:
            # Extract the domain from the mirror URL (e.g., "https://hf-mirror.com" -> "hf-mirror.com")
            mirror_domain = urlparse(hf_mirror).netloc
            return url.replace('huggingface.co', mirror_domain)
        return url
    
    def get_file_size(self, url: str, timeout: int = 10) -> Optional[int]:
        """Get file size from URL using HEAD request with proxy support."""
        try:
            # Transform URL to use mirror
            transformed_url = self._transform_url(url)
            
            log_message(f"[SIZE FETCH] Attempting to fetch size for: {url}")
            if transformed_url != url:
                log_message(f"[SIZE FETCH] Transformed URL: {transformed_url}")
            
            log_message(f"[SIZE FETCH] Using proxies: {self.proxies}")
            log_message(f"[SIZE FETCH] SSL verify: {self.verify_ssl}")
            
            response = requests.head(
                transformed_url, 
                timeout=timeout, 
                allow_redirects=True,
                proxies=self.proxies,
                verify=self.verify_ssl
            )
            
            log_message(f"[SIZE FETCH] Response status: {response.status_code}")
            log_message(f"[SIZE FETCH] Response headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                content_length = response.headers.get('content-length')
                if content_length:
                    size_bytes = int(content_length)
                    log_message(f"[SIZE FETCH] Success! Size: {size_bytes} bytes ({self.format_size(size_bytes)})")
                    return size_bytes
                else:
                    log_message(f"[SIZE FETCH] No content-length header found")
            else:
                log_message(f"[SIZE FETCH] HTTP error: {response.status_code}")
                
        except requests.exceptions.ConnectTimeout as e:
            log_message(f"[SIZE FETCH] Connection timeout for {url}: {e}")
        except requests.exceptions.ProxyError as e:
            log_message(f"[SIZE FETCH] Proxy error for {url}: {e}")
        except requests.exceptions.SSLError as e:
            log_message(f"[SIZE FETCH] SSL error for {url}: {e}")
        except requests.exceptions.ConnectionError as e:
            log_message(f"[SIZE FETCH] Connection error for {url}: {e}")
        except Exception as e:
            log_message(f"[SIZE FETCH] Unexpected error for {url}: {type(e).__name__}: {e}")
        
        return None
    
    @staticmethod
    def format_size(size_bytes: int) -> str:
        """Format file size in human readable format."""
        if size_bytes == 0:
            return "0 B"
        
        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = 0
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        
        return f"{size_bytes:.1f} {size_names[i]}"


class WebModelDownloader:
    """Web-based ComfyUI model downloader with Flask and SSE."""
    
    def __init__(self, yaml_file: str, models_dir: str, port: int = 5000):
        self.yaml_file = Path(yaml_file)
        self.models_dir = Path(models_dir)
        self.port = port
        self.models_data = {}
        self.model_sizes = {}
        self.download_stats = {
            'total': 0,
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'already_exists': 0
        }
        self.download_progress = {}
        self.download_thread = None
        self.stop_download_flag = False
        self.sse_queue = queue.Queue()
        
        # Initialize model size fetcher with proxy support
        self.size_fetcher = ModelSizeFetcher()
        
        # Initialize Flask app
        self.app = Flask(__name__, 
                        template_folder='templates',
                        static_folder='static')
        self.app.config['SECRET_KEY'] = 'comfyui-model-downloader-secret'
        
        # Load data
        self.load_yaml_data()
        
        # Setup routes
        self.setup_routes()
    
    def load_yaml_data(self) -> bool:
        """Load model data from YAML file."""
        try:
            with open(self.yaml_file, 'r', encoding='utf-8') as f:
                self.models_data = yaml.safe_load(f)
            return True
        except Exception as e:
            print(f"Error loading YAML file: {e}")
            return False
    
    def setup_routes(self):
        """Setup Flask routes."""
        
        @self.app.route('/')
        def index():
            return render_template('downloader.html')
        
        @self.app.route('/api/models')
        def get_models():
            """Get all models organized by directory."""
            if not self.models_data:
                return jsonify({'error': 'No model data loaded'}), 400
            
            models_by_dir = self.models_data.get('models_by_directory', {})
            result = {}
            
            for directory, data in models_by_dir.items():
                result[directory] = {
                    'count': data['count'],
                    'models': []
                }
                
                for model in data['models']:
                    model_path = self.models_dir / model['directory'] / model['model_name']
                    status = "downloaded" if model_path.exists() else "missing"
                    
                    # Debug logging for status check
                    log_message(f"[STATUS CHECK] Model: {model['model_name']}")
                    log_message(f"[STATUS CHECK] Expected path: {model_path}")
                    log_message(f"[STATUS CHECK] Path exists: {model_path.exists()}")
                    log_message(f"[STATUS CHECK] Status: {status}")
                    
                    # Get size if available
                    size = self.model_sizes.get(model['model_name'], "Unknown")
                    
                    model_info = {
                        'name': model['model_name'],
                        'workflow': model['workflow'],
                        'node_type': model['node_type'],
                        'download_url': model['download_url'],
                        'directory': model['directory'],
                        'status': status,
                        'size': size,
                        'hash': model.get('hash', ''),
                        'hash_type': model.get('hash_type', '')
                    }
                    
                    result[directory]['models'].append(model_info)
            
            return jsonify(result)
        
        @self.app.route('/api/fetch-sizes', methods=['POST'])
        def fetch_sizes():
            """Fetch model sizes in background."""
            def fetch_sizes_background():
                log_message("[SIZE FETCH] Starting background size fetching...")
                models_by_dir = self.models_data.get('models_by_directory', {})
                total_models = sum(len(data['models']) for data in models_by_dir.values())
                current = 0
                
                log_message(f"[SIZE FETCH] Total models to process: {total_models}")
                
                for directory, data in models_by_dir.items():
                    log_message(f"[SIZE FETCH] Processing directory: {directory} ({data['count']} models)")
                    for model in data['models']:
                        model_name = model['model_name']
                        log_message(f"[SIZE FETCH] Processing model: {model_name}")
                        
                        if model_name not in self.model_sizes:
                            log_message(f"[SIZE FETCH] Fetching size for: {model_name}")
                            size = self.size_fetcher.get_file_size(model['download_url'])
                            if size:
                                formatted_size = self.size_fetcher.format_size(size)
                                self.model_sizes[model_name] = formatted_size
                                log_message(f"[SIZE FETCH] Successfully got size for {model_name}: {formatted_size}")
                            else:
                                self.model_sizes[model_name] = "Unknown"
                                log_message(f"[SIZE FETCH] Failed to get size for {model_name}")
                        else:
                            log_message(f"[SIZE FETCH] Size already cached for {model_name}: {self.model_sizes[model_name]}")
                        
                        current += 1
                        progress = (current / total_models) * 100
                        
                        log_message(f"[SIZE FETCH] Progress: {current}/{total_models} ({progress:.1f}%)")
                        
                        # Send SSE update
                        self.sse_queue.put({
                            'type': 'size_progress',
                            'data': {
                                'current': current,
                                'total': total_models,
                                'progress': progress,
                                'model': model_name
                            }
                        })
                
                log_message("[SIZE FETCH] Size fetching completed!")
                # Send completion
                self.sse_queue.put({
                    'type': 'sizes_complete',
                    'data': {'message': 'Size fetching completed'}
                })
            
            # Start background thread
            threading.Thread(target=fetch_sizes_background, daemon=True).start()
            return jsonify({'message': 'Size fetching started'})
        
        @self.app.route('/api/download', methods=['POST'])
        def start_download():
            """Start downloading selected models."""
            data = request.get_json()
            selected_models = data.get('models', [])
            
            if not selected_models:
                return jsonify({'error': 'No models selected'}), 400
            
            # Start download in background thread
            self.stop_download_flag = False
            self.download_thread = threading.Thread(
                target=self.download_models_background,
                args=(selected_models,),
                daemon=True
            )
            self.download_thread.start()
            
            return jsonify({'message': 'Download started'})
        
        @self.app.route('/api/download/stop', methods=['POST'])
        def stop_download():
            """Stop current download."""
            self.stop_download_flag = True
            return jsonify({'message': 'Download stop requested'})
        
        @self.app.route('/api/status')
        def get_status():
            """Get download status."""
            return jsonify({
                'stats': self.download_stats,
                'progress': self.download_progress
            })
        
        @self.app.route('/api/progress')
        def progress_stream():
            """Server-Sent Events endpoint for real-time progress updates."""
            def event_stream():
                while True:
                    try:
                        # Get message from queue with timeout
                        message = self.sse_queue.get(timeout=1)
                        yield f"data: {json.dumps(message)}\n\n"
                    except queue.Empty:
                        # Send keepalive
                        yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"
            
            return Response(event_stream(), mimetype='text/event-stream')
    
    def download_models_background(self, selected_models: List[Dict[str, Any]]):
        """Download models in background thread."""
        self.download_stats = {
            'total': len(selected_models),
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'already_exists': 0
        }
        
        for i, model in enumerate(selected_models):
            if self.stop_download_flag:
                break
            
            model_name = model['name']
            model_path = self.models_dir / model['directory'] / model['name']
            
            # Create directory if it doesn't exist
            model_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Check if already exists
            if model_path.exists():
                self.download_stats['skipped'] += 1
                self.sse_queue.put({
                    'type': 'download_progress',
                    'data': {
                        'model': model_name,
                        'status': 'skipped',
                        'progress': (i + 1) / len(selected_models) * 100
                    }
                })
                continue
            
            # Download model
            try:
                self.sse_queue.put({
                    'type': 'download_start',
                    'data': {'model': model_name}
                })
                
                # Transform URL to use mirror
                transformed_url = self.size_fetcher._transform_url(model['download_url'])
                
                log_message(f"[DOWNLOAD] Starting download for: {model_name}")
                log_message(f"[DOWNLOAD] Original URL: {model['download_url']}")
                log_message(f"[DOWNLOAD] Transformed URL: {transformed_url}")
                log_message(f"[DOWNLOAD] Using proxies: {self.size_fetcher.proxies}")
                log_message(f"[DOWNLOAD] SSL verify: {self.size_fetcher.verify_ssl}")
                
                response = requests.get(
                    transformed_url, 
                    stream=True, 
                    timeout=30,
                    proxies=self.size_fetcher.proxies,
                    verify=self.size_fetcher.verify_ssl
                )
                
                log_message(f"[DOWNLOAD] Response status: {response.status_code}")
                log_message(f"[DOWNLOAD] Content-Length: {response.headers.get('content-length', 'Unknown')}")
                
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(model_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            
                            # Send progress update
                            if total_size > 0:
                                progress = (downloaded / total_size) * 100
                                self.sse_queue.put({
                                    'type': 'download_progress',
                                    'data': {
                                        'model': model_name,
                                        'status': 'downloading',
                                        'progress': progress,
                                        'downloaded': downloaded,
                                        'total': total_size
                                    }
                                })
                
                self.download_stats['downloaded'] += 1
                self.sse_queue.put({
                    'type': 'download_complete',
                    'data': {
                        'model': model_name,
                        'status': 'completed'
                    }
                })
                
            except requests.exceptions.ConnectTimeout as e:
                log_message(f"[DOWNLOAD] Connection timeout for {model_name}: {e}")
                self.download_stats['failed'] += 1
                self.sse_queue.put({
                    'type': 'download_error',
                    'data': {
                        'model': model_name,
                        'error': f"Connection timeout: {e}"
                    }
                })
            except requests.exceptions.ProxyError as e:
                log_message(f"[DOWNLOAD] Proxy error for {model_name}: {e}")
                self.download_stats['failed'] += 1
                self.sse_queue.put({
                    'type': 'download_error',
                    'data': {
                        'model': model_name,
                        'error': f"Proxy error: {e}"
                    }
                })
            except requests.exceptions.SSLError as e:
                log_message(f"[DOWNLOAD] SSL error for {model_name}: {e}")
                self.download_stats['failed'] += 1
                self.sse_queue.put({
                    'type': 'download_error',
                    'data': {
                        'model': model_name,
                        'error': f"SSL error: {e}"
                    }
                })
            except requests.exceptions.ConnectionError as e:
                log_message(f"[DOWNLOAD] Connection error for {model_name}: {e}")
                self.download_stats['failed'] += 1
                self.sse_queue.put({
                    'type': 'download_error',
                    'data': {
                        'model': model_name,
                        'error': f"Connection error: {e}"
                    }
                })
            except Exception as e:
                log_message(f"[DOWNLOAD] Unexpected error for {model_name}: {type(e).__name__}: {e}")
                self.download_stats['failed'] += 1
                self.sse_queue.put({
                    'type': 'download_error',
                    'data': {
                        'model': model_name,
                        'error': f"{type(e).__name__}: {e}"
                    }
                })
        
        # Send final status
        self.sse_queue.put({
            'type': 'download_finished',
            'data': {'stats': self.download_stats}
        })
    
    def run(self):
        """Start the web server."""
        log_message(f"Starting ComfyUI Model Downloader Web Interface")
        log_message(f"YAML file: {self.yaml_file}")
        log_message(f"Models directory: {self.models_dir}")
        log_message(f"Web interface: http://localhost:{self.port}")
        log_message(f"Press Ctrl+C to stop")
        log_message("")
        
        # Print environment configuration
        log_message("=== Environment Configuration ===")
        log_message(f"http_proxy: {os.getenv('http_proxy', 'Not set')}")
        log_message(f"https_proxy: {os.getenv('https_proxy', 'Not set')}")
        log_message(f"no_proxy: {os.getenv('no_proxy', 'Not set')}")
        log_message(f"HF_MIRROR: {os.getenv('HF_MIRROR', 'Not set')}")
        log_message(f"REQUESTS_CA_BUNDLE: {os.getenv('REQUESTS_CA_BUNDLE', 'Not set')}")
        log_message(f"SSL_CERT_FILE: {os.getenv('SSL_CERT_FILE', 'Not set')}")
        log_message("")
        
        # Print ModelSizeFetcher configuration
        log_message("=== ModelSizeFetcher Configuration ===")
        log_message(f"Proxies: {self.size_fetcher.proxies}")
        log_message(f"SSL Verify: {self.size_fetcher.verify_ssl}")
        log_message("")
        
        try:
            self.app.run(host='0.0.0.0', port=self.port, debug=False)
        except KeyboardInterrupt:
            log_message("Shutting down...")


def main():
    """Main function to handle command line arguments and start web server."""
    parser = argparse.ArgumentParser(description='ComfyUI Model Downloader Web Interface')
    parser.add_argument('yaml_file', nargs='?', default='official_templates_models.yaml',
                       help='YAML file with model information')
    parser.add_argument('models_directory', nargs='?', default='../models',
                       help='Directory to download models to')
    parser.add_argument('port', nargs='?', type=int, default=5000,
                       help='Port to run web server on')
    
    args = parser.parse_args()
    
    # Check if YAML file exists
    if not Path(args.yaml_file).exists():
        print(f"Error: YAML file '{args.yaml_file}' not found")
        print("Please run extract_model_info.py first to generate the YAML file")
        sys.exit(1)
    
    # Create models directory if it doesn't exist
    Path(args.models_directory).mkdir(parents=True, exist_ok=True)
    
    # Start web server
    downloader = WebModelDownloader(args.yaml_file, args.models_directory, args.port)
    downloader.run()


if __name__ == '__main__':
    main()
