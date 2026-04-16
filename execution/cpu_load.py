#!/usr/bin/env python3
"""
CPU load emulation using stress-ng.

Generates background CPU load for experimental conditions.
Uses context manager pattern for clean startup/shutdown.
"""
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

class CPULoadError(Exception):
    """Raised when CPU load operations fail."""
    pass

class CPULoad:
    """Context manager for applying CPU load via stress-ng."""
    
    def __init__(self, workers: int = 2, timeout_sec: int = None):
        """
        Initialize CPU load generator.
        
        Args:
            workers: Number of worker processes (default: 2)
            timeout_sec: Max runtime in seconds (None = indefinite until __exit__)
        """
        self.workers = max(1, workers)
        self.timeout_sec = timeout_sec
        self.process = None
        self.active = False
    
    def __enter__(self):
        """Start CPU load generator."""
        # Check if stress-ng is available
        result = subprocess.run(["which", "stress-ng"], capture_output=True)
        if result.returncode != 0:
            print("⚠ stress-ng not found. CPU load will be skipped.", file=sys.stderr)
            return self
        
        try:
            cmd = ["stress-ng", "--cpu", str(self.workers), "--quiet"]
            
            if self.timeout_sec:
                cmd.extend(["--timeout", f"{self.timeout_sec}s"])
            else:
                # Default to long timeout if not specified
                cmd.extend(["--timeout", "3600s"])  # 1 hour max
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                preexec_fn=lambda: None
            )
            
            # Give it a moment to start
            time.sleep(0.2)
            
            if self.process.poll() is not None:
                raise CPULoadError("stress-ng process exited immediately")
            
            self.active = True
            print(f"✓ CPU load applied: {self.workers} workers", file=sys.stderr)
            
        except Exception as e:
            raise CPULoadError(f"Failed to start CPU load: {e}")
        
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Stop CPU load generator."""
        if not self.active or self.process is None:
            return
        
        try:
            self.process.terminate()
            # Give it up to 2 seconds to die gracefully
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            
            self.active = False
            print(f"✓ CPU load stopped", file=sys.stderr)
        except Exception as e:
            print(f"⚠ Warning: Failed to stop CPU load: {e}", file=sys.stderr)
    
    def __repr__(self):
        return f"CPULoad(workers={self.workers}, timeout={self.timeout_sec}s)"


@contextmanager
def apply_cpu_load(workers: int = 2, timeout_sec: int = None):
    """
    Context manager for applying CPU load.
    
    Usage:
        with apply_cpu_load(workers=2):
            # Run your TLS handshakes here
            pass
    """
    load = CPULoad(workers, timeout_sec)
    with load:
        yield load


if __name__ == "__main__":
    # Quick test
    print("Testing CPU load wrapper...")
    try:
        print("Applying CPU load for 5 seconds...")
        with apply_cpu_load(workers=1, timeout_sec=5):
            print("CPU load active. Check 'top' to verify.")
            time.sleep(2)
        print("✓ Test passed!")
    except CPULoadError as e:
        print(f"✗ Test failed: {e}", file=sys.stderr)
        sys.exit(1)
