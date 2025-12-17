import socket
import threading
import os
import json
from datetime import datetime
from urllib.parse import unquote, parse_qs
import mimetypes
import io
import os.path
from threading import Thread
import psutil
import time
from collections import deque
import netifaces
import hashlib
import secrets

class WebServer:
    def __init__(self, host='0.0.0.0', port=8080, public_dir='public'):
        self.host = host  # Always bind to all interfaces
        self.port = port
        self.public_dir = public_dir
        self.messages = []
        self.clients = set()
        self.request_count = 0
        self.active_users = set()
        self.admin_sessions = {}  # Store admin session tokens
        
        # Initialize admin credentials (you should change these)
        self.admin_credentials = {
            'username': 'admin',
            'password_hash': self.hash_password('admin123')  # Default password, change this!
        }
        
        # Initialize settings
        self.settings = {
            'general': {
                'port': port,
                'maxConnections': 10,
                'uploadLimit': 100  # MB
            },
            'security': {
                'enableCors': True,
                'allowFileUpload': True,
                'enableLogging': True,
                'allowedIPs': [],
                'adminIPs': ['127.0.0.1', 'localhost']  # Only local access for admin by default
            },
            'network': {
                'selectedInterface': '',
                'interfaces': self.get_network_interfaces()
            },
            'advanced': {
                'requestTimeout': 30,  # seconds
                'bufferSize': 8,  # KB
                'enableCompression': True,
                'sessionTimeout': 3600  # 1 hour
            }
        }
        
        # Load settings from file if exists
        self.settings_file = 'server_settings.json'
        self.load_settings()
        
        # Ensure public directory exists and is absolute path
        self.public_dir = os.path.abspath(public_dir)
        if not os.path.exists(self.public_dir):
            os.makedirs(self.public_dir)
            print(f"[*] Created public directory: {self.public_dir}")
        else:
            print(f"[*] Using existing public directory: {self.public_dir}")

        # Ensure admin directory exists
        self.admin_dir = os.path.join(self.public_dir, 'admin')
        if not os.path.exists(self.admin_dir):
            os.makedirs(self.admin_dir)
            print(f"[*] Created admin directory: {self.admin_dir}")

        self.uploads_dir = os.path.join(self.public_dir, 'uploads')
        if not os.path.exists(self.uploads_dir):
            os.makedirs(self.uploads_dir)
            print(f"[*] Created uploads directory: {self.uploads_dir}")

        self.request_times = deque(maxlen=60)  # Store last minute of requests
        self.recent_logs = deque(maxlen=100)  # Store recent logs
        self.start_time = time.time()
        self.active_connections = set()  # Store active connections

    def get_network_interfaces(self):
        """Get all network interfaces and their IP addresses"""
        interfaces = {}
        try:
            # Get all network interfaces
            for iface in netifaces.interfaces():
                addrs = netifaces.ifaddresses(iface)
                # Get IPv4 addresses
                if netifaces.AF_INET in addrs:
                    for addr in addrs[netifaces.AF_INET]:
                        if 'addr' in addr:
                            interfaces[iface] = {
                                'ip': addr['addr'],
                                'netmask': addr.get('netmask', ''),
                                'broadcast': addr.get('broadcast', '')
                            }
        except Exception as e:
            print(f"[!] Error getting network interfaces: {e}")
        return interfaces

    def load_settings(self):
        """Load settings from file"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r') as f:
                    saved_settings = json.load(f)
                    # Update each section while preserving defaults
                    for section in self.settings:
                        if section in saved_settings:
                            self.settings[section].update(saved_settings[section])
                print("[*] Settings loaded from file")
        except Exception as e:
            print(f"[!] Error loading settings: {e}")

    def save_settings(self):
        """Save settings to file"""
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(self.settings, f, indent=4)
            print("[*] Settings saved to file")
            return True
        except Exception as e:
            print(f"[!] Error saving settings: {e}")
            return False

    def update_settings(self, section, new_settings):
        """Update settings for a specific section"""
        if section in self.settings:
            # Validate settings before updating
            if section == 'general':
                if 'port' in new_settings:
                    new_settings['port'] = max(1, min(65535, new_settings['port']))
                if 'maxConnections' in new_settings:
                    new_settings['maxConnections'] = max(1, min(1000, new_settings['maxConnections']))
                if 'uploadLimit' in new_settings:
                    new_settings['uploadLimit'] = max(1, min(1000, new_settings['uploadLimit']))
            
            # Update settings
            self.settings[section].update(new_settings)
            return self.save_settings()
        return False

    def start(self):
        try:
            # Create server socket with explicit IPv4
            server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Bind to all interfaces
            server_socket.bind((self.host, self.port))
            server_socket.listen(10)
            
            print(f"\n[*] Server is running at http://{self.host}:{self.port}")
            print("[*] Press Ctrl+C to stop the server")
            
            while True:
                client_socket, client_address = server_socket.accept()
                print(f"\n[*] New connection from {client_address[0]}:{client_address[1]}")
                client_thread = Thread(target=self.handle_request, args=(client_socket, client_address))
                client_thread.daemon = True
                client_thread.start()
                
        except Exception as e:
            print(f"\n[!] Server error: {e}")
            raise e

    def hash_password(self, password):
        """Hash a password using SHA-256"""
        return hashlib.sha256(password.encode()).hexdigest()

    def verify_password(self, password, password_hash):
        """Verify a password against its hash"""
        return self.hash_password(password) == password_hash

    def generate_session_token(self):
        """Generate a secure session token"""
        return secrets.token_urlsafe(32)

    def is_admin_session(self, headers):
        """Check if the request has a valid admin session"""
        session_token = None
        for header in headers:
            if header.lower().startswith('x-session-token:'):
                session_token = header.split(':', 1)[1].strip()
                break
                
        if not session_token:
            return False
            
        # Check if session exists and hasn't expired
        if session_token in self.admin_sessions:
            session_time = self.admin_sessions[session_token]
            if time.time() - session_time < self.settings['advanced']['sessionTimeout']:
                # Update session time
                self.admin_sessions[session_token] = time.time()
                return True
            else:
                # Session expired
                del self.admin_sessions[session_token]
                
        return False

    def is_local_client(self, client_address):
        """Check if the client is connecting locally"""
        return client_address[0] in ['127.0.0.1', 'localhost', '::1']

    def handle_request(self, client_socket, client_address):
        try:
            # Read the initial request
            request_data = b''
            while b'\r\n\r\n' not in request_data:
                chunk = client_socket.recv(self.settings['advanced']['bufferSize'] * 1024)
                if not chunk:
                    return
                request_data += chunk

            # Split headers and potential body
            header_data, body_data = request_data.split(b'\r\n\r\n', 1)
            headers = header_data.decode('utf-8', errors='replace').split('\n')
            
            # Parse request line
            request_line = headers[0]
            parts = request_line.split()
            if len(parts) < 3:
                print(f"[!] Invalid request: {request_line}")
                return
                
            method, path, _ = parts

            # Check if client is local
            is_local = self.is_local_client(client_address)

            # Only apply restrictions to non-local (WiFi) users
            if not is_local:
                # Define allowed paths for WiFi users
                allowed_paths = [
                    '/chat.html',
                    '/files.html',
                    '/upload',
                    '/files',
                    '/messages',
                    '/styles.css',
                    '/app.js',
                    '/delete-file/',
                    '/uploads/',
                    '/wifi_index.html',
                    '/index.html',
                    '/delete-file',
                    '/uploads',
                    '/favicon.ico',
                    '/',
                    '/chat',
                    '/files'
                ]
                
                # Check if the requested path is allowed
                path_allowed = False
                for allowed_path in allowed_paths:
                    if path.startswith(allowed_path) or path == '/':
                        path_allowed = True
                        break
                
                if not path_allowed:
                    print(f"[!] Restricted access attempt from {client_address[0]} to {path}")
                    self.send_error(client_socket, 403, "Access restricted. Only chat and file management features are available.")
                    return

                # Serve WiFi-specific index page for root path
                if path == '/':
                    file_path = os.path.join(self.public_dir, 'wifi_index.html')
                    self.serve_file(client_socket, file_path)
                    return

            # For local users, continue with normal request handling
            if path == '/':
                file_path = os.path.join(self.public_dir, 'index.html')
                self.serve_file(client_socket, file_path)
                return

            # Handle messages endpoint
            if path == '/messages':
                if method == 'GET':
                    self.send_json_response(client_socket, {
                        'status': 'success',
                        'messages': self.messages
                    })
                    return
                elif method == 'POST':
                    try:
                        data = json.loads(body_data.decode())
                        if data.get('type') == 'message':
                            # Add timestamp if not provided
                            if 'timestamp' not in data:
                                data['timestamp'] = datetime.now().strftime('%H:%M:%S')
                            
                            # Store the message
                            self.messages.append({
                                'username': data['username'],
                                'message': data['message'],
                                'timestamp': data['timestamp']
                            })
                            self.send_json_response(client_socket, {'status': 'success'})
                            return
                    except json.JSONDecodeError as e:
                        print(f"[!] Error decoding JSON: {e}")
                        self.send_json_response(client_socket, {
                            'status': 'error',
                            'message': 'Invalid JSON data'
                        })
                        return
                    except KeyError as e:
                        print(f"[!] Missing required field: {e}")
                        self.send_json_response(client_socket, {
                            'status': 'error',
                            'message': f'Missing required field: {str(e)}'
                        })
                        return

            # Handle admin access
            if path.startswith('/admin'):
                if not is_local:
                    print(f"[!] Non-local admin access attempt from {client_address[0]}")
                    self.send_error(client_socket, 403, "Admin access restricted to local connections")
                    return
                    
                if path == '/admin.html':
                    # Serve admin login page
                    file_path = os.path.join(self.public_dir, 'admin.html')
                    self.serve_file(client_socket, file_path)
                    return
                elif path == '/admin/login' and method == 'POST':
                    self.handle_admin_login(client_socket, body_data)
                    return
                elif path.startswith('/admin/'):
                    # Check admin session for other admin routes
                    if not self.is_admin_session(headers):
                        self.send_error(client_socket, 403, "Admin authentication required")
                        return
                    # Serve admin dashboard or other admin content
                    file_path = os.path.join(self.public_dir, path[1:])
                    self.serve_file(client_socket, file_path)
                    return

            # Handle settings requests
            if path == '/settings':
                if method == 'GET':
                    # Return all settings
                    self.send_json_response(client_socket, self.settings)
                    return
                elif method == 'POST':
                    try:
                        data = json.loads(body_data.decode())
                        settings_type = data.get('type')
                        new_settings = data.get('settings')
                        
                        if settings_type and new_settings:
                            section = settings_type.replace('Settings', '')  # Convert formId to section name
                            if self.update_settings(section, new_settings):
                                self.send_json_response(client_socket, {'status': 'success'})
                            else:
                                self.send_json_response(client_socket, {
                                    'status': 'error',
                                    'message': 'Failed to save settings'
                                })
                        else:
                            self.send_json_response(client_socket, {
                                'status': 'error',
                                'message': 'Invalid settings data'
                            })
                    except json.JSONDecodeError:
                        self.send_json_response(client_socket, {
                            'status': 'error',
                            'message': 'Invalid JSON data'
                        })
                    return

            # Handle CORS preflight request
            if method == 'OPTIONS':
                response = "HTTP/1.1 200 OK\r\n"
                if self.settings['security']['enableCors']:
                    response += "Access-Control-Allow-Origin: *\r\n"
                    response += "Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n"
                    response += "Access-Control-Allow-Headers: Content-Type\r\n"
                response += "Content-Length: 0\r\n"
                response += "\r\n"
                client_socket.send(response.encode())
                return

            # Log the request if enabled
            if self.settings['security']['enableLogging']:
                print(f"[*] {method} request for {path}")
                self.log_request(method, path)
            self.request_count += 1

            # Add connection to active connections
            conn_info = (client_address[0], client_address[1], time.time())
            self.active_connections.add(conn_info)

            # Handle stats request
            if path == '/stats':
                stats_data = {
                    'requests': self.request_count,
                    'active_users': len(self.active_connections),
                    'uptime': int(time.time() - self.start_time),
                    'cpu_usage': psutil.cpu_percent(),
                    'memory_usage': psutil.virtual_memory().percent
                }
                self.send_json_response(client_socket, stats_data)
                return

            # Handle monitor request
            if path == '/monitor':
                # Calculate requests per minute
                current_time = time.time()
                self.request_times.append(current_time)
                # Remove requests older than 1 minute
                while self.request_times and self.request_times[0] < current_time - 60:
                    self.request_times.popleft()

                monitoring_data = {
                    'requests_per_minute': len(self.request_times),
                    'cpu_usage': psutil.cpu_percent(),
                    'memory_usage': psutil.virtual_memory().percent,
                    'active_connections': [
                        {
                            'ip': client[0],
                            'port': client[1],
                            'duration': int(time.time() - client[2])
                        }
                        for client in self.active_connections
                    ],
                    'recent_logs': list(self.recent_logs)
                }
                self.send_json_response(client_socket, monitoring_data)
                return

            # Handle file listing
            if path == '/files' and method == 'GET':
                try:
                    if not os.path.exists(self.uploads_dir):
                        os.makedirs(self.uploads_dir)
                    
                    files = []
                    for filename in os.listdir(self.uploads_dir):
                        file_path = os.path.join(self.uploads_dir, filename)
                        if os.path.isfile(file_path):
                            file_size = os.path.getsize(file_path)
                            mod_time = os.path.getmtime(file_path)
                            files.append({
                                'name': filename,
                                'size': file_size,
                                'modified': datetime.fromtimestamp(mod_time).strftime('%Y-%m-%d %H:%M:%S')
                            })
                    
                    self.send_json_response(client_socket, {
                        'status': 'success',
                        'files': files
                    })
                    return
                except Exception as e:
                    print(f"[!] Error listing files: {e}")
                    self.send_error(client_socket, 500, "Error listing files")
                    return

            # Handle file upload
            if path == '/upload' and method == 'POST':
                try:
                    # Parse headers
                    content_type = None
                    boundary = None
                    content_length = 0
                    
                    for line in headers:
                        if line.lower().startswith('content-type:'):
                            content_type = line.split(':', 1)[1].strip()
                            if 'boundary=' in content_type:
                                boundary = content_type.split('boundary=')[1].strip()
                        elif line.lower().startswith('content-length:'):
                            content_length = int(line.split(':', 1)[1].strip())

                    if not boundary:
                        raise ValueError("No boundary found in multipart form data")

                    # Ensure uploads directory exists
                    if not os.path.exists(self.uploads_dir):
                        os.makedirs(self.uploads_dir)

                    # Read the complete request body
                    while len(body_data) < content_length:
                        chunk = client_socket.recv(8192)
                        if not chunk:
                            break
                        body_data += chunk

                    # Process the multipart form data
                    body = body_data.decode('latin1')
                    parts = body.split('--' + boundary)

                    for part in parts:
                        if 'filename=' in part:
                            # Extract filename
                            filename_start = part.find('filename="') + 10
                            if filename_start > 10:
                                filename_end = part.find('"', filename_start)
                                if filename_end > filename_start:
                                    filename = part[filename_start:filename_end]
                                    
                                    if filename:
                                        # Find the content start
                                        content_start = part.find('\r\n\r\n')
                                        if content_start > 0:
                                            content_start += 4
                                            content_end = part.rfind('\r\n')
                                            
                                            if content_end > content_start:
                                                # Extract and save file content
                                                content = part[content_start:content_end].encode('latin1')
                                                safe_filename = os.path.basename(filename)
                                                file_path = os.path.join(self.uploads_dir, safe_filename)
                                                
                                                with open(file_path, 'wb') as f:
                                                    f.write(content)
                                                
                                                print(f"[*] File uploaded successfully: {safe_filename} ({len(content)} bytes)")
                                                self.send_json_response(client_socket, {
                                                    'status': 'success',
                                                    'message': f'File {safe_filename} uploaded successfully'
                                                })
                                                return

                    raise ValueError("No valid file found in upload request")
                    
                except Exception as e:
                    error_msg = str(e)
                    print(f"[!] Error handling file upload: {error_msg}")
                    self.send_json_response(client_socket, {
                        'status': 'error',
                        'message': f'Error uploading file: {error_msg}'
                    })
                    return

            # Handle file deletion
            if path.startswith('/delete-file/') and method == 'DELETE':
                try:
                    filename = unquote(path[12:])
                    safe_filename = os.path.basename(filename)  # Ensure no directory traversal
                    file_path = os.path.join(self.uploads_dir, safe_filename)
                    
                    if os.path.exists(file_path) and os.path.isfile(file_path):
                        os.remove(file_path)
                        print(f"[*] File deleted successfully: {safe_filename}")
                        self.send_json_response(client_socket, {
                            'status': 'success',
                            'message': f'File {safe_filename} deleted successfully'
                        })
                    else:
                        self.send_json_response(client_socket, {
                            'status': 'error',
                            'message': 'File not found'
                        })
                    return
                except Exception as e:
                    print(f"[!] Error deleting file: {e}")
                    self.send_json_response(client_socket, {
                        'status': 'error',
                        'message': f'Error deleting file: {str(e)}'
                    })
                    return

            # Handle GET requests for files
            if method == 'GET':
                if path == '/':
                    path = '/index.html'
                
                # Handle access to uploaded files
                if path.startswith('/uploads/'):
                    filename = unquote(path[9:])
                    file_path = os.path.join(self.uploads_dir, filename)
                    
                    if os.path.exists(file_path) and os.path.isfile(file_path):
                        try:
                            with open(file_path, 'rb') as f:
                                content = f.read()
                            
                            content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
                            
                            response = f'HTTP/1.1 200 OK\r\n'
                            response += f'Content-Type: {content_type}\r\n'
                            response += f'Content-Length: {len(content)}\r\n'
                            response += f'Content-Disposition: inline; filename="{os.path.basename(file_path)}"\r\n'
                            response += 'Access-Control-Allow-Origin: *\r\n'
                            response += 'Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n'
                            response += 'Access-Control-Allow-Headers: Content-Type\r\n'
                            response += '\r\n'
                            
                            client_socket.send(response.encode())
                            client_socket.send(content)
                            return
                        except Exception as e:
                            print(f"[!] Error serving file {filename}: {e}")
                            self.send_error(client_socket, 500, f"Error serving file: {str(e)}")
                            return
                    else:
                        self.send_error(client_socket, 404, "File not found")
                        return
                
                # Serve files from public directory
                file_path = os.path.join(self.public_dir, path.lstrip('/'))
                print(f"[*] Attempting to serve file: {file_path}")
                
                if not os.path.abspath(file_path).startswith(os.path.abspath(self.public_dir)):
                    print(f"[!] Security: Attempted directory traversal: {file_path}")
                    self.send_error(client_socket, 403, "Forbidden")
                    return
                
                try:
                    if os.path.isdir(file_path):
                        self.handle_directory_listing(client_socket, file_path)
                        return
                        
                    with open(file_path, 'rb') as f:
                        content = f.read()
                        print(f"[*] Successfully read file: {file_path} ({len(content)} bytes)")
                        
                    content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
                    
                    response = f"HTTP/1.1 200 OK\r\n"
                    response += f"Content-Type: {content_type}\r\n"
                    response += f"Content-Length: {len(content)}\r\n"
                    response += "Access-Control-Allow-Origin: *\r\n"
                    response += "Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n"
                    response += "Access-Control-Allow-Headers: Content-Type\r\n"
                    response += "\r\n"
                    
                    client_socket.send(response.encode())
                    client_socket.send(content)
                    print(f"[*] Successfully sent response for: {path}")
                    
                except FileNotFoundError:
                    print(f"[!] File not found: {file_path}")
                    self.send_error(client_socket, 404, "Not Found")
                except Exception as e:
                    print(f"[!] Error serving {file_path}: {str(e)}")
                    self.send_error(client_socket, 500, "Internal Server Error")
                
            # Handle network info request
            if path == '/network-info':
                if method == 'GET':
                    network_info = {
                        'interfaces': self.get_network_interfaces(),
                        'selectedInterface': self.settings['network']['selectedInterface'],
                        'currentIp': self.settings['network'].get('customIp', '')
                    }
                    self.send_json_response(client_socket, network_info)
                    return
                elif method == 'POST':
                    try:
                        data = json.loads(body_data.decode())
                        if 'customIp' in data:
                            self.settings['network']['customIp'] = data['customIp']
                            self.save_settings()
                            self.send_json_response(client_socket, {'status': 'success'})
                        else:
                            self.send_json_response(client_socket, {
                                'status': 'error',
                                'message': 'No IP address provided'
                            })
                    except json.JSONDecodeError:
                        self.send_json_response(client_socket, {
                            'status': 'error',
                            'message': 'Invalid JSON data'
                        })
                    return

        except Exception as e:
            print(f"Error handling request: {e}")
            try:
                self.send_error(client_socket, 500, "Internal Server Error")
            except:
                pass
        finally:
            # Remove connection from active connections
            self.active_connections = {
                conn for conn in self.active_connections 
                if conn[0] != client_address[0] or conn[1] != client_address[1]
            }
            client_socket.close()

    def send_json_response(self, client_socket, data):
        json_data = json.dumps(data)
        response = f"HTTP/1.1 200 OK\r\n"
        response += f"Content-Type: application/json\r\n"
        response += f"Content-Length: {len(json_data)}\r\n"
        response += "Access-Control-Allow-Origin: *\r\n"
        response += "Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n"
        response += "Access-Control-Allow-Headers: Content-Type\r\n"
        response += "\r\n"
        response += json_data
        client_socket.send(response.encode())

    def handle_directory_listing(self, client_socket, path=None):
        if path is None:
            path = self.public_dir
            
        files = os.listdir(path)
        files_html = []
        
        for file in files:
            full_path = os.path.join(path, file)
            rel_path = os.path.relpath(full_path, self.public_dir)
            is_dir = os.path.isdir(full_path)
            size = os.path.getsize(full_path) if not is_dir else '-'
            mod_time = datetime.fromtimestamp(os.path.getmtime(full_path))
            
            files_html.append(f"""
                <tr>
                    <td><a href="/{rel_path}">{'📁' if is_dir else '📄'} {file}</a></td>
                    <td>{size}</td>
                    <td>{mod_time.strftime('%Y-%m-%d %H:%M:%S')}</td>
                </tr>
            """)

        content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Directory Listing</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                table {{ width: 100%; border-collapse: collapse; }}
                th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
                th {{ background-color: #f5f5f5; }}
                a {{ text-decoration: none; color: #0066cc; }}
                a:hover {{ text-decoration: underline; }}
            </style>
        </head>
        <body>
            <h2>Directory Listing</h2>
            <table>
                <tr>
                    <th>Name</th>
                    <th>Size</th>
                    <th>Modified</th>
                </tr>
                {''.join(files_html)}
            </table>
        </body>
        </html>
        """
        
        content = content.encode()
        response = f"HTTP/1.1 200 OK\r\n"
        response += f"Content-Type: text/html\r\n"
        response += f"Content-Length: {len(content)}\r\n"
        response += "\r\n"
        
        client_socket.send(response.encode())
        client_socket.send(content)

    def send_error(self, client_socket, code, message):
        response = f"HTTP/1.1 {code} {message}\r\n"
        response += "Content-Type: text/html\r\n"
        content = f"<h1>{code} {message}</h1>".encode()
        response += f"Content-Length: {len(content)}\r\n"
        response += "\r\n"
        client_socket.send(response.encode())
        client_socket.send(content)

    def log_request(self, method, path, status_code=200):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = {
            'timestamp': timestamp,
            'message': f'{method} {path} - {status_code}'
        }
        self.recent_logs.append(log_entry)
        print(f"[{timestamp}] {method} {path}")

    def handle_admin_login(self, client_socket, body_data):
        """Handle admin login requests"""
        try:
            data = json.loads(body_data.decode())
            username = data.get('username')
            password = data.get('password')
            
            if (username == self.admin_credentials['username'] and 
                self.verify_password(password, self.admin_credentials['password_hash'])):
                # Generate session token
                session_token = self.generate_session_token()
                self.admin_sessions[session_token] = time.time()
                
                self.send_json_response(client_socket, {
                    'status': 'success',
                    'session_token': session_token
                })
            else:
                self.send_json_response(client_socket, {
                    'status': 'error',
                    'message': 'Invalid credentials'
                })
        except Exception as e:
            self.send_json_response(client_socket, {
                'status': 'error',
                'message': str(e)
            })

    def serve_file(self, client_socket, file_path):
        """Serve a file to the client"""
        try:
            if os.path.exists(file_path) and os.path.isfile(file_path):
                with open(file_path, 'rb') as f:
                    content = f.read()
                
                content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
                
                response = f"HTTP/1.1 200 OK\r\n"
                response += f"Content-Type: {content_type}\r\n"
                response += f"Content-Length: {len(content)}\r\n"
                response += "Access-Control-Allow-Origin: *\r\n"  # Allow all origins
                response += "Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS\r\n"
                response += "Access-Control-Allow-Headers: Content-Type\r\n"
                response += "\r\n"
                
                client_socket.send(response.encode())
                client_socket.send(content)
            else:
                self.send_error(client_socket, 404, "File not found")
        except Exception as e:
            print(f"[!] Error serving file {file_path}: {e}")
            self.send_error(client_socket, 500, "Internal Server Error")

if __name__ == "__main__":
    # Your actual WiFi IP address
    wifi_ip = '192.168.1.5'  # Actual WiFi IP
    port = 8080
    
    print("\n[*] Starting server...")
    print(f"[*] Using WiFi IP: {wifi_ip}")
    
    try:
        # Create server instance that binds to all interfaces
        server = WebServer(host='0.0.0.0', port=port)
        print("\n[*] You can access the server at:")
        print("[*] Local machine:")
        print("    - http://localhost:8080")
        print("    - http://127.0.0.1:8080")
        print("\n[*] On your WiFi network:")
        print(f"    - http://{wifi_ip}:8080")
        print("\n[*] Important:")
        print("1. Make sure your phone is connected to the same WiFi network")
        print("2. Windows Defender Firewall must be OFF for the network")
        print("3. Try using Chrome or Firefox on your phone")
        server.start()
    except Exception as e:
        print(f"\n[!] Error: {e}")
        print("[!] Try running as administrator") 