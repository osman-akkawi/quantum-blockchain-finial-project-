import gradio as gr
import requests
import json
import time
import asyncio
import websocket
import threading
from datetime import datetime, timedelta
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, List, Any, Optional, Tuple
import qrcode
from PIL import Image
import io
import base64
import os
from dataclasses import dataclass
import logging
from functools import lru_cache
import hashlib
import random  # ✅ Added missing import

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:5000")
WS_URL = os.getenv("WS_URL", "ws://localhost:5000")
REFRESH_INTERVAL = 5  # seconds

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Custom CSS for professional appearance
CUSTOM_CSS = """
<style>
    /* Global Styles */
    .gradio-container {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
        max-width: 1400px !important;
        margin: 0 auto !important;
    }
    /* Header Styles */
    .header-container {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 2rem;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    .stats-card {
        background: white;
        border-radius: 8px;
        padding: 1.5rem;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
        border: 1px solid #e5e7eb;
        transition: all 0.3s ease;
    }
    .stats-card:hover {
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
        transform: translateY(-2px);
    }
    .status-badge {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 9999px;
        font-size: 0.875rem;
        font-weight: 500;
    }
    .status-success {
        background-color: #10b981;
        color: white;
    }
    .status-pending {
        background-color: #f59e0b;
        color: white;
    }
    .status-failed {
        background-color: #ef4444;
        color: white;
    }
    /* Button Styles */
    .primary-button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white !important;
        border: none !important;
        padding: 0.75rem 1.5rem !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        transition: all 0.3s ease !important;
    }
    .primary-button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4) !important;
    }
    /* Table Styles */
    .dataframe {
        border: none !important;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05) !important;
    }
    .dataframe thead th {
        background-color: #f3f4f6 !important;
        font-weight: 600 !important;
        text-transform: uppercase !important;
        font-size: 0.75rem !important;
        letter-spacing: 0.05em !important;
    }
    /* Card Styles */
    .feature-card {
        background: white;
        border-radius: 12px;
        padding: 2rem;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
        border: 1px solid #e5e7eb;
        margin-bottom: 1rem;
    }
    /* Animation */
    @keyframes pulse {
        0% {
            opacity: 1;
        }
        50% {
            opacity: 0.5;
        }
        100% {
            opacity: 1;
        }
    }
    .loading {
        animation: pulse 2s infinite;
    }
    /* Dark mode support */
    @media (prefers-color-scheme: dark) {
        .stats-card, .feature-card {
            background: #1f2937;
            border-color: #374151;
            color: #f9fafb;
        }
    }
</style>
"""

@dataclass
class WalletData:
    """Wallet data structure"""
    address: str
    balance: float
    wif: Optional[str] = None
    proofs: Optional[Dict[str, str]] = None


class BlockchainAPI:
    """API client for blockchain backend"""
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.token = None

    def login(self, username: str, password: str) -> Tuple[bool, str]:
        """Login to get JWT token"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/auth/login",
                json={"username": username, "password": password}
            )
            if response.status_code == 200:
                data = response.json()
                self.token = data['data']['token']
                self.session.headers.update({'Authorization': f'Bearer {self.token}'})
                return True, "Login successful"
            else:
                return False, response.json().get('error', 'Login failed')
        except Exception as e:
            logger.error(f"Login error: {e}")
            return False, str(e)

    def get_blockchain_info(self) -> Optional[Dict[str, Any]]:
        """Get blockchain information"""
        try:
            response = self.session.get(f"{self.base_url}/api/blockchain/info")
            if response.status_code == 200:
                return response.json()['data']
            return None
        except Exception as e:
            logger.error(f"Error getting blockchain info: {e}")
            return None

    def get_blocks(self, page: int = 1, limit: int = 10) -> Optional[Dict[str, Any]]:
        """Get blocks with pagination"""
        try:
            response = self.session.get(
                f"{self.base_url}/api/blocks",
                params={"page": page, "limit": limit}
            )
            if response.status_code == 200:
                return response.json()['data']
            return None
        except Exception as e:
            logger.error(f"Error getting blocks: {e}")
            return None

    def create_wallet(self) -> Optional[WalletData]:
        """Create new wallet"""
        try:
            response = self.session.post(f"{self.base_url}/api/wallet/create")
            if response.status_code == 200:
                data = response.json()['data']
                return WalletData(
                    address=data['address'],
                    balance=data.get('balance', 0),
                    wif=data.get('wif'),  # Use proper WIF format instead of hex private_key
                    proofs=data.get('proofs')
                )
            return None
        except Exception as e:
            logger.error(f"Error creating wallet: {e}")
            return None
    
    def import_wallet(self, wif: str, proofs: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Import wallet with WIF and proofs"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/wallet/import",
                json={
                    "wif": wif,
                    "proofs": proofs
                }
            )
            if response.status_code == 200:
                return response.json()['data']
            else:
                return {
                    'success': False,
                    'error': response.json().get('error', 'Import failed')
                }
        except Exception as e:
            logger.error(f"Error importing wallet: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def regenerate_proofs(self, wif: str, address: str) -> Dict[str, Any]:
        """Regenerate wallet authentication proofs"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/wallet/proofs/regenerate",
                json={
                    "wif": wif,
                    "address": address
                }
            )
            if response.status_code == 200:
                return response.json()['data']
            else:
                return {
                    'success': False,
                    'error': response.json().get('error', 'Failed to regenerate proofs')
                }
        except Exception as e:
            logger.error(f"Error regenerating proofs: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def get_balance(self, address: str) -> Optional[float]:
        """Get wallet balance"""
        try:
            response = self.session.get(f"{self.base_url}/api/wallet/{address}/balance")
            if response.status_code == 200:
                return response.json()['data']['balance']
            return None
        except Exception as e:
            logger.error(f"Error getting balance: {e}")
            return None

    def send_transaction(self, from_address: str, to_address: str, amount: float,
                         wif: str, proofs: Dict[str, str], fee: float = 0.001) -> Tuple[bool, str]:
        """Send transaction"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/transactions/send",
                json={
                    "from_address": from_address,
                    "to_address": to_address,
                    "amount": amount,
                    "fee": fee,
                    "private_key": wif,  # API still expects private_key field but we pass WIF
                    "proofs": proofs
                }
            )
            if response.status_code == 200:
                data = response.json()['data']
                return True, f"Transaction sent! Hash: {data['transaction_hash']}"
            else:
                return False, response.json().get('error', 'Transaction failed')
        except Exception as e:
            logger.error(f"Error sending transaction: {e}")
            return False, str(e)

    def get_transaction_history(self, address: str) -> Optional[List[Dict[str, Any]]]:
        """Get transaction history for address"""
        try:
            response = self.session.get(f"{self.base_url}/api/transactions/{address}")
            if response.status_code == 200:
                return response.json()['data']['transactions']
            return None
        except Exception as e:
            logger.error(f"Error getting transaction history: {e}")
            return None

    def get_mining_stats(self) -> Optional[Dict[str, Any]]:
        """Get mining statistics"""
        try:
            response = self.session.get(f"{self.base_url}/api/mining/stats")
            if response.status_code == 200:
                return response.json()['data']
            return None
        except Exception as e:
            logger.error(f"Error getting mining stats: {e}")
            return None

    def start_mining(self, address: str) -> Tuple[bool, str]:
        """Start mining"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/mining/start",
                json={"address": address}
            )
            if response.status_code == 200:
                return True, "Mining started successfully"
            else:
                return False, response.json().get('error', 'Failed to start mining')
        except Exception as e:
            logger.error(f"Error starting mining: {e}")
            return False, str(e)

    def stop_mining(self) -> Tuple[bool, str]:
        """Stop mining"""
        try:
            response = self.session.post(f"{self.base_url}/api/mining/stop")
            if response.status_code == 200:
                return True, "Mining stopped"
            else:
                return False, response.json().get('error', 'Failed to stop mining')
        except Exception as e:
            logger.error(f"Error stopping mining: {e}")
            return False, str(e)


class BlockchainMonitor:
    """Real-time blockchain monitoring"""
    def __init__(self, api: BlockchainAPI):
        self.api = api
        self.running = False
        self.callbacks = []
        self.latest_data = {}

    def add_callback(self, callback):
        """Add callback for updates"""
        self.callbacks.append(callback)

    def start(self):
        """Start monitoring"""
        self.running = True
        threading.Thread(target=self._monitor_loop, daemon=True).start()

    def stop(self):
        """Stop monitoring"""
        self.running = False

    def _monitor_loop(self):
        """Main monitoring loop"""
        while self.running:
            try:
                # Get latest blockchain info
                info = self.api.get_blockchain_info()
                if info:
                    self.latest_data['info'] = info
                # Get latest blocks
                blocks = self.api.get_blocks(page=1, limit=5)
                if blocks:
                    self.latest_data['blocks'] = blocks
                # Get mining stats
                mining_stats = self.api.get_mining_stats()
                if mining_stats:
                    self.latest_data['mining'] = mining_stats
                # Notify callbacks
                for callback in self.callbacks:
                    callback(self.latest_data)
            except Exception as e:
                logger.error(f"Monitor error: {e}")
            time.sleep(REFRESH_INTERVAL)


# Initialize API client
api = BlockchainAPI(API_BASE_URL)
monitor = BlockchainMonitor(api)

# State management
current_wallet = None
logged_in = False


def create_header() -> str:
    """Create header HTML"""
    return f"""
    {CUSTOM_CSS}
    <div class="header-container">
        <h1 style="margin: 0; font-size: 2.5rem; font-weight: 700;">⚡ Quantum Blockchain</h1>
        <p style="margin: 0.5rem 0 0 0; opacity: 0.9;">Enterprise-Grade Blockchain with 5D Authentication</p>
    </div>
    """


def format_number(num: float, decimals: int = 2) -> str:
    """Format number with thousands separator"""
    return f"{num:,.{decimals}f}"


def format_hash(hash_str: str, length: int = 16) -> str:
    """Format hash for display"""
    if not hash_str or hash_str == "Not available":
        return "Not available"
    if len(hash_str) <= length:
        return hash_str
    return f"{hash_str[:length]}..."


def generate_qr_code(data: str) -> Image.Image:
    """Generate QR code"""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert QRCode image to standard PIL Image
    if hasattr(qr_img, 'convert'):
        # If it's already a PIL-compatible image, convert it
        pil_img = qr_img.convert('RGB')
    else:
        # Create a new PIL image and paste the QR code
        pil_img = Image.new('RGB', qr_img.size, 'white')
        pil_img.paste(qr_img)
    
    return pil_img


def create_placeholder_image() -> Image.Image:
    """Create a placeholder image when QR generation fails"""
    from PIL import Image, ImageDraw, ImageFont
    
    # Create a simple placeholder image
    img = Image.new('RGB', (200, 200), color='lightgray')
    draw = ImageDraw.Draw(img)
    
    # Add text to indicate it's a placeholder
    try:
        # Try to use a default font, fall back to basic if not available
        font = ImageFont.load_default()
    except:
        font = None
    
    text = "QR Code\nNot Available"
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    # Center the text
    x = (200 - text_width) // 2
    y = (200 - text_height) // 2
    
    draw.text((x, y), text, fill='black', font=font, align='center')
    
    return img


# Dashboard Tab
def create_dashboard_tab():
    """Create dashboard interface"""
    def update_dashboard():
        """Update dashboard with latest data"""
        info = api.get_blockchain_info()
        if not info:
            return [
                "No data available",
                pd.DataFrame(),
                go.Figure(),
                go.Figure()
            ]
        # Stats display
        stats_html = f"""
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
            <div class="stats-card">
                <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Chain Height</h3>
                <p style="margin: 0.5rem 0; font-size: 2rem; font-weight: 700;">{format_number(info['height'], 0)}</p>
            </div>
            <div class="stats-card">
                <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Total Supply</h3>
                <p style="margin: 0.5rem 0; font-size: 2rem; font-weight: 700;">{format_number(info['total_supply'])}</p>
            </div>
            <div class="stats-card">
                <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Difficulty</h3>
                <p style="margin: 0.5rem 0; font-size: 2rem; font-weight: 700;">{info['difficulty']}</p>
            </div>
            <div class="stats-card">
                <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Mempool Size</h3>
                <p style="margin: 0.5rem 0; font-size: 2rem; font-weight: 700;">{info['mempool_size']}</p>
            </div>
        </div>
        """
        # Recent blocks table
        blocks_data = api.get_blocks(page=1, limit=10)
        blocks_df = pd.DataFrame()
        if blocks_data and blocks_data.get('blocks'):
            blocks_list = []
            for block in blocks_data['blocks']:
                blocks_list.append({
                    'Height': block['height'],
                    'Hash': format_hash(block['hash']),
                    'Timestamp': datetime.fromtimestamp(block['timestamp']).strftime('%Y-%m-%d %H:%M:%S'),
                    'Transactions': block['tx_count'],
                    'Size': f"{block['size'] / 1024:.2f} KB"
                })
            blocks_df = pd.DataFrame(blocks_list)
        # Create charts
        # Block time chart
        block_times = []
        if blocks_data and len(blocks_data['blocks']) > 1:
            blocks = blocks_data['blocks']
            for i in range(1, len(blocks)):
                time_diff = blocks[i-1]['timestamp'] - blocks[i]['timestamp']
                block_times.append({
                    'Height': blocks[i]['height'],
                    'Time': time_diff
                })
        block_time_fig = go.Figure()
        if block_times:
            df_times = pd.DataFrame(block_times)
            block_time_fig.add_trace(go.Scatter(
                x=df_times['Height'],
                y=df_times['Time'],
                mode='lines+markers',
                name='Block Time',
                line=dict(color='#667eea', width=2),
                marker=dict(size=8)
            ))
        block_time_fig.update_layout(
            title="Block Time (seconds)",
            xaxis_title="Block Height",
            yaxis_title="Time (s)",
            hovermode='x unified',
            height=300
        )
        # Transaction volume chart
        tx_volume_fig = go.Figure()
        if blocks_data and blocks_data.get('blocks'):
            heights = [b['height'] for b in blocks_data['blocks']]
            tx_counts = [b['tx_count'] for b in blocks_data['blocks']]
            tx_volume_fig.add_trace(go.Bar(
                x=heights,
                y=tx_counts,
                name='Transactions',
                marker=dict(color='#764ba2')
            ))
        tx_volume_fig.update_layout(
            title="Transaction Volume by Block",
            xaxis_title="Block Height",
            yaxis_title="Transaction Count",
            height=300
        )
        return [stats_html, blocks_df, block_time_fig, tx_volume_fig]

    with gr.Column():
        gr.HTML(create_header())
        with gr.Row():
            refresh_btn = gr.Button("🔄 Refresh", variant="primary")
        stats_display = gr.HTML()
        with gr.Row():
            with gr.Column(scale=2):
                blocks_table = gr.DataFrame(
                    label="Recent Blocks",
                    interactive=False
                )
        with gr.Row():
            with gr.Column():
                block_time_chart = gr.Plot(label="Block Time Analysis")
            with gr.Column():
                tx_volume_chart = gr.Plot(label="Transaction Volume")
        # Auto-refresh
        def auto_refresh():
            while True:
                yield update_dashboard()
                time.sleep(REFRESH_INTERVAL)
        refresh_btn.click(
            fn=update_dashboard,
            outputs=[stats_display, blocks_table, block_time_chart, tx_volume_chart]
        )
        # Initial load
        stats_display.value = update_dashboard()[0]


# Wallet Tab
def create_wallet_tab():
    """Create wallet interface"""
    def create_new_wallet():
        """Create new wallet"""
        wallet = api.create_wallet()
        if wallet:
            global current_wallet
            current_wallet = wallet
            # Generate QR codes
            address_qr = generate_qr_code(wallet.address)
            # Format wallet info
            wallet_info = f"""
            <div class="feature-card">
                <h3>✅ Wallet Created Successfully!</h3>
                <div style="background: #f3f4f6; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                    <p><strong>Address:</strong> <code>{wallet.address}</code></p>
                    <p><strong>Balance:</strong> {wallet.balance} QBC</p>
                    <p><strong>Security Level:</strong> Maximum (5D Authentication)</p>
                </div>
                <div style="background: #fef3c7; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                    <p><strong>⚠️ Important:</strong> Save your private key securely. It cannot be recovered!</p>
                </div>
            </div>
            """
            # Private key display (hidden by default)
            private_key_info = f"""
            <div style="background: #fee2e2; padding: 1rem; border-radius: 8px;">
                <p><strong>Private Key:</strong></p>
                <code style="word-break: break-all;">{wallet.wif or 'Not available'}</code>
            </div>
            """
            # 5D Authentication proofs (full display)
            proofs = wallet.proofs or {}
            proofs_info = f"""
            <div class="feature-card">
                <h4>5D Authentication Proofs</h4>
                <ul style="list-style: none; padding: 0;">
                    <li style="margin-bottom: 10px;"><strong>Knowledge:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('0', 'Not available')}</code></li>
                    <li style="margin-bottom: 10px;"><strong>Temporal:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('1', 'Not available')}</code></li>
                    <li style="margin-bottom: 10px;"><strong>Network:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('2', 'Not available')}</code></li>
                    <li style="margin-bottom: 10px;"><strong>Behavioral:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('3', 'Not available')}</code></li>
                    <li style="margin-bottom: 10px;"><strong>Contextual:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('4', 'Not available')}</code></li>
                </ul>
            </div>
            """
            return wallet_info, private_key_info, proofs_info, address_qr, "Wallet created successfully!"
        else:
            # Create a placeholder image when wallet creation fails
            placeholder_qr = create_placeholder_image()
            error_info = """
            <div style="background: #fee2e2; padding: 1rem; border-radius: 8px;">
                <h3>❌ Wallet Creation Failed</h3>
                <p>Unable to connect to the blockchain backend. Please ensure the backend server is running.</p>
            </div>
            """
            return error_info, "Backend connection failed", "Backend connection failed", placeholder_qr, "Failed to create wallet - Backend not available"

    def check_balance(address: str):
        """Check wallet balance"""
        if not address:
            return "Please enter an address"
        balance = api.get_balance(address)
        if balance is not None:
            return f"""
            <div class="stats-card">
                <h3>Wallet Balance</h3>
                <p style="font-size: 2rem; font-weight: 700;">{format_number(balance)} QBC</p>
                <p style="color: #6b7280;">Address: {format_hash(address, 20)}</p>
            </div>
            """
        return "Failed to get balance"

    def get_transaction_history(address: str):
        """Get transaction history"""
        if not address:
            return pd.DataFrame()
        transactions = api.get_transaction_history(address)
        if transactions:
            tx_list = []
            for tx in transactions:
                tx_list.append({
                    'Hash': format_hash(tx['txid']),
                    'Direction': tx.get('direction', 'unknown'),
                    'Amount': f"{tx['amount']:.8f}",
                    'Fee': f"{tx.get('fee', 0):.8f}",
                    'Status': tx.get('status', 'pending'),
                    'Timestamp': datetime.fromtimestamp(tx['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
                })
            return pd.DataFrame(tx_list)
        return pd.DataFrame()

    def create_wallet_backup(wif: str, address: str, proofs_text: str):
        """Create wallet backup file with automatic proof retrieval"""
        if not wif or not address:
            return None, "Please provide WIF and address"
        
        try:
            # First, try to regenerate/retrieve proofs automatically
            proofs = {}
            
            # Try to get proofs from the API
            try:
                result = api.regenerate_proofs(wif, address)
                if result.get('success') and result.get('proofs'):
                    proofs = result.get('proofs', {})
                    print(f"Retrieved proofs from API: {proofs}")
            except Exception as api_error:
                print(f"API proof retrieval failed: {api_error}")
            
            # If API failed or returned empty proofs, try to parse from text area
            if not proofs or all(not v for v in proofs.values()):
                if proofs_text:
                    lines = proofs_text.strip().split('\n')
                    for line in lines:
                        if ':' in line:
                            key, value = line.split(':', 1)
                            key = key.strip().lower()
                            value = value.strip()
                            if 'knowledge' in key:
                                proofs['1'] = value
                            elif 'temporal' in key:
                                proofs['2'] = value
                            elif 'network' in key:
                                proofs['3'] = value
                            elif 'behavioral' in key:
                                proofs['4'] = value
                            elif 'contextual' in key:
                                proofs['5'] = value
            
            # Ensure all proof dimensions are present
            for i in range(1, 6):
                if str(i) not in proofs:
                    proofs[str(i)] = ""
            
            # Get additional wallet information
            balance = api.get_balance(address) or 0
            
            backup_data = {
                'wallet_type': '5D_Quantum_Wallet',
                'version': '2.0',
                'timestamp': time.time(),
                'address': address,
                'wif': wif,
                'balance': balance,
                'proofs': proofs,
                'proof_dimensions': {
                    '0': 'Knowledge Proof',
                    '1': 'Temporal Proof',
                    '2': 'Network Proof',
                    '3': 'Behavioral Proof',
                    '4': 'Contextual Proof'
                },
                'security_level': 'Maximum (5D Authentication)',
                'backup_created': datetime.now().isoformat(),
                'backup_method': 'automatic' if any(proofs.values()) else 'manual'
            }
            
            # Create backup filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"wallet_backup_{address[:8]}_{timestamp}.json"
            
            # Save backup file
            backup_content = json.dumps(backup_data, indent=2)
            
            # Write to temporary file for download
            backup_path = f"temp_{filename}"
            with open(backup_path, 'w') as f:
                f.write(backup_content)
            
            # Create status message
            proof_count = sum(1 for v in proofs.values() if v and v.strip())
            status_msg = f"Backup created successfully: {filename}\n"
            status_msg += f"✅ Proofs included: {proof_count}/5 dimensions\n"
            if proof_count == 5:
                status_msg += "🔒 Full security backup with all 5D authentication proofs"
            elif proof_count > 0:
                status_msg += f"⚠️ Partial backup - {5-proof_count} proof(s) missing"
            else:
                status_msg += "⚠️ No proofs included - you may need to regenerate proofs first"
            
            return backup_path, status_msg
            
        except Exception as e:
            return None, f"Backup creation failed: {str(e)}"
    
    def import_wallet_from_backup(backup_file):
        """Import wallet from backup file with enhanced validation"""
        if not backup_file:
            return "Please select a backup file", "", "", "", ""
        
        try:
            # Read backup file
            with open(backup_file.name, 'r') as f:
                backup_content = f.read()
            backup_data = json.loads(backup_content)
            
            # Validate backup format
            if backup_data.get('wallet_type') != '5D_Quantum_Wallet':
                return "❌ Invalid backup file format - not a 5D Quantum Wallet backup", "", "", "", ""
            
            # Check backup version
            version = backup_data.get('version', '1.0')
            if version not in ['1.0', '2.0']:
                return f"⚠️ Unsupported backup version: {version}", "", "", "", ""
            
            wif = backup_data.get('wif')
            address = backup_data.get('address')
            proofs = backup_data.get('proofs', {})
            balance = backup_data.get('balance', 0)
            backup_method = backup_data.get('backup_method', 'unknown')
            
            if not wif or not address:
                return "❌ Invalid backup data - missing WIF or address", "", "", "", ""
            
            # Import wallet using API
            result = api.import_wallet(wif, proofs)
            
            if result and result.get('success'):
                # Format proofs for display
                proofs_display = "\n".join([
                    f"Knowledge: {proofs.get('0', 'Not available')}",
                    f"Temporal: {proofs.get('1', 'Not available')}",
                    f"Network: {proofs.get('2', 'Not available')}",
                    f"Behavioral: {proofs.get('3', 'Not available')}",
                    f"Contextual: {proofs.get('4', 'Not available')}"
                ])
                
                # Count available proofs
                proof_count = sum(1 for v in proofs.values() if v and v.strip() and v != 'Not available')
                
                # Create detailed success message
                success_msg = f"✅ Wallet imported successfully!\n"
                success_msg += f"📍 Address: {address}\n"
                success_msg += f"💰 Balance: {balance} QBC\n"
                success_msg += f"🔒 Proofs: {proof_count}/5 dimensions available\n"
                success_msg += f"📦 Backup version: {version}\n"
                success_msg += f"🔧 Backup method: {backup_method}"
                
                if proof_count < 5:
                    success_msg += "\n⚠️ Some proofs are missing - you may need to regenerate them for full functionality"
                
                return (
                    success_msg,
                    address,
                    wif,
                    proofs_display,
                    f"Successfully imported wallet: {address[:16]}..."
                )
            else:
                error_msg = result.get('error', 'Unknown error') if result else 'Backend connection failed'
                return f"❌ Import failed: {error_msg}", "", "", "", ""
                
        except Exception as e:
            return f"Import failed: {str(e)}", "", "", "", ""

    with gr.Column():
        with gr.Tab("Create Wallet"):
            gr.Markdown("### Create New Wallet")
            gr.Markdown("Generate a new wallet with 5D authentication security.")
            create_btn = gr.Button("🔐 Create New Wallet", variant="primary")
            wallet_info = gr.HTML()
            with gr.Accordion("🔑 Private Key (Click to reveal)", open=False):
                private_key_info = gr.HTML()
            with gr.Accordion("🛡️ 5D Authentication Proofs (Full Display)", open=False):
                proofs_info = gr.HTML()
            address_qr = gr.Image(label="Address QR Code", type="pil")
            create_status = gr.Textbox(label="Status", interactive=False)
            create_btn.click(
                fn=create_new_wallet,
                outputs=[wallet_info, private_key_info, proofs_info, address_qr, create_status]
            )
            
        with gr.Tab("Backup Wallet"):
            gr.Markdown("### Create Enhanced Wallet Backup")
            gr.Markdown("Create a secure backup of your 5-layer wallet with automatic proof retrieval and comprehensive wallet data.")
            
            gr.HTML("""
            <div style="background: #e0f2fe; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                <h4>🔒 Enhanced Backup Features:</h4>
                <ul>
                    <li><strong>Automatic Proof Retrieval:</strong> The system will automatically fetch your 5D authentication proofs</li>
                    <li><strong>Complete Wallet Data:</strong> Includes balance, security level, and all authentication dimensions</li>
                    <li><strong>Backup Verification:</strong> Shows exactly which proofs are included in your backup</li>
                    <li><strong>Secure Format:</strong> JSON format with all necessary recovery information</li>
                </ul>
            </div>
            """)
            
            backup_wif = gr.Textbox(label="Private Key (WIF)", placeholder="Enter your wallet's private key...", type="password")
            backup_address = gr.Textbox(label="Wallet Address", placeholder="Enter your wallet address...")
            
            gr.Markdown("#### Manual Proof Entry (Optional)")
            gr.Markdown("Only needed if automatic proof retrieval fails. You can find your proofs in the wallet creation results or regenerate them.")
            
            backup_proofs = gr.Textbox(
                label="5D Authentication Proofs (Fallback)",
                placeholder="Only fill this if automatic retrieval fails:\nKnowledge: your_knowledge_proof\nTemporal: your_temporal_proof\nNetwork: your_network_proof\nBehavioral: your_behavioral_proof\nContextual: your_contextual_proof",
                lines=6
            )
            
            backup_btn = gr.Button("💾 Create Enhanced Backup", variant="primary")
            backup_file = gr.File(label="Download Backup File", file_count="single")
            backup_status = gr.Textbox(label="Backup Status", interactive=False, lines=4)
            
            backup_btn.click(
                fn=create_wallet_backup,
                inputs=[backup_wif, backup_address, backup_proofs],
                outputs=[backup_file, backup_status]
            )
            
        with gr.Tab("Import Wallet"):
            gr.Markdown("### Import Wallet from Backup")
            gr.Markdown("Import a 5-layer wallet from a backup file containing private key and 5D authentication proofs.")
            
            import_file = gr.File(label="Select Backup File", file_types=[".json"])
            import_btn = gr.Button("📥 Import Wallet", variant="primary")
            
            import_status = gr.Textbox(label="Import Status", interactive=False)
            imported_address = gr.Textbox(label="Imported Address", interactive=False)
            imported_wif = gr.Textbox(label="Private Key (WIF)", interactive=False, type="password")
            imported_proofs = gr.Textbox(label="5D Authentication Proofs", interactive=False, lines=5)
            
            import_btn.click(
                fn=import_wallet_from_backup,
                inputs=[import_file],
                outputs=[import_status, imported_address, imported_wif, imported_proofs, import_status]
            )
        with gr.Tab("Check Balance"):
            gr.Markdown("### Check Wallet Balance")
            with gr.Row():
                address_input = gr.Textbox(
                    label="Wallet Address",
                    placeholder="Enter wallet address..."
                )
                check_btn = gr.Button("💰 Check Balance", variant="primary")
            balance_display = gr.HTML()
            check_btn.click(
                fn=check_balance,
                inputs=[address_input],
                outputs=[balance_display]
            )
        with gr.Tab("Transaction History"):
            gr.Markdown("### View Transaction History")
            with gr.Row():
                history_address = gr.Textbox(
                    label="Wallet Address",
                    placeholder="Enter wallet address..."
                )
                history_btn = gr.Button("📜 Get History", variant="primary")
            history_table = gr.DataFrame(
                label="Transaction History",
                interactive=False
            )
            history_btn.click(
                fn=get_transaction_history,
                inputs=[history_address],
                outputs=[history_table]
            )
            
        with gr.Tab("🔄 Regenerate Proofs"):
            gr.Markdown("### Regenerate 5D Authentication Proofs")
            gr.Markdown("""
            <div style="background: #fef3c7; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                <h4>⚠️ When to Regenerate Proofs:</h4>
                <ul>
                    <li><strong>Transaction Failures:</strong> If you're getting "Multi-dimensional authentication failed" errors</li>
                    <li><strong>Missing Proofs:</strong> If your wallet shows "Expecting value: line 1 column 1" errors</li>
                    <li><strong>After Import:</strong> When importing a wallet from backup without proofs</li>
                    <li><strong>Security Refresh:</strong> Periodically for enhanced security (recommended monthly)</li>
                    <li><strong>Network Issues:</strong> After extended offline periods or network problems</li>
                </ul>
            </div>
            """)
            
            gr.Markdown("""
            <div style="background: #dbeafe; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                <h4>ℹ️ What This Does:</h4>
                <p>Regenerates all 5 authentication dimensions (Knowledge, Temporal, Network, Behavioral, Contextual) 
                required for secure transactions in the quantum blockchain.</p>
            </div>
            """)
            
            def regenerate_wallet_proofs(wif: str, address: str):
                """Regenerate proofs for a wallet"""
                if not wif or not address:
                    return "Please enter both private key and wallet address", ""
                
                try:
                    result = api.regenerate_proofs(wif, address)
                    
                    if result.get('success'):
                        proofs = result.get('proofs', {})
                        proofs_display = f"""
                        <div class="feature-card">
                            <h4>✅ Proofs Regenerated Successfully!</h4>
                            <div style="background: #f3f4f6; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                                <h5>New 5D Authentication Proofs:</h5>
                                <ul style="list-style: none; padding: 0;">
                                    <li style="margin-bottom: 10px;"><strong>Knowledge:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('0', 'Not available')}</code></li>
                                    <li style="margin-bottom: 10px;"><strong>Temporal:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('1', 'Not available')}</code></li>
                                    <li style="margin-bottom: 10px;"><strong>Network:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('2', 'Not available')}</code></li>
                                    <li style="margin-bottom: 10px;"><strong>Behavioral:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('3', 'Not available')}</code></li>
                                    <li style="margin-bottom: 10px;"><strong>Contextual:</strong><br><code style="word-break: break-all; font-size: 12px;">{proofs.get('4', 'Not available')}</code></li>
                                </ul>
                            </div>
                            <div style="background: #d1fae5; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                                <p><strong>✅ Success:</strong> Your wallet can now perform transactions securely!</p>
                            </div>
                        </div>
                        """
                        return "Proofs regenerated successfully! You can now perform transactions.", proofs_display
                    else:
                        error_msg = result.get('error', 'Unknown error occurred')
                        return f"Failed to regenerate proofs: {error_msg}", ""
                        
                except Exception as e:
                    return f"Error: {str(e)}", ""
            
            regen_wif = gr.Textbox(
                label="Private Key (WIF)", 
                placeholder="Enter your wallet's private key...", 
                type="password"
            )
            regen_address = gr.Textbox(
                label="Wallet Address", 
                placeholder="Enter your wallet address..."
            )
            
            regen_btn = gr.Button("🔄 Regenerate Proofs", variant="primary")
            regen_status = gr.Textbox(label="Status", interactive=False)
            regen_proofs_display = gr.HTML()
            
            regen_btn.click(
                fn=regenerate_wallet_proofs,
                inputs=[regen_wif, regen_address],
                outputs=[regen_status, regen_proofs_display]
            )


# Transactions Tab
def create_transactions_tab():
    """Create transactions interface"""
    def send_transaction(from_address: str, to_address: str, amount: float,
                         wif: str, proofs_json: str):
        """Send a transaction"""
        try:
            # Validate inputs
            if not all([from_address, to_address, amount, wif, proofs_json]):
                return "Please fill all fields", ""
            if amount <= 0:
                return "Amount must be positive", ""
            # Parse proofs
            try:
                proofs = json.loads(proofs_json)
            except:
                return "Invalid proofs JSON format", ""
            # Send transaction
            success, message = api.send_transaction(
                from_address, to_address, amount, wif, proofs
            )
            if success:
                return f"""
                <div class="stats-card" style="background: #d1fae5;">
                    <h3>✅ Transaction Sent Successfully!</h3>
                    <p>{message}</p>
                </div>
                """, message
            else:
                # Check if it's an authentication error and provide helpful guidance
                error_guidance = ""
                if "Multi-dimensional authentication failed" in message or "Expecting value" in message:
                    error_guidance = """
                    <div style="background: #fef3c7; padding: 1rem; border-radius: 8px; margin: 1rem 0;">
                        <h4>🔧 Authentication Error Detected!</h4>
                        <p><strong>This error usually means your wallet proofs are missing or invalid.</strong></p>
                        <p>👉 <strong>Solution:</strong> Go to the <strong>"🔄 Regenerate Proofs"</strong> tab in the Wallet section to fix this issue.</p>
                        <p>📝 <strong>You'll need:</strong> Your wallet's private key and address</p>
                    </div>
                    """
                return f"""
                <div class="stats-card" style="background: #fee2e2;">
                    <h3>❌ Transaction Failed</h3>
                    <p>{message}</p>
                    {error_guidance}
                </div>
                """, message
        except Exception as e:
            return f"Error: {str(e)}", str(e)

    def estimate_fee(amount: float):
        """Estimate transaction fee"""
        if amount <= 0:
            return "Enter a valid amount"
        base_fee = 0.0001
        percentage_fee = 0.0001 * amount if amount > 100 else 0
        total_fee = base_fee + percentage_fee
        return f"""
        <div class="stats-card">
            <h4>Fee Estimation</h4>
            <p>Base Fee: {base_fee} QBC</p>
            <p>Percentage Fee: {percentage_fee:.8f} QBC</p>
            <p><strong>Total Fee: {total_fee:.8f} QBC</strong></p>
        </div>
        """

    with gr.Column():
        gr.Markdown("## Send Transaction")
        gr.Markdown("Send QBC to another wallet using 5D authentication.")
        
        # Proactive reminder about proof requirements
        gr.Markdown("""
        <div style="background: #e0f2fe; padding: 1rem; border-radius: 8px; margin: 1rem 0; border-left: 4px solid #0288d1;">
            <h4>💡 Before Sending Transactions:</h4>
            <p><strong>Ensure your wallet has valid 5D authentication proofs!</strong></p>
            <ul>
                <li>🔄 If you're getting authentication errors, use the <strong>"Regenerate Proofs"</strong> tab in the Wallet section</li>
                <li>📋 You can find your proofs in your wallet backup file or after creating/regenerating them</li>
                <li>⚠️ Without valid proofs, transactions will fail with authentication errors</li>
            </ul>
        </div>
        """)
        with gr.Row():
            with gr.Column():
                from_address = gr.Textbox(
                    label="From Address",
                    placeholder="Your wallet address..."
                )
                to_address = gr.Textbox(
                    label="To Address",
                    placeholder="Recipient wallet address..."
                )
                amount = gr.Number(
                    label="Amount (QBC)",
                    minimum=0.00000001,
                    value=1.0
                )
                with gr.Accordion("🔐 Authentication", open=True):
                    wif_input = gr.Textbox(
                        label="Private Key (WIF Format)",
                        type="password",
                        placeholder="Your WIF private key..."
                    )
                    proofs_input = gr.Textbox(
                        label="5D Authentication Proofs (JSON)",
                        placeholder='{"1": "proof1", "2": "proof2", ...}',
                        lines=5
                    )
            with gr.Column():
                fee_estimate = gr.HTML()
                amount.change(
                    fn=estimate_fee,
                    inputs=[amount],
                    outputs=[fee_estimate]
                )
                send_btn = gr.Button("📤 Send Transaction", variant="primary", size="lg")
                transaction_result = gr.HTML()
                status_output = gr.Textbox(label="Transaction Status", interactive=False)
        send_btn.click(
            fn=send_transaction,
            inputs=[from_address, to_address, amount, wif_input, proofs_input],
            outputs=[transaction_result, status_output]
        )
        gr.Markdown("---")
        # Transaction lookup
        gr.Markdown("### Transaction Lookup")
        with gr.Row():
            tx_hash = gr.Textbox(
                label="Transaction Hash",
                placeholder="Enter transaction hash..."
            )
            lookup_btn = gr.Button("🔍 Lookup", variant="primary")
        tx_details = gr.JSON(label="Transaction Details")
        def lookup_transaction(tx_hash):
            # This would need to be implemented in the API
            return {"status": "Feature coming soon"}
        lookup_btn.click(
            fn=lookup_transaction,
            inputs=[tx_hash],
            outputs=[tx_details]
        )


# Mining Tab
def create_mining_tab():
    """Create mining interface"""
    mining_active = False  # ✅ Moved to top for nonlocal use

    def update_mining_stats():
        """Update mining statistics"""
        stats = api.get_mining_stats()
        if stats:
            return f"""
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Mining Status</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       <span class="status-badge {'status-success' if stats['is_mining'] else 'status-failed'}">
                           {'Active' if stats['is_mining'] else 'Inactive'}
                       </span>
                   </p>
               </div>
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Hash Rate</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       {format_number(stats.get('hash_rate', 0), 2)} H/s
                   </p>
               </div>
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Difficulty</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       {stats.get('difficulty', 0)}
                   </p>
               </div>
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Blocks Mined</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       {stats.get('blocks_mined', 0)}
                   </p>
               </div>
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Current Reward</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       {stats.get('current_reward', 50)} QBC
                   </p>
               </div>
               <div class="stats-card">
                   <h3 style="margin: 0; color: #6b7280; font-size: 0.875rem;">Est. Block Time</h3>
                   <p style="margin: 0.5rem 0; font-size: 1.5rem; font-weight: 700;">
                       {stats.get('estimated_block_time', 600)}s
                   </p>
               </div>
           </div>
           """
        return "Unable to fetch mining statistics"

    def start_mining(miner_address):
        """Start mining"""
        nonlocal mining_active  # ✅ Correct usage after moving declaration
        if not miner_address:
            return "Please enter your wallet address", update_mining_stats()
        success, message = api.start_mining(miner_address)
        if success:
            mining_active = True
            return f"""
            <div class="stats-card" style="background: #d1fae5;">
                <h3>✅ Mining Started!</h3>
                <p>{message}</p>
                <p>Miner Address: {format_hash(miner_address, 20)}</p>
            </div>
            """, update_mining_stats()
        else:
            return f"""
            <div class="stats-card" style="background: #fee2e2;">
                <h3>❌ Failed to Start Mining</h3>
                <p>{message}</p>
            </div>
            """, update_mining_stats()

    def stop_mining():
        """Stop mining"""
        nonlocal mining_active  # ✅ Correct usage after moving declaration
        success, message = api.stop_mining()
        if success:
            mining_active = False
            return f"""
            <div class="stats-card" style="background: #fef3c7;">
                <h3>⏹️ Mining Stopped</h3>
                <p>{message}</p>
            </div>
            """, update_mining_stats()
        else:
            return f"""
            <div class="stats-card" style="background: #fee2e2;">
                <h3>❌ Failed to Stop Mining</h3>
                <p>{message}</p>
            </div>
            """, update_mining_stats()

    def create_mining_chart():
        """Create mining performance chart"""
        # Simulated data - in production, this would come from the API
        times = pd.date_range(start=datetime.now() - timedelta(hours=1), end=datetime.now(), freq='5min')
        hashrates = [random.uniform(1000, 2000) for _ in times]  # ✅ Now uses imported random
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=times,
            y=hashrates,
            mode='lines',
            name='Hash Rate',
            line=dict(color='#667eea', width=2),
            fill='tozeroy',
            fillcolor='rgba(102, 126, 234, 0.1)'
        ))
        fig.update_layout(
            title="Mining Hash Rate Over Time",
            xaxis_title="Time",
            yaxis_title="Hash Rate (H/s)",
            height=400,
            hovermode='x unified'
        )
        return fig

    with gr.Column():
        gr.Markdown("## Mining Dashboard")
        gr.Markdown("ASIC-resistant mining with enhanced security features.")
        # Mining stats
        stats_display = gr.HTML(value=update_mining_stats())
        # Mining controls
        with gr.Row():
            with gr.Column(scale=2):
                miner_address = gr.Textbox(
                    label="Miner Wallet Address",
                    placeholder="Enter your wallet address to receive rewards..."
                )
            with gr.Column(scale=1):
                start_btn = gr.Button("⛏️ Start Mining", variant="primary", size="lg")
                stop_btn = gr.Button("⏹️ Stop Mining", variant="secondary", size="lg")
        mining_status = gr.HTML()
        # Mining chart
        mining_chart = gr.Plot(value=create_mining_chart())
        # Mining calculator
        gr.Markdown("### Mining Profitability Calculator")
        with gr.Row():
            with gr.Column():
                hash_rate_input = gr.Number(
                    label="Your Hash Rate (H/s)",
                    value=1000
                )
                power_consumption = gr.Number(
                    label="Power Consumption (W)",
                    value=100
                )
                electricity_cost = gr.Number(
                    label="Electricity Cost ($/kWh)",
                    value=0.10
                )
            with gr.Column():
                profitability_result = gr.HTML()
                def calculate_profitability(hash_rate, power, cost):
                    """Calculate mining profitability"""
                    # Simplified calculation
                    network_hashrate = 1000000  # 1 MH/s
                    block_reward = 50
                    blocks_per_day = 144  # target: 10 min blocks
                    # Your share of rewards
                    your_share = hash_rate / network_hashrate
                    daily_rewards = your_share * block_reward * blocks_per_day
                    # Electricity costs
                    daily_power_kwh = (power * 24) / 1000
                    daily_cost = daily_power_kwh * cost
                    # Profit
                    qbc_price = 10  # Assumed price
                    daily_revenue = daily_rewards * qbc_price
                    daily_profit = daily_revenue - daily_cost
                    return f"""
                    <div class="feature-card">
                        <h4>Profitability Analysis</h4>
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                            <div>
                                <p><strong>Daily Rewards:</strong> {daily_rewards:.4f} QBC</p>
                                <p><strong>Daily Revenue:</strong> ${daily_revenue:.2f}</p>
                            </div>
                            <div>
                                <p><strong>Daily Cost:</strong> ${daily_cost:.2f}</p>
                                <p><strong>Daily Profit:</strong> 
                                    <span style="color: {'green' if daily_profit > 0 else 'red'}">
                                        ${daily_profit:.2f}
                                    </span>
                                </p>
                            </div>
                        </div>
                        <p><strong>ROI Period:</strong> {abs(1000 / daily_profit):.1f} days</p>
                    </div>
                    """
                calculate_btn = gr.Button("Calculate", variant="primary")
                calculate_btn.click(
                    fn=calculate_profitability,
                    inputs=[hash_rate_input, power_consumption, electricity_cost],
                    outputs=[profitability_result]
                )
        # Event handlers
        start_btn.click(
            fn=start_mining,
            inputs=[miner_address],
            outputs=[mining_status, stats_display]
        )
        stop_btn.click(
            fn=stop_mining,
            outputs=[mining_status, stats_display]
        )
        # Auto-refresh stats
        def auto_refresh_mining():
            while True:
                yield update_mining_stats()
                time.sleep(REFRESH_INTERVAL)


# Network Tab
def create_network_tab():
    """Create network monitoring interface"""
    def get_network_stats():
        """Get network statistics"""
        # This would need additional API endpoints
        return f"""
        <div class="feature-card">
            <h3>Network Overview</h3>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                <div class="stats-card">
                    <h4>Connected Peers</h4>
                    <p style="font-size: 2rem; font-weight: 700;">12</p>
                </div>
                <div class="stats-card">
                    <h4>Network Hash Rate</h4>
                    <p style="font-size: 2rem; font-weight: 700;">1.2 MH/s</p>
                </div>
                <div class="stats-card">
                    <h4>Pending Transactions</h4>
                    <p style="font-size: 2rem; font-weight: 700;">47</p>
                </div>
            </div>
        </div>
        """

    def create_network_graph():
        """Create network topology visualization"""
        # Create a network graph
        fig = go.Figure()
        # Add nodes (simplified example)
        node_x = [0, 1, -1, 0.5, -0.5, 1.5, -1.5]
        node_y = [0, 1, 1, -1, -1, 0, 0]
        node_text = ['You', 'Peer 1', 'Peer 2', 'Peer 3', 'Peer 4', 'Peer 5', 'Peer 6']
        # Add edges
        edge_x = []
        edge_y = []
        connections = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 5), (2, 6)]
        for edge in connections:
            x0, y0 = node_x[edge[0]], node_y[edge[0]]
            x1, y1 = node_x[edge[1]], node_y[edge[1]]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
        fig.add_trace(go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=1, color='#e5e7eb'),
            hoverinfo='none',
            mode='lines'
        ))
        fig.add_trace(go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            text=node_text,
            textposition="top center",
            marker=dict(
                size=30,
                color=['#667eea'] + ['#a78bfa'] * 6,
                line=dict(width=2, color='white')
            )
        ))
        fig.update_layout(
            title="Network Topology",
            showlegend=False,
            hovermode='closest',
            margin=dict(b=0, l=0, r=0, t=40),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            height=400
        )
        return fig

    with gr.Column():
        gr.Markdown("## Network Monitor")
        gr.Markdown("Real-time P2P network monitoring and analysis.")
        network_stats = gr.HTML(value=get_network_stats())
        with gr.Row():
            refresh_network_btn = gr.Button("🔄 Refresh Network", variant="primary")
        # Network visualization
        network_graph = gr.Plot(value=create_network_graph())
        # Peer list
        gr.Markdown("### Connected Peers")
        peer_data = [
            ["Peer 1", "192.168.1.100:8333", "1.2.0", "Active", "12ms"],
            ["Peer 2", "10.0.0.50:8333", "1.2.0", "Active", "45ms"],
            ["Peer 3", "172.16.0.10:8333", "1.1.9", "Active", "78ms"],
        ]
        peer_table = gr.DataFrame(
            value=pd.DataFrame(peer_data, columns=["Node", "Address", "Version", "Status", "Latency"]),
            label="Peer Information",
            interactive=False
        )


# Explorer Tab
def create_explorer_tab():
    """Create blockchain explorer interface"""
    def search_blockchain(query, search_type):
        """Search blockchain by various criteria"""
        if not query:
            return "Please enter a search query"
        # This would need to be implemented in the API
        # For now, return mock data based on search type
        if search_type == "Block Height":
            return f"""
            <div class="feature-card">
                <h3>Block #{query}</h3>
                <div style="background: #f3f4f6; padding: 1rem; border-radius: 8px;">
                    <p><strong>Hash:</strong> <code>00000abc123def456789...</code></p>
                    <p><strong>Previous Hash:</strong> <code>00000def789abc123456...</code></p>
                    <p><strong>Timestamp:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    <p><strong>Transactions:</strong> 5</p>
                    <p><strong>Size:</strong> 1.2 KB</p>
                    <p><strong>Difficulty:</strong> 4</p>
                </div>
            </div>
            """
        elif search_type == "Transaction Hash":
            return f"""
            <div class="feature-card">
                <h3>Transaction Details</h3>
                <div style="background: #f3f4f6; padding: 1rem; border-radius: 8px;">
                    <p><strong>Hash:</strong> <code>{query[:32]}...</code></p>
                    <p><strong>Status:</strong> <span class="status-badge status-success">Confirmed</span></p>
                    <p><strong>Block:</strong> #12345</p>
                    <p><strong>From:</strong> <code>1A2B3C4D5E...</code></p>
                    <p><strong>To:</strong> <code>5E4D3C2B1A...</code></p>
                    <p><strong>Amount:</strong> 10.5 QBC</p>
                    <p><strong>Fee:</strong> 0.001 QBC</p>
                </div>
            </div>
            """
        elif search_type == "Address":
            # Get real balance from API
            balance = api.get_balance(query)
            if balance is None:
                balance = 0.0
            
            # Get transaction history to calculate received/sent amounts
            tx_history = api.get_transaction_history(query)
            total_received = 0.0
            total_sent = 0.0
            tx_count = 0
            
            if tx_history:
                for tx in tx_history:
                    tx_count += 1
                    if tx.get('recipient') == query:
                        total_received += tx.get('amount', 0)
                    elif tx.get('sender') == query:
                        total_sent += tx.get('amount', 0)
            
            return f"""
            <div class="feature-card">
                <h3>Address Information</h3>
                <div style="background: #f3f4f6; padding: 1rem; border-radius: 8px;">
                    <p><strong>Address:</strong> <code>{query}</code></p>
                    <p><strong>Balance:</strong> {format_number(balance)} QBC</p>
                    <p><strong>Total Received:</strong> {format_number(total_received)} QBC</p>
                    <p><strong>Total Sent:</strong> {format_number(total_sent)} QBC</p>
                    <p><strong>Transaction Count:</strong> {tx_count}</p>
                </div>
            </div>
            """
        return "Invalid search type"

    def get_rich_list():
        """Get top addresses by balance"""
        # Mock data - would come from API
        rich_list_data = []
        for i in range(10):
            rich_list_data.append({
                "Rank": i + 1,
                "Address": f"1{''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=20))}...",
                "Balance": f"{random.uniform(10000, 100000):.2f} QBC",
                "% of Supply": f"{random.uniform(0.1, 2.0):.2f}%",
                "Transactions": random.randint(100, 10000)
            })
        return pd.DataFrame(rich_list_data)

    with gr.Column():
        gr.Markdown("## Blockchain Explorer")
        gr.Markdown("Search and explore the blockchain.")
        with gr.Row():
            search_input = gr.Textbox(
                label="Search",
                placeholder="Enter block height, transaction hash, or address..."
            )
            search_type = gr.Radio(
                choices=["Block Height", "Transaction Hash", "Address"],
                value="Block Height",
                label="Search Type"
            )
            search_btn = gr.Button("🔍 Search", variant="primary")
        search_result = gr.HTML()
        search_btn.click(
            fn=search_blockchain,
            inputs=[search_input, search_type],
            outputs=[search_result]
        )
        # Rich list
        gr.Markdown("### Top Addresses (Rich List)")
        rich_list = gr.DataFrame(
            value=get_rich_list(),
            label="Top 10 Addresses by Balance",
            interactive=False
        )
        refresh_rich_btn = gr.Button("🔄 Refresh Rich List", variant="primary")
        refresh_rich_btn.click(
            fn=get_rich_list,
            outputs=[rich_list]
        )


# Settings Tab
def create_settings_tab():
    """Create settings interface"""
    def save_settings(api_url, refresh_interval, theme):
        """Save user settings"""
        global API_BASE_URL, REFRESH_INTERVAL
        API_BASE_URL = api_url
        REFRESH_INTERVAL = int(refresh_interval)
        # Update API client
        global api
        api = BlockchainAPI(API_BASE_URL)
        return f"""
        <div class="stats-card" style="background: #d1fae5;">
            <h3>✅ Settings Saved</h3>
            <p>API URL: {api_url}</p>
            <p>Refresh Interval: {refresh_interval} seconds</p>
            <p>Theme: {theme}</p>
        </div>
        """

    def test_connection():
        """Test API connection"""
        try:
            info = api.get_blockchain_info()
            if info:
                return f"""
                <div class="stats-card" style="background: #d1fae5;">
                    <h3>✅ Connection Successful</h3>
                    <p>Connected to blockchain at height {info['height']}</p>
                </div>
                """
            else:
                return f"""
                <div class="stats-card" style="background: #fee2e2;">
                    <h3>❌ Connection Failed</h3>
                    <p>Unable to connect to API</p>
                </div>
                """
        except Exception as e:
            return f"""
            <div class="stats-card" style="background: #fee2e2;">
                <h3>❌ Connection Error</h3>
                <p>{str(e)}</p>
            </div>
            """

    with gr.Column():
        gr.Markdown("## Settings")
        gr.Markdown("Configure your Quantum Blockchain client.")
        with gr.Row():
            with gr.Column():
                api_url_input = gr.Textbox(
                    label="API URL",
                    value=API_BASE_URL,
                    placeholder="http://localhost:5000"
                )
                refresh_interval_input = gr.Number(
                    label="Refresh Interval (seconds)",
                    value=REFRESH_INTERVAL,
                    minimum=1,
                    maximum=60
                )
                theme_select = gr.Radio(
                    choices=["Light", "Dark", "Auto"],
                    value="Light",
                    label="Theme"
                )
                save_btn = gr.Button("💾 Save Settings", variant="primary")
                test_btn = gr.Button("🔌 Test Connection", variant="secondary")
            with gr.Column():
                settings_status = gr.HTML()
                connection_status = gr.HTML()
        save_btn.click(
            fn=save_settings,
            inputs=[api_url_input, refresh_interval_input, theme_select],
            outputs=[settings_status]
        )
        test_btn.click(
            fn=test_connection,
            outputs=[connection_status]
        )
        # About section
        gr.Markdown("---")
        gr.Markdown("""
        ### About Quantum Blockchain
        **Version:** 2.0.0  
        **Network:** Mainnet  
        **Protocol:** 5D Authentication  
        Quantum Blockchain is an enterprise-grade blockchain platform featuring:
        - 🔐 5-Dimensional Authentication System
        - ⚡ ASIC-Resistant Mining Algorithm
        - 🌐 Distributed P2P Network
        - 📊 Advanced Analytics and Monitoring
        - 🛡️ Enterprise Security Features
        For more information, visit [documentation](#).
        """)


# Main Application
def create_app():
    """Create main Gradio application"""
    with gr.Blocks(title="Quantum Blockchain", theme=gr.themes.Soft()) as app:
        # Login interface
        with gr.Row(visible=True) as login_row:
            with gr.Column(scale=1):
                pass
            with gr.Column(scale=1):
                gr.Markdown("# 🔐 Quantum Blockchain Login")
                username_input = gr.Textbox(label="Username", value="admin")
                password_input = gr.Textbox(label="Password", type="password")
                login_btn = gr.Button("Login", variant="primary", size="lg")
                login_status = gr.Textbox(label="Status", interactive=False)
            with gr.Column(scale=1):
                pass
        # Main interface (hidden until login)
        with gr.Column(visible=False) as main_interface:
            # Header
            gr.HTML(create_header())
            # Tabs
            with gr.Tabs():
                with gr.Tab("📊 Dashboard"):
                    create_dashboard_tab()
                with gr.Tab("💰 Wallet"):
                    create_wallet_tab()
                with gr.Tab("💸 Transactions"):
                    create_transactions_tab()
                with gr.Tab("⛏️ Mining"):
                    create_mining_tab()
                with gr.Tab("🌐 Network"):
                    create_network_tab()
                with gr.Tab("🔍 Explorer"):
                    create_explorer_tab()
                with gr.Tab("⚙️ Settings"):
                    create_settings_tab()
        # Login handler
        def handle_login(username, password):
            global logged_in
            success, message = api.login(username, password)
            if success:
                logged_in = True
                # Start monitoring
                monitor.start()
                return {
                    login_status: message,
                    login_row: gr.update(visible=False),
                    main_interface: gr.update(visible=True)
                }
            else:
                return {
                    login_status: f"Login failed: {message}",
                    login_row: gr.update(visible=True),
                    main_interface: gr.update(visible=False)
                }
        login_btn.click(
            fn=handle_login,
            inputs=[username_input, password_input],
            outputs=[login_status, login_row, main_interface]
        )
    return app


# Launch application
if __name__ == "__main__":
    app = create_app()
    # Launch with custom settings
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        debug=False,
        show_error=True,
        quiet=False,
        max_threads=40,
        ssl_keyfile=None,  # Add path for HTTPS
        ssl_certfile=None,  # Add path for HTTPS
        ssl_verify=False
    )