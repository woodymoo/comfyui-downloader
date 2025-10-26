#!/usr/bin/env python3
"""
ComfyUI Model Information Extractor

This script extracts model information from ComfyUI workflow JSON files and outputs
it to a YAML file. It can process either a single JSON file or all JSON files
in a directory.

Usage:
    python extract_model_info.py [folder_path_or_json_file] [output_yaml_file]

Examples:
    python extract_model_info.py                                    # Process current directory
    python extract_model_info.py /path/to/workflows/               # Process specific folder
    python extract_model_info.py workflow.json                     # Process single file
    python extract_model_info.py /path/to/workflows/ models.yaml   # Custom output file
"""

import json
import yaml
import os
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from collections import defaultdict


class ModelInfoExtractor:
    """Extracts model information from ComfyUI workflow JSON files."""
    
    def __init__(self):
        self.model_info = defaultdict(list)
        self.workflow_info = {}
        self.model_relationships = defaultdict(set)
        
    def extract_from_workflow(self, workflow_data: Dict[str, Any], workflow_name: str) -> None:
        """Extract model information from a single workflow JSON."""
        nodes = workflow_data.get('nodes', [])
        
        for node in nodes:
            node_type = node.get('type', '')
            properties = node.get('properties', {})
            models = properties.get('models', [])
            
            if models:
                for model in models:
                    model_entry = {
                        'workflow': workflow_name,
                        'node_type': node_type,
                        'node_id': node.get('id'),
                        'model_name': model.get('name', ''),
                        'download_url': model.get('url', ''),
                        'directory': model.get('directory', ''),
                        'hash': model.get('hash', ''),
                        'hash_type': model.get('hash_type', ''),
                        'file_size': model.get('file_size', ''),
                        'description': model.get('description', '')
                    }
                    
                    # Store by directory for organization
                    directory = model.get('directory', 'unknown')
                    self.model_info[directory].append(model_entry)
                    
                    # Track model relationships within the workflow
                    if len(models) > 1:
                        model_names = [m.get('name', '') for m in models if m.get('name')]
                        for i, name1 in enumerate(model_names):
                            for name2 in model_names[i+1:]:
                                self.model_relationships[name1].add(name2)
                                self.model_relationships[name2].add(name1)
        
        # Store workflow metadata
        self.workflow_info[workflow_name] = {
            'total_nodes': len(nodes),
            'model_nodes': len([n for n in nodes if n.get('properties', {}).get('models')]),
            'workflow_id': workflow_data.get('id', ''),
            'version': workflow_data.get('version', ''),
            'last_node_id': workflow_data.get('last_node_id', '')
        }
    
    def process_file(self, file_path: Path) -> bool:
        """Process a single JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                workflow_data = json.load(f)
            
            workflow_name = file_path.stem
            self.extract_from_workflow(workflow_data, workflow_name)
            print(f"✓ Processed: {file_path.name}")
            return True
            
        except json.JSONDecodeError as e:
            print(f"✗ JSON Error in {file_path.name}: {e}")
            return False
        except Exception as e:
            print(f"✗ Error processing {file_path.name}: {e}")
            return False
    
    def process_directory(self, directory_path: Path) -> int:
        """Process all JSON files in a directory."""
        json_files = list(directory_path.glob('*.json'))
        
        if not json_files:
            print(f"No JSON files found in {directory_path}")
            return 0
        
        print(f"Found {len(json_files)} JSON files in {directory_path}")
        processed_count = 0
        
        for json_file in json_files:
            if self.process_file(json_file):
                processed_count += 1
        
        return processed_count
    
    def generate_yaml_output(self) -> Dict[str, Any]:
        """Generate the final YAML output structure."""
        output = {
            'metadata': {
                'total_workflows': len(self.workflow_info),
                'total_models': sum(len(models) for models in self.model_info.values()),
                'extraction_timestamp': str(Path().cwd()),
                'directories_found': list(self.model_info.keys())
            },
            'workflows': self.workflow_info,
            'models_by_directory': {},
            'model_relationships': {},
            'download_summary': {}
        }
        
        # Organize models by directory
        for directory, models in self.model_info.items():
            output['models_by_directory'][directory] = {
                'count': len(models),
                'models': models
            }
        
        # Generate model relationships
        for model, related_models in self.model_relationships.items():
            output['model_relationships'][model] = list(related_models)
        
        # Generate download summary
        download_urls = set()
        for models in self.model_info.values():
            for model in models:
                if model['download_url']:
                    download_urls.add(model['download_url'])
        
        output['download_summary'] = {
            'unique_download_urls': len(download_urls),
            'urls': list(download_urls)
        }
        
        return output
    
    def save_yaml(self, output_path: Path, data: Dict[str, Any]) -> None:
        """Save data to YAML file."""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
            print(f"✓ YAML output saved to: {output_path}")
        except Exception as e:
            print(f"✗ Error saving YAML: {e}")


def main():
    """Main function to handle command line arguments and execute extraction."""
    parser = argparse.ArgumentParser(
        description='Extract model information from ComfyUI workflow JSON files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python extract_model_info.py                                    # Process current directory
  python extract_model_info.py /path/to/workflows/               # Process specific folder  
  python extract_model_info.py workflow.json                     # Process single file
  python extract_model_info.py /path/to/workflows/ models.yaml   # Custom output file
        """
    )
    
    parser.add_argument(
        'input_path',
        nargs='?',
        default='.',
        help='Path to JSON file or directory containing JSON files (default: current directory)'
    )
    
    parser.add_argument(
        'output_file',
        nargs='?',
        default='extracted_model_info.yaml',
        help='Output YAML file path (default: extracted_model_info.yaml)'
    )
    
    args = parser.parse_args()
    
    # Determine input path
    input_path = Path(args.input_path)
    output_path = Path(args.output_file)
    
    # Validate input path
    if not input_path.exists():
        print(f"✗ Error: Path '{input_path}' does not exist")
        sys.exit(1)
    
    # Initialize extractor
    extractor = ModelInfoExtractor()
    processed_count = 0
    
    print(f"ComfyUI Model Information Extractor")
    print(f"{'='*50}")
    print(f"Input: {input_path}")
    print(f"Output: {output_path}")
    print()
    
    # Process input
    if input_path.is_file():
        if input_path.suffix.lower() != '.json':
            print(f"✗ Error: File '{input_path}' is not a JSON file")
            sys.exit(1)
        if extractor.process_file(input_path):
            processed_count = 1
    elif input_path.is_dir():
        processed_count = extractor.process_directory(input_path)
    else:
        print(f"✗ Error: '{input_path}' is neither a file nor a directory")
        sys.exit(1)
    
    if processed_count == 0:
        print("✗ No files were processed successfully")
        sys.exit(1)
    
    # Generate and save output
    print(f"\nGenerating YAML output...")
    yaml_data = extractor.generate_yaml_output()
    extractor.save_yaml(output_path, yaml_data)
    
    # Print summary
    print(f"\n{'='*50}")
    print(f"EXTRACTION SUMMARY")
    print(f"{'='*50}")
    print(f"Workflows processed: {processed_count}")
    print(f"Total models found: {yaml_data['metadata']['total_models']}")
    print(f"Directories: {', '.join(yaml_data['metadata']['directories_found'])}")
    print(f"Unique download URLs: {yaml_data['download_summary']['unique_download_urls']}")
    print(f"Output saved to: {output_path}")


if __name__ == '__main__':
    main()
