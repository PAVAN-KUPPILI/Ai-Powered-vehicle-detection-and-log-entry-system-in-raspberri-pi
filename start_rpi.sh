#!/bin/bash

# ANPR Startup Script for Raspberry Pi 4
# Optimized for performance

echo "Starting ANPR System..."
echo "Mode: Live Camera (0)"
echo "Optimization: Skipping every 3rd frame, No GUI window"

# Activate virtual environment if it exists
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Run main.py with optimized flags
# --detect-interval 3: Only process 1 out of every 3 frames (increases FPS)
# --no-window: Don't show the video window (saves CPU/RAM)
# --input 0: Use default camera
# --mode live: Live mode

python main.py --mode live --input 0 --detect-interval 3 --no-window

echo "System stopped."
