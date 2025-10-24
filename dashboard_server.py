import json
import os
import time
import threading
import uuid
from datetime import datetime
from flask import Flask, render_template, jsonify, request, redirect, url_for, flash, session
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from fetch_nagios import fetch_nagios_data
import subprocess

# Configuration
REFRESH_INTERVAL = 30
PORT = 5000
HOST = '0.0.0.0'
TARGET_SERVICES = [
    "3PCC",
    "ACD Engine",
    "WSICP",
    "ActiveMQ",
    "Admin5",
]

# User storage file
USERS_FILE = 'users.json'

# Task tracking for async operations
tasks = {}
tasks_lock = threading.Lock()

def load_users():
    """Load users from JSON file"""
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading users file: {e}")
            return create_default_users()
    else:
        return create_default_users()

def save_users(users_data):
    """Save users to JSON file"""
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users_data, f, indent=2)
        return True
    except Exception as e:
        print(f"Error saving users file: {e}")
        return False

def create_default_users():
    """Create default users if no users file exists"""
    default_users = {
        'admin': {
            'username': 'admin',
            'password_hash': generate_password_hash('admin123'),
            'role': 'admin',
            'created_at': datetime.now().isoformat()
        },
        'operator': {
            'username': 'operator',
            'password_hash': generate_password_hash('operator123'),
            'role': 'operator',
            'created_at': datetime.now().isoformat()
        },
        'viewer': {
            'username': 'viewer',
            'password_hash': generate_password_hash('viewer123'),
            'role': 'viewer',
            'created_at': datetime.now().isoformat()
        }
    }
    save_users(default_users)
    return default_users

def add_user(username, password, role):
    """Add a new user"""
    users = load_users()
    if username in users:
        return False, "User already exists"
    
    users[username] = {
        'username': username,
        'password_hash': generate_password_hash(password),
        'role': role,
        'created_at': datetime.now().isoformat()
    }
    
    if save_users(users):
        return True, "User created successfully"
    else:
        return False, "Error saving user"

def change_password(username, new_password):
    """Change user password"""
    users = load_users()
    if username not in users:
        return False, "User not found"
    
    users[username]['password_hash'] = generate_password_hash(new_password)
    users[username]['password_changed_at'] = datetime.now().isoformat()
    
    if save_users(users):
        return True, "Password changed successfully"
    else:
        return False, "Error saving password"

def delete_user(username):
    """Delete a user"""
    if username == 'admin':
        return False, "Cannot delete admin user"
    
    users = load_users()
    if username not in users:
        return False, "User not found"
    
    del users[username]
    
    if save_users(users):
        return True, "User deleted successfully"
    else:
        return False, "Error deleting user"

def list_users():
    """Get list of all users (without passwords)"""
    users = load_users()
    user_list = []
    for username, data in users.items():
        user_list.append({
            'username': username,
            'role': data['role'],
            'created_at': data.get('created_at', 'Unknown'),
            'password_changed_at': data.get('password_changed_at', 'Never')
        })
    return user_list

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['TEMPLATES_AUTO_RELOAD'] = True

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access the dashboard.'

class User(UserMixin):
    def __init__(self, username, role):
        self.id = username
        self.username = username
        self.role = role

@login_manager.user_loader
def load_user(username):
    users = load_users()
    user_data = users.get(username)
    if user_data:
        return User(username, user_data['role'])
    return None

# Global variables to store data
nagios_data = None
last_updated = None
data_lock = threading.Lock()

def is_service_running(service_data):
    """Check if a service is running based on plugin_output"""
    if not isinstance(service_data, dict):
        return "unknown"
    
    plugin_output = service_data.get("plugin_output", "").lower()
    if "critical" in plugin_output:
        return "critical"
    elif "warning" in plugin_output:
        return "warning"
    elif "ok" in plugin_output or "running" in plugin_output:
        return "ok"
    else:
        return "unknown"

def process_data():
    """Process raw Nagios data into dashboard format"""
    global nagios_data, last_updated
    
    with data_lock:
        data = nagios_data
    
    if not data or "data" not in data or "servicelist" not in data["data"]:
        return {
            "error": "Invalid data structure",
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "services": [],
            "stats": {"hosts": 0, "services": 0, "ok": 0, "warning": 0, "critical": 0, "unknown": 0}
        }
    
    service_data = data["data"]["servicelist"]
    services_to_hosts = {service: {} for service in TARGET_SERVICES}
    
    # Track statistics
    total_hosts = set()
    total_services = 0
    stats = {"critical": 0, "warning": 0, "unknown": 0, "ok": 0}
    
    # Process service data
    for host_ip, services in service_data.items():
        for service_name in services:
            if service_name in TARGET_SERVICES:
                service_info = services[service_name]
                status = is_service_running(service_info)
                services_to_hosts[service_name][host_ip] = status
                
                total_hosts.add(host_ip)
                total_services += 1
                stats[status] += 1
    
    # Sort services by priority (critical/unknown/warning first)
    def sort_key(service):
        hosts = services_to_hosts[service]
        if not hosts:
            return (3, service)
        
        statuses = list(hosts.values())
        if "critical" in statuses:
            return (0, service)
        elif "unknown" in statuses:
            return (1, service)
        elif "warning" in statuses:
            return (2, service)
        else:
            return (3, service)
    
    sorted_services = sorted(TARGET_SERVICES, key=sort_key)
    
    # Create service rows
    service_rows = []
    for service in sorted_services:
        hosts = services_to_hosts[service]
        
        # Determine row class
        statuses = list(hosts.values()) if hosts else []
        row_class = ""
        if "critical" in statuses:
            row_class = "critical-row"
        elif "warning" in statuses:
            row_class = "warning-row"
        
        # Create host list
        host_list = [{"ip": host, "status": status} for host, status in hosts.items()]
        
        service_rows.append({
            "name": service,
            "hosts": host_list,
            "row_class": row_class,
            "statuses": list(set(statuses)) if statuses else []
        })
    
    return {
        "timestamp": last_updated.strftime('%Y-%m-%d %H:%M:%S') if last_updated else datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "services": service_rows,
        "stats": {
            "hosts": len(total_hosts),
            "services": total_services,
            **stats
        }
    }

def data_fetcher():
    """Background thread that fetches data at regular intervals"""
    global nagios_data, last_updated
    
    while True:
        try:
            print(f"Fetching latest Nagios data at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}...")
            data = fetch_nagios_data()
            
            if data:
                with data_lock:
                    nagios_data = data
                    last_updated = datetime.now()
                print("Data updated successfully")
            else:
                print("Failed to fetch data")
        except Exception as e:
            print(f"Error in data fetcher: {e}")
            
        time.sleep(REFRESH_INTERVAL)

# Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        users = load_users()
        user_data = users.get(username)
        if user_data and check_password_hash(user_data['password_hash'], password):
            user = User(username, user_data['role'])
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Invalid username or password')
    
    return render_template('login.html')

@app.route('/ajax-login', methods=['POST'])
def ajax_login():
    """AJAX login endpoint for modal login"""
    username = request.form.get('username')
    password = request.form.get('password')
    
    users = load_users()
    user_data = users.get(username)
    if user_data and check_password_hash(user_data['password_hash'], password):
        user = User(username, user_data['role'])
        login_user(user)
        return jsonify({
            'success': True, 
            'message': 'Login successful',
            'user': {'username': username, 'role': user_data['role']}
        })
    else:
        return jsonify({'success': False, 'message': 'Invalid username or password'})

@app.route('/logout')
@login_required
def logout():
    """Logout user"""
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('index'))

@app.route('/user-management')
@login_required
def user_management():
    """User management page (admin only)"""
    if current_user.role != 'admin':
        flash('Access denied. Admin privileges required.')
        return redirect(url_for('index'))
    
    users = list_users()
    return render_template('user_management.html', users=users)

@app.route('/add-user', methods=['POST'])
@login_required
def add_user_route():
    """Add new user (admin only)"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Access denied'})
    
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role')
    
    if not all([username, password, role]):
        return jsonify({'success': False, 'message': 'All fields required'})
    
    success, message = add_user(username, password, role)
    return jsonify({'success': success, 'message': message})

@app.route('/change-password', methods=['POST'])
@login_required
def change_password_route():
    """Change user password"""
    username = request.form.get('username')
    new_password = request.form.get('new_password')
    
    if current_user.role != 'admin' and current_user.username != username:
        return jsonify({'success': False, 'message': 'Access denied'})
    
    if not all([username, new_password]):
        return jsonify({'success': False, 'message': 'All fields required'})
    
    success, message = change_password(username, new_password)
    return jsonify({'success': success, 'message': message})

@app.route('/delete-user', methods=['POST'])
@login_required
def delete_user_route():
    """Delete user (admin only)"""
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Access denied'})
    
    username = request.form.get('username')
    if not username:
        return jsonify({'success': False, 'message': 'Username required'})
    
    success, message = delete_user(username)
    return jsonify({'success': success, 'message': message})

def run_host_action_async(task_id, username, host_ip, service_name, action):
    """Run host action in background thread"""
    try:
        with tasks_lock:
            tasks[task_id]['status'] = 'running'
            tasks[task_id]['message'] = f'Executing {action} on {service_name}...'
        
        # Execute the action
        result = execute_host_action(host_ip, service_name, action)
        
        with tasks_lock:
            if result['success']:
                # Log the action
                log_user_action(username, action, host_ip, service_name)
                tasks[task_id]['status'] = 'completed'
                tasks[task_id]['success'] = True
                tasks[task_id]['message'] = f'{action.capitalize()} action completed successfully for {service_name} on {host_ip}'
                tasks[task_id]['result'] = result
            else:
                tasks[task_id]['status'] = 'failed'
                tasks[task_id]['success'] = False
                tasks[task_id]['message'] = result['message']
                tasks[task_id]['result'] = result
                
    except Exception as e:
        print(f"Error executing host action: {e}")
        with tasks_lock:
            tasks[task_id]['status'] = 'failed'
            tasks[task_id]['success'] = False
            tasks[task_id]['message'] = f'Error executing action: {str(e)}'
    
    finally:
        with tasks_lock:
            tasks[task_id]['completed_at'] = datetime.now().isoformat()

@app.route('/host-action', methods=['POST'])
@login_required
def host_action():
    """Handle host actions (stop/start/deploy) - ASYNC VERSION"""
    if current_user.role not in ['operator', 'admin']:
        return jsonify({'success': False, 'message': 'Access denied. Operator or Admin privileges required.'})
    
    host_ip = request.form.get('host_ip')
    service_name = request.form.get('service_name')
    action = request.form.get('action')
    
    if not all([host_ip, service_name, action]):
        return jsonify({'success': False, 'message': 'Missing required parameters'})
    
    if action not in ['start', 'stop', 'deploy']:
        return jsonify({'success': False, 'message': 'Invalid action'})
    
    try:
        # Generate unique task ID
        task_id = str(uuid.uuid4())
        
        # Initialize task tracking
        with tasks_lock:
            tasks[task_id] = {
                'task_id': task_id,
                'status': 'pending',
                'username': current_user.username,
                'host_ip': host_ip,
                'service_name': service_name,
                'action': action,
                'created_at': datetime.now().isoformat(),
                'message': 'Task initiated...',
                'success': None,
                'result': None
            }
        
        # Start background thread for the operation
        thread = threading.Thread(
            target=run_host_action_async,
            args=(task_id, current_user.username, host_ip, service_name, action)
        )
        thread.daemon = True
        thread.start()
        
        # Immediately return with task ID
        return jsonify({
            'success': True,
            'task_id': task_id,
            'message': 'Operation started in background. Polling for status...'
        })
            
    except Exception as e:
        print(f"Error initiating host action: {e}")
        return jsonify({'success': False, 'message': f'Error initiating action: {str(e)}'})

@app.route('/task-status/<task_id>', methods=['GET'])
@login_required
def task_status(task_id):
    """Get the status of an async task"""
    with tasks_lock:
        task = tasks.get(task_id)
    
    if not task:
        return jsonify({'success': False, 'message': 'Task not found'}), 404
    
    # Return task status
    return jsonify({
        'success': True,
        'task_id': task_id,
        'status': task['status'],  # pending, running, completed, failed
        'message': task['message'],
        'task_success': task.get('success'),
        'host_ip': task['host_ip'],
        'service_name': task['service_name'],
        'action': task['action'],
        'created_at': task['created_at'],
        'completed_at': task.get('completed_at')
    })

def execute_host_action(host_ip, service_name, action):
    """Execute the backend script for host actions"""
    try:
        script_path = os.path.join(os.path.dirname(__file__), 'host_action_script.py')
        
        # Execute the host action script which will call the service manager API
        result = subprocess.run(
            ['python', script_path, host_ip, service_name, action],
            capture_output=True, 
            text=True, 
            timeout=90
        )
        
        # Process the output
        if result.returncode == 0:
            try:
                # Parse JSON response from the script
                response_data = json.loads(result.stdout)
                return {
                    'success': response_data.get('success', True),
                    'message': response_data.get('message', f"Service {service_name} {action}ed on {host_ip}"),
                    'output': response_data.get('output', '')
                }
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                return {
                    'success': True,
                    'message': f"Service {service_name} {action}ed on {host_ip}",
                    'output': result.stdout
                }
        else:
            try:
                # Try to parse error JSON
                error_data = json.loads(result.stdout)
                return {
                    'success': False,
                    'message': error_data.get('message', f"Failed to {action} {service_name} on {host_ip}"),
                    'output': error_data.get('error', result.stderr)
                }
            except json.JSONDecodeError:
                # Fallback if JSON parsing fails
                return {
                    'success': False,
                    'message': f"Failed to {action} {service_name} on {host_ip}",
                    'output': result.stderr or result.stdout
                }
    except Exception as e:
        return {'success': False, 'message': str(e)}

def log_user_action(username, action, host_ip, service_name):
    """Log user actions for audit trail"""
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'username': username,
        'action': action,
        'host_ip': host_ip,
        'service_name': service_name
    }
    
    try:
        # Load existing logs
        log_file = 'user_actions.log'
        if os.path.exists(log_file):
            with open(log_file, 'r') as f:
                logs = json.load(f)
        else:
            logs = []
        
        # Add new log entry
        logs.append(log_entry)
        
        # Keep only last 1000 entries
        if len(logs) > 1000:
            logs = logs[-1000:]
        
        # Save logs
        with open(log_file, 'w') as f:
            json.dump(logs, f, indent=2)
            
    except Exception as e:
        print(f"Error logging user action: {e}")

@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('dashboard.html', 
                         refresh_interval=REFRESH_INTERVAL * 1000,
                         current_user=current_user if current_user.is_authenticated else None)

@app.route('/data')
def get_data():
    """API endpoint to get the latest processed data"""
    return jsonify(process_data())

if __name__ == '__main__':
    # Start background data fetcher thread
    data_thread = threading.Thread(target=data_fetcher, daemon=True)
    data_thread.start()
    
    # Give time for initial data fetch
    time.sleep(2)
    
    print(f"\n🚀 Starting dashboard server on http://localhost:{PORT}")
    print("=" * 50)
    print("🌐 Access: http://localhost:5000")
    print("⏹️  Press Ctrl+C to stop the server\n")
    
    app.run(host=HOST, port=PORT, debug=True)