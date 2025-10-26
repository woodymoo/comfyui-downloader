#!/usr/bin/env python3
"""
ComfyUI Model Downloader

This script downloads models from the extracted YAML file with interactive selection,
progress tracking, and organized display using tree structure.

Usage:
    python download_models.py [yaml_file] [models_directory]

Examples:
    python download_models.py                                    # Use default YAML and models dir
    python download_models.py official_templates_models.yaml    # Use specific YAML file
    python download_models.py models.yaml /path/to/models/     # Custom YAML and models directory
"""

import yaml
import os
import sys
import argparse
import requests
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from urllib.parse import urlparse
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import json


class ModelDownloader:
    """Downloads ComfyUI models with interactive selection and progress tracking."""
    
    def __init__(self, yaml_file: str, models_dir: str):
        self.yaml_file = Path(yaml_file)
        self.models_dir = Path(models_dir)
        self.models_data = {}
        self.download_stats = {
            'total': 0,
            'downloaded': 0,
            'skipped': 0,
            'failed': 0,
            'already_exists': 0
        }
        self.download_results = {}
        
    def load_yaml_data(self) -> bool:
        """Load model data from YAML file."""
        try:
            with open(self.yaml_file, 'r', encoding='utf-8') as f:
                self.models_data = yaml.safe_load(f)
            print(f"✓ Loaded model data from {self.yaml_file}")
            return True
        except Exception as e:
            print(f"✗ Error loading YAML file: {e}")
            return False
    
    def create_directory_structure(self):
        """Create the models directory structure."""
        directories = self.models_data.get('metadata', {}).get('directories_found', [])
        
        for directory in directories:
            dir_path = self.models_dir / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"✓ Created directory: {dir_path}")
    
    def display_model_tree(self):
        """Display models in a tree structure."""
        print("\n" + "="*80)
        print("MODEL DIRECTORY TREE")
        print("="*80)
        
        models_by_dir = self.models_data.get('models_by_directory', {})
        
        for directory, data in models_by_dir.items():
            print(f"\n📁 {directory}/ ({data['count']} models)")
            print("   " + "─" * 50)
            
            for i, model in enumerate(data['models'], 1):
                status = self.get_model_status(model)
                status_icon = self.get_status_icon(status)
                
                print(f"   {status_icon} {i:2d}. {model['model_name']}")
                print(f"      📍 Workflow: {model['workflow']}")
                print(f"      🔗 URL: {model['download_url'][:60]}...")
                if model.get('hash'):
                    print(f"      🔐 Hash: {model['hash'][:16]}...")
                print()
    
    def get_model_status(self, model: Dict[str, Any]) -> str:
        """Check if model file already exists."""
        model_path = self.models_dir / model['directory'] / model['model_name']
        if model_path.exists():
            return 'exists'
        return 'missing'
    
    def get_status_icon(self, status: str) -> str:
        """Get icon for model status."""
        icons = {
            'exists': '✅',
            'missing': '❌',
            'downloading': '⬇️',
            'failed': '💥'
        }
        return icons.get(status, '❓')
    
    def show_download_summary(self):
        """Show summary of models to download."""
        models_by_dir = self.models_data.get('models_by_directory', {})
        
        print("\n" + "="*80)
        print("DOWNLOAD SUMMARY")
        print("="*80)
        
        total_models = 0
        existing_models = 0
        missing_models = 0
        
        for directory, data in models_by_dir.items():
            dir_total = data['count']
            dir_existing = 0
            dir_missing = 0
            
            for model in data['models']:
                model_path = self.models_dir / model['directory'] / model['model_name']
                if model_path.exists():
                    dir_existing += 1
                else:
                    dir_missing += 1
            
            total_models += dir_total
            existing_models += dir_existing
            missing_models += dir_missing
            
            print(f"📁 {directory:15} | Total: {dir_total:3d} | ✅ Existing: {dir_existing:3d} | ❌ Missing: {dir_missing:3d}")
        
        print("-" * 80)
        print(f"📊 OVERALL     | Total: {total_models:3d} | ✅ Existing: {existing_models:3d} | ❌ Missing: {missing_models:3d}")
        
        return missing_models
    
    def interactive_model_selection(self) -> List[Dict[str, Any]]:
        """Interactive model selection interface."""
        models_by_dir = self.models_data.get('models_by_directory', {})
        selected_models = []
        
        print("\n" + "="*80)
        print("MODEL SELECTION")
        print("="*80)
        
        # Show available directories
        directories = list(models_by_dir.keys())
        print("\nAvailable model directories:")
        for i, directory in enumerate(directories, 1):
            count = models_by_dir[directory]['count']
            print(f"  {i:2d}. {directory} ({count} models)")
        
        print(f"  {len(directories)+1:2d}. Download ALL missing models")
        print(f"  {len(directories)+2:2d}. Cancel")
        
        while True:
            try:
                choice = input(f"\nSelect option (1-{len(directories)+2}): ").strip()
                
                if choice == str(len(directories)+2):
                    print("❌ Download cancelled")
                    return []
                
                if choice == str(len(directories)+1):
                    # Download all missing models
                    for directory, data in models_by_dir.items():
                        for model in data['models']:
                            model_path = self.models_dir / model['directory'] / model['model_name']
                            if not model_path.exists():
                                selected_models.append(model)
                    print(f"✓ Selected ALL missing models ({len(selected_models)} models)")
                    break
                
                choice_idx = int(choice) - 1
                if 0 <= choice_idx < len(directories):
                    directory = directories[choice_idx]
                    data = models_by_dir[directory]
                    
                    print(f"\nSelected directory: {directory}")
                    print("Models in this directory:")
                    
                    for i, model in enumerate(data['models'], 1):
                        status = self.get_model_status(model)
                        status_icon = self.get_status_icon(status)
                        print(f"  {status_icon} {i:2d}. {model['model_name']}")
                    
                    sub_choice = input("\nDownload all models in this directory? (y/n): ").strip().lower()
                    
                    if sub_choice == 'y':
                        for model in data['models']:
                            model_path = self.models_dir / model['directory'] / model['model_name']
                            if not model_path.exists():
                                selected_models.append(model)
                        print(f"✓ Selected all missing models from {directory} ({len([m for m in data['models'] if not (self.models_dir / m['directory'] / m['model_name']).exists()])} models)")
                        break
                    else:
                        # Individual model selection
                        print("\nSelect individual models (comma-separated numbers, or 'all' for all missing):")
                        model_choice = input("Enter selection: ").strip()
                        
                        if model_choice.lower() == 'all':
                            for model in data['models']:
                                model_path = self.models_dir / model['directory'] / model['model_name']
                                if not model_path.exists():
                                    selected_models.append(model)
                        else:
                            try:
                                indices = [int(x.strip()) - 1 for x in model_choice.split(',')]
                                for idx in indices:
                                    if 0 <= idx < len(data['models']):
                                        model = data['models'][idx]
                                        model_path = self.models_dir / model['directory'] / model['model_name']
                                        if not model_path.exists():
                                            selected_models.append(model)
                            except ValueError:
                                print("❌ Invalid selection")
                                continue
                        break
                else:
                    print("❌ Invalid choice")
                    
            except (ValueError, KeyboardInterrupt):
                print("\n❌ Download cancelled")
                return []
        
        return selected_models
    
    def download_file(self, model: Dict[str, Any], progress_callback=None) -> bool:
        """Download a single model file."""
        model_path = self.models_dir / model['directory'] / model['model_name']
        url = model['download_url']
        
        try:
            # Create directory if it doesn't exist
            model_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Download with progress
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(model_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress_callback and total_size > 0:
                            progress = (downloaded / total_size) * 100
                            progress_callback(model['model_name'], progress, downloaded, total_size)
            
            # Verify file size
            if total_size > 0 and model_path.stat().st_size != total_size:
                model_path.unlink()  # Remove incomplete file
                return False
            
            return True
            
        except Exception as e:
            print(f"✗ Error downloading {model['model_name']}: {e}")
            if model_path.exists():
                model_path.unlink()  # Remove incomplete file
            return False
    
    def progress_callback(self, filename: str, progress: float, downloaded: int, total: int):
        """Progress callback for downloads."""
        bar_length = 40
        filled_length = int(bar_length * progress / 100)
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        
        size_mb = downloaded / (1024 * 1024)
        total_mb = total / (1024 * 1024) if total > 0 else 0
        
        print(f"\r⬇️  {filename[:30]:30} |{bar}| {progress:5.1f}% ({size_mb:6.1f}MB/{total_mb:6.1f}MB)", end='', flush=True)
    
    def download_models(self, selected_models: List[Dict[str, Any]], max_workers: int = 3):
        """Download selected models with progress tracking."""
        if not selected_models:
            print("❌ No models selected for download")
            return
        
        print(f"\n🚀 Starting download of {len(selected_models)} models...")
        print("="*80)
        
        self.download_stats['total'] = len(selected_models)
        
        # Download models with threading
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_model = {
                executor.submit(self.download_file, model, self.progress_callback): model 
                for model in selected_models
            }
            
            for future in as_completed(future_to_model):
                model = future_to_model[future]
                try:
                    success = future.result()
                    if success:
                        self.download_stats['downloaded'] += 1
                        self.download_results[model['model_name']] = 'success'
                        print(f"\n✅ Downloaded: {model['model_name']}")
                    else:
                        self.download_stats['failed'] += 1
                        self.download_results[model['model_name']] = 'failed'
                        print(f"\n💥 Failed: {model['model_name']}")
                except Exception as e:
                    self.download_stats['failed'] += 1
                    self.download_results[model['model_name']] = 'error'
                    print(f"\n💥 Error: {model['model_name']} - {e}")
        
        self.show_download_results()
    
    def show_download_results(self):
        """Show final download results."""
        print("\n" + "="*80)
        print("DOWNLOAD RESULTS")
        print("="*80)
        
        print(f"📊 Total models: {self.download_stats['total']}")
        print(f"✅ Downloaded: {self.download_stats['downloaded']}")
        print(f"💥 Failed: {self.download_stats['failed']}")
        print(f"⏭️  Skipped: {self.download_stats['skipped']}")
        
        if self.download_stats['failed'] > 0:
            print("\n❌ Failed downloads:")
            for model_name, status in self.download_results.items():
                if status in ['failed', 'error']:
                    print(f"   • {model_name}")
        
        success_rate = (self.download_stats['downloaded'] / self.download_stats['total']) * 100 if self.download_stats['total'] > 0 else 0
        print(f"\n📈 Success rate: {success_rate:.1f}%")
    
    def run(self):
        """Main execution function."""
        print("ComfyUI Model Downloader")
        print("="*50)
        
        # Load YAML data
        if not self.load_yaml_data():
            return False
        
        # Create directory structure
        self.create_directory_structure()
        
        # Show model tree
        self.display_model_tree()
        
        # Show download summary
        missing_count = self.show_download_summary()
        
        if missing_count == 0:
            print("🎉 All models are already downloaded!")
            return True
        
        # Interactive selection
        selected_models = self.interactive_model_selection()
        
        if not selected_models:
            return False
        
        # Download models
        self.download_models(selected_models)
        
        return True


def main():
    """Main function to handle command line arguments and execute download."""
    parser = argparse.ArgumentParser(
        description='Download ComfyUI models with interactive selection',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python download_models.py                                    # Use default YAML and models dir
  python download_models.py official_templates_models.yaml    # Use specific YAML file
  python download_models.py models.yaml /path/to/models/     # Custom YAML and models directory
        """
    )
    
    parser.add_argument(
        'yaml_file',
        nargs='?',
        default='official_templates_models.yaml',
        help='YAML file with model information (default: official_templates_models.yaml)'
    )
    
    parser.add_argument(
        'models_directory',
        nargs='?',
        default='../models',
        help='Directory to download models to (default: ../models)'
    )
    
    parser.add_argument(
        '--workers',
        type=int,
        default=3,
        help='Number of concurrent downloads (default: 3)'
    )
    
    args = parser.parse_args()
    
    # Initialize downloader
    downloader = ModelDownloader(args.yaml_file, args.models_directory)
    
    try:
        success = downloader.run()
        if success:
            print("\n🎉 Model download process completed!")
        else:
            print("\n❌ Model download process failed or cancelled")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n❌ Download interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
