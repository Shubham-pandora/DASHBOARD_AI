import requests
import json
import time
import logging
from requests.auth import HTTPBasicAuth
import os

# Import configuration from existing file
NAGIOS_URL = "http://10.30.48.171/nagios/cgi-bin/statusjson.cgi?query=servicelist&details=true"
# NAGIOS_URL = "http://http://nagiosai.beta-wspbx.com/nagios/cgi-bin/statusjson.cgi?query=servicelist&details=true"
NAGIOS_USERNAME = "nagiosadmin"
NAGIOS_PASSWORD = "Nagios@beta"
OUTPUT_FILE = "nagiosai_legacy.json"
SERVICE_NAMES_FILE = "service_names.txt"
FETCH_INTERVAL = 60
RETRY_COUNT = 3
RETRY_DELAY = 5
LOG_FILE = "fetch_legacy.log"
DEBUG = False

# Setup logging
logging_level = logging.DEBUG if DEBUG else logging.INFO
logging.basicConfig(filename=LOG_FILE, level=logging_level,
                    format='%(asctime)s - %(levelname)s - %(message)s')

def fetch_nagios_data():
    """Fetch data from Nagios server and return the response"""
    for attempt in range(RETRY_COUNT):
        try:
            logging.info(f"Attempting to fetch data from {NAGIOS_URL}")
            response = requests.get(
                NAGIOS_URL,
                auth=HTTPBasicAuth(NAGIOS_USERNAME, NAGIOS_PASSWORD),
                timeout=30
            )
            response.raise_for_status()  # Raise exception for HTTP errors
            
            # Parse JSON response
            data = response.json()
            
            # Write to output file
            with open(OUTPUT_FILE, 'w') as f:
                json.dump(data, f, indent=2)
            
            logging.info(f"Successfully fetched data and saved to {OUTPUT_FILE}")
            return data
        
        except requests.exceptions.RequestException as e:
            logging.error(f"Attempt {attempt+1}/{RETRY_COUNT} failed: {str(e)}")
            if attempt < RETRY_COUNT - 1:
                logging.info(f"Retrying in {RETRY_DELAY} seconds...")
                time.sleep(RETRY_DELAY)
            else:
                logging.error("All retry attempts failed")
                return None

def extract_service_names(data):
    """Extract unique service names from the Nagios data"""
    try:
        service_list = data.get("data", {}).get("servicelist", {})
        
        all_services = set()
        hosts_services = {}
        
        # Extract services from each host
        for host_ip, services in service_list.items():
            host_services = []
            for service_name in services.keys():
                all_services.add(service_name)
                host_services.append(service_name)
            hosts_services[host_ip] = host_services
        
        return sorted(list(all_services)), hosts_services
    except Exception as e:
        logging.error(f"Error extracting service names: {str(e)}")
        return [], {}

TARGET_SERVICES = [
    "opensips_b2b",
    "mariadb_local",
    "vrrp_state_file",
    "apache2_httpd",
    "mysql_wsrep",
    "mongodb",
    "gunicorn_oss_api",
    "rabbitmq_beam",
    "rabbitmq_consumer",
    "redis_7000",
    "VPBX_API",
    "monit",
    "freeswitch",
    "rtpengine",
    "monit_process"
]

if __name__ == "__main__":
    print(f"Fetching Nagios data from {NAGIOS_URL}...")
    data = fetch_nagios_data()
    
    if data:
        print(f"Data successfully saved to {OUTPUT_FILE}")
        
        # Extract service names
        service_names, hosts_services = extract_service_names(data)
        
        # Display service names in terminal
        print("\n===== UNIQUE SERVICE NAMES =====")
        for i, name in enumerate(service_names, 1):
            print(f"{i}. {name}")
        
        # Save service names to file
        with open(SERVICE_NAMES_FILE, 'w') as f:
            f.write("=== UNIQUE SERVICE NAMES ===\n")
            for i, name in enumerate(service_names, 1):
                f.write(f"{i}. {name}\n")
            
            f.write("\n\n=== SERVICES BY HOST ===\n")
            for host, services in hosts_services.items():
                f.write(f"\nHost: {host}\n")
                for i, service in enumerate(sorted(services), 1):
                    f.write(f"  {i}. {service}\n")
        
        print(f"\nTotal unique services: {len(service_names)}")
        print(f"Service names saved to {SERVICE_NAMES_FILE}")
    else:
        print("Failed to fetch data from Nagios server. Check the logs for details.")