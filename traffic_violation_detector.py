import cv2
import numpy as np
import easyocr
import mysql.connector
from ultralytics import YOLO
from datetime import datetime
import os
import sys
import argparse
import tkinter as tk
from tkinter import filedialog, messagebox

# Load models
print("Loading YOLO models...")
try:
    helmet_model = YOLO("Weights/best.pt")
    print("Helmet model loaded.")
except Exception as e:
    print(f"Error loading helmet model: {e}")
    sys.exit(1)

try:
    plate_model = YOLO("Weights/license_plate_detector.pt")
    print("Plate model loaded.")
except Exception as e:
    print(f"Error loading plate model: {e}")
    sys.exit(1)

try:
    # Try YOLOv11 first, fallback to YOLOv8
    try:
        general_model = YOLO("yolov11n.pt")  # YOLOv11 for better performance
        print("YOLOv11 general model loaded.")
    except:
        general_model = YOLO("yolov8n.pt")  # Fallback to YOLOv8
        print("YOLOv8 general model loaded.")
except Exception as e:
    print(f"Error loading general model: {e}")
    sys.exit(1)

try:
    reader = easyocr.Reader(['en'])
    print("EasyOCR loaded.")
except Exception as e:
    print(f"Error loading EasyOCR: {e}")
    sys.exit(1)

print("All models loaded successfully.")

# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        passwd="root",
        database="TrafficDB"
    )

# Object classes
helmet_classes = ['With Helmet', 'Without Helmet']

def detect_violations(img):
    violations = []
    annotated_img = img.copy()

    try:
        # General object detection
        general_results = general_model(img)
        vehicles = []
        persons = []

        for r in general_results:
            boxes = r.boxes
            for box in boxes:
                cls = int(box.cls[0])
                class_name = general_model.names[cls]
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                if class_name in ['car', 'motorcycle', 'bike', 'truck', 'bus']:
                    vehicles.append((class_name, (x1, y1, x2, y2)))
                    cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (255, 255, 0), 2)  # Cyan for vehicles
                    cv2.putText(annotated_img, class_name, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 0), 2)
                elif class_name == 'person':
                    persons.append((x1, y1, x2, y2))
                    cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (255, 165, 0), 2)  # Orange for persons
                    cv2.putText(annotated_img, 'Person', (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 165, 0), 2)
    except Exception as e:
        print(f"Error in general detection: {e}")

    try:
        # Helmet detection for persons
        helmet_results = helmet_model(img)
        persons_with_helmet = 0
        persons_without_helmet = 0

        for r in helmet_results:
            boxes = r.boxes
            for box in boxes:
                cls = int(box.cls[0])
                class_name = helmet_classes[cls]
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                if class_name == 'With Helmet':
                    color = (0, 255, 0)  # Green
                    persons_with_helmet += 1
                else:
                    color = (0, 0, 255)  # Red
                    persons_without_helmet += 1
                    violations.append(('No Helmet', (x1, y1, x2, y2)))

                cv2.rectangle(annotated_img, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated_img, class_name, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
    except Exception as e:
        print(f"Error in helmet detection: {e}")

    # Check for triple riding (more than 2 persons on motorcycle)
    for vehicle_type, vehicle_bbox in vehicles:
        if vehicle_type in ['motorcycle', 'bike']:
            vx1, vy1, vx2, vy2 = vehicle_bbox
            persons_on_vehicle = 0
            for px1, py1, px2, py2 in persons:
                # Check if person is within vehicle bbox (simple overlap check)
                if px1 < vx2 and px2 > vx1 and py1 < vy2 and py2 > vy1:
                    persons_on_vehicle += 1

            if persons_on_vehicle > 2:
                violations.append(('Triple Riding', vehicle_bbox))
                cv2.rectangle(annotated_img, (vx1, vy1), (vx2, vy2), (0, 0, 255), 3)  # Red thicker border
                cv2.putText(annotated_img, 'TRIPLE RIDING VIOLATION', (vx1, vy1 - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)

    # Detect license plates for violations
    plate_text = None
    if violations:
        try:
            plate_results = plate_model(img, conf=0.1)

            for r_plate in plate_results:
                boxes_plate = r_plate.boxes
                if len(boxes_plate) > 0:
                    best_plate_box = boxes_plate[0]
                    px1, py1, px2, py2 = map(int, best_plate_box.xyxy[0])

                    # Crop plate
                    padding = 5
                    py1_crop, py2_crop = max(0, py1 - padding), min(img.shape[0], py2 + padding)
                    px1_crop, px2_crop = max(0, px1 - padding), min(img.shape[1], px2 + padding)
                    plate_crop = img[py1_crop:py2_crop, px1_crop:px2_crop]

                    # OCR
                    try:
                        ocr_result = reader.readtext(plate_crop)
                        if ocr_result:
                            plate_text = "".join(filter(str.isalnum, ocr_result[0][1])).upper()
                            cv2.rectangle(annotated_img, (px1, py1), (px2, py2), (255, 0, 0), 2)  # Blue for plate
                            cv2.putText(annotated_img, plate_text, (px1, py1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 0, 0), 2)
                    except Exception as e:
                        print(f"OCR Error: {e}")
        except Exception as e:
            print(f"Error in plate detection: {e}")

    return annotated_img, violations, plate_text

def log_violation(violation_type, vehicle_number, image_path):
    try:
        db = get_db_connection()
        cursor = db.cursor()

        now = datetime.now()
        date = now.date()
        time = now.time()

        query = "INSERT INTO violation (date, time, violation_type, vehicle_number, image_path) VALUES (%s, %s, %s, %s, %s)"
        values = (date, time, violation_type, vehicle_number, image_path)

        cursor.execute(query, values)
        db.commit()
        cursor.close()
        db.close()
        print(f"Violation logged: {violation_type} - {vehicle_number}")
    except Exception as e:
        print(f"Database error: {e}")

def process_image(image_path):
    if not os.path.exists(image_path):
        print(f"Image file not found: {image_path}")
        return

    img = cv2.imread(image_path)
    if img is None:
        print(f"Could not read image: {image_path}")
        return

    print("Processing image...")
    annotated_img, violations, plate_text = detect_violations(img)

    # Save annotated image
    output_path = f"processed_{os.path.basename(image_path)}"
    cv2.imwrite(output_path, annotated_img)
    print(f"Processed image saved as: {output_path}")

    # Log violations
    for violation_type, bbox in violations:
        log_violation(violation_type, plate_text, output_path)

    # Display
    cv2.imshow('Original', img)
    cv2.imshow('Processed', annotated_img)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

def process_video(video_path):
    if not os.path.exists(video_path):
        print(f"Video file not found: {video_path}")
        return

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"Could not open video: {video_path}")
        return

    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        print(f"Processing frame {frame_count}...")

        annotated_frame, violations, plate_text = detect_violations(frame)

        # Log violations (only log once per video for simplicity, or per frame if needed)
        if violations and frame_count == 1:  # Log only for first violation frame
            output_path = f"processed_frame_{frame_count}_{os.path.basename(video_path)}.jpg"
            cv2.imwrite(output_path, annotated_frame)
            for violation_type, bbox in violations:
                log_violation(violation_type, plate_text, output_path)

        # Display
        cv2.imshow('Video Processing', annotated_frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Video processing completed.")

def select_file_gui():
    root = tk.Tk()
    root.withdraw()  # Hide the main window

    file_path = filedialog.askopenfilename(
        title="Select Image or Video File",
        filetypes=[
            ("Image files", "*.png *.jpg *.jpeg *.bmp *.tiff"),
            ("Video files", "*.mp4 *.avi *.mov *.mkv"),
            ("All files", "*.*")
        ]
    )

    if file_path:
        # Determine type
        if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff')):
            input_type = 'image'
        elif file_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')):
            input_type = 'video'
        else:
            messagebox.showerror("Error", "Unsupported file type")
            return

        try:
            if input_type == 'image':
                process_image(file_path)
            elif input_type == 'video':
                process_video(file_path)
            messagebox.showinfo("Success", "Processing completed!")
        except Exception as e:
            messagebox.showerror("Error", f"Processing failed: {str(e)}")
    else:
        print("No file selected")

def main():
    if len(sys.argv) > 1:
        # Command line mode
        parser = argparse.ArgumentParser(description='Traffic Violation Detection')
        parser.add_argument('input_path', help='Path to image or video file')
        parser.add_argument('--type', choices=['image', 'video'], help='Input type (auto-detected if not specified)')

        args = parser.parse_args()

        input_path = args.input_path
        input_type = args.type

        if not input_type:
            if input_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff')):
                input_type = 'image'
            elif input_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')):
                input_type = 'video'
            else:
                print("Could not determine input type. Please specify --type image or --type video")
                return

        if input_type == 'image':
            process_image(input_path)
        elif input_type == 'video':
            process_video(input_path)
    else:
        # GUI mode
        select_file_gui()

if __name__ == "__main__":
    main()