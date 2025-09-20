from app.config import Config
from web3 import Web3
import logging
import time
from datetime import datetime

class BlockchainService:
    @staticmethod
    def store_evidence_hash(sha256_hash, case_id, description=""):
        """Store evidence hash on blockchain and return transaction hash and gas used"""
        try:
            # Check if blockchain is available
            if not hasattr(Config, 'WEB3') or not Config.WEB3.is_connected():
                raise Exception("Blockchain not connected")
            
            if not hasattr(Config, 'CONTRACT'):
                raise Exception("Contract not initialized")
            
            # Convert hex string to bytes32
            hash_bytes = bytes.fromhex(sha256_hash)
            if len(hash_bytes) != 32:
                raise ValueError("Invalid SHA256 hash length")
            
            # Get the account balance to ensure we have enough ETH
            checksum_address = Web3.to_checksum_address(Config.PUBLIC_ADDRESS)
            balance = Config.WEB3.eth.get_balance(checksum_address)
            print(f"Account balance: {Config.WEB3.from_wei(balance, 'ether')} ETH")
            
            # Prepare the transaction with Ganache-appropriate settings
            nonce = Config.WEB3.eth.get_transaction_count(checksum_address)
            
            # Build transaction
            tx = Config.CONTRACT.functions.logEvidence(
                str(case_id),  # Convert to string to match contract
                hash_bytes     # Send as bytes32
            ).build_transaction({
                'chainId': Config.WEB3.eth.chain_id,
                'gas': 300000,  # Increased gas limit
                'gasPrice': Config.WEB3.to_wei('20', 'gwei'),  # Ganache default
                'nonce': nonce,
                'from': Config.PUBLIC_ADDRESS
            })
            
            print(f"Transaction details: gas={tx.get('gas', 'N/A')}, gasPrice={tx.get('gasPrice', 'N/A')}, nonce={tx.get('nonce', 'N/A')}")
            
            # Sign and send transaction
            signed_tx = Config.WEB3.eth.account.sign_transaction(tx, private_key=Config.PRIVATE_KEY)
            tx_hash = Config.WEB3.eth.send_raw_transaction(signed_tx.rawTransaction)
            
            print(f"Transaction sent with hash: {tx_hash.hex()}")
            
            # Wait for transaction receipt
            tx_receipt = Config.WEB3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            
            if tx_receipt["status"] == 1:
                # Calculate gas cost in ETH
                gas_used_wei = tx_receipt["gasUsed"] * tx_receipt["effectiveGasPrice"]
                gas_used_eth = Config.WEB3.from_wei(gas_used_wei, 'ether')
                
                print(f"Transaction successful! Block: {tx_receipt['blockNumber']}, Gas used: {tx_receipt['gasUsed']}")
                
                return tx_hash.hex(), float(gas_used_eth)
            else:
                logging.error(f"Transaction failed: {tx_receipt}")
                raise Exception("Blockchain transaction failed")
                
        except Exception as e:
            logging.error(f"Error storing evidence on blockchain: {str(e)}")
            raise
    
    @staticmethod
    def get_blockchain_logs_by_case(case_id):
        """Get all blockchain transactions for a case"""
        try:
            from app.models.evidence import Evidence
            evidences = Evidence.query.filter_by(case_id=case_id).all()
            
            logs = []
            for i, evidence in enumerate(evidences):
                if evidence.blockchain_tx_hash and not evidence.blockchain_tx_hash.startswith('fallback_'):
                    try:
                        # Get real transaction data from blockchain
                        tx_hash = evidence.blockchain_tx_hash
                        tx_receipt = Config.WEB3.eth.get_transaction_receipt(tx_hash)
                        tx_data = Config.WEB3.eth.get_transaction(tx_hash)
                        
                        # Get block data for timestamp
                        block = Config.WEB3.eth.get_block(tx_receipt['blockNumber'])
                        
                        logs.append({
                            'id': evidence.id,
                            'txHash': tx_hash,
                            'blockNumber': tx_receipt['blockNumber'],
                            'timestamp': datetime.fromtimestamp(block.get('timestamp', 0)).isoformat(),
                            'gasUsed': float(Config.WEB3.from_wei(tx_receipt['gasUsed'] * tx_receipt['effectiveGasPrice'], 'ether')),
                            'status': 'confirmed' if tx_receipt['status'] == 1 else 'failed',
                            'confirmations': Config.WEB3.eth.block_number - tx_receipt['blockNumber'] + 1,
                            'from': tx_data.get('from', 'Unknown'),
                            'to': tx_data.get('to', 'Unknown'),
                            'evidenceHash': evidence.sha256_hash,
                            'filename': evidence.filename,
                            'action': 'Evidence Stored',
                            'description': f'Evidence "{evidence.filename}" hash stored for case {case_id}'
                        })
                    except Exception as e:
                        # If we can't get blockchain data, create a fallback entry
                        logging.warning(f"Could not fetch blockchain data for tx {evidence.blockchain_tx_hash}: {e}")
                        logs.append({
                            'id': evidence.id,
                            'txHash': evidence.blockchain_tx_hash,
                            'blockNumber': 'Unknown',
                            'timestamp': evidence.created_at.isoformat() if evidence.created_at else datetime.now().isoformat(),
                            'gasUsed': 0.00001,
                            'status': 'unknown',
                            'confirmations': 0,
                            'from': 'Unknown',
                            'to': Config.CONTRACT_ADDRESS,
                            'evidenceHash': evidence.sha256_hash,
                            'filename': evidence.filename,
                            'action': 'Evidence Stored',
                            'description': f'Evidence "{evidence.filename}" hash stored for case {case_id} (blockchain data unavailable)'
                        })
            
            return logs
            
        except Exception as e:
            logging.error(f"Error getting blockchain logs: {str(e)}")
            return []
    
    @staticmethod
    def log_evidence_to_blockchain(case_id, sha256_hash):
        try:
            # Convert hex string to bytes32
            hash_bytes = bytes.fromhex(sha256_hash)
            if len(hash_bytes) != 32:
                raise ValueError("Invalid SHA256 hash length")
            
            # Prepare the transaction
            checksum_address = Web3.to_checksum_address(Config.PUBLIC_ADDRESS)
            nonce = Config.WEB3.eth.get_transaction_count(checksum_address)
            tx = Config.CONTRACT.functions.logEvidence(
                str(case_id),  # Convert to string to match contract
                hash_bytes     # Send as bytes32
            ).build_transaction({
                'chainId': Config.WEB3.eth.chain_id,
                'gas': 200000,
                'gasPrice': Config.WEB3.to_wei('50', 'gwei'),
                'nonce': nonce,
                'from': checksum_address
            })
            
            # Rest of the method remains the same...
            signed_tx = Config.WEB3.eth.account.sign_transaction(tx, private_key=Config.PRIVATE_KEY)
            tx_hash = Config.WEB3.eth.send_raw_transaction(signed_tx.rawTransaction)
            tx_receipt = Config.WEB3.eth.wait_for_transaction_receipt(tx_hash)
            
            if tx_receipt["status"] == 1:
                return tx_hash.hex()
            else:
                logging.error(f"Transaction failed: {tx_receipt}")
                return None
                
        except Exception as e:
            logging.error(f"Error logging to blockchain: {str(e)}")
            raise