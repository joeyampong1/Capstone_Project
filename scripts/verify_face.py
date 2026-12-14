"""
Face verification script.
Usage:
    python verify_face.py <standalone_id_path> <selfie_path>

Output (JSON):
    {"success": true, "match": true, "distance": 0.4118, "confidence": 72.55}
    {"success": false, "error": "..."}
"""
import json
import sys
import face_recognition
import numpy as np
from PIL import Image, ImageOps


def load_rgb_image(image_path):
    with Image.open(image_path) as raw_img:
        transposed = ImageOps.exif_transpose(raw_img)
        rgb_img = transposed.convert("RGB")
        return np.array(rgb_img)


def resize_for_cnn(img, max_dim=800):
    height, width = img.shape[:2]
    largest_side = max(height, width)
    if largest_side <= max_dim:
        return img

    scale = max_dim / float(largest_side)
    new_width = max(1, int(round(width * scale)))
    new_height = max(1, int(round(height * scale)))

    resized = Image.fromarray(img).resize((new_width, new_height), Image.Resampling.BILINEAR)
    return np.array(resized)


def detect_faces(img):
    # 1. Try fast HOG detector first
    locations = face_recognition.face_locations(img, model="hog")
    if len(locations) > 0:
        return locations

    # 2. Fallback to CNN detector on a resized copy to protect CPU/RAM
    try:
        height, width = img.shape[:2]
        cnn_img = resize_for_cnn(img, max_dim=800)
        cnn_h, cnn_w = cnn_img.shape[:2]

        locations = face_recognition.face_locations(cnn_img, model="cnn")
        if not locations:
            return []

        scale_y = height / float(cnn_h)
        scale_x = width / float(cnn_w)

        scaled_locations = []
        for top, right, bottom, left in locations:
            scaled_locations.append((
                max(0, int(round(top * scale_y))),
                min(width, int(round(right * scale_x))),
                min(height, int(round(bottom * scale_y))),
                max(0, int(round(left * scale_x))),
            ))
        return scaled_locations
    except Exception:
        return []


def compute_confidence(distance, tolerance=0.6):
    dist = float(distance)
    if dist <= tolerance:
        score = (1.0 - (dist / tolerance) * 0.40) * 100.0
    else:
        score = max(0.0, (1.0 - dist) * 100.0)
    return max(0.0, min(100.0, score))


# ================================================================
# HELPER: Get face encoding from a single image
# ================================================================
def get_face_encoding(image_path):
    try:
        img = load_rgb_image(image_path)
    except Exception as e:
        return None, f"Cannot load image: {e}"

    locations = detect_faces(img)

    if len(locations) == 0:
        return None, "No face detected."

    # SORT FACES BY AREA (Take the biggest face)
    def area(loc):
        top, right, bottom, left = loc
        return (bottom - top) * (right - left)

    locations.sort(key=area, reverse=True)

    # FACE ENCODING (128-D vectors)
    encodings = face_recognition.face_encodings(img, known_face_locations=[locations[0]])

    if not encodings:
        return None, "Could not encode face."

    return encodings[0], None


# ================================================================
# MAIN FUNCTION
# ================================================================
def main():
    if len(sys.argv) < 3:
        print(json.dumps({"success": False, "error": "Missing arguments: Need Standalone ID and Selfie paths"}))
        return

    id_path = sys.argv[1]
    selfie_path = sys.argv[2]
    tolerance = 0.6

    # 1. Get ID Face Encoding
    id_encoding, error = get_face_encoding(id_path)
    if error:
        print(json.dumps({"success": False, "error": f"ID Error: {error}"}))
        return

    # 2. Get Selfie Face Encoding
    selfie_encoding, error = get_face_encoding(selfie_path)
    if error:
        print(json.dumps({"success": False, "error": f"Selfie Error: {error}"}))
        return

    # 3. FACE COMPARISON — Euclidean Distance
    distance = face_recognition.face_distance([id_encoding], selfie_encoding)[0]
    is_match = bool(distance < tolerance)
    confidence = compute_confidence(distance, tolerance=tolerance)

    print(json.dumps({
        "success": True,
        "match": is_match,
        "distance": round(float(distance), 4),
        "confidence": round(confidence, 2)
    }))


if __name__ == "__main__":
    main()
