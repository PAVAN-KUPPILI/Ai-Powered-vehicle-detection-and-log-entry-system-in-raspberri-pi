from flask import Flask, render_template, request, jsonify
import db
import os
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Get the script directory for relative paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
app.config['PLATES_FOLDER'] = os.path.join(SCRIPT_DIR, 'plates')


@app.route('/')
def index():
    """Main dashboard page."""
    return render_template('index.html')


@app.route('/api/detections', methods=['GET'])
def get_detections():
    """Get all detections or filtered detections."""
    try:
        filter_type = request.args.get('filter_type', 'all')
        
        if filter_type == 'all':
            detections = db.get_all_detections()
        
        elif filter_type == 'date':
            date = request.args.get('date')
            if date:
                detections = db.get_detections_by_date(date)
            else:
                detections = db.get_all_detections()
        
        elif filter_type == 'date_range':
            start_date = request.args.get('start_date')
            end_date = request.args.get('end_date')
            if start_date and end_date:
                detections = db.get_detections_by_date_range(start_date, end_date)
            else:
                detections = db.get_all_detections()
        
        elif filter_type == 'time_range':
            start_date = request.args.get('start_date')
            start_time = request.args.get('start_time')
            end_date = request.args.get('end_date')
            end_time = request.args.get('end_time')
            if all([start_date, start_time, end_date, end_time]):
                detections = db.get_detections_by_time_range(start_date, start_time, end_date, end_time)
            else:
                detections = db.get_all_detections()
        
        elif filter_type == 'license_plate':
            license_plate = request.args.get('license_plate')
            if license_plate:
                detections = db.search_by_license_plate(license_plate)
            else:
                detections = db.get_all_detections()
        
        else:
            detections = db.get_all_detections()
        
        # Convert to list of dicts for JSON response and check known vehicles
        columns = db.get_column_names()
        detections_list = []
        for row in detections:
            detection_dict = {}
            for i, col in enumerate(columns):
                detection_dict[col] = row[i]
            
            # Check if this detection's license plate belongs to a known vehicle
            license_plate = detection_dict.get('license_plate', '')
            known_vehicle = db.get_known_vehicle_by_plate(license_plate)
            if known_vehicle:
                detection_dict['vehicle_name'] = known_vehicle[1]
                detection_dict['is_known'] = True
            else:
                detection_dict['vehicle_name'] = None
                detection_dict['is_known'] = False
            
            detections_list.append(detection_dict)
        
        return jsonify({
            'status': 'success',
            'total': len(detections_list),
            'data': detections_list
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/detection/<int:detection_id>', methods=['GET'])
def get_detection(detection_id):
    """Get a specific detection by ID."""
    try:
        detection = db.get_detection_by_id(detection_id)
        if detection:
            columns = db.get_column_names()
            detection_dict = {}
            for i, col in enumerate(columns):
                detection_dict[col] = detection[i]
            
            return jsonify({
                'status': 'success',
                'data': detection_dict
            })
        else:
            return jsonify({
                'status': 'error',
                'message': 'Detection not found'
            }), 404
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/image/<int:detection_id>', methods=['GET'])
def get_image(detection_id):
    """Get the image path for a detection."""
    try:
        detection = db.get_detection_by_id(detection_id)
        if detection:
            columns = db.get_column_names()
            detection_dict = {}
            for i, col in enumerate(columns):
                detection_dict[col] = detection[i]
            
            image_path = detection_dict.get('plate_image_path', '')
            if os.path.exists(image_path):
                return jsonify({
                    'status': 'success',
                    'image_path': image_path,
                    'image_url': f'/plates/{os.path.basename(image_path)}'
                })
            else:
                return jsonify({
                    'status': 'error',
                    'message': 'Image file not found'
                }), 404
        else:
            return jsonify({
                'status': 'error',
                'message': 'Detection not found'
            }), 404
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/plates/<filename>')
def serve_plate_image(filename):
    """Serve cropped plate images."""
    from flask import send_from_directory
    plates_folder = app.config['PLATES_FOLDER']
    try:
        return send_from_directory(plates_folder, filename)
    except Exception as e:
        return jsonify({'error': str(e)}), 404


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get statistics about detections."""
    try:
        all_detections = db.get_all_detections()
        
        # Calculate statistics
        total = len(all_detections)
        vehicle_types = {}
        
        columns = db.get_column_names()
        vehicle_type_idx = columns.index('vehicle_type')
        
        for detection in all_detections:
            vtype = detection[vehicle_type_idx]
            vehicle_types[vtype] = vehicle_types.get(vtype, 0) + 1
        
        return jsonify({
            'status': 'success',
            'total_detections': total,
            'vehicle_types': vehicle_types
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


# Known Vehicle Management Routes

@app.route('/api/known-vehicles', methods=['GET'])
def get_known_vehicles():
    """Get all known vehicles."""
    try:
        vehicles = db.get_all_known_vehicles()
        vehicles_list = []
        
        for v in vehicles:
            vehicles_list.append({
                'id': v[0],
                'vehicle_name': v[1],
                'license_plate': v[2],
                'vehicle_type': v[3],
                'created_at': v[4]
            })
        
        return jsonify({
            'status': 'success',
            'total': len(vehicles_list),
            'data': vehicles_list
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/known-vehicles', methods=['POST'])
def add_known_vehicle():
    """Add a new known vehicle."""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'status': 'error',
                'message': 'No data provided'
            }), 400
        
        vehicle_name = data.get('vehicle_name', '').strip()
        license_plate = data.get('license_plate', '').strip().upper()
        vehicle_type = data.get('vehicle_type', '').strip()
        
        if not vehicle_name or not license_plate or not vehicle_type:
            return jsonify({
                'status': 'error',
                'message': 'Missing required fields: vehicle_name, license_plate, vehicle_type'
            }), 400
        
        success, message = db.add_known_vehicle(vehicle_name, license_plate, vehicle_type)
        
        if success:
            return jsonify({
                'status': 'success',
                'message': message
            }), 201
        else:
            return jsonify({
                'status': 'error',
                'message': message
            }), 400
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/known-vehicles/<int:vehicle_id>', methods=['PUT'])
def update_known_vehicle(vehicle_id):
    """Update a known vehicle."""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'status': 'error',
                'message': 'No data provided'
            }), 400
        
        vehicle_name = data.get('vehicle_name', '').strip()
        license_plate = data.get('license_plate', '').strip().upper()
        vehicle_type = data.get('vehicle_type', '').strip()
        
        if not vehicle_name or not license_plate or not vehicle_type:
            return jsonify({
                'status': 'error',
                'message': 'Missing required fields: vehicle_name, license_plate, vehicle_type'
            }), 400
        
        success, message = db.update_known_vehicle(vehicle_id, vehicle_name, license_plate, vehicle_type)
        
        if success:
            return jsonify({
                'status': 'success',
                'message': message
            }), 200
        else:
            return jsonify({
                'status': 'error',
                'message': message
            }), 400
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/known-vehicles/<int:vehicle_id>', methods=['DELETE'])
def delete_known_vehicle(vehicle_id):
    """Delete a known vehicle."""
    try:
        success, message = db.delete_known_vehicle(vehicle_id)
        
        if success:
            return jsonify({
                'status': 'success',
                'message': message
            }), 200
        else:
            return jsonify({
                'status': 'error',
                'message': message
            }), 400
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/check-known-vehicle/<license_plate>', methods=['GET'])
def check_known_vehicle(license_plate):
    """Check if a license plate belongs to a known vehicle."""
    try:
        vehicle = db.get_known_vehicle_by_plate(license_plate)
        
        if vehicle:
            return jsonify({
                'status': 'success',
                'found': True,
                'vehicle_name': vehicle[1],
                'license_plate': vehicle[2],
                'vehicle_type': vehicle[3]
            })
        else:
            return jsonify({
                'status': 'success',
                'found': False
            })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/api/delete/<int:detection_id>', methods=['DELETE'])
def delete_detection(detection_id):
    """Delete a detection record."""
    try:
        db.delete_detection(detection_id)
        return jsonify({
            'status': 'success',
            'message': 'Detection deleted successfully'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


if __name__ == '__main__':
    # Initialize database
    db.init_database()
    
    # Run Flask app
    app.run(debug=True, host='0.0.0.0', port=5000)
