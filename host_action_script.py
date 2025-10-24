#!/usr/bin/env python3
"""
Service Manager API client with enhanced logging
Usage: python host_action_script.py <host_ip> <service_name> <action>
"""

import sys
import json
import logging
import requests
from datetime import datetime

# Configure logging with more detailed format
LOG_FILE = 'service_actions.log'
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Service Manager API configuration
SERVICE_MANAGER_API = "http://10.30.48.171:5002/api/service/manage"

# Service name mapping
SERVICE_NAME_MAP = {
    "Admin5": "admin5",
    "Apihandler": "apihandler",
    "ACD Engine": "acdengine",
    "WSICP": "wsicp",
    "3PCC": "3pcc"
}

def normalize_service_name(service_name):
    """Convert user-friendly service name to API format"""
    return SERVICE_NAME_MAP.get(service_name, service_name.replace(" ", "").lower())

def main():
    if len(sys.argv) != 4:
        print("Usage: python host_action_script.py <host_ip> <service_name> <action>")
        sys.exit(1)
    
    host_ip = sys.argv[1]
    service_name = sys.argv[2]
    action = sys.argv[3]
    
    # Normalize the service name for API call
    api_service_name = normalize_service_name(service_name)
    
    # Build the API URL
    api_url = f"{SERVICE_MANAGER_API}/{host_ip}/{api_service_name}/{action}/text"
    
    # Log detailed API request
    logging.info(f"API REQUEST: {action.upper()} {service_name} on {host_ip}")
    logging.info(f"API URL: {api_url}")
    logging.info(f"Parameters: host_ip={host_ip}, service={service_name} ({api_service_name}), action={action}")
    
    try:
        # Make the request with added logging
        logging.info(f"Sending GET request to: {api_url}")
        start_time = datetime.now()
        
        # Make the API call
        response = requests.get(
            api_url, 
            timeout=60,
            headers={'User-Agent': 'Service-Dashboard/1.0'}
        )
        
        # Calculate request duration
        duration = (datetime.now() - start_time).total_seconds()
        
        # Log response details
        logging.info(f"API RESPONSE: Status {response.status_code} (took {duration:.2f}s)")
        logging.info(f"Content-Type: {response.headers.get('Content-Type', 'unknown')}")
        logging.info(f"Content-Length: {response.headers.get('Content-Length', 'unknown')}")
        
        # Process the response
        if response.status_code == 200:
            result = {
                'success': True,
                'message': f'{action.capitalize()} completed successfully',
                'host_ip': host_ip,
                'service_name': service_name,
                'action': action,
                'timestamp': datetime.now().isoformat(),
                'output': response.text[:500]  # Limit output length in the result
            }
            
            # Log first 100 chars of response body (truncated if longer)
            response_preview = response.text[:100].replace('\n', ' ')
            if len(response.text) > 100:
                response_preview += "..."
                
            logging.info(f"Response preview: {response_preview}")
            logging.info(f"SUCCESS: {action} {service_name} on {host_ip}")
        else:
            result = {
                'success': False,
                'message': f'Failed to {action} {service_name}',
                'host_ip': host_ip,
                'service_name': service_name,
                'action': action,
                'timestamp': datetime.now().isoformat(),
                'error': f"HTTP {response.status_code}: {response.text[:200]}"
            }
            
            logging.error(f"FAILED: {action} {service_name} on {host_ip} - HTTP {response.status_code}")
            logging.error(f"Error response: {response.text[:200]}")
            
    except Exception as e:
        # Handle connection errors
        result = {
            'success': False,
            'message': f'Connection error',
            'host_ip': host_ip,
            'service_name': service_name,
            'action': action,
            'timestamp': datetime.now().isoformat(),
            'error': str(e)
        }
        
        logging.error(f"CONNECTION ERROR: {action} {service_name} on {host_ip}")
        logging.error(f"Exception: {e.__class__.__name__}: {str(e)}")
    
    # Output the result as JSON
    print(json.dumps(result))
    return 0 if result['success'] else 1

if __name__ == '__main__':
    sys.exit(main())