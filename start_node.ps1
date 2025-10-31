# ===========================================
# Distributed Chat Room - PowerShell Startup
# Works locally on Windows 11
# Usage: .\start_node.ps1 server | node1 | node2 | node3
# ===========================================

param(
    [Parameter(Mandatory = $true)]
    [string]$NodeID
)

switch ($NodeID) {
    "server" {
        Write-Host "🚀 Starting File Server..."
        python fileserver.py --host 127.0.0.1 --port 9001
    }

    "node1" {
        Write-Host "💬 Starting Client Node 1..."
        python client.py --node-id node1 --host 127.0.0.1 --port 10001 `
            --peers peers_node1 --fileserver-host 127.0.0.1 --fileserver-port 9001
    }

    "node2" {
        Write-Host "💬 Starting Client Node 2..."
        python client.py --node-id node2 --host 127.0.0.1 --port 10002 `
            --peers peers_node2 --fileserver-host 127.0.0.1 --fileserver-port 9001
    }

    "node3" {
        Write-Host "💬 Starting Client Node 3..."
        python client.py --node-id node3 --host 127.0.0.1 --port 10003 `
            --peers peers_node3 --fileserver-host 127.0.0.1 --fileserver-port 9001
    }

    Default {
        Write-Host "Usage: .\start_node.ps1 [server|node1|node2|node3]" -ForegroundColor Yellow
    }
}