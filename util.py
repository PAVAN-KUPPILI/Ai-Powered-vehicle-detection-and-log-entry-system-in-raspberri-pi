import string
import easyocr
import cv2
import numpy as np

# Initialize the OCR reader
reader = easyocr.Reader(['en'], gpu=False)

# Character conversion mapping - ONLY obvious OCR mistakes
# Being conservative to avoid converting valid characters
# Character conversion mapping
# Maps characters (letters) to integers (digits)
dict_char_to_int = {
    'O': '0',
    'I': '1',
    'J': '3',
    'A': '4',
    'G': '6',
    'S': '5',
    'Z': '2',
    'B': '8',
    'D': '0',
    'T': '1',
    'L': '1',
    'Q': '0'
}

# Maps integers (digits) to characters (letters)
dict_int_to_char = {
    '0': 'O',
    '1': 'I',
    '3': 'J',
    '4': 'A',
    '6': 'G',
    '5': 'S',
    '2': 'Z',
    '8': 'B'
}


def write_csv(results, output_path):
    """
    Write the results to a CSV file.

    Args:
        results (dict): Dictionary containing the results.
        output_path (str): Path to the output CSV file.
    """
    with open(output_path, 'w') as f:
        f.write('{},{},{},{},{},{},{}\n'.format('frame_nmr', 'car_id', 'car_bbox',
                                                'license_plate_bbox', 'license_plate_bbox_score', 'license_number',
                                                'license_number_score'))

        for frame_nmr in results.keys():
            for car_id in results[frame_nmr].keys():
                print(results[frame_nmr][car_id])
                if 'car' in results[frame_nmr][car_id].keys() and \
                   'license_plate' in results[frame_nmr][car_id].keys() and \
                   'text' in results[frame_nmr][car_id]['license_plate'].keys():
                    f.write('{},{},{},{},{},{},{}\n'.format(frame_nmr,
                                                            car_id,
                                                            '[{} {} {} {}]'.format(
                                                                results[frame_nmr][car_id]['car']['bbox'][0],
                                                                results[frame_nmr][car_id]['car']['bbox'][1],
                                                                results[frame_nmr][car_id]['car']['bbox'][2],
                                                                results[frame_nmr][car_id]['car']['bbox'][3]),
                                                            '[{} {} {} {}]'.format(
                                                                results[frame_nmr][car_id]['license_plate']['bbox'][0],
                                                                results[frame_nmr][car_id]['license_plate']['bbox'][1],
                                                                results[frame_nmr][car_id]['license_plate']['bbox'][2],
                                                                results[frame_nmr][car_id]['license_plate']['bbox'][3]),
                                                            results[frame_nmr][car_id]['license_plate']['bbox_score'],
                                                            results[frame_nmr][car_id]['license_plate']['text'],
                                                            results[frame_nmr][car_id]['license_plate']['text_score'])
                            )
        f.close()


def license_complies_format(text):
    """
    Check if the license plate text complies with common Indian formats.
    Standard: AA 00 AA 0000 (10 chars)
    Others: AA 00 A 0000 (9 chars), AA 00 0000 (8 chars)
    """
    if len(text) < 7 or len(text) > 10:
        return False

    # Common Indian pattern: [Letter, Letter, Digit, Digit, ...]
    if not (text[0].isalpha() and text[1].isalpha()):
        return False
        
    # Standard 10-char: AA 00 AA 0000
    if len(text) == 10:
        if text[2:4].isdigit() and text[4:6].isalpha() and text[6:10].isdigit():
            return True
            
    # 9-char: AA 00 A 0000
    if len(text) == 9:
        if text[2:4].isdigit() and text[4].isalpha() and text[5:9].isdigit():
            return True
        if text[2:4].isdigit() and text[4:6].isalpha() and text[6:9].isdigit():
            return True

    # 8-char: AA 00 0000
    if len(text) == 8:
        if text[2:4].isdigit() and text[4:8].isdigit():
            return True

    return False


def format_license(text):
    """
    Format the license plate text by converting characters based on their expected position 
    in Indian plate formats.
    """
    license_plate_ = list(text)
    
    # First 2 should be letters
    for i in range(min(2, len(text))):
        if text[i] in dict_int_to_char:
            license_plate_[i] = dict_int_to_char[text[i]]
            
    # Next 2 should be digits
    for i in range(2, min(4, len(text))):
        if text[i] in dict_char_to_int:
            license_plate_[i] = dict_char_to_int[text[i]]

    # For 10 characters: AA 00 AA 0000
    if len(text) == 10:
        for i in [4, 5]:
            if text[i] in dict_int_to_char:
                license_plate_[i] = dict_int_to_char[text[i]]
        for i in range(6, 10):
            if text[i] in dict_char_to_int:
                license_plate_[i] = dict_char_to_int[text[i]]
                
    # For 9 characters: AA 00 A 0000 or AA 00 AA 000
    elif len(text) == 9:
        # Heuristic: if 5th char is alpha, assume AA 00 A 0000
        if text[4].isalpha() or text[4] in dict_int_to_char:
             license_plate_[4] = dict_int_to_char.get(text[4], text[4])
             for i in range(5, 9):
                 license_plate_[i] = dict_char_to_int.get(text[i], text[i])
        else:
             # Assume AA 00 AA 000? (Less common but possible)
             pass

    return "".join(license_plate_)


def read_license_plate(license_plate_crop):
    """
    Read the license plate text from the given cropped image.
    With multiple preprocessing strategies to improve OCR accuracy.

    Args:
        license_plate_crop (numpy.ndarray): Cropped image containing the license plate.

    Returns:
        tuple: Tuple containing the formatted license plate text and its confidence score.
    """
    best_text = None
    best_score = 0.0
    
    # [ENHANCEMENT] Pre-process the crop to make it bigger and sharper
    # 1. Upscale (Zoom in) - often plates are too small
    scale_factor = 2
    if license_plate_crop.shape[0] < 100: # If height is small
        scale_factor = 3
    
    # Resize
    processed_crop = cv2.resize(license_plate_crop, None, fx=scale_factor, fy=scale_factor, interpolation=cv2.INTER_CUBIC)
    
    # 2. Sharpening (Double Kernel / Two-Stage)
    # Stage 1: Basic Kernel Sharpening
    kernel1 = np.array([[0, -1, 0],
                        [-1, 5, -1],
                        [0, -1, 0]])
    processed_crop = cv2.filter2D(processed_crop, -1, kernel1)

    # Stage 2: Unsharp Masking (adds micro-contrast without over-blooming)
    gaussian_blur = cv2.GaussianBlur(processed_crop, (0, 0), 2.0)
    processed_crop = cv2.addWeighted(processed_crop, 1.5, gaussian_blur, -0.5, 0)
    
    # 3. Add White Border - helps OCR not get confused by edges
    processed_crop = cv2.copyMakeBorder(processed_crop, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    
    # Try multiple preprocessing strategies on the ENHANCED image
    candidates = []
    
    # Strategy 1: Enhanced Color Image
    try:
        detections = reader.readtext(processed_crop)
        if detections:
            # Strip symbols and keep only alphanumeric
            text = ''.join([d[1].upper() for d in detections])
            text = ''.join(c for c in text if c.isalnum())
            score = np.mean([d[2] for d in detections])
            if text:
                candidates.append((text, score, 'enhanced_color'))
                # [SPEEDUP] If Strategy 1 is very good, don't bother with others
                if score > 0.85 and len(text) >= 8:
                    pass # We'll check candidates pick after
    except Exception:
        pass
    
    # Strategy 2: Grayscale + Contrast
    if not any(c[1] > 0.85 for c in candidates):
        try:
            if len(processed_crop.shape) == 3:
                gray = cv2.cvtColor(processed_crop, cv2.COLOR_BGR2GRAY)
            else:
                gray = processed_crop
            
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced_gray = clahe.apply(gray)
            
            detections = reader.readtext(enhanced_gray)
            if detections:
                text = ''.join([d[1].upper() for d in detections])
                text = ''.join(c for c in text if c.isalnum())
                score = np.mean([d[2] for d in detections])
                if text:
                    candidates.append((text, score, 'enhanced_gray'))
        except Exception:
            pass
    
    # Strategy 3: Binarization (Black & White)
    if not any(c[1] > 0.85 for c in candidates):
        try:
            if len(processed_crop.shape) == 3:
                gray = cv2.cvtColor(processed_crop, cv2.COLOR_BGR2GRAY)
            else:
                gray = processed_crop
                
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            detections = reader.readtext(binary)
            if detections:
                text = ''.join([d[1].upper() for d in detections])
                text = ''.join(c for c in text if c.isalnum())
                score = np.mean([d[2] for d in detections])
                if text:
                    candidates.append((text, score, 'binary'))
        except Exception:
            pass
    
    # Pick best candidate based on Indian Plate Format
    for text, score, strategy in candidates:
        formatted = format_license(text)
        if license_complies_format(formatted) and score > best_score:
            best_text = formatted
            best_score = score
    
    # Fallback to best overall alphanumeric string if no strict format match found
    if not best_text:
        for text, score, strategy in candidates:
            if len(text) >= 4 and len(text) <= 12 and score > best_score:
                best_text = text
                best_score = score
    
    return best_text, best_score if best_text else None
    
    return best_text, best_score if best_text else None


def get_car(license_plate, vehicle_track_ids):
    """
    Retrieve the vehicle coordinates and ID based on the license plate coordinates.

    Args:
        license_plate (tuple): Tuple containing the coordinates of the license plate (x1, y1, x2, y2, score, class_id).
        vehicle_track_ids (list): List of vehicle track IDs and their corresponding coordinates.

    Returns:
        tuple: Tuple containing the vehicle coordinates (x1, y1, x2, y2) and ID.
    """
    x1, y1, x2, y2, score, class_id = license_plate

    foundIt = False
    for j in range(len(vehicle_track_ids)):
        xcar1, ycar1, xcar2, ycar2, car_id = vehicle_track_ids[j]

        if x1 > xcar1 and y1 > ycar1 and x2 < xcar2 and y2 < ycar2:
            car_indx = j
            foundIt = True
            break

    if foundIt:
        return vehicle_track_ids[car_indx]

    return -1, -1, -1, -1, -1
