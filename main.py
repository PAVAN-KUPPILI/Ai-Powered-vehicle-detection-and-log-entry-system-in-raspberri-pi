import argparse
import time
import os
import threading
import queue
from datetime import datetime

from ultralytics import YOLO
import cv2
import numpy as np

import util
import db
import gpio_handler  
from sort.sort import *
from util import get_car, read_license_plate


COCO_NAME_TO_ID = {
    'bicycle': 1, 'car': 2, 'motorcycle': 3,
    'bus': 4,'truck': 5
}

COCO_ID_TO_NAME = {v: k for k, v in COCO_NAME_TO_ID.items()}


def save_plate_and_log(plate_crop, license_plate_text, text_score, vehicle_type, vehicle_id, frame_nmr):
    """Save cropped plate image and log to database."""
    if not license_plate_text or license_plate_text == '':
        return
    
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        plates_folder = os.path.join(script_dir, 'plates')
        
        # Create filename with timestamp and plate number
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        plate_filename = f'{timestamp}_{license_plate_text}.jpg'
        plate_path = os.path.join(plates_folder, plate_filename)
        
        # Save the cropped image
        cv2.imwrite(plate_path, plate_crop)
        
        # Log to database
        db.insert_detection(
            vehicle_type=vehicle_type,
            license_plate=license_plate_text,
            plate_image_path=plate_path,
            detection_score=text_score,
            frame_number=frame_nmr,
            vehicle_id=vehicle_id
        )
        
        # [NEW] Trigger GPIO Alert (LED + Buzzer)
        # This runs in a separate thread, so it won't slow down detection
        gpio_handler.trigger_alert(duration=1.0)
        
    except Exception as e:
        print(f'Error saving plate: {e}')


def parse_args():
    p = argparse.ArgumentParser(description='ANPR runner (image/video/live)')
    p.add_argument('--mode', choices=['video', 'image', 'live'], default=None, help='Input mode: image, video, or live')
    p.add_argument('--input', '-i', default=None, help='Input path (image/video) or camera index for live')
    p.add_argument('--out', '-o', default=None, help='Output video path')
    p.add_argument('--save-out', action='store_true', help='Save visualized video to disk')
    p.add_argument('--classes', default='car,motorcycle,bus,truck', help='Comma separated COCO class names')
    p.add_argument('--detect-interval', type=int, default=1, help='Initial detection interval (frames)')
    p.add_argument('--realtime', action='store_true', help='Try to keep playback at original video fps by skipping detection when needed')
    p.add_argument('--no-window', action='store_true', help='Do not open a display window (useful headless)')
    return p.parse_args()


def names_to_ids(names_csv):
    names = [n.strip().lower() for n in names_csv.split(',') if n.strip()]
    ids = []
    for n in names:
        if n in COCO_NAME_TO_ID:
            ids.append(COCO_NAME_TO_ID[n])
    return ids


def draw_box_with_id(frame, box, tid, color=(0, 255, 0)):
    x1, y1, x2, y2 = [int(v) for v in box]
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    cv2.putText(frame, f'ID:{int(tid)}', (x1, max(12, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)


if __name__ == '__main__':
    args = parse_args()
    
    # Validate required arguments
    if args.input is None:
        raise SystemExit('Error: --input is required. Use --input <path> for image/video or --input <camera_index> for live')
    
    if args.mode is None:
        # auto-detect mode
        if args.input.isdigit():
            args.mode = 'live'
        elif os.path.isfile(args.input):
            _ext = os.path.splitext(args.input)[1].lower()
            if _ext in ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'):
                args.mode = 'image'
            else:
                args.mode = 'video'
        else:
            raise SystemExit(f'Error: Cannot find file {args.input}')
    else:
        # auto-detect image mode when an image file path is provided
        if args.mode != 'live' and os.path.isfile(args.input):
            _ext = os.path.splitext(args.input)[1].lower()
            if _ext in ('.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'):
                args.mode = 'image'

    vehicles = names_to_ids(args.classes)
    if len(vehicles) == 0:
        vehicles = [2, 3, 5, 7]

    # Get script directory for relative paths
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # Create plates folder for storing cropped images
    plates_folder = os.path.join(script_dir, 'plates')
    if not os.path.exists(plates_folder):
        os.makedirs(plates_folder)
        print(f'Created plates folder: {plates_folder}')
    
    # Initialize database
    db.init_database()
    
    # [NEW] Initialize GPIO for Raspberry Pi
    gpio_handler.setup_gpio()

    # models
    coco_model_path = os.path.join(script_dir, 'yolov8n.pt')
    license_plate_model_path = os.path.join(script_dir, 'models', 'best.pt')
    
    coco_model = YOLO(coco_model_path)
    license_plate_detector = YOLO(license_plate_model_path) if os.path.exists(license_plate_model_path) else YOLO('best.pt')

    results = {}
    mot_tracker = Sort()

    # modes
    if args.mode == 'image':
        img = cv2.imread(args.input)
        if img is None:
            raise SystemExit(f'Cannot read image {args.input}')

        detections = coco_model(img)[0]
        detections_ = []
        # collect vehicle detections
        for d in detections.boxes.data.tolist():
            x1, y1, x2, y2, score, class_id = d
            if int(class_id) in vehicles:
                detections_.append([x1, y1, x2, y2, score])

        # apply simple NMS to avoid duplicate boxes (helps motorcycles detected twice)
        filtered = []
        if len(detections_) > 0:
            boxes_xywh = []
            scores = []
            for (x1, y1, x2, y2, score) in detections_:
                boxes_xywh.append([int(x1), int(y1), int(x2 - x1), int(y2 - y1)])
                scores.append(float(score))
            try:
                idxs = cv2.dnn.NMSBoxes(boxes_xywh, scores, 0.2, 0.5)
                # cv2 returns list of lists or a flat list depending on version
                idxs_flat = []
                if isinstance(idxs, (list, tuple)):
                    for i in idxs:
                        if isinstance(i, (list, tuple, np.ndarray)):
                            idxs_flat.append(int(i[0]))
                        else:
                            idxs_flat.append(int(i))
                elif isinstance(idxs, np.ndarray):
                    idxs_flat = idxs.flatten().tolist()
                else:
                    idxs_flat = [int(idxs)]
                for i in idxs_flat:
                    filtered.append(detections_[i])
            except Exception:
                filtered = detections_
        else:
            filtered = []

        # draw filtered vehicle boxes
        for x1, y1, x2, y2, score in filtered:
            cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)

        # update tracker (single image, used only to keep API consistent)
        try:
            track_ids = mot_tracker.update(np.asarray(filtered))
        except Exception:
            track_ids = []

        # license plates: draw all detected plate boxes and OCR their crops
        license_plates = license_plate_detector(img)[0]
        for lp in license_plates.boxes.data.tolist():
            x1, y1, x2, y2, score, class_id = lp
            x1i, y1i, x2i, y2i = int(x1), int(y1), int(x2), int(y2)
            # draw plate bbox
            cv2.rectangle(img, (x1i, y1i), (x2i, y2i), (0, 0, 255), 2)
            # crop and OCR
            lp_crop = img[y1i:y2i, x1i:x2i]
            if lp_crop.size == 0:
                continue
            # Try OCR on original color crop first, then grayscale if needed
            text, text_score = read_license_plate(lp_crop)
            if text is None:
                # Fallback: try grayscale without aggressive thresholding
                lp_gray = cv2.cvtColor(lp_crop, cv2.COLOR_BGR2GRAY)
                text, text_score = read_license_plate(lp_gray)
            if not text:
                display_text = 'NO_OCR'
            else:
                display_text = text
                # Get vehicle type by matching bbox overlap
                vehicle_type = 'vehicle'
                for d in detections.boxes.data.tolist():
                    dx1, dy1, dx2, dy2, dscore, dclass_id = d
                    # Check if license plate is inside vehicle bbox
                    if (x1i > dx1 and y1i > dy1 and x2i < dx2 and y2i < dy2):
                        if int(dclass_id) in vehicles:
                            vehicle_type = COCO_ID_TO_NAME.get(int(dclass_id), 'vehicle')
                            break
                # Log to database when text is successfully detected
                save_plate_and_log(lp_crop, text, text_score if text_score else 0.0, vehicle_type, 0, 0)
            
            cv2.putText(img, display_text, (x1i, max(12, y1i - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,0,255), 2)
            print(f'Plate: {display_text} (score={0.0 if text is None else text_score:.2f}) at bbox {(x1i,y1i,x2i,y2i)}')

        # optionally save result image
        if args.save_out and args.out is not None:
            out_path = args.out if args.out.lower().endswith(('.jpg', '.png')) else args.out.replace('.mp4', '.jpg')
            cv2.imwrite(out_path, img)
            print('Saved result to', out_path)

        # show image until user closes (press 'q')
        if not args.no_window:
            while True:
                cv2.imshow('ANPR image (press q to close)', img)
                if cv2.waitKey(100) & 0xFF == ord('q'):
                    break
            cv2.destroyAllWindows()
        raise SystemExit(0)

    # video / live
    if args.mode == 'live':
        try:
            cam_index = int(args.input)
        except:
            cam_index = 0
        cap = cv2.VideoCapture(cam_index)
    else:
        cap = cv2.VideoCapture(args.input)

    if not cap.isOpened():
        raise SystemExit(f'Cannot open source {args.input}')

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) if cap.get(cv2.CAP_PROP_FPS) > 0 else 25

    # output writer (optional)
    out_writer = None
    if args.save_out and args.out is not None:
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out_writer = cv2.VideoWriter(args.out, fourcc, fps, (width, height))

    frame_nmr = -1
    ret = True

    last_track_ids = []
    last_results = {}
    detect_interval = max(1, args.detect_interval)
    prev_detect_time = 0.0

    # detection thread setup to avoid blocking UI
    frame_queue = queue.Queue(maxsize=1)
    lock = threading.Lock()
    stop_event = threading.Event()

    def detector_worker():
        global last_track_ids, last_results, prev_detect_time
        while not stop_event.is_set():
            try:
                item = frame_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            frm_n, frm = item
            t0d = time.time()
            # object detection
            detections = coco_model(frm)[0]
            detections_ = []
            for d in detections.boxes.data.tolist():
                x1, y1, x2, y2, score, class_id = d
                if int(class_id) in vehicles:
                    detections_.append([x1, y1, x2, y2, score])

            # update tracker
            if len(detections_) > 0:
                track_ids_local = mot_tracker.update(np.asarray(detections_))
            else:
                track_ids_local = mot_tracker.update(np.empty((0, 5)))

            # [NEW] Track best OCR results to avoid re-running expensive OCR
            # Format: { car_id: {'text': 'KA05...', 'score': 0.85} }
            global vehicle_ocr_cache
            if 'vehicle_ocr_cache' not in globals():
                vehicle_ocr_cache = {}

            # license plates detection/recognition
            license_plates = license_plate_detector(frm)[0]
            results_local = {}
            for lp in license_plates.boxes.data.tolist():
                x1, y1, x2, y2, score, class_id = lp
                car = get_car(lp, track_ids_local)
                if isinstance(car, (list, tuple, np.ndarray)) and car[-1] != -1:
                    xcar1, ycar1, xcar2, ycar2, car_id = car
                    
                    # [OPTIMIZATION] Check if we already have a high-confidence reading for this car
                    # If we do, SKIP the expensive read_license_plate() call
                    cached_data = vehicle_ocr_cache.get(car_id)
                    
                    # Lowered threshold from 0.85 to 0.75 to accept "good enough" readings
                    if cached_data and cached_data['score'] > 0.75:
                        # Use cached result
                        text = cached_data['text']
                        text_score = cached_data['score']
                    else:
                        # We need to run OCR
                        lp_crop = frm[int(y1):int(y2), int(x1):int(x2), :]
                        if lp_crop.size == 0:
                            continue
                        
                        # Try OCR
                        text, text_score = read_license_plate(lp_crop)
                        if text is None:
                            lp_gray = cv2.cvtColor(lp_crop, cv2.COLOR_BGR2GRAY)
                            text, text_score = read_license_plate(lp_gray)
                        
                        if text is None:
                            text = ''
                            text_score = 0.0
                        
                        # Update cache if this result is better or if we don't have one
                        if text and len(text) > 4: # Basic length check
                            if not cached_data or text_score > cached_data['score']:
                                vehicle_ocr_cache[car_id] = {'text': text, 'score': text_score}

                    # Log to database if text is successfully detected (debounce logic handles duplicates)
                    # Lowered threshold from 0.45 to 0.2 to catch difficult plates
                    if text and text != '' and text_score > 0.2:
                        # Get vehicle type
                        vehicle_type = 'vehicle'
                        for d in detections.boxes.data.tolist():
                            dx1, dy1, dx2, dy2, dscore, dclass_id = d
                            if (xcar1 < dx2 and xcar2 > dx1 and ycar1 < dy2 and ycar2 > dy1):
                                if int(dclass_id) in vehicles:
                                    vehicle_type = COCO_ID_TO_NAME.get(int(dclass_id), 'vehicle')
                                    break
                        
                        # Only save if we just computed it or if debounce allows (save_plate checks logic)
                        # Actually save_plate_and_log writes to DB. 
                        # We should only call it if we actually want to log.
                        # But wait, debounce is inside the loop in original code? 
                        # No, debounce was added in the MAIN loop, but this is the THREAD worker.
                        # IMPORTANT: The user's code structure has "detector_worker" and "main loop".
                        
                        # [FIXED] Debounce Logic for Multiple Vehicles
                        # Ensure we can log multiple DIFFERENT plates at the same time
                        # while still debouncing the SAME plate.
                        
                        current_time = time.time()
                        global processed_numbers
                        if 'processed_numbers' not in globals():
                            processed_numbers = {}

                        # Check if THIS specific plate is in cooldown
                        last_time = processed_numbers.get(text, 0)
                        if (current_time - last_time) > 60.0:
                             # Log it
                             save_plate_and_log(lp_crop, text, text_score, vehicle_type, car_id, frm_n)
                             # Update timestamp
                             processed_numbers[text] = current_time
                             print(f"Logged: {text}") 
                        else:
                             # print(f"Skipping duplicate: {text}")
                             pass

                    results_local[car_id] = {'car': {'bbox': [xcar1, ycar1, xcar2, ycar2]},
                                             'license_plate': {'bbox': [x1, y1, x2, y2],
                                                               'text': text,
                                                               'bbox_score': score,
                                                               'text_score': text_score}}
            with lock:
                last_track_ids = track_ids_local
                last_results = results_local
                results[frm_n] = results_local if results_local else results.get(frm_n, {})
            prev_detect_time = time.time() - t0d
            frame_queue.task_done()

    detector_thread = threading.Thread(target=detector_worker, daemon=True)
    detector_thread.start()

    start_time = time.time()

    while True:
        frame_nmr += 1
        ret, frame = cap.read()
        if not ret:
            break

        do_detect = (frame_nmr % detect_interval == 0)
        t0 = time.time()

        # if it's time to detect, push latest frame into the detector queue (non-blocking)
        if do_detect:
            try:
                frame_queue.put_nowait((frame_nmr, frame.copy()))
            except queue.Full:
                # busy, drop this detection request (detector will pick up latest available)
                pass

            # adapt detect interval based on last detection time (best-effort)
            if args.realtime and fps > 0 and prev_detect_time > 0:
                frame_duration = 1.0 / fps
                detect_interval = max(1, int(np.ceil(prev_detect_time / frame_duration)))

        # Visualization: draw last tracks and last_results
        with lock:
            tracks_copy = list(last_track_ids)
            results_copy = dict(last_results)

        for t in tracks_copy:
            try:
                tx1, ty1, tx2, ty2, tid = t
                draw_box_with_id(frame, (tx1, ty1, tx2, ty2), tid, color=(0, 255, 0))
            except:
                pass
        for car_id, data in results_copy.items():
            if 'license_plate' in data:
                x1, y1, x2, y2 = data['license_plate']['bbox']
                text = data['license_plate'].get('text', '')
                text_score = data['license_plate'].get('text_score', 0.0)
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
                display_text = text if text else f'NO_OCR({text_score:.2f})'
                cv2.putText(frame, display_text, (int(x1), int(y1) - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,0,255), 2)

        # write and display
        if out_writer is not None:
            out_writer.write(frame)

        if not args.no_window:
            # scale to fit screen without cropping
            max_w, max_h = 1280, 720
            scale = min(1.0, max_w / width, max_h / height)
            disp_w, disp_h = max(1, int(width * scale)), max(1, int(height * scale))
            vis_frame = cv2.resize(frame, (disp_w, disp_h))
            cv2.imshow('ANPR (press q to quit)', vis_frame)

            # compute wait to try to match video fps (only best-effort)
            if fps > 0:
                frame_duration_ms = 1000.0 / fps
                processing_ms = (time.time() - t0) * 1000.0
                wait_ms = int(max(1, frame_duration_ms - processing_ms))
            else:
                wait_ms = 1

            if cv2.waitKey(wait_ms) & 0xFF == ord('q'):
                break

    # cleanup
    if out_writer is not None:
        out_writer.release()
    cap.release()
    if not args.no_window:
        cv2.destroyAllWindows()

    # stop detector thread
    stop_event.set()
    detector_thread.join(timeout=1.0)
    
    # [NEW] Cleanup GPIO
    gpio_handler.cleanup()

    # results are already saved to database via save_plate_and_log()
    print('Finished. Results saved to SQLite database and visualized video to', args.out)
