import json
import os

MCP_STATUS_FILE = "mcp_status.json"

def update_status(data: dict):
    """Komut ve yanıt durumunu güncelle"""
    try:
        if os.path.exists(MCP_STATUS_FILE):
            with open(MCP_STATUS_FILE, "r") as f:
                status = json.load(f)
        else:
            status = {}

        status.update(data)

        with open(MCP_STATUS_FILE, "w") as f:
            json.dump(status, f, indent=4)
        print("MCP durumu güncellendi:", data)
    except Exception as e:
        print("MCP güncelleme hatası:", e)

def read_status():
    """Güncel durumu oku"""
    if os.path.exists(MCP_STATUS_FILE):
        with open(MCP_STATUS_FILE, "r") as f:
            return json.load(f)
    return {}
