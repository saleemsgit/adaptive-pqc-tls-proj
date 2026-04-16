#!/usr/bin/env python3
"""
Parse OpenSSL s_client output to extract negotiated TLS group.

Captures what group was actually selected by the server.
Critical for verifying that adaptive selection matches reality.
"""
import re
import subprocess
from pathlib import Path
from typing import Optional

class NegotiationParseError(Exception):
    """Raised when negotiation parsing fails."""
    pass

def extract_negotiated_group(openssl_output: str) -> Optional[str]:
    """
    Extract the negotiated group from openssl s_client output.
    
    Looks for patterns like:
      "Supported groups: X25519, mlkem768, ..."
      "ECDHE-based key exchange with curve X25519"
      "shared curve: X25519MLKEM768"
      "selected group: X25519MLKEM768"
    
    Args:
        openssl_output: Full stdout from openssl s_client
    
    Returns:
        Group name (e.g., "X25519MLKEM768") or None if not found
    """
    if not openssl_output:
        return None
    
    # Pattern 1: "shared curve:" or "selected group:"
    match = re.search(r'(?:shared curve|selected group):\s*([A-Za-z0-9_]+)', openssl_output)
    if match:
        return match.group(1)
    
    # Pattern 2: Key exchange info
    match = re.search(r'Supported groups:.*?([A-Za-z0-9_MLKEM]+)', openssl_output)
    if match:
        group = match.group(1)
        if group not in ['Supported', 'groups']:
            return group
    
    # Pattern 3: ECDHE/X25519/mlkem patterns
    match = re.search(r'(?:curve|group)\s+([A-Za-z0-9_]+)', openssl_output)
    if match:
        return match.group(1)
    
    # Pattern 4: TLS 1.3 key_share extension
    match = re.search(r'key_share.*?([A-Za-z0-9_MLKEM]+)', openssl_output)
    if match:
        return match.group(1)
    
    return None

def run_tls_handshake(host: str, port: int, intended_group: str = None, 
                     timeout_sec: int = 10) -> dict:
    """
    Run openssl s_client and capture negotiation info.
    
    Args:
        host: Server hostname/IP
        port: Server port
        intended_group: What we intended to request (for logging)
        timeout_sec: Timeout for openssl command
    
    Returns:
        Dict with:
          - negotiated_group: Group actually selected (or None)
          - raw_output: Full openssl output
          - returncode: OpenSSL exit code
          - error: Error message if any
    """
    result = {
        "negotiated_group": None,
        "raw_output": "",
        "returncode": -1,
        "error": None,
        "intended_group": intended_group
    }
    
    try:
        # Run openssl s_client
        cmd = [
            "openssl", "s_client",
            "-connect", f"{host}:{port}",
            "-tls1_3",  # Force TLS 1.3 for PQC support
            "-quiet",
        ]
        
        proc = subprocess.run(
            cmd,
            input=b"Q\n",  # Send quit command
            capture_output=True,
            text=False,
            timeout=timeout_sec
        )
        
        result["returncode"] = proc.returncode
        output = proc.stdout.decode('utf-8', errors='ignore') + \
                 proc.stderr.decode('utf-8', errors='ignore')
        result["raw_output"] = output
        
        # Extract negotiated group
        group = extract_negotiated_group(output)
        result["negotiated_group"] = group
        
        if not group:
            result["error"] = "Could not parse negotiated group from output"
        
    except subprocess.TimeoutExpired:
        result["error"] = f"Timeout after {timeout_sec}s"
    except Exception as e:
        result["error"] = str(e)
    
    return result

def verify_negotiation(intended_group: str, negotiated_group: Optional[str]) -> dict:
    """
    Verify that intended and negotiated groups match.
    
    Args:
        intended_group: What selector chose (e.g., "X25519MLKEM768")
        negotiated_group: What server actually accepted (e.g., "X25519MLKEM768")
    
    Returns:
        Dict with:
          - match: bool - did they match?
          - intended: str
          - negotiated: str
          - mismatch_type: str or None ("missing", "downgrade", "unexpected")
    """
    result = {
        "match": False,
        "intended": intended_group,
        "negotiated": negotiated_group,
        "mismatch_type": None
    }
    
    if negotiated_group is None:
        result["mismatch_type"] = "missing"
        return result
    
    # Normalize for comparison (handle case variations)
    intended_norm = str(intended_group).lower()
    negotiated_norm = str(negotiated_group).lower()
    
    if intended_norm == negotiated_norm:
        result["match"] = True
        return result
    
    # Check if it's a downgrade (negotiated is weaker than intended)
    security_map = {
        "x25519": 1,
        "mlkem512": 2,
        "mlkem768": 3,
        "mlkem1024": 4,
    }
    
    # Extract base algorithms
    intended_algs = [a.lower() for a in intended_norm.split('_')]
    negotiated_algs = [a.lower() for a in negotiated_norm.split('_')]
    
    # If any algorithm in negotiated is weaker than in intended, it's a downgrade
    for n_alg in negotiated_algs:
        for i_alg in intended_algs:
            i_sec = security_map.get(i_alg, 0)
            n_sec = security_map.get(n_alg, 0)
            if n_sec < i_sec:
                result["mismatch_type"] = "downgrade"
                return result
    
    result["mismatch_type"] = "unexpected"
    return result


if __name__ == "__main__":
    # Quick test
    print("Testing negotiation parser...")
    
    # Test output parsing
    sample_output = """
    Supported groups: X25519, mlkem768, P-256, P-384, P-521, ffdhe2048, ffdhe3072, ffdhe4096, ffdhe6144, ffdhe8192, X25519MLKEM768
    shared curve: X25519MLKEM768
    """
    
    group = extract_negotiated_group(sample_output)
    print(f"Extracted group: {group}")
    assert group == "X25519MLKEM768", f"Expected X25519MLKEM768, got {group}"
    
    # Test verification
    result = verify_negotiation("X25519MLKEM768", "X25519MLKEM768")
    assert result["match"], "Verification failed"
    
    print("✓ Tests passed!")
