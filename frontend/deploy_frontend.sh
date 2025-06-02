#!/bin/bash

# Frontend Deployment Script

set -euo pipefail

# Configuration
FRONTEND_PORT=${FRONTEND_PORT:-7860}
BACKEND_URL=${BACKEND_URL:-"http://localhost:5000"}
WORKERS=${WORKERS:-4}

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Set environment variables
export API_BASE_URL=$BACKEND_URL
export WS_URL="ws://$(echo $BACKEND_URL | sed 's/http:\/\///')"

# Create systemd service
cat > /etc/systemd/system/quantum-blockchain-frontend.service << EOF
[Unit]
Description=Quantum Blockchain Frontend
After=network.target

[Service]
Type=simple
User=blockchain
WorkingDirectory=/opt/quantum-blockchain/frontend
Environment="API_BASE_URL=$BACKEND_URL"
Environment="WS_URL=$WS_URL"
ExecStart=/usr/bin/python3 app.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
systemctl daemon-reload
systemctl enable quantum-blockchain-frontend
systemctl start quantum-blockchain-frontend

echo "Frontend deployed successfully!"
echo "Access at: http://localhost:$FRONTEND_PORT"