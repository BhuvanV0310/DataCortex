import os
import json
from pathlib import Path
from web3 import Web3

class Config:
    # Flask Config
    SECRET_KEY: str = os.getenv('SECRET_KEY', '8b261a3077d88137be89194bca1465aba0ab9eee16be5f137178261b2e43f9ac')
    JWT_SECRET_KEY: str = os.getenv('JWT_SECRET_KEY', '11ae615a07681c6550376de57e2d830618dda1d15f4c2d7cf155a6b86793d554')
    JWT_ACCESS_TOKEN_EXPIRES: int = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', '3600'))  # 1 hour
    
    # Database Config
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    SQLALCHEMY_DATABASE_URI: str = os.getenv('DATABASE_URL', 'postgresql://forensic_user:postgres@localhost/forensic_db')
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    
    # File Upload Config
    UPLOAD_FOLDER: str = os.path.join(BASE_DIR, 'uploads')
    ALLOWED_EXTENSIONS: set = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'txt', 'doc', 'docx'}
    MAX_CONTENT_LENGTH: int = 16 * 1024 * 1024  # 16MB
    
    # Blockchain Config
    GANACHE_URL: str = os.getenv('GANACHE_URL', 'http://127.0.0.1:7545')
    CONTRACT_ADDRESS: str = os.getenv('CONTRACT_ADDRESS', '0x166d378eBFA88b5d78C64579C1C06FB6A848b056')
    PRIVATE_KEY: str = os.getenv('PRIVATE_KEY', '0x999e2cd63cfc80dd8aeadc8e0f88846a67b2eb1b5fd73f9735f163d2380277ac')
    PUBLIC_ADDRESS: str = os.getenv('PUBLIC_ADDRESS', '0x4fE6F4B91E8B994a58F46a6D0313cc8b5917B988')
    
    @classmethod
    def init_blockchain(cls) -> object:
        """Initialize Web3 and contract - raises exception if connection fails"""
        try:
            # Initialize Web3
            cls.WEB3 = Web3(Web3.HTTPProvider(cls.GANACHE_URL))
            
            # Test connection
            if not cls.WEB3.is_connected():
                error_msg = f"CRITICAL: Failed to connect to Ganache at {cls.GANACHE_URL}. Make sure Ganache is running on port 7545"
                print(error_msg)
                raise ConnectionError(error_msg)
            
            print(f"✓ Connected to Ganache at {cls.GANACHE_URL}")
            print(f"✓ Chain ID: {cls.WEB3.eth.chain_id}")
            print(f"✓ Latest block: {cls.WEB3.eth.block_number}")
            
            # Check account balance
            balance = cls.WEB3.eth.get_balance(cls.WEB3.to_checksum_address(cls.PUBLIC_ADDRESS))
            print(f"✓ Account balance: {cls.WEB3.from_wei(balance, 'ether')} ETH")
            
            # Load ABI from JSON file
            abi_path = cls.BASE_DIR / 'contract_abi.json'
            if not abi_path.exists():
                error_msg = "CRITICAL: contract_abi.json not found - blockchain features required"
                print(error_msg)
                raise FileNotFoundError(error_msg)
                
            with open(abi_path) as f:
                cls.CONTRACT_ABI = json.load(f)
            
            # Verify contract exists at address
            try:
                contract_code = cls.WEB3.eth.get_code(cls.WEB3.to_checksum_address(cls.CONTRACT_ADDRESS))
                if contract_code == '0x':
                    error_msg = f"CRITICAL: No contract found at address {cls.CONTRACT_ADDRESS}. You need to deploy the contract first"
                    print(error_msg)
                    raise ValueError(error_msg)
            except Exception as e:
                if isinstance(e, ValueError):
                    raise  # Re-raise our custom error
                error_msg = f"CRITICAL: Could not verify contract at {cls.CONTRACT_ADDRESS}: {e}"
                print(error_msg)
                raise ConnectionError(error_msg)
            
            # Initialize the contract
            cls.CONTRACT = cls.WEB3.eth.contract(
                address=cls.WEB3.to_checksum_address(cls.CONTRACT_ADDRESS),
                abi=cls.CONTRACT_ABI
            )
            
            print(f"✓ Contract loaded at address: {cls.CONTRACT_ADDRESS}")
            
            # Test contract interaction
            try:
                owner = cls.CONTRACT.functions.owner().call()
                print(f"✓ Contract owner: {owner}")
            except Exception as e:
                error_msg = f"CRITICAL: Could not call contract functions: {e}"
                print(error_msg)
                raise ConnectionError(error_msg)
            
            return cls.CONTRACT
                
        except Exception as e:
            if isinstance(e, (ConnectionError, FileNotFoundError, ValueError)):
                raise  # Re-raise our specific errors
            error_msg = f"CRITICAL: Blockchain initialization failed: {e}"
            print(error_msg)
            raise RuntimeError(error_msg)