#!/usr/bin/env python3
"""
HFD Wrapper for ComfyUI Model Downloader
Provides progress tracking and concurrent download management for hfd tool
"""

import os
import re
import subprocess
import threading
import time
import json
from pathlib import Path
from urllib.parse import urlparse
from typing import Dict, List, Optional, Tuple, Callable


class HFDProgressTracker:
    """Tracks download progress for hfd tool with aria2c"""
    
    def __init__(self, model_name: str, output_dir: str, progress_callback: Optional[Callable] = None):
        self.model_name = model_name
        self.output_dir = Path(output_dir)
        self.progress_callback = progress_callback
        self.is_running = False
        self.progress = 0.0
        self.downloaded_bytes = 0
        self.total_bytes = 0
        self.speed = 0.0
        self.status = "pending"
        self.error_message = None
        self.process = None
        self.thread = None
        
    def start_download(self, repo_id: str, hf_mirror: Optional[str] = None, 
                      hf_username: Optional[str] = None, hf_token: Optional[str] = None,
                      threads: int = 4, concurrent: int = 5) -> bool:
        """Start download using hfd tool"""
        try:
            self.is_running = True
            self.status = "downloading"
            
            # Prepare environment
            env = os.environ.copy()
            if hf_mirror:
                env['HF_ENDPOINT'] = hf_mirror
            
            # Build hfd command
            cmd = [
                './hfd.sh',
                repo_id,
                '--local-dir', str(self.output_dir),
                '--tool', 'aria2c',
                '-x', str(threads),
                '-j', str(concurrent)
            ]
            
            # Add authentication if provided
            if hf_username and hf_token:
                cmd.extend(['--hf_username', hf_username])
                cmd.extend(['--hf_token', hf_token])
            
            # Start process
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env,
                cwd=os.path.dirname(os.path.abspath(__file__))
            )
            
            # Start progress tracking thread
            self.thread = threading.Thread(target=self._track_progress)
            self.thread.daemon = True
            self.thread.start()
            
            return True
            
        except Exception as e:
            self.error_message = str(e)
            self.status = "error"
            self.is_running = False
            return False
    
    def _track_progress(self):
        """Track download progress by monitoring aria2c output"""
        try:
            while self.is_running and self.process and self.process.poll() is None:
                # Read output line by line
                line = self.process.stdout.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                
                # Parse aria2c progress output
                self._parse_aria2c_output(line)
                
                # Call progress callback if provided
                if self.progress_callback:
                    self.progress_callback(self)
                    
        except Exception as e:
            self.error_message = str(e)
            self.status = "error"
        finally:
            self.is_running = False
            
            # Wait for process to complete
            if self.process:
                return_code = self.process.wait()
                if return_code == 0:
                    self.status = "completed"
                    self.progress = 100.0
                else:
                    self.status = "error"
                    if not self.error_message:
                        self.error_message = f"Process exited with code {return_code}"
    
    def _parse_aria2c_output(self, line: str):
        """Parse aria2c output to extract progress information"""
        try:
            # Debug: Log lines that might contain progress info
            if any(keyword in line.lower() for keyword in ['mib', 'kib', 'gib', 'b', 'dl:', 'cn:']):
                print(f"[DEBUG] Parsing aria2c line: {line.strip()}")
            
            # Look for aria2c progress patterns
            # Examples: 
            # [#ad9773 790MiB/797MiB(99%) CN:2 DL:15MiB]
            # [#ad9773 0B/0B CN:1 DL:0B]
            # [#ad9773 160KiB/797MiB(0%) CN:2 DL:580KiB ETA:23m27s]
            
            # Multiple regex patterns to handle different aria2c output formats
            progress_patterns = [
                # Pattern 1: Standard format with percentage
                r'\[#[a-f0-9]+\s+([0-9.]+)([KMGT]?i?B)/([0-9.]+)([KMGT]?i?B)\((\d+)%\)',
                # Pattern 2: Format with additional fields
                r'\[#[a-f0-9]+\s+([0-9.]+)([KMGT]?i?B)/([0-9.]+)([KMGT]?i?B)\((\d+)%\)\s+CN:\d+',
                # Pattern 3: Handle cases where percentage might be missing
                r'\[#[a-f0-9]+\s+([0-9.]+)([KMGT]?i?B)/([0-9.]+)([KMGT]?i?B)\((\d+)%\)'
            ]
            
            for pattern in progress_patterns:
                progress_match = re.search(pattern, line)
                if progress_match:
                    downloaded_str = progress_match.group(1)
                    downloaded_unit = progress_match.group(2)
                    total_str = progress_match.group(3)
                    total_unit = progress_match.group(4)
                    percentage = int(progress_match.group(5))
                    
                    # Convert to bytes
                    self.downloaded_bytes = self._parse_size(downloaded_str + downloaded_unit)
                    self.total_bytes = self._parse_size(total_str + total_unit)
                    self.progress = float(percentage)
                    
                    print(f"[DEBUG] Progress parsed: {downloaded_str}{downloaded_unit}/{total_str}{total_unit} ({percentage}%)")
                    break
            
            # Extract speed information - multiple patterns
            speed_patterns = [
                r'DL:(\d+\.?\d*)([KMGT]?i?B)',
                r'(\d+\.?\d*)([KMGT]?i?B/s)',
                r'(\d+\.?\d*)([KMGT]?i?B)\s*ETA:'
            ]
            
            for pattern in speed_patterns:
                speed_match = re.search(pattern, line)
                if speed_match:
                    speed_value = float(speed_match.group(1))
                    speed_unit = speed_match.group(2)
                    # Handle both DL: format and speed format
                    if 'DL:' in line:
                        self.speed = self._parse_size(f"{speed_value}{speed_unit}")
                    else:
                        self.speed = self._parse_size(f"{speed_value}{speed_unit}/s")
                    print(f"[DEBUG] Speed parsed: {speed_value}{speed_unit}")
                    break
            
            # Check for errors
            if "error" in line.lower() or "failed" in line.lower():
                self.error_message = line.strip()
                self.status = "error"
                print(f"[DEBUG] Error detected: {line.strip()}")
                
        except Exception as e:
            # Ignore parsing errors, continue tracking
            print(f"[DEBUG] Parsing error: {e}")
            pass
    
    def _parse_size(self, size_str: str) -> int:
        """Parse size string like '1.2MiB' to bytes"""
        try:
            size_str = size_str.upper()
            if 'KIB' in size_str:
                return int(float(size_str.replace('KIB', '')) * 1024)
            elif 'MIB' in size_str:
                return int(float(size_str.replace('MIB', '')) * 1024 * 1024)
            elif 'GIB' in size_str:
                return int(float(size_str.replace('GIB', '')) * 1024 * 1024 * 1024)
            elif 'TIB' in size_str:
                return int(float(size_str.replace('TIB', '')) * 1024 * 1024 * 1024 * 1024)
            elif 'KB' in size_str:
                return int(float(size_str.replace('KB', '')) * 1000)
            elif 'MB' in size_str:
                return int(float(size_str.replace('MB', '')) * 1000 * 1000)
            elif 'GB' in size_str:
                return int(float(size_str.replace('GB', '')) * 1000 * 1000 * 1000)
            elif 'TB' in size_str:
                return int(float(size_str.replace('TB', '')) * 1000 * 1000 * 1000 * 1000)
            else:
                return int(float(size_str))
        except:
            return 0
    
    def stop_download(self):
        """Stop the download process"""
        self.is_running = False
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.status = "stopped"
    
    def get_progress_info(self) -> Dict:
        """Get current progress information"""
        return {
            'model_name': self.model_name,
            'status': self.status,
            'progress': self.progress,
            'downloaded_bytes': self.downloaded_bytes,
            'total_bytes': self.total_bytes,
            'speed': self.speed,
            'error_message': self.error_message
        }


class HFDManager:
    """Manages multiple concurrent hfd downloads"""
    
    def __init__(self, max_concurrent: int = 3):
        self.max_concurrent = max_concurrent
        self.active_downloads: Dict[str, HFDProgressTracker] = {}
        self.download_queue: List[Dict] = []
        self.completed_downloads: List[str] = []
        self.failed_downloads: List[str] = []
        self.progress_callback: Optional[Callable] = None
        
    def set_progress_callback(self, callback: Callable):
        """Set callback for progress updates"""
        self.progress_callback = callback
        
    def add_download(self, model_name: str, repo_id: str, output_dir: str, 
                    hf_mirror: Optional[str] = None, hf_username: Optional[str] = None, 
                    hf_token: Optional[str] = None) -> bool:
        """Add a download to the queue"""
        if model_name in self.active_downloads:
            return False  # Already downloading
            
        download_info = {
            'model_name': model_name,
            'repo_id': repo_id,
            'output_dir': output_dir,
            'hf_mirror': hf_mirror,
            'hf_username': hf_username,
            'hf_token': hf_token
        }
        
        self.download_queue.append(download_info)
        self._process_queue()
        return True
    
    def _process_queue(self):
        """Process download queue"""
        while (len(self.active_downloads) < self.max_concurrent and 
               len(self.download_queue) > 0):
            
            download_info = self.download_queue.pop(0)
            model_name = download_info['model_name']
            
            # Create progress tracker
            tracker = HFDProgressTracker(
                model_name=model_name,
                output_dir=download_info['output_dir'],
                progress_callback=self._on_progress_update
            )
            
            # Start download
            success = tracker.start_download(
                repo_id=download_info['repo_id'],
                hf_mirror=download_info['hf_mirror'],
                hf_username=download_info['hf_username'],
                hf_token=download_info['hf_token']
            )
            
            if success:
                self.active_downloads[model_name] = tracker
            else:
                self.failed_downloads.append(model_name)
    
    def _on_progress_update(self, tracker: HFDProgressTracker):
        """Handle progress updates from trackers"""
        if tracker.status == "completed":
            self.completed_downloads.append(tracker.model_name)
            if tracker.model_name in self.active_downloads:
                del self.active_downloads[tracker.model_name]
            self._process_queue()  # Start next download
            
        elif tracker.status == "error":
            self.failed_downloads.append(tracker.model_name)
            if tracker.model_name in self.active_downloads:
                del self.active_downloads[tracker.model_name]
            self._process_queue()  # Start next download
        
        # Call external progress callback
        if self.progress_callback:
            self.progress_callback(tracker)
    
    def get_all_progress(self) -> Dict:
        """Get progress information for all downloads"""
        active_progress = {}
        for model_name, tracker in self.active_downloads.items():
            active_progress[model_name] = tracker.get_progress_info()
        
        return {
            'active_downloads': active_progress,
            'completed_downloads': self.completed_downloads.copy(),
            'failed_downloads': self.failed_downloads.copy(),
            'queue_size': len(self.download_queue),
            'active_count': len(self.active_downloads)
        }
    
    def stop_download(self, model_name: str) -> bool:
        """Stop a specific download"""
        if model_name in self.active_downloads:
            tracker = self.active_downloads[model_name]
            tracker.stop_download()
            del self.active_downloads[model_name]
            return True
        return False
    
    def stop_all_downloads(self):
        """Stop all active downloads"""
        for tracker in self.active_downloads.values():
            tracker.stop_download()
        self.active_downloads.clear()
        self.download_queue.clear()


def extract_repo_id_from_url(url: str) -> Optional[str]:
    """Extract Hugging Face repo ID from URL"""
    try:
        # Handle different URL formats
        if 'huggingface.co' in url:
            # Extract from huggingface.co URLs
            match = re.search(r'huggingface\.co/([^/]+/[^/]+)', url)
            if match:
                return match.group(1)
        elif 'hf-mirror.com' in url:
            # Extract from hf-mirror.com URLs
            match = re.search(r'hf-mirror\.com/([^/]+/[^/]+)', url)
            if match:
                return match.group(1)
        
        # Try to parse as general URL
        parsed = urlparse(url)
        path_parts = parsed.path.strip('/').split('/')
        if len(path_parts) >= 2:
            return f"{path_parts[0]}/{path_parts[1]}"
            
    except Exception as e:
        print(f"Error extracting repo ID from {url}: {e}")
    
    return None


def test_hfd_integration():
    """Test hfd integration with a simple download"""
    print("Testing hfd integration...")
    
    # Test repo ID extraction
    test_urls = [
        "https://huggingface.co/runwayml/stable-diffusion-v1-5/resolve/main/v1-5-pruned-emaonly.ckpt",
        "https://hf-mirror.com/stabilityai/stable-diffusion-2-1/resolve/main/v2-1_768_ema.ckpt"
    ]
    
    for url in test_urls:
        repo_id = extract_repo_id_from_url(url)
        print(f"URL: {url}")
        print(f"Repo ID: {repo_id}")
        print()


if __name__ == "__main__":
    test_hfd_integration()
