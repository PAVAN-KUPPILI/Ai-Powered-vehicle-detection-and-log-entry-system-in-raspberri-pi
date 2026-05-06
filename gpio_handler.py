import time
import threading
import sys

# Default GPIO Pin Numbers (BCM mode)
# You can change these to match your wiring
LED_PIN = 23
BUZZER_PIN = 24

# Mock RPi.GPIO if not available (e.g., on Windows)
try:
    import RPi.GPIO as GPIO
    IS_RPI = True
except ImportError:
    IS_RPI = False
    print(" [GPIO] RPi.GPIO not found. Running in simulation mode (Windows/Linux PC).")
    
    # Mock class to prevent errors on Windows
    class MockGPIO:
        BCM = 'BCM'
        OUT = 'OUT'
        HIGH = 'HIGH'
        LOW = 'LOW'
        def setmode(self, mode): pass
        def setup(self, pin, mode): pass
        def output(self, pin, state): pass
        def cleanup(self): pass
        def setwarnings(self, flag): pass
    
    GPIO = MockGPIO()

def setup_gpio():
    """Setting up the GPIO pins for LED and Buzzer."""
    if IS_RPI:
        try:
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(LED_PIN, GPIO.OUT)
            GPIO.setup(BUZZER_PIN, GPIO.OUT)
            
            # Ensure they are off initially
            GPIO.output(LED_PIN, GPIO.LOW)
            GPIO.output(BUZZER_PIN, GPIO.LOW)
            print(f" [GPIO] Setup complete. LED on GPIO {LED_PIN}, Buzzer on GPIO {BUZZER_PIN}")
        except Exception as e:
            print(f" [GPIO] Error setting up GPIO: {e}")

def _alert_thread_func(duration=1.0):
    """Function to run in a separate thread to avoid blocking detection."""
    try:
        if IS_RPI:
            GPIO.output(LED_PIN, GPIO.HIGH)
            GPIO.output(BUZZER_PIN, GPIO.HIGH)
        else:
            print(f" [GPIO SIMULATION] 🔴 LED ON | 🔊 BUZZER ON")
            
        time.sleep(duration)
        
        if IS_RPI:
            GPIO.output(LED_PIN, GPIO.LOW)
            GPIO.output(BUZZER_PIN, GPIO.LOW)
        else:
            print(f" [GPIO SIMULATION] ⚫ LED OFF | 🔇 BUZZER OFF")
            
    except Exception as e:
        print(f" [GPIO] Error in alert thread: {e}")

def trigger_alert(duration=1.0):
    """
    Triggers the LED and Buzzer for a short duration.
    Runs in a non-blocking thread so video processing doesn't freeze.
    """
    # Create and start a thread
    t = threading.Thread(target=_alert_thread_func, args=(duration,))
    t.daemon = True # Daemon thread ensuring it doesn't block program exit
    t.start()

def cleanup():
    """Clean up GPIO settings on exit."""
    if IS_RPI:
        GPIO.cleanup()
