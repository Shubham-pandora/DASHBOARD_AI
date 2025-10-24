# Nagios Dashboard - Setup Instructions

## 📦 Package Contents

This archive contains the complete Nagios Dashboard application with all improvements implemented.

## 🚀 Quick Start

### 1. Extract the Archive

```bash
tar -xzf nagios_dashboard_complete.tar.gz -C /your/desired/directory
cd /your/desired/directory
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the Dashboard

```bash
# Option 1: Run in foreground
python3 dashboard_server.py

# Option 2: Run in background
nohup python3 dashboard_server.py > dashboard.log 2>&1 &
```

### 4. Access the Dashboard

Open your browser and navigate to:
```
http://localhost:5000
```

## 🔐 Default Login Credentials

- **Admin** (Full access + User Management)
  - Username: `admin`
  - Password: `admin123`

- **QA** (Operator - Can start/stop/deploy services)
  - Username: `qa`
  - Password: `[your_qa_password]`

- **Shubham** (Viewer - Read-only access)
  - Username: `shubham`
  - Password: `[your_shubham_password]`

> **Note:** Change these passwords after first login!

## 📁 Directory Structure

```
/app/
├── dashboard_server.py           # Main Flask application
├── fetch_nagios.py               # Nagios data fetcher
├── host_action_script.py         # Host action handler
├── requirements.txt              # Python dependencies
├── users.json                    # User database
├── templates/                    # HTML templates
│   ├── dashboard.html           # Main dashboard (with confirmations)
│   ├── login.html               # Login page
│   └── user_management.html     # User management (with confirmations)
├── static/                       # Static files
│   └── dolphin_icon.png         # Dashboard logo
└── documentation files          # Setup guides and change logs
```

## ✨ Features Implemented

### Confirmation Dialogs
✅ Start/Stop/Deploy services - Confirmation with host IP and service name
✅ Add User - Confirmation with username and role
✅ Change Password - Confirmation with username
✅ Delete User - Confirmation with username
✅ Logout - Confirmation

### UX Improvements
✅ Prevent double-clicking on action buttons
✅ Visual feedback during operations (disabled buttons, loading states)
✅ Toast notifications for success/error messages
✅ Better error handling and network error recovery
✅ Button text updates during operations

## 🔧 Configuration

### Port Configuration

By default, the dashboard runs on port **5000**. To change:

Edit `dashboard_server.py`:
```python
PORT = 5000  # Change to your desired port
```

### Refresh Interval

To change how often the dashboard refreshes data:

Edit `dashboard_server.py`:
```python
REFRESH_INTERVAL = 30  # Change to your desired interval in seconds
```

### Target Services

To monitor different services:

Edit `dashboard_server.py`:
```python
TARGET_SERVICES = [
    "3PCC",
    "ACD Engine",
    "WSICP",
    "ActiveMQ",
    "Admin5",
]
```

## 📊 User Management

### As Admin User:

1. Login as admin
2. Click "Manage Users" button
3. You can:
   - Add new users
   - Change passwords
   - Delete users (except admin)

### User Roles:

- **Admin**: Full access + user management
- **Operator**: Can view dashboard and start/stop/deploy services
- **Viewer**: Read-only access to dashboard

## 🛠️ Troubleshooting

### Server won't start

Check if port 5000 is already in use:
```bash
netstat -tuln | grep 5000
```

If in use, either:
1. Stop the existing process
2. Change the PORT in dashboard_server.py

### Missing dependencies

Make sure all dependencies are installed:
```bash
pip install -r requirements.txt
```

### Check server logs

```bash
tail -f dashboard.log
```

## 📝 API Integration

The dashboard integrates with Nagios via the `fetch_nagios.py` module. Make sure your Nagios API is accessible and configured correctly.

## 🔄 Updates Made

This version includes:
- ✅ Confirmation dialogs for all critical operations
- ✅ Improved UX with loading states and error handling
- ✅ Toast notifications
- ✅ Double-click prevention
- ✅ Better error recovery

For detailed code changes, see:
- `CODE_CHANGES_DETAIL.md` - Before/after code comparison
- `IMPROVEMENTS_SUMMARY.md` - Complete overview of changes

## 🆘 Support

For issues or questions:
1. Check the dashboard logs: `tail -f dashboard.log`
2. Review the service logs: `tail -f service_actions.log`
3. Check user action logs: `cat user_actions.log`

## 📄 License

[Your License Information]

## 👥 Contributors

[Your Team Information]

---

**Version:** 2.0 (with Confirmation Dialogs & UX Improvements)
**Last Updated:** October 24, 2025
