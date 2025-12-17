// Navigation
function showSection(sectionId) {
    console.log('Showing section:', sectionId); // Debug log
    
    // Hide all sections
    document.querySelectorAll('.section').forEach(section => {
        section.style.display = 'none';
    });
    
    // Show selected section
    const selectedSection = document.getElementById(sectionId);
    if (selectedSection) {
        selectedSection.style.display = 'block';
        
        // Update navigation highlighting
        document.querySelectorAll('.nav-links li').forEach(li => {
            li.classList.remove('active');
        });
        
        const navItem = document.querySelector(`.nav-links li[data-section="${sectionId}"]`);
        if (navItem) {
            navItem.classList.add('active');
        }

        // Load section-specific data
        if (sectionId === 'files') {
            updateFilesList();
        } else if (sectionId === 'chat') {
            updateMessages();
            // Start message updates
            if (messageUpdateInterval) clearInterval(messageUpdateInterval);
            messageUpdateInterval = setInterval(updateMessages, 3000);
        } else {
            // Clear message update interval when leaving chat
            if (messageUpdateInterval) {
                clearInterval(messageUpdateInterval);
            }
        }
    }
}

// Dashboard Updates
let startTime = Date.now();

function updateStats() {
    // Update server time
    const timeElement = document.getElementById('time');
    if (timeElement) {
        timeElement.textContent = new Date().toLocaleString();
    }

    // Fetch server stats
    fetch('/stats')
        .then(response => response.json())
        .then(stats => {
            // Update requests count
            const requestsElement = document.getElementById('requests');
            if (requestsElement) {
                requestsElement.textContent = stats.requests;
            }

            // Update active users
            const activeUsersElement = document.getElementById('activeUsers');
            if (activeUsersElement) {
                activeUsersElement.textContent = stats.active_users;
            }

            // Update uptime
            const uptimeElement = document.getElementById('uptime');
            if (uptimeElement) {
                const hours = Math.floor(stats.uptime / 3600);
                const minutes = Math.floor((stats.uptime % 3600) / 60);
                const seconds = stats.uptime % 60;
                uptimeElement.textContent = `${hours}h ${minutes}m ${seconds}s`;
            }

            // Update system status
            const cpuProgress = document.querySelector('#systemStatus .progress-bar:first-child .progress');
            const memoryProgress = document.querySelector('#systemStatus .progress-bar:last-child .progress');
            
            if (cpuProgress) {
                cpuProgress.style.width = `${stats.cpu_usage}%`;
            }
            if (memoryProgress) {
                memoryProgress.style.width = `${stats.memory_usage}%`;
            }
        })
        .catch(error => console.error('Error fetching stats:', error));
}

// Chat functionality
function sendMessage() {
    const messageInput = document.getElementById('message');
    const usernameInput = document.getElementById('username');
    
    if (!usernameInput?.value) {
        alert('Please enter a username');
        return;
    }
    
    if (!messageInput?.value) {
        alert('Please enter a message');
        return;
    }
    
    const message = {
        type: 'message',
        username: usernameInput.value,
        message: messageInput.value,
        timestamp: new Date().toLocaleTimeString()
    };
    
    fetch('/messages', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(message)
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        return response.json();
    })
    .then(data => {
        if (data.status === 'success') {
            messageInput.value = '';
            updateMessages();
        } else {
            throw new Error(data.message || 'Failed to send message');
        }
    })
    .catch(error => {
        console.error('Error sending message:', error);
        alert('Error sending message: ' + error.message);
    });
}

function updateMessages() {
    fetch('/messages', {
        method: 'GET',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        return response.json();
    })
    .then(data => {
        const messagesDiv = document.getElementById('messages');
        if (!messagesDiv) return;

        if (!data.messages || data.messages.length === 0) {
            messagesDiv.innerHTML = `
                <div class="message empty">
                    <p>No messages yet. Be the first to say hello!</p>
                </div>`;
        } else {
            messagesDiv.innerHTML = data.messages.map(msg => `
                <div class="message">
                    <div class="message-header">
                        <strong>${msg.username}</strong>
                        <span class="message-time">${msg.timestamp}</span>
                    </div>
                    <p class="message-text">${msg.message}</p>
                </div>
            `).join('');
            
            // Auto-scroll to bottom
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
    })
    .catch(error => {
        console.error('Error updating messages:', error);
        const messagesDiv = document.getElementById('messages');
        if (messagesDiv) {
            messagesDiv.innerHTML = `
                <div class="message error">
                    <p>Error loading messages: ${error.message}</p>
                </div>`;
        }
    });
}

// Auto-update messages every 5 seconds
let messageUpdateInterval;

// File Upload
const dragDrop = document.getElementById('dragDrop');
const fileInput = document.getElementById('fileInput');

if (dragDrop && fileInput) {
    dragDrop.addEventListener('click', () => fileInput.click());

    dragDrop.addEventListener('dragover', (e) => {
        e.preventDefault();
        dragDrop.style.borderColor = '#4f46e5'; // Use actual color instead of CSS variable
    });

    dragDrop.addEventListener('dragleave', () => {
        dragDrop.style.borderColor = '#e2e8f0';
    });

    dragDrop.addEventListener('drop', (e) => {
        e.preventDefault();
        dragDrop.style.borderColor = '#e2e8f0';
        handleFiles(e.dataTransfer.files);
    });

    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
}

function handleFiles(files) {
    if (!files || files.length === 0) {
        alert('No files selected');
        return;
    }
    
    // Show upload progress
    const filesList = document.getElementById('filesList');
    if (filesList) {
        filesList.innerHTML = `
            <div class="file-card uploading">
                <div class="file-icon">
                    <i class="fas fa-spinner fa-spin"></i>
                </div>
                <div class="file-info">
                    <span class="file-name">Uploading ${files.length} file(s)...</span>
                </div>
            </div>`;
    }

    // Process each file
    Array.from(files).forEach(file => {
        console.log(`Uploading file: ${file.name} (${file.type})`);
        
        const formData = new FormData();
        formData.append('file', file);
        
        fetch('/upload', {
            method: 'POST',
            body: formData,
            headers: {
                'Accept': 'application/json'
            }
        })
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`Server responded with status ${response.status}: ${text}`);
                });
            }
            return response.json();
        })
        .then(data => {
            console.log('Upload success:', data);
            if (data.status === 'success') {
                updateFilesList();
                // Show success message
                alert(data.message || 'File uploaded successfully!');
            } else {
                throw new Error(data.message || 'Upload failed');
            }
        })
        .catch(error => {
            console.error('Error uploading file:', error);
            alert(`Error uploading file: ${error.message}. Please try again.`);
            updateFilesList(); // Refresh the list anyway
        });
    });
}

function updateFilesList() {
    fetch('/files')
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`Server responded with status ${response.status}: ${text}`);
                });
            }
            return response.json();
        })
        .then(data => {
            const filesList = document.getElementById('filesList');
            if (filesList) {
                if (!data.files || data.files.length === 0) {
                    filesList.innerHTML = `
                        <div class="file-card empty">
                            <i class="fas fa-folder-open"></i>
                            <p>No files uploaded yet</p>
                        </div>`;
                } else {
                    filesList.innerHTML = data.files.map(file => {
                        // Determine file icon based on extension
                        let iconClass = 'fa-file';
                        const ext = file.name.split('.').pop().toLowerCase();
                        
                        if (['jpg', 'jpeg', 'png', 'gif', 'bmp', 'svg'].includes(ext)) {
                            iconClass = 'fa-file-image';
                        } else if (['pdf'].includes(ext)) {
                            iconClass = 'fa-file-pdf';
                        } else if (['doc', 'docx'].includes(ext)) {
                            iconClass = 'fa-file-word';
                        } else if (['xls', 'xlsx'].includes(ext)) {
                            iconClass = 'fa-file-excel';
                        } else if (['ppt', 'pptx'].includes(ext)) {
                            iconClass = 'fa-file-powerpoint';
                        } else if (['zip', 'rar', '7z'].includes(ext)) {
                            iconClass = 'fa-file-archive';
                        } else if (['mp3', 'wav', 'ogg'].includes(ext)) {
                            iconClass = 'fa-file-audio';
                        } else if (['mp4', 'avi', 'mov', 'wmv'].includes(ext)) {
                            iconClass = 'fa-file-video';
                        } else if (['txt', 'log'].includes(ext)) {
                            iconClass = 'fa-file-alt';
                        } else if (['html', 'css', 'js', 'py', 'java', 'c', 'cpp'].includes(ext)) {
                            iconClass = 'fa-file-code';
                        }

                        // Format file size
                        const size = formatFileSize(file.size);
                        
                        return `
                        <div class="file-card">
                            <div class="file-icon">
                                <i class="fas ${iconClass}"></i>
                            </div>
                            <div class="file-info">
                                <div class="file-details">
                                    <span class="file-name">${file.name}</span>
                                    <span class="file-meta">
                                        ${size} • ${file.modified}
                                    </span>
                                </div>
                                <div class="file-actions">
                                    <a href="/uploads/${file.name}" download title="Download">
                                        <i class="fas fa-download"></i>
                                    </a>
                                    <button onclick="deleteFile('${file.name}')" title="Delete">
                                        <i class="fas fa-trash"></i>
                                    </button>
                                </div>
                            </div>
                        </div>
                    `}).join('');
                }
            }
        })
        .catch(error => {
            console.error('Error updating files list:', error);
            const filesList = document.getElementById('filesList');
            if (filesList) {
                filesList.innerHTML = `
                    <div class="file-card error">
                        <i class="fas fa-exclamation-circle"></i>
                        <p>Error loading files: ${error.message}</p>
                    </div>`;
            }
        });
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function deleteFile(filename) {
    if (confirm(`Are you sure you want to delete ${filename}?`)) {
        fetch(`/delete-file/${encodeURIComponent(filename)}`, {
            method: 'DELETE'
        })
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`Server responded with status ${response.status}: ${text}`);
                });
            }
            return response.json();
        })
        .then(data => {
            if (data.status === 'success') {
                updateFilesList();
                alert(data.message || 'File deleted successfully!');
            } else {
                throw new Error(data.message || 'Delete failed');
            }
        })
        .catch(error => {
            console.error('Error deleting file:', error);
            alert(`Error deleting file: ${error.message}`);
            updateFilesList(); // Refresh the list anyway
        });
    }
}

// Monitor Charts
let requestsChart, resourceChart;
const requestsData = [];
const cpuData = [];
const memoryData = [];

function initializeCharts() {
    const chartOptions = {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
            duration: 750,
            easing: 'easeInOutQuart'
        },
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            x: {
                grid: {
                    display: false
                }
            },
            y: {
                beginAtZero: true,
                grid: {
                    color: '#e5e7eb'
                }
            }
        }
    };

    // Requests Chart
    const requestsCtx = document.getElementById('requestsChart').getContext('2d');
    requestsChart = new Chart(requestsCtx, {
        type: 'line',
        data: {
            labels: Array(10).fill(''),
            datasets: [{
                label: 'Requests/min',
                data: Array(10).fill(0),
                borderColor: '#4f46e5',
                backgroundColor: '#4f46e520',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            ...chartOptions,
            scales: {
                ...chartOptions.scales,
                y: {
                    ...chartOptions.scales.y,
                    max: 100
                }
            }
        }
    });

    // Resource Usage Chart
    const resourceCtx = document.getElementById('resourceChart').getContext('2d');
    resourceChart = new Chart(resourceCtx, {
        type: 'line',
        data: {
            labels: Array(10).fill(''),
            datasets: [{
                label: 'CPU Usage',
                data: Array(10).fill(0),
                borderColor: '#10b981',
                backgroundColor: '#10b98120',
                tension: 0.4,
                fill: true
            }, {
                label: 'Memory Usage',
                data: Array(10).fill(0),
                borderColor: '#f59e0b',
                backgroundColor: '#f59e0b20',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            ...chartOptions,
            scales: {
                ...chartOptions.scales,
                y: {
                    ...chartOptions.scales.y,
                    max: 100,
                    ticks: {
                        callback: value => `${value}%`
                    }
                }
            }
        }
    });
}

function updateMonitoringData() {
    fetch('/monitor')
        .then(response => response.json())
        .then(data => {
            const now = new Date().toLocaleTimeString();
            
            // Update charts
            [requestsChart, resourceChart].forEach(chart => {
                chart.data.labels.shift();
                chart.data.labels.push(now);
            });

            // Update requests chart
            requestsChart.data.datasets[0].data.shift();
            requestsChart.data.datasets[0].data.push(data.requests_per_minute);
            requestsChart.update('none'); // Update without animation

            // Update resource chart
            resourceChart.data.datasets[0].data.shift();
            resourceChart.data.datasets[0].data.push(data.cpu_usage);
            resourceChart.data.datasets[1].data.shift();
            resourceChart.data.datasets[1].data.push(data.memory_usage);
            resourceChart.update('none'); // Update without animation

            // Update active connections
            const connectionsList = document.getElementById('activeConnections');
            if (data.active_connections.length === 0) {
                connectionsList.innerHTML = `
                    <div class="connection-item">
                        <span>No active connections</span>
                        <span>-</span>
                    </div>`;
            } else {
                connectionsList.innerHTML = data.active_connections.map(conn => `
                    <div class="connection-item">
                        <span>${conn.ip}:${conn.port}</span>
                        <span>${conn.duration}s</span>
                    </div>
                `).join('');
            }

            // Update server logs
            const logsContainer = document.getElementById('serverLogs');
            data.recent_logs.forEach(log => {
                const logEntry = document.createElement('div');
                logEntry.className = 'log-entry';
                logEntry.innerHTML = `
                    <span class="log-time">[${log.timestamp}]</span>
                    <span class="log-message">${log.message}</span>
                `;
                logsContainer.appendChild(logEntry);
                
                // Keep only last 100 logs
                while (logsContainer.children.length > 100) {
                    logsContainer.removeChild(logsContainer.firstChild);
                }
            });
            
            // Auto-scroll logs to bottom
            logsContainer.scrollTop = logsContainer.scrollHeight;
        })
        .catch(error => console.error('Error updating monitoring data:', error));
}

// Settings functionality
function loadSettings() {
    fetch('/settings')
        .then(response => response.json())
        .then(settings => {
            // Update General Settings
            document.getElementById('serverPort').value = settings.port || 8080;
            document.getElementById('maxConnections').value = settings.maxConnections || 10;
            document.getElementById('uploadLimit').value = settings.uploadLimit || 100;

            // Update Security Settings
            document.getElementById('enableCors').checked = settings.enableCors !== false;
            document.getElementById('allowFileUpload').checked = settings.allowFileUpload !== false;
            document.getElementById('enableLogging').checked = settings.enableLogging !== false;
            document.getElementById('allowedIPs').value = settings.allowedIPs?.join('\n') || '';

            // Update Advanced Settings
            document.getElementById('requestTimeout').value = settings.requestTimeout || 30;
            document.getElementById('bufferSize').value = settings.bufferSize || 8;
            document.getElementById('enableCompression').checked = settings.enableCompression !== false;
        })
        .catch(error => {
            console.error('Error loading settings:', error);
            showSettingsFeedback('error', 'Failed to load settings');
        });
}

function saveSettings(formId) {
    const form = document.getElementById(formId);
    const formData = new FormData(form);
    const settings = {};

    // Convert FormData to object
    for (let [key, value] of formData.entries()) {
        if (key === 'allowedIPs') {
            // Split IPs into array and filter empty lines
            settings[key] = value.split('\n').filter(ip => ip.trim());
        } else if (form.elements[key].type === 'checkbox') {
            settings[key] = form.elements[key].checked;
        } else if (form.elements[key].type === 'number') {
            settings[key] = parseInt(value, 10);
        } else {
            settings[key] = value;
        }
    }

    fetch('/settings', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            type: formId,
            settings: settings
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.status === 'success') {
            showSettingsFeedback('success', 'Settings saved successfully');
        } else {
            throw new Error(data.message || 'Failed to save settings');
        }
    })
    .catch(error => {
        console.error('Error saving settings:', error);
        showSettingsFeedback('error', error.message);
    });
}

function showSettingsFeedback(type, message) {
    const feedbackDiv = document.createElement('div');
    feedbackDiv.className = `settings-feedback ${type}`;
    feedbackDiv.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'}"></i>
        <span>${message}</span>
    `;

    // Find the form that triggered the feedback
    const activeForm = document.querySelector('.settings-form:focus-within');
    if (activeForm) {
        // Remove any existing feedback
        const existingFeedback = activeForm.querySelector('.settings-feedback');
        if (existingFeedback) {
            existingFeedback.remove();
        }
        
        // Add new feedback
        activeForm.appendChild(feedbackDiv);
        
        // Remove feedback after 3 seconds
        setTimeout(() => {
            feedbackDiv.remove();
        }, 3000);
    }
}

// Network Settings functionality
function updateNetworkInterfaces() {
    fetch('/network-info')
        .then(response => response.json())
        .then(data => {
            const interfacesDiv = document.getElementById('networkInterfaces');
            const interfaceSelect = document.getElementById('selectedInterface');
            
            if (!interfacesDiv || !interfaceSelect) return;

            // Clear existing content
            interfacesDiv.innerHTML = '';
            interfaceSelect.innerHTML = '<option value="">Select an interface</option>';

            // Add interfaces to both the display and select
            Object.entries(data.interfaces).forEach(([name, info]) => {
                // Add to visual display
                const interfaceDiv = document.createElement('div');
                interfaceDiv.className = `network-interface ${name === data.selectedInterface ? 'selected' : ''}`;
                interfaceDiv.innerHTML = `
                    <div class="interface-name">
                        <span class="interface-status ${info.ip ? 'active' : 'inactive'}"></span>
                        ${name}
                    </div>
                    <div class="interface-details">
                        <div>
                            <span>IP:</span> 
                            ${info.ip || 'Not available'}
                            ${info.ip ? `
                                <button class="copy-button" onclick="copyToClipboard('${info.ip}')">
                                    <i class="fas fa-copy"></i>
                                </button>
                            ` : ''}
                        </div>
                        <div><span>Netmask:</span> ${info.netmask || 'Not available'}</div>
                        <div><span>Broadcast:</span> ${info.broadcast || 'Not available'}</div>
                    </div>
                `;
                interfacesDiv.appendChild(interfaceDiv);

                // Add to select dropdown
                const option = document.createElement('option');
                option.value = name;
                option.text = `${name} (${info.ip || 'No IP'})`;
                option.selected = name === data.selectedInterface;
                interfaceSelect.appendChild(option);
            });
        })
        .catch(error => {
            console.error('Error fetching network interfaces:', error);
            const interfacesDiv = document.getElementById('networkInterfaces');
            if (interfacesDiv) {
                interfacesDiv.innerHTML = `
                    <div class="network-interface error">
                        <div class="interface-name">Error</div>
                        <div class="interface-details">
                            Failed to load network interfaces: ${error.message}
                        </div>
                    </div>
                `;
            }
        });
}

function copyToClipboard(text) {
    navigator.clipboard.writeText(text)
        .then(() => {
            // Show a brief success message
            const tooltip = document.createElement('div');
            tooltip.className = 'copy-tooltip';
            tooltip.textContent = 'Copied!';
            document.body.appendChild(tooltip);
            
            setTimeout(() => {
                tooltip.remove();
            }, 2000);
        })
        .catch(err => {
            console.error('Failed to copy text:', err);
            alert('Failed to copy to clipboard');
        });
}

// Theme functionality
function toggleTheme() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    
    // Update theme toggle icon
    const themeToggle = document.querySelector('.theme-toggle i');
    if (themeToggle) {
        themeToggle.className = `fas fa-${newTheme === 'dark' ? 'moon' : 'sun'}`;
    }
}

// IP Configuration
function setCustomIp() {
    const ipInput = document.getElementById('customIp');
    const ip = ipInput.value.trim();
    
    // Validate IP address format
    const ipPattern = /^(\d{1,3}\.){3}\d{1,3}$/;
    if (!ipPattern.test(ip)) {
        showSettingsFeedback('error', 'Please enter a valid IP address');
        return;
    }
    
    // Validate IP address values
    const parts = ip.split('.');
    const validParts = parts.every(part => {
        const num = parseInt(part, 10);
        return num >= 0 && num <= 255;
    });
    
    if (!validParts) {
        showSettingsFeedback('error', 'IP address values must be between 0 and 255');
        return;
    }

    fetch('/network-info', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ customIp: ip })
    })
    .then(response => response.json())
    .then(data => {
        if (data.status === 'success') {
            showSettingsFeedback('success', 'IP address updated successfully');
            updateNetworkInterfaces();
        } else {
            throw new Error(data.message || 'Failed to update IP address');
        }
    })
    .catch(error => {
        console.error('Error updating IP:', error);
        showSettingsFeedback('error', error.message);
    });
}

// Initialize when the page loads
document.addEventListener('DOMContentLoaded', () => {
    console.log('Page loaded'); // Debug log
    
    // Add click events to navigation items
    document.querySelectorAll('.nav-links li').forEach(li => {
        li.addEventListener('click', () => {
            const sectionId = li.getAttribute('data-section');
            console.log('Nav click:', sectionId); // Debug log
            showSection(sectionId);
        });
    });

    // Initialize chat functionality
    const sendButton = document.querySelector('.send-button');
    const messageInput = document.getElementById('message');
    if (sendButton && messageInput) {
        sendButton.addEventListener('click', sendMessage);
        messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                sendMessage();
            }
        });
    }

    // Initialize theme
    const savedTheme = localStorage.getItem('theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    const themeToggle = document.getElementById('themeToggle');
    if (themeToggle) {
        themeToggle.innerHTML = `<i class="fas fa-${savedTheme === 'dark' ? 'moon' : 'sun'}"></i>`;
        themeToggle.addEventListener('click', toggleTheme);
    }

    // Show dashboard by default
    showSection('dashboard');
    
    // Start periodic updates
    updateStats();
    setInterval(updateStats, 1000); // Update stats every second

    // Initialize charts if on monitor section
    if (document.getElementById('monitor')) {
        initializeCharts();
        updateMonitoringData();
        setInterval(updateMonitoringData, 5000); // Update every 5 seconds
    }

    // Load settings if on settings section
    if (document.getElementById('settings')) {
        loadSettings();
        // Add submit event listeners to settings forms
        document.querySelectorAll('.settings-form').forEach(form => {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                saveSettings(form.id);
            });
        });
    }
}); 