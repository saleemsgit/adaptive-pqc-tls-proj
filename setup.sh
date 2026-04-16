#!/bin/bash
# Quick setup script for Adaptive PQC/TLS Selector project
# Run: bash setup.sh

set -e

echo "=== Adaptive PQC/TLS Selector - Quick Setup ==="
echo

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.9 or later."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✅ Python $PYTHON_VERSION found"

# Create virtual environment
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
else
    echo "✅ Virtual environment already exists"
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source .venv/bin/activate

# Upgrade pip
echo "📥 Upgrading pip..."
pip install --upgrade pip setuptools wheel > /dev/null 2>&1

# Install dependencies
echo "📚 Installing dependencies from requirements.txt..."
pip install -r requirements.txt

echo
echo "=== Setup Complete! ==="
echo
echo "To activate the environment in the future:"
echo "  source .venv/bin/activate"
echo
echo "To run the selector demo:"
echo "  python3 scripts/adaptive_select_improved.py --policy balanced --security-mode l3 --json"
echo
echo "To run full evaluation:"
echo "  python3 scripts/run_matrix.py"
echo
