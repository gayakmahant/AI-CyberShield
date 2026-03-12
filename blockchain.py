import hashlib
import json
import os
from datetime import datetime

CHAIN_FILE = "blockchain_data.json"


class Blockchain:
    def __init__(self):
        self.chain = []
        self.load_chain()

        # ✅ Ensure Genesis Block
        if len(self.chain) == 0:
            self.create_block("Genesis Block", "0")

    # ---------------- CREATE BLOCK ----------------
    def create_block(self, data, previous_hash):
        block = {
            "index": len(self.chain) + 1,  # 1-based index
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data": data,
            "previous_hash": previous_hash
        }

        block["hash"] = self.hash_block(block)
        self.chain.append(block)
        self.save_chain()
        return block

    # ---------------- HASH BLOCK ----------------
    def hash_block(self, block):
        temp = block.copy()
        temp.pop("hash", None)
        encoded = json.dumps(temp, sort_keys=True).encode()
        return hashlib.sha256(encoded).hexdigest()

    # ---------------- LAST BLOCK ----------------
    def get_last_block(self):
        return self.chain[-1]

    # ---------------- VERIFY SINGLE BLOCK ----------------
    def verify_block(self, index):
        try:
            if index < 1 or index > len(self.chain):
                return False

            block = self.chain[index - 1]

            # 🔐 Hash check
            if block["hash"] != self.hash_block(block):
                return False

            # 🔗 Previous hash check
            if index > 1:
                prev = self.chain[index - 2]
                if block["previous_hash"] != prev["hash"]:
                    return False

            return True
        except:
            return False

    # ---------------- VERIFY COMPLETE CHAIN ----------------
    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            # 🔐 Hash integrity
            if current["hash"] != self.hash_block(current):
                return False

            # 🔗 Chain linkage
            if current["previous_hash"] != previous["hash"]:
                return False

        return True

    # ---------------- SAVE ----------------
    def save_chain(self):
        with open(CHAIN_FILE, "w") as f:
            json.dump(self.chain, f, indent=4)

    # ---------------- LOAD ----------------
    def load_chain(self):
        if os.path.exists(CHAIN_FILE):
            with open(CHAIN_FILE, "r") as f:
                self.chain = json.load(f)
        else:
            self.chain = []
