# Web Server Project

## Setup Instructions for Fedora

1. Install system dependencies:
```bash
sudo dnf install python3-devel gcc
```

2. Create a virtual environment (optional but recommended):
```bash
python3 -m venv venv
source venv/bin/activate
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Create required directories:
```bash
mkdir -p public/uploads
mkdir -p public/admin
```

5. Configure firewall:
```bash
sudo firewall-cmd --zone=public --add-port=8080/tcp --permanent
sudo firewall-cmd --reload
```

6. Run the server:
```bash
python3 server.py
```

## Accessing the Server

- Local access: http://localhost:8080 or http://127.0.0.1:8080
- Network access: http://<your-ip>:8080

## Default Admin Credentials
- Username: admin
- Password: admin123

## Important Notes
- Make sure to change the default admin credentials in production
- The server needs to be run with appropriate permissions to bind to network interfaces
- For development/testing, you might want to temporarily disable SELinux if you encounter permission issues:
  ```bash
  sudo setenforce 0  # Temporarily disable SELinux
  ``` 