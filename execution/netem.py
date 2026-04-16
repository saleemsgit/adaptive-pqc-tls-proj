#!/usr/bin/env python3
"""
Network condition emulation using Linux tc (traffic control).

Applies delay, jitter, and packet loss to localhost or specified interface.
Uses context manager pattern for clean setup/teardown.
"""
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

class NetemError(Exception):
    """Raised when netem operations fail."""
    pass

class NetemScenario:
    """Context manager for applying network conditions via tc netem."""
    
    def __init__(self, interface: str = "lo", delay_ms: float = 0, 
                 jitter_ms: float = 0, loss_pct: float = 0):
        """
        Initialize network scenario.
        
        Args:
            interface: Network interface (default: lo for localhost)
            delay_ms: Base delay in milliseconds
            jitter_ms: Jitter in milliseconds
            loss_pct: Packet loss percentage (0-100)
        """
        self.interface = interface
        self.delay_ms = max(0, delay_ms)
        self.jitter_ms = max(0, jitter_ms)
        self.loss_pct = max(0, min(100, loss_pct))
        self.active = False
    
    def __enter__(self):
        """Apply network conditions."""
        if self.delay_ms == 0 and self.jitter_ms == 0 and self.loss_pct == 0:
            # No conditions to apply
            return self
        
        try:
            # Clean any existing qdisc
            self._run_tc(["qdisc", "del", "dev", self.interface, "root"], ignore_errors=True)
            time.sleep(0.1)
            
            # Build netem command
            cmd = ["qdisc", "add", "dev", self.interface, "root", "netem"]
            
            if self.delay_ms > 0:
                cmd.extend(["delay", f"{self.delay_ms}ms"])
                
                # Add jitter if specified
                if self.jitter_ms > 0:
                    cmd.extend([f"{self.jitter_ms}ms", "distribution", "normal"])
            
            if self.loss_pct > 0:
                cmd.extend(["loss", f"{self.loss_pct}%"])
            
            # Apply the qdisc
            self._run_tc(cmd)
            self.active = True
            
            print(f"✓ Netem applied to {self.interface}: "
                  f"delay={self.delay_ms}ms, jitter={self.jitter_ms}ms, loss={self.loss_pct}%",
                  file=sys.stderr)
            
        except Exception as e:
            raise NetemError(f"Failed to apply netem: {e}")
        
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Remove network conditions."""
        if not self.active:
            return
        
        try:
            self._run_tc(["qdisc", "del", "dev", self.interface, "root"], ignore_errors=True)
            self.active = False
            print(f"✓ Netem removed from {self.interface}", file=sys.stderr)
        except Exception as e:
            print(f"⚠ Warning: Failed to remove netem: {e}", file=sys.stderr)
    
    def _run_tc(self, args, ignore_errors=False):
        """Execute tc command with sudo."""
        cmd = ["sudo", "tc"] + args
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0 and not ignore_errors:
            raise NetemError(f"tc command failed: {result.stderr}")
        
        return result
    
    def __repr__(self):
        return f"NetemScenario(iface={self.interface}, delay={self.delay_ms}ms, jitter={self.jitter_ms}ms, loss={self.loss_pct}%)"


@contextmanager
def apply_network_conditions(interface: str = "lo", delay_ms: float = 0,
                            jitter_ms: float = 0, loss_pct: float = 0):
    """
    Context manager for applying network conditions.
    
    Usage:
        with apply_network_conditions(delay_ms=80):
            # Run your TLS handshakes here
            pass
    """
    scenario = NetemScenario(interface, delay_ms, jitter_ms, loss_pct)
    with scenario:
        yield scenario


if __name__ == "__main__":
    # Quick test
    print("Testing netem wrapper...")
    try:
        with apply_network_conditions(delay_ms=50, jitter_ms=10):
            print("Network conditions applied. Run 'ping localhost' to test.")
            time.sleep(2)
        print("✓ Test passed!")
    except NetemError as e:
        print(f"✗ Test failed: {e}", file=sys.stderr)
        sys.exit(1)
