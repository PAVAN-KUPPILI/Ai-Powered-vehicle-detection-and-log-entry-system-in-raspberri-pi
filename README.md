# ANPR (Automatic Number Plate Recognition) System

Professional-grade license plate detection, recognition, and logging system with real-time web dashboard.

## 📁 Project Structure

```
project-root/
│
├── 📄 main.py                              [MAIN APPLICATION]
│   └── Core detection engine, handles image/video/live input
│
├── 🗄️  db.py                               [DATABASE MODULE]
│   └── SQLite operations, CRUD functions
│
├── 🔧 util.py                              [UTILITIES]
│   └── OCR engine, character mapping, license plate validation
│
├── 🌐 app.py                               [FLASK WEB SERVER]
│   └── REST API endpoints, dashboard backend
│
├── 📋 requirements.txt                     [DEPENDENCIES]
│   └── All Python packages needed
│
├── 🗂️ templates/                           [WEB TEMPLATES]
│   └── index.html                         Main dashboard page
│
├── 🎨 static/                              [STATIC FILES]
│   ├── style.css                          Dashboard styling
│   └── script.js                          Dashboard functionality
│
├── 🤖 models/                              [ML MODELS]
│   └── best.pt                            Plate detection model (custom)
│
├── 📷 plates/                              [CROPPED IMAGES] (auto-created)
│   └── YYYYMMDD_HHMMSS_PLATENO.jpg       Cropped plate images
│
├── 🎯 sort/                                [TRACKING MODULE]
│   ├── sort.py                            Multi-object tracking
│   ├── requirements.txt
│   └── data/                              Training data
│
├── 💿 anpr_database.db                    [DATABASE] (auto-created)
│   └── SQLite database with detection logs
│
├── 🤖 yolov8n.pt                          [COCO MODEL]
│   └── Vehicle detection model
│
└── 📚 Documentation
    └── README.md                          This file
```

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Process an Image
```bash
python main.py --input "path/to/image.jpg"
```

### 3. View Web Dashboard
```bash
python app.py
# Open http://localhost:5000
```

## 📊 Command Guide

### Image Detection
```bash
python main.py --input "C:\path\image.jpg"
```

### Video Detection
```bash
python main.py --input "C:\path\video.mp4"
```

### Live Webcam
```bash
python main.py --input 0 --mode live
```

### Advanced Options
```bash
# Save output video
python main.py --input "video.mp4" --out "output.mp4" --save-out

# Specify vehicle classes
python main.py --input "image.jpg" --classes "car,bus,truck"

# Skip frames for speed (process 1 in 3 frames)
python main.py --input "video.mp4" --detect-interval 3

# Disable display window
python main.py --input "video.mp4" --no-window

# Real-time playback
python main.py --input "video.mp4" --realtime
```

## 💻 Core Modules

### main.py
- **Purpose**: Main detection and processing engine
- **Handles**: Image, Video, Live camera input
- **Features**:
  - Vehicle detection using YOLOv8
  - License plate detection
  - Multi-object tracking (SORT algorithm)
  - Database logging
  - Image saving

### db.py
- **Purpose**: Database operations
- **Functions**:
  - `init_database()` - Create/initialize DB
  - `insert_detection()` - Log new detection
  - `get_all_detections()` - Retrieve all records
  - `get_detections_by_date()` - Filter by date
  - `get_detections_by_date_range()` - Filter by date range
  - `get_detections_by_time_range()` - Filter by time
  - `search_by_license_plate()` - Search by plate
  - `delete_detection()` - Delete record
  - `get_detection_by_id()` - Get specific record

### util.py
- **Purpose**: Utility functions & OCR
- **Features**:
  - Multi-preprocessing OCR pipeline
  - Character mapping & correction
  - License plate format validation
  - Support for multi-row plates
  - Text extraction and formatting

### app.py
- **Purpose**: Flask REST API server
- **Endpoints**:
  - `GET /` - Dashboard page
  - `GET /api/detections` - Get detections (with filters)
  - `GET /api/detection/<id>` - Get specific detection
  - `GET /api/image/<id>` - Get image path
  - `GET /api/stats` - Get statistics
  - `DELETE /api/delete/<id>` - Delete record
  - `GET /plates/<filename>` - Serve image

## 📊 Database Schema

**Table: detections**

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| sno | INTEGER | Serial number |
| timestamp | DATETIME | Full timestamp |
| date | TEXT | YYYY-MM-DD |
| time | TEXT | HH:MM:SS |
| vehicle_type | TEXT | Car, Motorcycle, Bus, etc. |
| license_plate | TEXT | Detected plate number |
| plate_image_path | TEXT | Path to cropped image |
| detection_score | REAL | OCR confidence (0-1) |
| frame_number | INTEGER | Video frame number |
| vehicle_id | INTEGER | Tracking ID |

## 🎯 Dashboard Features

### Filters
- **Show All**: Display all records
- **Filter by Date**: Select specific date
- **Date Range**: Select date range
- **Time Range**: Select time range
- **Search**: Find by license plate (partial match)

### Actions
- **View**: Click to preview cropped plate image
- **Delete**: Remove record from database
- **Statistics**: View total detections, vehicle types

### Display
- **Pagination**: 10 records per page
- **Modal Preview**: Large image view with details
- **Real-time Updates**: Auto-refresh on page load

## 🔧 Configuration

### Adjust Detection Sensitivity
Edit `main.py`, line with NMSBoxes:
```python
cv2.dnn.NMSBoxes(boxes_xywh, scores, 0.2, 0.5)
# Lower values = stricter duplicate removal
```

### Change Vehicle Classes
Edit `main.py` parse_args():
```python
p.add_argument('--classes', default='car,motorcycle,bus,truck')
# Available: person, bicycle, car, motorcycle, airplane, bus, train, truck, boat
```

### Adjust OCR Confidence Threshold
Edit `util.py`:
```python
if best_score > 0.7:  # Change 0.7 to desired threshold
    break
```

## 📈 Performance Tips

### For Faster Processing
- Use `--detect-interval 3` to skip frames
- Reduce YOLO model size (yolov8n < yolov8s < yolov8m)
- Disable window display with `--no-window`
- Run on GPU if available

### For Better Accuracy
- Process every frame (`--detect-interval 1`)
- Use larger YOLO model
- Ensure good lighting on number plates
- Use high-quality images/video

## 🛠️ Troubleshooting

| Problem | Solution |
|---------|----------|
| "Cannot read image" | Use absolute path: `C:\full\path\to\image.jpg` |
| "NO_OCR" output | Improve image quality, check lighting |
| Dashboard not loading | Run `python app.py`, check port 5000 |
| Database locked | Close dashboard before running detection |
| Poor accuracy | Use better quality images, improve lighting |

## 📋 File Size Reference

| File | Size | Purpose |
|------|------|---------|
| main.py | ~450 lines | Detection engine |
| app.py | ~200 lines | Flask server |
| db.py | ~200 lines | Database module |
| util.py | ~220 lines | OCR & utilities |
| models/best.pt | ~6-12 MB | Plate detector model |
| yolov8n.pt | ~13 MB | Vehicle detector model |
| templates/index.html | ~150 lines | Dashboard HTML |
| static/style.css | ~400 lines | Dashboard styling |
| static/script.js | ~300 lines | Dashboard JavaScript |

## 🔐 Security Notes

- Database stored locally in project directory
- Images stored in `plates/` folder
- Dashboard accessible on localhost by default
- For production: Use environment variables, add authentication

## 📚 What Each File Does

### Detection Engine (main.py)
1. Parse command-line arguments
2. Load ML models (YOLOv8 + custom plate detector)
3. Initialize tracking system (SORT)
4. Process input (image/video/live)
5. Save plates and log to database

### Database (db.py)
1. Create SQLite database on startup
2. Insert detection records
3. Query records with various filters
4. Delete records by ID
5. Manage table schema

### OCR Engine (util.py)
1. Read license plate image
2. Apply multiple preprocessing techniques
3. Extract text using EasyOCR
4. Map characters (O→0, l→1, etc.)
5. Validate plate format
6. Return best result with confidence score

### Web Server (app.py)
1. Serve Flask application
2. Provide REST API endpoints
3. Handle database queries
4. Serve cropped plate images
5. Calculate statistics

### Dashboard (HTML/CSS/JS)
1. Display real-time statistics
2. Provide filtering interface
3. Show detection table with pagination
4. Preview images in modal
5. Delete records from UI

## 🚀 System Ready!

Your ANPR system is fully operational with:
- ✅ Professional detection engine
- ✅ Multi-row plate support
- ✅ SQLite database logging
- ✅ Web dashboard with filtering
- ✅ Image preview functionality
- ✅ RESTful API
- ✅ Clean file structure

**Start detecting!** 🚗📷
