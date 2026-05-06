import sqlite3
import os
from datetime import datetime

DATABASE_PATH = 'anpr_database.db'


def init_database():
    """Initialize the SQLite database with the required tables."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Create detections table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sno INTEGER,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            date TEXT,
            time TEXT,
            vehicle_type TEXT,
            license_plate TEXT,
            plate_image_path TEXT,
            detection_score REAL,
            frame_number INTEGER,
            vehicle_id INTEGER
        )
    ''')
    
    # Create known_vehicles table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS known_vehicles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_name TEXT NOT NULL,
            license_plate TEXT NOT NULL UNIQUE,
            vehicle_type TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()


def insert_detection(vehicle_type, license_plate, plate_image_path, detection_score=0.0, frame_number=0, vehicle_id=0):
    """
    Insert a detection record into the database.
    
    Args:
        vehicle_type (str): Type of vehicle (car, motorcycle, bus, truck, etc.)
        license_plate (str): The detected license plate number
        plate_image_path (str): Path to the saved cropped plate image
        detection_score (float): OCR confidence score
        frame_number (int): Frame number from video
        vehicle_id (int): Vehicle tracking ID
    """
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    from datetime import timedelta
    # Explicitly calculate IST (+5:30) from UTC to avoid server-dependent local time issues
    now_utc = datetime.utcnow()
    now_ist = now_utc + timedelta(hours=5, minutes=30)
    
    date = now_ist.strftime('%Y-%m-%d')
    time = now_ist.strftime('%H:%M:%S')
    
    # We should also pass a custom IST timestamp if we want to override SQLite's UTC default
    timestamp_ist = now_ist.strftime('%Y-%m-%d %H:%M:%S')
    
    # Get the next sno
    cursor.execute('SELECT MAX(sno) FROM detections')
    result = cursor.fetchone()
    sno = (result[0] or 0) + 1
    
    cursor.execute('''
        INSERT INTO detections 
        (sno, timestamp, date, time, vehicle_type, license_plate, plate_image_path, detection_score, frame_number, vehicle_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (sno, timestamp_ist, date, time, vehicle_type, license_plate, plate_image_path, detection_score, frame_number, vehicle_id))
    
    conn.commit()
    conn.close()


def get_all_detections():
    """Get all detection records from the database."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM detections ORDER BY timestamp DESC')
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def get_detections_by_date(date):
    """Get detections filtered by date (YYYY-MM-DD format)."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM detections WHERE date = ? ORDER BY time DESC', (date,))
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def get_detections_by_date_range(start_date, end_date):
    """Get detections within a date range."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM detections 
        WHERE date BETWEEN ? AND ? 
        ORDER BY timestamp DESC
    ''', (start_date, end_date))
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def get_detections_by_time_range(start_date, start_time, end_date, end_time):
    """Get detections within a time range."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM detections 
        WHERE (date > ? OR (date = ? AND time >= ?))
        AND (date < ? OR (date = ? AND time <= ?))
        ORDER BY timestamp DESC
    ''', (start_date, start_date, start_time, end_date, end_date, end_time))
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def search_by_license_plate(license_plate):
    """Search detections by license plate number (partial match)."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM detections 
        WHERE license_plate LIKE ? 
        ORDER BY timestamp DESC
    ''', (f'%{license_plate}%',))
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def get_column_names():
    """Get the column names of the detections table."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('PRAGMA table_info(detections)')
    columns = cursor.fetchall()
    
    conn.close()
    
    return [col[1] for col in columns]


def delete_detection(detection_id):
    """Delete a detection record by ID."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM detections WHERE id = ?', (detection_id,))
    
    conn.commit()
    conn.close()


def get_detection_by_id(detection_id):
    """Get a specific detection by ID."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM detections WHERE id = ?', (detection_id,))
    row = cursor.fetchone()
    
    conn.close()
    
    return row


# Known Vehicle Management Functions

def add_known_vehicle(vehicle_name, license_plate, vehicle_type):
    """Add a known vehicle to the database."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO known_vehicles (vehicle_name, license_plate, vehicle_type)
            VALUES (?, ?, ?)
        ''', (vehicle_name, license_plate.upper(), vehicle_type))
        
        conn.commit()
        conn.close()
        return True, 'Vehicle added successfully'
    except sqlite3.IntegrityError:
        conn.close()
        return False, 'License plate already exists'
    except Exception as e:
        conn.close()
        return False, str(e)


def get_all_known_vehicles():
    """Get all known vehicles."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM known_vehicles ORDER BY created_at DESC')
    rows = cursor.fetchall()
    
    conn.close()
    
    return rows


def get_known_vehicle_by_plate(license_plate):
    """Get a known vehicle by license plate."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM known_vehicles WHERE license_plate = ?', (license_plate.upper(),))
    row = cursor.fetchone()
    
    conn.close()
    
    return row


def update_known_vehicle(vehicle_id, vehicle_name, license_plate, vehicle_type):
    """Update a known vehicle."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            UPDATE known_vehicles 
            SET vehicle_name = ?, license_plate = ?, vehicle_type = ?
            WHERE id = ?
        ''', (vehicle_name, license_plate.upper(), vehicle_type, vehicle_id))
        
        conn.commit()
        conn.close()
        return True, 'Vehicle updated successfully'
    except Exception as e:
        conn.close()
        return False, str(e)


def delete_known_vehicle(vehicle_id):
    """Delete a known vehicle."""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM known_vehicles WHERE id = ?', (vehicle_id,))
        conn.commit()
        conn.close()
        return True, 'Vehicle deleted successfully'
    except Exception as e:
        conn.close()
        return False, str(e)


# Initialize database on module import
if not os.path.exists(DATABASE_PATH):
    init_database()
