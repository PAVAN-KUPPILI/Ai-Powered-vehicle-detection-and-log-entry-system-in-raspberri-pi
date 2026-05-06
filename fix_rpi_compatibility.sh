#!/bin/bash

# RPi Binary Compatibility Fix Script
# This script targets the "Illegal instruction" error by cleaning up 
# incompatible library binaries and installing ARM-friendly versions.

echo "--- Starting RPi ANPR Environment Repair ---"

# 1. Activate Virtual Environment
if [ -d "venv" ]; then
    echo "[1/4] Activating venv..."
    source venv/bin/activate
elif [ -d ".venv" ]; then
    echo "[1/4] Activating .venv..."
    source .venv/bin/activate
else
    # Try creating one if missing
    echo "[1/4] No virtual environment found. Creating one..."
    python3 -m venv venv
    source venv/bin/activate
fi

# 2. Complete Cleanup
echo "[2/4] Uninstalling potentially corrupt/incompatible binaries..."
pip uninstall -y numpy opencv-python opencv-python-headless ultralytics torch torchvision torchaudio

# 3. Targeted Reinstall
echo "[3/4] Installing ARM-safe versions..."

# Fix for NumPy 1.26+ issue on some RPi OS versions
pip install "numpy<1.26.0"

# Fix for OpenCV Illegal Instruction
pip install opencv-python-headless

# Install Torch and Ultralytics (Pi-friendly versions)
# We install them explicitly to avoid caching issues
# For 32-bit Pi systems, torch might need extra steps, but this is standard for 64-bit
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install ultralytics

# 4. Final Verification
echo "[4/4] Verifying installations..."
python3 -c "import numpy; import cv2; import torch; import ultralytics; print('--- Verification Success: All modules imported without Illegal Instruction ---')"

echo "--- Repair Complete. Try running the system now ---"
